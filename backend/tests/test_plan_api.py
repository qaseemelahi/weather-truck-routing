from datetime import timedelta

import pytest
from rest_framework.exceptions import Throttled
from rest_framework.test import APIClient

from config.settings import _listed
from routing import clock
from routing.api.errors import error_response
from routing.domain.route import Route
from routing.providers import valhalla
from routing.providers.errors import NoRouteError, ProviderError
from tests.plans import client, trip
from tests.routes import eastbound

pytestmark = pytest.mark.usefixtures("calm_weather")


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"origin": None}, "origin", "required"),
        ({"destination": None}, "destination", "required"),
        ({"origin": {"label": "Nowhere", "lat": 91, "lon": 0}}, "origin.lat", "max_value"),
        (
            {"destination": {"label": "Start", "lat": 40.0, "lon": -90.0}},
            "destination",
            "same_place",
        ),
        ({"depart_at": "tomorrow"}, "depart_at", "invalid"),
        ({"load_lb": -1}, "load_lb", "min_value"),
        ({"load_lb": 80001}, "load_lb", "max_value"),
        ({"interval_mi": 20}, "interval_mi", "invalid_choice"),
    ],
)
def test_invalid_request_is_rejected_with_the_field_and_code(changes, field, code):
    body = {name: value for name, value in trip(**changes).items() if value is not None}

    response = client.post("/api/plan", body, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["field"] == field
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"]


@pytest.mark.parametrize(
    ("from_now", "code"),
    [(timedelta(hours=-2), "too_early"), (timedelta(days=14, minutes=1), "too_late")],
)
def test_departure_outside_the_forecast_is_rejected(from_now, code):
    body = trip(depart_at=(clock.now() + from_now).isoformat())

    response = client.post("/api/plan", body, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["field"] == "depart_at"
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize(
    "changes",
    [{"load_lb": 0}, {"load_lb": 80000}, {"interval_mi": 10}, {"interval_mi": 50}],
)
def test_values_on_the_allowed_edges_are_accepted(three_routes, changes):
    response = client.post("/api/plan", trip(**changes), format="json")

    assert response.status_code == 200


@pytest.mark.parametrize("from_now", [timedelta(minutes=-59), timedelta(days=14, minutes=-1)])
def test_departure_on_the_edges_of_the_forecast_is_accepted(three_routes, from_now):
    body = trip(depart_at=(clock.now() + from_now).isoformat())

    assert client.post("/api/plan", body, format="json").status_code == 200


def test_plan_warns_when_fewer_than_three_routes_exist(monkeypatch):
    def fetch_routes(origin, destination, weight_kg, timeout_s, via=None):
        if via is not None:
            raise ProviderError("no detour")
        return [eastbound(40.0), eastbound(40.2)]

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)

    plan = client.post("/api/plan", trip(), format="json").json()

    assert len(plan["routes"]) == 2
    assert plan["warnings"] == [
        {"code": "few_routes", "message": "Only 2 distinct routes found for this trip."}
    ]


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


def test_health_fails_when_the_cache_folder_cannot_be_written(settings, tmp_path):
    (tmp_path / "file").write_text("")
    unwritable = {"LOCATION": tmp_path / "file" / "cache"}
    settings.CACHES = {"default": settings.CACHES["default"] | unwritable}

    response = APIClient(raise_request_exception=False).get("/api/health")

    assert response.status_code == 500


def test_forged_forwarded_address_does_not_get_a_fresh_throttle_bucket():
    statuses = [
        client.post("/api/plan", {}, format="json", HTTP_X_FORWARDED_FOR=f"10.0.0.{n}").status_code
        for n in range(21)
    ]

    assert statuses == [400] * 20 + [429]


@pytest.mark.parametrize("path", ["/api/nothing-here", "/nothing-here"])
def test_unknown_address_gets_the_json_error_shape(path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "There is nothing at this address.",
        "field": None,
    }


def test_request_for_another_host_gets_the_json_error_shape():
    response = client.get("/api/health", HTTP_HOST="elsewhere.example")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_request"


def test_crash_gets_the_json_error_shape(monkeypatch, three_routes):
    def crash(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(valhalla, "fetch_routes", crash)
    quiet = APIClient(raise_request_exception=False)

    response = quiet.post("/api/plan", trip(), format="json")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"


def test_too_many_plans_from_one_address_are_told_when_to_come_back(three_routes):
    for _ in range(20):
        client.post("/api/plan", trip(load_lb=-1), format="json")

    response = client.post("/api/plan", trip(), format="json")

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "throttled"
    assert "Try again in" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    ("wait", "words"),
    [(None, "a minute"), (0.2, "1 second"), (1.0, "1 second"), (41.3, "42 seconds")],
)
def test_throttled_visitor_is_told_a_whole_number_of_seconds_to_wait(wait, words):
    response = error_response(Throttled(wait), {})

    assert response.data["error"]["message"] == (
        f"Too many requests from this address. Try again in {words}."
    )


def test_settings_lists_ignore_spaces_and_empty_entries(monkeypatch):
    monkeypatch.setenv("ORIGINS", " https://a.example , https://b.example,")
    monkeypatch.setenv("NO_ORIGINS", "")

    assert _listed("ORIGINS", "") == ["https://a.example", "https://b.example"]
    assert _listed("NO_ORIGINS", "http://localhost:5173") == []
