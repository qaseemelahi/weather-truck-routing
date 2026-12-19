import base64
from datetime import timedelta

import pytest
from django.utils import timezone

from routing.providers import open_meteo
from tests.plans import client, failing_weather, plan_for, ranked_ids, set_weather, trip
from tests.weather import steady

pytestmark = pytest.mark.usefixtures("calm_weather")


def test_routes_with_the_same_weather_are_ranked_fastest_first(three_routes):
    body = trip()

    plan = client.post("/api/plan", body, format="json").json()

    assert ranked_ids(plan) == ["r1", "r2", "r3"]
    assert [route["rank"] for route in plan["routes"]] == [1, 2, 3]
    assert [route["duration_s"] for route in plan["routes"]] == [3600, 4000, 5000]
    assert plan["routes"][0]["geometry"][0] == [-90.0, 40.2]
    depart_at = timezone.datetime.fromisoformat(body["depart_at"])
    arrive_at = timezone.datetime.fromisoformat(plan["routes"][0]["arrive_at"])
    assert arrive_at - depart_at == timedelta(hours=1)
    assert plan["recommended_route_id"] == "r1"
    assert plan["recommendation_reason"] == (
        "Same risk as the next best route, with the shorter drive."
    )
    assert plan["warnings"] == []


def test_storm_on_the_fastest_route_makes_a_calmer_route_the_recommended_one(
    monkeypatch, three_routes
):
    set_weather(monkeypatch, {40.2: {"wind_mph": 50.0}, 40.4: {"rain_in_hr": 0.3}})

    plan = plan_for(load_lb=20000)

    assert ranked_ids(plan) == ["r2", "r3", "r1"]
    assert plan["recommended_route_id"] == "r2"
    assert plan["recommendation_reason"] == (
        "Fewest High miles: 0 against 52.6 on the next best route."
    )
    assert [route["worst_level"] for route in plan["routes"]] == ["low", "high", "severe"]
    assert [route["status"] for route in plan["routes"]] == ["ok", "ok", "ok"]
    assert plan["routes"][2]["miles_by_level"] == {
        "low": 0,
        "moderate": 0,
        "high": 0,
        "severe": 52.8,
        "no_travel": 0,
        "unknown": 0,
    }
    assert plan["routes"][2]["avg_risk"] == 3
    assert plan["routes"][0]["avg_risk"] == 0


def test_heavier_load_in_the_same_wind_turns_a_route_into_no_travel(monkeypatch, three_routes):
    set_weather(monkeypatch, {40.2: {"wind_mph": 50.0}})

    plan = plan_for(load_lb=30001)

    stormy = plan["routes"][2]
    assert (stormy["id"], stormy["status"], stormy["worst_level"]) == (
        "r1",
        "no_travel",
        "no_travel",
    )
    assert {checkpoint["cause"] for checkpoint in stormy["checkpoints"]} == {"load_rule"}
    assert plan["recommended_route_id"] == "r2"


def test_no_route_is_recommended_when_all_of_them_cross_no_travel_weather(
    monkeypatch, three_routes
):
    storm = {"snow_in_hr": 3.5}
    set_weather(monkeypatch, {40.0: storm, 40.2: storm, 40.4: storm})

    plan = plan_for()

    assert plan["recommended_route_id"] is None
    assert plan["recommendation_reason"] is None
    assert plan["warnings"] == [
        {
            "code": "no_travel",
            "message": "No route avoids No Travel conditions, so none is recommended.",
        }
    ]
    assert [route["status"] for route in plan["routes"]] == ["no_travel"] * 3


def test_missing_forecast_is_reported_as_unknown_not_calm(monkeypatch, three_routes):
    set_weather(monkeypatch, {40.2: {"wind_mph": None}})

    plan = plan_for()

    unknown = next(route for route in plan["routes"] if route["id"] == "r1")
    assert unknown["worst_level"] == "unknown"
    assert unknown["avg_risk"] is None
    assert unknown["miles_by_level"]["unknown"] == unknown["distance_mi"]
    assert unknown["miles_by_level"]["low"] == 0
    assert {checkpoint["level"] for checkpoint in unknown["checkpoints"]} == {"unknown"}
    assert plan["recommended_route_id"] == "r2"
    assert plan["warnings"] == []


def test_nothing_is_recommended_when_every_route_has_a_forecast_gap(monkeypatch, three_routes):
    gap = {"wind_mph": None}
    set_weather(monkeypatch, {40.0: gap, 40.2: gap, 40.4: gap})

    plan = plan_for()

    assert plan["recommended_route_id"] is None
    assert plan["warnings"] == [
        {
            "code": "forecast_gap",
            "message": (
                "The forecast does not cover every mile of the best route, so none is recommended."
            ),
        }
    ]


