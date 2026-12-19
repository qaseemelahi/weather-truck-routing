import base64
from datetime import datetime, timedelta

import pytest
from django.core.cache import cache
from django.core.cache.backends.base import BaseCache

from routing import clock
from routing.domain.weather import Forecast, conditions_at
from routing.providers import open_meteo, valhalla
from routing.providers.errors import DailyLimitError
from routing.services import forecasts
from tests.conftest import NOW
from tests.plans import client, plan_for, set_weather, tomorrow_at, trip
from tests.routes import eastbound
from tests.weather import hours_asked_for, recorded_requests, steady

PLACE = (40.0, -90.0)


def levels(plan: dict, route: int = 0) -> list[str]:
    return [stop["level"] for stop in plan["routes"][route]["checkpoints"]]


def unknown_heatmap_bytes(plan: dict) -> int:
    return base64.b64decode(plan["heatmap"]["risk"]).count(255)


def routes_lasting(monkeypatch, drive: timedelta) -> None:
    routes = [eastbound(lat, seconds=drive.total_seconds()) for lat in (40.0, 40.2, 40.4)]
    monkeypatch.setattr(valhalla, "fetch_routes", lambda *args, **kwargs: routes)


def test_same_roads_on_the_same_day_ask_for_no_weather_again(calm_weather, three_routes):
    body = trip(depart_at=tomorrow_at(0).isoformat())

    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body | {"load_lb": 30001}, format="json")
    for hour, minute in [(12, 34), (22, 59), (23, 0), (23, 59)]:
        plan_for(depart_at=tomorrow_at(hour, minute).isoformat())

    assert len(calm_weather) == 1


def test_another_departure_time_does_not_ask_the_router_again(calm_weather, three_routes):
    plan_for(depart_at=tomorrow_at(1).isoformat())
    plan_for(depart_at=tomorrow_at(22).isoformat())

    assert len(three_routes) == 1


def test_departure_on_another_day_asks_for_the_weather_again(calm_weather, three_routes):
    plan_for(depart_at=tomorrow_at(10).isoformat())
    plan_for(depart_at=(tomorrow_at(10) + timedelta(days=1)).isoformat())

    assert len(calm_weather) == 2


@pytest.mark.parametrize(("hour", "minute"), [(0, 0), (0, 30), (22, 30), (23, 30), (23, 59)])
def test_forecast_covers_the_trip_and_the_heatmap_whenever_the_day_it_departs(
    calm_weather, three_routes, hour, minute
):
    plan = plan_for(depart_at=tomorrow_at(hour, minute).isoformat(), interval_mi=10)

    assert set(levels(plan)) == {"low"}
    assert unknown_heatmap_bytes(plan) == 0


@pytest.mark.parametrize("days", [3, 5])
def test_forecast_covers_an_arrival_in_the_last_hour_of_a_day(calm_weather, monkeypatch, days):
    depart_at = tomorrow_at(10)
    routes_lasting(monkeypatch, tomorrow_at(23, 30) + timedelta(days=days) - depart_at)

    plan = plan_for(depart_at=depart_at.isoformat())

    assert levels(plan)[-1] == "low"


def test_storm_in_one_hour_raises_only_the_checkpoint_that_is_there_then(monkeypatch):
    depart_at = tomorrow_at(22, 30)
    routes_lasting(monkeypatch, timedelta(hours=8))
    storm_ends = int((depart_at + timedelta(hours=2, minutes=30)).timestamp())

    def fetch_forecasts(points, first, last, timeout_s):
        calm = steady(first, last)
        snow = list(calm.snow_in_hr)
        snow[(storm_ends - calm.start) // 3600] = 1.0
        stormy = Forecast(calm.start, calm.wind_mph, calm.gust_mph, calm.rain_in_hr, snow)
        return [stormy for _ in points]

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)

    plan = plan_for(depart_at=depart_at.isoformat(), interval_mi=10)

    route = plan["routes"][0]
    arrive_after_h = [stop["mile"] / route["distance_mi"] * 8 for stop in route["checkpoints"]]
    in_storm = [1.5 < hours <= 2.5 for hours in arrive_after_h]
    assert in_storm.count(True) == 1
    assert [level != "low" for level in levels(plan)] == in_storm


def test_weather_is_asked_for_whole_days_from_the_day_of_departure(monkeypatch):
    asked = recorded_requests(monkeypatch, hours_asked_for)
    depart_at = tomorrow_at(23, 59)

    found, _ = forecasts.forecasts_for([PLACE], depart_at, depart_at + timedelta(hours=49), 12)

    assert asked[0]["start_hour"] == f"{depart_at:%Y-%m-%d}T00:00"
    assert asked[0]["end_hour"] == f"{depart_at + timedelta(days=4):%Y-%m-%d}T00:00"
    assert len(found[PLACE].wind_mph) == 4 * 24 + 1


