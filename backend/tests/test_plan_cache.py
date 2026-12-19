from datetime import timedelta

import pytest
from django.utils import timezone

from routing.providers import open_meteo, valhalla
from routing.providers.errors import NoRouteError, ProviderError
from routing.services import plan as plan_service
from tests.plans import client, failing_weather, plan_for, set_weather, trip
from tests.routes import eastbound
from tests.weather import steady

pytestmark = pytest.mark.usefixtures("calm_weather")


def test_retry_after_a_weather_failure_does_not_ask_the_router_again(monkeypatch, three_routes):
    body = trip()
    failing_weather(monkeypatch)
    client.post("/api/plan", body, format="json")
    set_weather(monkeypatch, {})

    response = client.post("/api/plan", body, format="json")

    assert response.status_code == 200
    assert len(three_routes) == 1


def test_changing_only_the_spacing_reuses_the_routes_and_asks_the_weather_again(
    calm_weather, three_routes
):
    body = trip(interval_mi=25)

    wide = client.post("/api/plan", body, format="json").json()
    narrow = client.post("/api/plan", body | {"interval_mi": 10}, format="json").json()

    assert len(three_routes) == 1
    assert len(calm_weather) == 2
    assert len(narrow["routes"][0]["checkpoints"]) > len(wide["routes"][0]["checkpoints"])


def test_changing_the_load_asks_the_router_again(calm_weather, three_routes):
    body = trip()

    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body | {"load_lb": 30001}, format="json")

    assert len(three_routes) == 2


def test_same_request_within_ten_minutes_is_answered_from_the_cache(calm_weather, three_routes):
    body = trip()
    renamed = body | {"origin": body["origin"] | {"label": "Another name for the same place"}}

    first = client.post("/api/plan", body, format="json").json()
    again = client.post("/api/plan", body, format="json").json()
    under_another_label = client.post("/api/plan", renamed, format="json").json()

    assert again == first == under_another_label
    assert len(calm_weather) == 1


def two_routes_only(monkeypatch, detour_error=NoRouteError) -> list[tuple]:
    calls = []

    def fetch_routes(origin, destination, weight_kg, timeout_s, via=None):
        calls.append(via)
        if via is not None:
            raise detour_error("no detour")
        return [eastbound(40.0), eastbound(40.2)]

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)
    return calls


def test_routes_cut_short_by_the_deadline_are_not_cached(monkeypatch, calm_weather):
    calls = two_routes_only(monkeypatch)
    monkeypatch.setattr(plan_service, "ROUTING_BUDGET_S", 0)
    body = trip()

    first = client.post("/api/plan", body, format="json").json()
    client.post("/api/plan", body, format="json")

    assert len(first["routes"]) == 2
    assert calls == [None, None]


def test_routes_found_while_a_detour_call_failed_are_not_cached(monkeypatch, calm_weather):
    calls = two_routes_only(monkeypatch, detour_error=ProviderError)
    body = trip()

    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body, format="json")

    assert calls.count(None) == 2


def test_two_routes_found_with_time_to_spare_are_cached(monkeypatch, calm_weather):
    calls = two_routes_only(monkeypatch)
    body = trip()

    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body, format="json")

    assert calls.count(None) == 1


def test_weather_call_may_use_the_time_the_router_left(calm_weather, three_routes, monkeypatch):
    timeouts = []

    def fetch_forecasts(points, first, last, timeout_s):
        timeouts.append(timeout_s)
        return [steady(first) for _ in points]

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)

    plan_for(load_lb=1000)
    monkeypatch.setattr(plan_service, "PLAN_DEADLINE_S", 1)
    plan_for(load_lb=2000, depart_at=(timezone.now() + timedelta(hours=5)).isoformat())

    assert timeouts == [pytest.approx(20, abs=1), 12]


def test_failed_plan_is_not_cached(monkeypatch, calm_weather):
    def fail(*args, **kwargs):
        raise ProviderError("The routing service did not respond. Try again.")

    body = trip()
    monkeypatch.setattr(valhalla, "fetch_routes", fail)
    client.post("/api/plan", body, format="json")
    routes = [eastbound(40.0), eastbound(40.2), eastbound(40.4)]
    monkeypatch.setattr(valhalla, "fetch_routes", lambda *args, **kwargs: routes)

    response = client.post("/api/plan", body, format="json")

    assert response.status_code == 200


def test_changing_only_the_spacing_asks_only_for_the_new_checkpoints(calm_weather, three_routes):
    body = trip(interval_mi=25)

    wide = client.post("/api/plan", body, format="json").json()
    narrow = client.post("/api/plan", body | {"interval_mi": 10}, format="json").json()

    first, second = calm_weather
    assert len(first) == len(checkpoint_places(wide)) + len(wide["heatmap"]["cells"])
    assert set(second) == checkpoint_places(narrow) - checkpoint_places(wide)
    assert narrow["heatmap"] == wide["heatmap"]


def test_same_roads_in_the_same_departure_hour_ask_for_no_weather_again(calm_weather, three_routes):
    ten_past = (timezone.now() + timedelta(days=1)).replace(minute=10)
    body = trip(depart_at=ten_past.isoformat())

    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body | {"load_lb": 30001}, format="json")
    a_minute_later = ten_past.replace(minute=11).isoformat()
    client.post("/api/plan", body | {"depart_at": a_minute_later}, format="json")

    assert len(three_routes) == 3
    assert len(calm_weather) == 1


def test_departure_in_another_hour_asks_for_the_weather_again(calm_weather, three_routes):
    ten_past = (timezone.now() + timedelta(days=1)).replace(minute=10)

    plan_for(depart_at=ten_past.isoformat())
    plan_for(depart_at=(ten_past + timedelta(hours=1)).isoformat())

    assert len(calm_weather) == 2


def checkpoint_places(plan: dict) -> set[tuple[float, float]]:
    return {
        (round(checkpoint["lat"], 1), round(checkpoint["lon"], 1))
        for route in plan["routes"]
        for checkpoint in route["checkpoints"]
    }
