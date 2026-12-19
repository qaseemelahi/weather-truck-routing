import json
from pathlib import Path

import httpx
import pytest

from routing.domain.geo import haversine_miles
from routing.providers import valhalla
from routing.providers.errors import NoRouteError, ProviderError
from routing.providers.valhalla import decode_polyline, parse_routes

FIXTURE = Path(__file__).parent / "fixtures" / "valhalla_chicago_milwaukee.json"
CHICAGO = (41.8781, -87.6298)
MILWAUKEE = (43.0389, -87.9065)
DENVER = (39.7392, -104.9903)
LOS_ANGELES = (34.0522, -118.2437)


@pytest.fixture(scope="module")
def payload() -> dict:
    return json.loads(FIXTURE.read_text())


@pytest.fixture(scope="module")
def routes(payload):
    return parse_routes(payload)


def test_main_route_and_alternates_are_all_parsed(routes):
    assert [route.roads[0] for route in routes] == ["I 94", "US 41"]


def test_route_runs_from_origin_to_destination(routes):
    for route in routes:
        assert haversine_miles(route.points[0], CHICAGO) < 1
        assert haversine_miles(route.points[-1], MILWAUKEE) < 1


def test_totals_match_the_router_summary(routes, payload):
    summary = payload["trip"]["summary"]

    assert routes[0].total_miles == pytest.approx(summary["length"], rel=0.01)
    assert routes[0].total_seconds == pytest.approx(summary["time"], abs=1)


def test_every_point_has_cumulative_miles_and_seconds(routes):
    for route in routes:
        assert len(route.miles) == len(route.seconds) == len(route.points)
        assert route.miles[0] == route.seconds[0] == 0
        assert route.miles == sorted(route.miles)
        assert route.seconds == sorted(route.seconds)


def test_time_is_spread_inside_a_maneuver_by_distance(routes, payload):
    route = routes[0]
    maneuver = max(payload["trip"]["legs"][0]["maneuvers"], key=lambda m: m["length"])
    begin, end = maneuver["begin_shape_index"], maneuver["end_shape_index"]
    middle = (begin + end) // 2

    share_of_miles = (route.miles[middle] - route.miles[begin]) / (
        route.miles[end] - route.miles[begin]
    )
    share_of_time = (route.seconds[middle] - route.seconds[begin]) / maneuver["time"]

    assert share_of_time == pytest.approx(share_of_miles)


def trip_with(maneuvers: list[dict]) -> dict:
    return {"trip": {"legs": [{"shape": "__lhkA~fdtjD??_ibE?", "maneuvers": maneuvers}]}}


def maneuver(begin: int, end: int, time: float, length: float, *street_names: str) -> dict:
    return {
        "begin_shape_index": begin,
        "end_shape_index": end,
        "time": time,
        "length": length,
        "street_names": list(street_names),
    }


def test_repeated_shape_point_does_not_break_the_time_spread():
    payload = trip_with([maneuver(0, 1, 30, 0), maneuver(1, 2, 600, 6.9, "Main Street")])

    (route,) = parse_routes(payload)

    assert route.seconds == [0, 30, 630]


def test_one_road_under_two_direction_names_is_listed_once():
    payload = trip_with([maneuver(0, 1, 30, 3, "US 41 North"), maneuver(1, 2, 600, 3.9, "US 41")])

    (route,) = parse_routes(payload)

    assert route.roads == ["US 41"]


def test_roads_are_listed_longest_first_without_short_streets():
    payload = trip_with(
        [
            maneuver(0, 1, 30, 0.2, "Depot Street"),
            maneuver(1, 2, 300, 2.7, "IL 50"),
            maneuver(1, 2, 300, 4.0, "I 57", "Dan Ryan Expressway"),
        ]
    )

    (route,) = parse_routes(payload)

    assert route.roads == ["I 57", "IL 50"]


def test_decode_polyline_reads_six_decimal_coordinates():
    decoded = decode_polyline("_izlhA~rlgdF_{geC~ywl@_kwzCn`{nI")

    assert decoded == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def recorded_requests(monkeypatch, handler) -> list[dict]:
    bodies = []

    def record(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return handler(request)

    monkeypatch.setattr(valhalla, "_client", httpx.Client(transport=httpx.MockTransport(record)))
    return bodies


def fetch(via=None, destination=MILWAUKEE):
    return valhalla.fetch_routes(CHICAGO, destination, weight_kg=36287, timeout_s=5, via=via)


def test_direct_request_asks_for_truck_alternates_at_the_gross_weight(monkeypatch, payload):
    bodies = recorded_requests(monkeypatch, lambda request: httpx.Response(200, json=payload))

    routes = fetch()

    assert len(routes) == 2
    assert bodies[0]["costing"] == "truck"
    assert bodies[0]["costing_options"]["truck"]["weight"] == 36.29
    assert bodies[0]["alternates"] == 2
    assert len(bodies[0]["locations"]) == 2


def test_detour_request_passes_through_the_via_point_without_alternates(monkeypatch, payload):
    bodies = recorded_requests(monkeypatch, lambda request: httpx.Response(200, json=payload))

    fetch(via=(42.5, -88.2))

    origin, via, destination = bodies[0]["locations"]
    assert (via["lat"], via["lon"], via["type"]) == (42.5, -88.2, "through")
    assert "alternates" not in bodies[0]


@pytest.mark.parametrize(
    ("destination", "via"),
    [(LOS_ANGELES, None), (DENVER, (45.0, -96.0))],
    ids=["direct trip", "detour"],
)
def test_trip_over_the_distance_limit_is_refused_without_calling_the_router(
    monkeypatch, destination, via
):
    bodies = recorded_requests(monkeypatch, lambda request: httpx.Response(500))

    with pytest.raises(NoRouteError, match="about 932 miles"):
        fetch(via=via, destination=destination)

    assert bodies == []


def test_request_the_router_cannot_carry_out_is_a_no_route_error(monkeypatch):
    refusal = {"error_code": 171, "error": "No suitable edges near location"}
    recorded_requests(monkeypatch, lambda request: httpx.Response(400, json=refusal))

    with pytest.raises(NoRouteError, match="could not find a truck route"):
        fetch()


@pytest.mark.parametrize("status", [429, 500, 503])
def test_busy_router_is_reported_as_worth_trying_again(monkeypatch, status):
    recorded_requests(monkeypatch, lambda request: httpx.Response(status, text="<html>busy</html>"))

    with pytest.raises(ProviderError, match="busy") as raised:
        fetch()

    assert not isinstance(raised.value, NoRouteError)


@pytest.mark.parametrize(
    "reply",
    [
        {"text": "<html>maintenance</html>"},
        {"json": {"unexpected": True}},
        {"json": {"trip": {"legs": []}}},
    ],
    ids=["html", "missing trip", "no legs"],
)
def test_reply_that_cannot_be_parsed_is_a_provider_error(monkeypatch, reply):
    recorded_requests(monkeypatch, lambda request: httpx.Response(200, **reply))

    with pytest.raises(ProviderError, match="could not be read"):
        fetch()


def test_unreachable_router_is_reported_as_a_provider_error(monkeypatch):
    def time_out(request):
        raise httpx.ConnectTimeout("timed out")

    recorded_requests(monkeypatch, time_out)

    with pytest.raises(ProviderError, match="did not respond"):
        fetch()