@pytest.mark.parametrize("from_now", [timedelta(days=13), timedelta(days=14, minutes=-1)])
@pytest.mark.parametrize("now_hour", [0, 10, 23])
def test_departure_near_the_end_of_the_forecast_asks_for_no_hour_past_it(
    monkeypatch, from_now, now_hour
):
    now = NOW.replace(hour=now_hour, minute=30)
    monkeypatch.setattr(clock, "now", lambda: now)
    asked = recorded_requests(monkeypatch, hours_asked_for)
    depart_at = (now + from_now).replace(hour=23)

    found, complete = forecasts.forecasts_for([PLACE], depart_at, depart_at, 12)

    assert asked[0]["end_hour"] == f"{now + timedelta(days=15):%Y-%m-%d}T23:00"
    assert complete
    assert conditions_at(found[PLACE], depart_at.timestamp()).wind_mph == 0.0


def test_forecasts_are_kept_until_the_three_hour_block_of_the_clock_ends(
    calm_weather, three_routes, monkeypatch
):
    kept = []
    monkeypatch.setattr(
        BaseCache, "set_many", lambda self, entries, timeout: kept.append((entries, timeout))
    )
    monkeypatch.setattr(clock, "now", lambda: NOW.replace(hour=2, minute=59, second=0))
    plan_for(load_lb=1000)
    monkeypatch.setattr(clock, "now", lambda: NOW.replace(hour=3, minute=0, second=0))
    plan_for(load_lb=2000)

    assert [timeout for _, timeout in kept] == [60, 3 * 60 * 60]
    assert set(kept[0][0]) == set(kept[1][0])


def test_place_given_twice_is_asked_for_once(calm_weather):
    found, complete = forecasts.forecasts_for([PLACE, (41.0, -90.0), PLACE], NOW, NOW, 12)

    assert calm_weather == [[PLACE, (41.0, -90.0)]]
    assert set(found) == {PLACE, (41.0, -90.0)} and complete


def daily_limit(monkeypatch) -> list[list]:
    requests = []

    def fetch_forecasts(points, first, last, timeout_s):
        requests.append(points)
        raise DailyLimitError("The weather service has reached its daily limit.")

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)
    return requests


def test_daily_weather_limit_still_shows_the_routes_and_recommends_none(monkeypatch, three_routes):
    daily_limit(monkeypatch)

    response = client.post("/api/plan", trip(), format="json")

    plan = response.json()
    assert response.status_code == 200
    assert [warning["code"] for warning in plan["warnings"]] == ["weather_limit"]
    assert plan["recommended_route_id"] is None
    assert len(plan["routes"]) == 3
    assert {level for route in range(3) for level in levels(plan, route)} == {"unknown"}


def test_forecasts_already_kept_are_used_when_the_daily_limit_is_reached(
    monkeypatch, calm_weather, three_routes
):
    wide = plan_for(interval_mi=25)
    daily_limit(monkeypatch)

    narrow = plan_for(interval_mi=10)

    assert "low" in levels(narrow) and "unknown" in levels(narrow)
    assert narrow["heatmap"] == wide["heatmap"]


def test_no_route_is_recommended_under_the_daily_limit_even_when_the_best_one_is_fully_known(
    monkeypatch, calm_weather, three_routes
):
    body = trip(interval_mi=10)
    depart_at = datetime.fromisoformat(body["depart_at"])
    fastest_route = [(40.2, round(-90 + lon / 10, 1)) for lon in range(11)]
    forecasts.forecasts_for(fastest_route, depart_at, depart_at, 12)
    daily_limit(monkeypatch)

    plan = client.post("/api/plan", body, format="json").json()

    assert plan["routes"][0]["miles_by_level"]["unknown"] == 0
    assert plan["recommended_route_id"] is None
    assert plan["recommendation_reason"] is None
    assert [warning["code"] for warning in plan["warnings"]] == ["weather_limit"]


def test_plan_without_forecasts_is_not_kept_and_the_service_is_left_alone_for_a_while(
    monkeypatch, three_routes
):
    body = trip()
    refused = daily_limit(monkeypatch)
    client.post("/api/plan", body, format="json")
    client.post("/api/plan", body, format="json")
    asked_while_refused = len(refused)
    cache.delete(forecasts.LIMIT_KEY)
    set_weather(monkeypatch, {})

    plan = client.post("/api/plan", body, format="json").json()

    assert asked_while_refused == 1
    assert plan["warnings"] == []
