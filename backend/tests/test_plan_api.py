from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from routing.domain.route import Route
from routing.providers import valhalla
from routing.providers.errors import NoRouteError, ProviderError
from tests.routes import eastbound

client = APIClient()


def trip(**changes) -> dict:
    return {
        "origin": {"label": "Start", "lat": 40.0, "lon": -90.0},
        "destination": {"label": "End", "lat": 40.0, "lon": -89.0},
        "depart_at": (timezone.now() + timedelta(hours=1)).isoformat(),
        "load_lb": 42000,
        "interval_mi": 25,
        **changes,
    }


def without(field: str) -> dict:
    body = trip()
    del body[field]
    return body


@pytest.fixture
def three_routes(monkeypatch):
    routes = [
        eastbound(40.0, seconds=4000),
        eastbound(40.2, seconds=3600),
        eastbound(40.4, seconds=5000),
    ]
    monkeypatch.setattr(valhalla, "fetch_routes", lambda *args, **kwargs: routes)


@pytest.mark.parametrize(
    ("body", "field", "code"),
    [
        (without("origin"), "origin", "required"),
        (without("destination"), "destination", "required"),
        (trip(origin={"label": "Nowhere", "lat": 91, "lon": 0}), "origin.lat", "max_value"),
        (trip(destination=trip()["origin"]), "destination", "same_place"),
        (
            trip(depart_at=(timezone.now() - timedelta(hours=2)).isoformat()),
            "depart_at",
            "too_early",
        ),
        (
            trip(depart_at=(timezone.now() + timedelta(days=15)).isoformat()),
            "depart_at",
            "too_late",
        ),
        (trip(depart_at="tomorrow"), "depart_at", "invalid"),
        (trip(load_lb=-1), "load_lb", "min_value"),
        (trip(load_lb=80001), "load_lb", "max_value"),
        (trip(interval_mi=20), "interval_mi", "invalid_choice"),
    ],
)
def test_invalid_request_is_rejected_with_the_field_and_code(body, field, code):
    response = client.post("/api/plan", body, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["field"] == field
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"]


@pytest.mark.parametrize(
    "changes",
    [
        {"load_lb": 0},
        {"load_lb": 80000},
        {"interval_mi": 10},
        {"interval_mi": 50},
        {"depart_at": (timezone.now() - timedelta(minutes=59)).isoformat()},
        {"depart_at": (timezone.now() + timedelta(days=14, minutes=-1)).isoformat()},
    ],
)
def test_values_on_the_allowed_edges_are_accepted(three_routes, changes):
    response = client.post("/api/plan", trip(**changes), format="json")

    assert response.status_code == 200


def test_plan_lists_routes_fastest_first_with_arrival_times(three_routes):
    body = trip()

    plan = client.post("/api/plan", body, format="json").json()

    assert [route["id"] for route in plan["routes"]] == ["r1", "r2", "r3"]
    assert [route["duration_s"] for route in plan["routes"]] == [3600, 4000, 5000]
    assert plan["routes"][0]["geometry"][0] == [-90.0, 40.2]
    depart_at = timezone.datetime.fromisoformat(body["depart_at"])
    arrive_at = timezone.datetime.fromisoformat(plan["routes"][0]["arrive_at"])
    assert arrive_at - depart_at == timedelta(hours=1)
    assert plan["warnings"] == []


def test_unscored_weather_is_reported_as_unknown_not_calm(three_routes):
    plan = client.post("/api/plan", trip(), format="json").json()

    route = plan["routes"][0]
    assert plan["recommended_route_id"] is None
    assert route["worst_level"] == "unknown"
    assert route["miles_by_level"]["unknown"] == route["distance_mi"]
    assert route["miles_by_level"]["low"] == 0


def test_plan_warns_when_fewer_than_three_routes_exist(monkeypatch):
    def fetch_routes(origin, destination, weight_kg, timeout_s, via=None):
        if via is not None:
            raise ProviderError("no detour")
        return [eastbound(40.0), eastbound(40.2)]

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)

    plan = client.post("/api/plan", trip(), format="json").json()

    assert len(plan["routes"]) == 2
    assert plan["warnings"] == ["Only 2 distinct routes found for this trip."]


def test_router_failure_becomes_a_502_with_a_plain_message(monkeypatch):
    def fetch_routes(*args, **kwargs):
        raise ProviderError("The routing service did not respond. Try again.")

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)

    response = client.post("/api/plan", trip(), format="json")

    assert response.status_code == 502
    assert response.json() == {
        "error": {
            "code": "upstream_failed",
            "message": "The routing service did not respond. Try again.",
            "field": None,
        }
    }


def test_trip_the_router_cannot_route_becomes_a_422(monkeypatch):
    def fetch_routes(*args, **kwargs):
        raise NoRouteError("The routing service could not find a truck route for this trip.")

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)

    response = client.post("/api/plan", trip(), format="json")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_route"
    assert response.json()["error"]["field"] is None


def on_roads(lat: float, seconds: float, *roads: str) -> Route:
    route = eastbound(lat, seconds)
    return Route(list(roads), route.points, route.miles, route.seconds)


def test_each_route_is_named_after_a_road_the_faster_ones_do_not_use(monkeypatch):
    routes = [
        on_roads(40.0, 3600, "I 80", "I 76"),
        on_roads(40.2, 3700, "I 80", "I 88", "I 76"),
        on_roads(40.4, 3800, "I 80", "I 76"),
    ]
    monkeypatch.setattr(valhalla, "fetch_routes", lambda *args, **kwargs: routes)

    plan = client.post("/api/plan", trip(), format="json").json()

    assert [route["label"] for route in plan["routes"]] == ["via I 80", "via I 88", "Route 3"]


def test_geometry_in_the_response_is_thinned_to_the_points_that_shape_the_line(three_routes):
    plan = client.post("/api/plan", trip(), format="json").json()

    assert plan["routes"][0]["geometry"] == [[-90.0, 40.2], [-89.0, 40.2]]


def test_gross_weight_sent_to_the_router_is_capped_at_80000_lb(monkeypatch):
    weights = []

    def fetch_routes(origin, destination, weight_kg, timeout_s, via=None):
        weights.append(weight_kg)
        return [eastbound(40.0), eastbound(40.2), eastbound(40.4)]

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)

    client.post("/api/plan", trip(load_lb=20000), format="json")
    client.post("/api/plan", trip(load_lb=60000), format="json")

    assert weights == pytest.approx([53000 * 0.45359237, 80000 * 0.45359237])


def test_health_reports_ok():
    assert client.get("/api/health").json() == {"ok": True}


def test_forged_forwarded_address_does_not_get_a_fresh_throttle_bucket():
    statuses = [
        client.post("/api/plan", {}, format="json", HTTP_X_FORWARDED_FOR=f"10.0.0.{n}").status_code
        for n in range(21)
    ]

    assert statuses == [400] * 20 + [429]