def test_each_checkpoint_carries_its_arrival_time_and_the_weather_then(monkeypatch, three_routes):
    set_weather(monkeypatch, {40.2: {"wind_mph": 30.0, "rain_in_hr": 0.05, "snow_in_hr": 0.2}})
    body = trip(interval_mi=25)

    route = client.post("/api/plan", body, format="json").json()["routes"][-1]

    checkpoints = route["checkpoints"]
    assert [checkpoint["mile"] for checkpoint in checkpoints] == [0, 25, 50, route["distance_mi"]]
    assert [checkpoint["index"] for checkpoint in checkpoints] == [0, 1, 2, 3]
    depart_at = timezone.datetime.fromisoformat(body["depart_at"])
    etas = [timezone.datetime.fromisoformat(checkpoint["eta"]) for checkpoint in checkpoints]
    assert etas[0] == depart_at
    assert etas[-1] == timezone.datetime.fromisoformat(route["arrive_at"])
    assert (etas[1] - depart_at).total_seconds() == pytest.approx(3600 * 25 / 52.8, rel=0.01)
    assert sum(checkpoint["owned_miles"] for checkpoint in checkpoints) == pytest.approx(
        route["distance_mi"], abs=0.1
    )
    first = checkpoints[0]
    assert (first["lat"], first["lon"]) == (40.2, -90.0)
    assert (first["wind_mph"], first["gust_mph"]) == (30.0, 30.0)
    assert (first["rain_in_hr"], first["snow_in_hr"]) == (0.05, 0.2)
    assert (first["level"], first["cause"]) == ("moderate", "wind")


def test_segments_join_neighbouring_checkpoints_at_the_same_level(monkeypatch, three_routes):
    def fetch_forecasts(points, first, last, timeout_s):
        return [steady(first, wind_mph=50.0 if lon > -89.6 else 5.0) for _, lon in points]

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)

    route = plan_for(interval_mi=10, load_lb=0)["routes"][0]

    assert route["segments"] == [
        {"from_mi": 0, "to_mi": 25, "level": "low"},
        {"from_mi": 25, "to_mi": route["distance_mi"], "level": "severe"},
    ]


def test_all_routes_share_one_weather_request_without_repeated_places(calm_weather, three_routes):
    plan = plan_for(interval_mi=10)

    (points,) = calm_weather
    grid_cells = len(plan["heatmap"]["cells"])
    assert len(points) == len(set(points)) == 20 + grid_cells
    assert (40.2, -90.0) in points[:20]


def test_shown_wind_is_cut_to_a_tenth_and_the_exact_wind_is_scored(monkeypatch, three_routes):
    set_weather(monkeypatch, {40.2: {"wind_mph": 24.96}, 40.4: {"wind_mph": 25.04}})

    plan = plan_for(load_lb=0)

    shown = {route["id"]: route["checkpoints"][0] for route in plan["routes"]}
    assert (shown["r1"]["wind_mph"], shown["r1"]["level"]) == (24.9, "low")
    assert (shown["r3"]["wind_mph"], shown["r3"]["level"]) == (25.0, "moderate")


def test_route_without_a_forecast_is_listed_below_a_route_with_severe_miles(
    monkeypatch, three_routes
):
    set_weather(monkeypatch, {40.2: {"wind_mph": None}, 40.0: {"wind_mph": 50.0}})

    plan = plan_for(load_lb=0)

    assert [route["worst_level"] for route in plan["routes"]] == ["low", "severe", "unknown"]
    assert plan["recommended_route_id"] == plan["routes"][0]["id"]


def test_known_severe_reading_counts_as_severe_miles_when_another_reading_is_missing(
    monkeypatch, three_routes
):
    set_weather(monkeypatch, {40.2: {"wind_mph": 50.0, "rain_in_hr": None}})

    stormy = plan_for(load_lb=0)["routes"][-1]

    assert stormy["miles_by_level"]["severe"] == stormy["distance_mi"]
    assert stormy["miles_by_level"]["unknown"] == 0
    assert {checkpoint["cause"] for checkpoint in stormy["checkpoints"]} == {"wind"}


def test_weather_failure_becomes_a_502_with_a_plain_message(monkeypatch, three_routes):
    failing_weather(monkeypatch)

    response = client.post("/api/plan", trip(), format="json")

    assert response.status_code == 502
    assert response.json()["error"]["message"] == (
        "The weather service is busy. Try again in a moment."
    )


def test_plan_carries_a_heatmap_of_the_land_near_the_routes(monkeypatch, three_routes):
    set_weather(monkeypatch, {40.375: {"wind_mph": 30.0}})

    heatmap = plan_for(load_lb=0)["heatmap"]

    risk = base64.b64decode(heatmap["risk"])
    cells = heatmap["cells"]
    assert len(risk) == heatmap["hours"] * len(cells) == 49 * len(cells)
    first_hour = dict(zip((lat for _, lat in cells), risk[: len(cells)], strict=True))
    assert first_hour[40.375] == 75
    assert first_hour[40.125] == 10
