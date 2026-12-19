import pytest

from routing.domain.corridor import MAX_CELLS, MAX_REACH_MI, MIN_REACH_MI, grid_near, reach
from routing.domain.geo import MILES_PER_DEGREE, cumulative_miles, haversine_miles
from routing.domain.route import Route
from tests.routes import eastbound


def westbound(degrees: int) -> Route:
    points = [(41.0, -88.0 - i * 0.1) for i in range(degrees * 10 + 1)]
    return Route(
        roads=[], points=points, miles=cumulative_miles(points), seconds=[0.0] * len(points)
    )


def crosstown() -> Route:
    points = [(41.88 + i * 0.004, -87.63 - i * 0.003) for i in range(11)]
    return Route(
        roads=[], points=points, miles=cumulative_miles(points), seconds=[0.0] * len(points)
    )


def test_every_point_of_a_route_lies_inside_a_cell():
    route = eastbound(40.1)

    grid = grid_near([route])

    half = grid.cell_deg / 2
    for lat, lon in route.points:
        assert any(
            abs(lat - cell_lat) <= half and abs(lon - cell_lon) <= half
            for cell_lat, cell_lon in grid.centres
        )


def test_cells_out_of_reach_of_the_route_are_left_out():
    route = eastbound(40.1)

    grid = grid_near([route])

    farthest_corner_mi = grid.cell_deg * MILES_PER_DEGREE
    for centre in grid.centres:
        nearest = min(haversine_miles(centre, point) for point in route.points)
        assert nearest <= reach([route]) + farthest_corner_mi
    assert min(lat for lat, _ in grid.centres) > 39.6
    assert max(lat for lat, _ in grid.centres) < 40.6


def test_reach_is_half_the_longest_route_within_its_limits():
    assert reach([eastbound(40.1)]) == pytest.approx(26.4, abs=0.1)
    assert reach([crosstown()]) == MIN_REACH_MI
    assert reach([westbound(17)]) == MAX_REACH_MI


def test_trip_across_town_gets_the_smallest_cells():
    grid = grid_near([crosstown()])

    assert grid.cell_deg == 0.05
    assert 20 <= len(grid.centres) <= 60


def test_trip_of_fifty_miles_gets_tenth_degree_cells():
    assert grid_near([eastbound(40.1)]).cell_deg == 0.1


def test_long_trip_gets_larger_cells_to_stay_under_the_cell_limit():
    grid = grid_near([westbound(17)])

    assert grid.cell_deg == 0.5
    assert len(grid.centres) <= MAX_CELLS


def test_routes_on_the_same_road_share_their_cells():
    one = grid_near([eastbound(40.1)])
    two = grid_near([eastbound(40.1), eastbound(40.1)])

    assert two.centres == one.centres
    assert len(set(one.centres)) == len(one.centres)
