import pytest

from routing.domain.geo import cumulative_miles
from routing.domain.route import Route
from routing.domain.sampling import checkpoints
from tests.routes import eastbound

ROUTE = eastbound(40.0, seconds=3600)


def straight(total_miles: float) -> Route:
    return Route(["road"], [(40.0, -90.0), (40.0, -89.0)], [0.0, total_miles], [0.0, 6000.0])


@pytest.mark.parametrize(("interval_mi", "miles"), [(10, 7), (25, 4)])
def test_checkpoints_fall_at_the_start_every_interval_and_the_end(interval_mi, miles):
    sampled = checkpoints(ROUTE, interval_mi)

    assert len(sampled) == miles
    assert [checkpoint.mile for checkpoint in sampled[:-1]] == [
        interval_mi * i for i in range(miles - 1)
    ]
    assert sampled[-1].mile == ROUTE.total_miles


def test_route_shorter_than_one_interval_has_only_its_two_ends():
    sampled = checkpoints(ROUTE, 100)

    assert [checkpoint.point for checkpoint in sampled] == [ROUTE.points[0], ROUTE.points[-1]]


def test_route_that_ends_on_an_interval_has_no_second_checkpoint_there():
    sampled = checkpoints(straight(100.0), 25)

    assert [checkpoint.mile for checkpoint in sampled] == [0, 25, 50, 75, 100]


@pytest.mark.parametrize(
    ("total_miles", "interval_mi", "miles"),
    [
        (50.3, 50, [0, 50.3]),
        (100.0000001, 25, [0, 25, 50, 75, 100.0000001]),
        (52.4, 25, [0, 25, 52.4]),
        (52.5, 25, [0, 25, 50, 52.5]),
        (0.5, 10, [0, 0.5]),
    ],
)
def test_interval_checkpoint_within_a_tenth_of_the_spacing_from_the_end_is_left_out(
    total_miles, interval_mi, miles
):
    sampled = checkpoints(straight(total_miles), interval_mi)

    assert [checkpoint.mile for checkpoint in sampled] == miles
    assert sum(checkpoint.owned_miles for checkpoint in sampled) == pytest.approx(total_miles)
    assert min(checkpoint.owned_miles for checkpoint in sampled) > 0


@pytest.mark.parametrize("interval_mi", [10, 25, 50])
def test_owned_miles_add_up_to_the_route_length(interval_mi):
    sampled = checkpoints(ROUTE, interval_mi)

    assert sum(checkpoint.owned_miles for checkpoint in sampled) == pytest.approx(ROUTE.total_miles)


def test_each_checkpoint_owns_half_the_gap_to_each_neighbour():
    sampled = checkpoints(straight(60.0), 25)

    assert [checkpoint.owned_miles for checkpoint in sampled] == [12.5, 25, 17.5, 5]


def test_drive_time_runs_from_zero_to_the_route_duration():
    sampled = checkpoints(ROUTE, 25)

    assert sampled[0].seconds == 0
    assert sampled[-1].seconds == ROUTE.total_seconds


def test_position_and_drive_time_are_read_between_the_two_points_around_the_mile():
    points = [(40.0, -90.0), (40.0, -89.0), (40.0, -88.0)]
    miles = cumulative_miles(points)
    route = Route(["road"], points, miles, [0.0, 1000.0, 5000.0])

    halfway_on_second_leg = checkpoints(route, 25)[3]

    assert halfway_on_second_leg.mile == 75
    share = (75 - miles[1]) / (miles[2] - miles[1])
    assert halfway_on_second_leg.point == pytest.approx((40.0, -89.0 + share))
    assert halfway_on_second_leg.seconds == pytest.approx(1000 + 4000 * share)
