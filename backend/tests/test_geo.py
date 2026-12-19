import pytest

from routing.domain.geo import (
    haversine_miles,
    offset_point,
    point_at_mile,
    sample_every,
    simplify,
)
from tests.routes import eastbound

CHICAGO = (41.8781, -87.6298)
MILWAUKEE = (43.0389, -87.9065)


def test_haversine_matches_known_city_distance():
    assert haversine_miles(CHICAGO, MILWAUKEE) == pytest.approx(81.5, abs=0.5)


def test_point_at_mile_interpolates_between_route_points():
    route = eastbound(40.0)
    halfway = (route.miles[10] + route.miles[11]) / 2

    lat, lon = point_at_mile(route, halfway)

    assert (lat, lon) == pytest.approx((40.0, -89.895))


@pytest.mark.parametrize(("mile", "index"), [(-5, 0), (0, 0), (1e6, -1)])
def test_point_at_mile_clamps_to_the_route_ends(mile, index):
    route = eastbound(40.0)

    assert point_at_mile(route, mile) == route.points[index]


def test_sample_every_includes_both_ends():
    route = eastbound(40.0)

    sampled = sample_every(route, 10)

    assert sampled[0] == route.points[0]
    assert sampled[-1] == pytest.approx(route.points[-1])
    assert len(sampled) == round(route.total_miles / 10) + 1


@pytest.mark.parametrize("sideways_mi", [20, -20])
def test_offset_point_is_pushed_sideways_by_the_given_miles(sideways_mi):
    west, east = (40.0, -90.0), (40.0, -89.0)

    lat, lon = offset_point(west, east, 0.5, sideways_mi)

    assert lon == pytest.approx(-89.5)
    assert haversine_miles((lat, lon), (40.0, -89.5)) == pytest.approx(20, abs=0.1)
    assert (lat > 40.0) == (sideways_mi > 0)


def test_simplify_reduces_a_straight_line_to_its_ends():
    route = eastbound(40.0)

    assert simplify(route.points, tolerance_mi=0.01) == [route.points[0], route.points[-1]]


@pytest.mark.parametrize(("bump_deg", "kept"), [(0.001, 3), (0.0001, 2)])
def test_simplify_keeps_a_bend_only_when_it_is_wider_than_the_tolerance(bump_deg, kept):
    points = [(40.0, -90.0), (40.0 + bump_deg, -89.5), (40.0, -89.0)]

    assert len(simplify(points, tolerance_mi=0.0125)) == kept
