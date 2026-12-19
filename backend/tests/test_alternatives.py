import time

import pytest

from routing.domain.geo import cumulative_miles, haversine_miles
from routing.domain.route import Route
from routing.services.alternatives import SIDEWAYS_SHARES, fill_with_detours, via_points
from tests.routes import eastbound

ORIGIN = (40.0, -90.0)
DESTINATION = (40.0, -89.0)
NARROW, MIDDLE, WIDE = SIDEWAYS_SHARES


class Router:
    def __init__(self, detours_by_share: dict[float, list[Route | None]]):
        self.detours = {
            via: detour
            for share, detours in detours_by_share.items()
            for via, detour in zip(via_points(ORIGIN, DESTINATION, share), detours, strict=True)
        }
        self.asked = []

    def __call__(self, via):
        self.asked.append(via)
        return self.detours.get(via)


def fill(routes, router, seconds_left=60):
    deadline = time.monotonic() + seconds_left
    return fill_with_detours(routes, ORIGIN, DESTINATION, router, deadline)


def names(routes):
    return [route.roads[0] for route in routes]


def with_spur(lat: float) -> Route:
    main = eastbound(lat)
    spur_out = [(lat + i * 0.01, -89.5) for i in range(1, 16)]
    points = [*main.points[:51], *spur_out, *reversed(spur_out[:-1]), *main.points[50:]]
    miles = cumulative_miles(points)
    return Route(["spur"], points, miles, [mile * 70 for mile in miles])


def test_three_distinct_routes_are_kept_without_asking_for_detours():
    router = Router({})

    kept = fill([eastbound(40.0), eastbound(40.2), eastbound(40.4)], router)

    assert names(kept) == ["lat 40.0", "lat 40.2", "lat 40.4"]
    assert router.asked == []


def test_route_on_the_same_roads_as_a_faster_one_is_dropped():
    routes = [eastbound(40.0, seconds=3600), eastbound(40.001, seconds=3700), eastbound(40.2)]

    kept = fill(routes, Router({}))

    assert names(kept) == ["lat 40.0", "lat 40.2"]


def test_route_much_slower_than_the_fastest_is_dropped():
    routes = [eastbound(40.0, seconds=3600), eastbound(40.2, seconds=3600 * 1.7)]

    kept = fill(routes, Router({}))

    assert names(kept) == ["lat 40.0"]


def test_detour_that_drives_out_and_back_on_a_spur_is_not_used():
    router = Router({NARROW: [with_spur(40.2), eastbound(40.4), None, None]})

    kept = fill([eastbound(40.0)], router)

    assert names(kept) == ["lat 40.0", "lat 40.4"]


def test_distinct_detours_fill_up_to_three_and_then_the_asking_stops():
    narrow = [eastbound(40.0), eastbound(40.2), eastbound(40.4), eastbound(40.6)]
    router = Router({NARROW: narrow})

    kept = fill([eastbound(40.0)], router)

    assert names(kept) == ["lat 40.0", "lat 40.2", "lat 40.4"]
    assert sorted(router.asked) == sorted(via_points(ORIGIN, DESTINATION, NARROW))


def test_wider_detours_are_tried_when_the_first_round_adds_nothing():
    same_road = [eastbound(40.0)] * 4
    router = Router({NARROW: same_road, MIDDLE: [eastbound(40.2), eastbound(40.4), None, None]})

    kept = fill([eastbound(40.0)], router)

    assert names(kept) == ["lat 40.0", "lat 40.2", "lat 40.4"]
    assert len(router.asked) == 8


def test_fewer_than_three_are_returned_when_no_detour_works():
    router = Router({})

    kept = fill([eastbound(40.0), eastbound(40.2)], router)

    assert names(kept) == ["lat 40.0", "lat 40.2"]
    assert len(router.asked) == 12


def test_no_detour_is_asked_for_once_the_deadline_has_passed():
    router = Router({NARROW: [eastbound(40.2), None, None, None]})

    kept = fill([eastbound(40.0)], router, seconds_left=0)

    assert names(kept) == ["lat 40.0"]
    assert router.asked == []


def test_slow_detours_are_abandoned_at_the_deadline():
    def slow_router(via):
        time.sleep(1)
        return eastbound(40.2)

    started = time.monotonic()
    kept = fill([eastbound(40.0)], slow_router, seconds_left=0.1)

    assert names(kept) == ["lat 40.0"]
    assert time.monotonic() - started < 0.5


@pytest.mark.parametrize("share", SIDEWAYS_SHARES)
def test_via_points_sit_left_and_right_of_the_line_at_a_third_and_two_thirds(share):
    trip_mi = haversine_miles(ORIGIN, DESTINATION)

    first_left, first_right, second_left, second_right = via_points(ORIGIN, DESTINATION, share)

    for left, right, lon in [
        (first_left, first_right, -90 + 1 / 3),
        (second_left, second_right, -90 + 2 / 3),
    ]:
        assert left[1] == pytest.approx(lon) == right[1]
        assert left[0] > 40.0 > right[0]
        assert haversine_miles(left, (40.0, lon)) == pytest.approx(trip_mi * share, rel=0.01)
        assert haversine_miles(right, (40.0, lon)) == pytest.approx(trip_mi * share, rel=0.01)
