import pytest

from routing.domain.ranking import Summary, no_recommendation, reason, sort_key, summarize
from routing.domain.risk import Level

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Level


def route(duration_s: float = 3600, unknown: float = 0.0, **miles: float) -> Summary:
    by_level = {level: float(miles.get(level.name.lower(), 0)) for level in Level}
    return Summary(by_level, unknown, duration_s)


def best_first(*summaries: Summary) -> list[Summary]:
    return sorted(summaries, key=sort_key)


def test_summary_adds_up_the_owned_miles_at_each_level():
    summary = summarize([LOW, HIGH, None, HIGH, NO_TRAVEL], [12.5, 25, 25, 25, 12.5], 5400)

    assert summary.miles_by_level == {LOW: 12.5, MODERATE: 0, HIGH: 50, SEVERE: 0, NO_TRAVEL: 12.5}
    assert summary.unknown_miles == 25
    assert summary.duration_s == 5400


def test_average_risk_is_weighted_by_miles_and_leaves_unknown_miles_out():
    summary = route(low=50, high=25, severe=25, unknown=400)

    assert summary.avg_risk == pytest.approx((0 * 50 + 2 * 25 + 3 * 25) / 100)


def test_worst_level_is_the_highest_one_with_any_miles():
    assert route(low=90, moderate=10).worst_level == MODERATE
    assert route(low=99, no_travel=1).worst_level == NO_TRAVEL


def test_route_without_any_forecast_has_no_average_and_no_worst_level():
    summary = route(unknown=100)

    assert summary.avg_risk is None
    assert summary.worst_level is None


def test_fewest_severe_miles_wins_first():
    calm_but_slow = route(duration_s=9000, low=60, high=40)
    severe = route(duration_s=3600, low=99, severe=1)

    assert best_first(severe, calm_but_slow) == [calm_but_slow, severe]


def test_fewest_high_miles_wins_when_severe_miles_tie():
    less_high = route(duration_s=9000, moderate=90, high=10, severe=5)
    more_high = route(duration_s=3600, low=75, high=20, severe=5)

    assert best_first(more_high, less_high) == [less_high, more_high]


def test_lowest_average_risk_wins_when_severe_and_high_miles_tie():
    calmer = route(duration_s=9000, low=80, moderate=10, high=10)
    rougher = route(duration_s=3600, low=10, moderate=80, high=10)

    assert best_first(rougher, calmer) == [calmer, rougher]


def test_shortest_drive_wins_when_the_risk_is_the_same():
    slow = route(duration_s=4000, low=100)
    fast = route(duration_s=3600, low=100)

    assert best_first(slow, fast) == [fast, slow]


def test_route_with_no_travel_miles_ranks_below_every_route_without_them():
    stormy = route(duration_s=9000, severe=80, high=20)
    blocked = route(duration_s=3600, low=99, no_travel=1)

    assert best_first(blocked, stormy) == [stormy, blocked]


def test_among_no_travel_routes_fewer_no_travel_miles_ranks_higher():
    barely = route(severe=95, no_travel=5)
    mostly = route(low=10, no_travel=90)

    assert best_first(mostly, barely) == [barely, mostly]


def test_difference_smaller_than_a_tenth_of_a_mile_does_not_decide():
    slow = route(duration_s=4000, low=99.98, severe=0.02)
    fast = route(duration_s=3600, low=99.96, severe=0.04)

    assert best_first(slow, fast) == [fast, slow]


def test_route_with_a_forecast_gap_ranks_below_a_fully_known_route_with_severe_miles():
    severe = route(duration_s=9000, low=45, severe=5)
    no_forecast = route(duration_s=3600, unknown=50)
    half_known = route(duration_s=3600, low=25, unknown=25)

    assert best_first(no_forecast, half_known, severe) == [severe, half_known, no_forecast]


def test_route_with_a_forecast_gap_still_ranks_above_one_with_no_travel_miles():
    blocked = route(low=99, no_travel=1)
    half_known = route(low=25, unknown=25)

    assert best_first(blocked, half_known) == [half_known, blocked]


def test_averages_that_read_the_same_to_two_decimals_fall_through_to_the_drive_time():
    longer = route(duration_s=4000, low=1075, moderate=25)
    shorter = route(duration_s=3600, low=1000, moderate=25)

    assert best_first(longer, shorter) == [shorter, longer]


def test_best_route_is_recommended_when_it_has_no_no_travel_miles():
    assert no_recommendation([route(low=100), route(low=50, no_travel=50)]) is None


def test_nothing_is_recommended_when_every_route_has_no_travel_miles():
    ranked = best_first(route(low=95, no_travel=5), route(no_travel=100))

    assert no_recommendation(ranked) == (
        "no_travel",
        "No route avoids No Travel conditions, so none is recommended.",
    )


def test_nothing_is_recommended_when_part_of_the_best_route_has_no_forecast():
    ranked = best_first(route(low=60, unknown=40), route(low=50, no_travel=50))

    assert no_recommendation(ranked) == (
        "forecast_gap",
        "The forecast does not cover every mile of the best route, so none is recommended.",
    )


def test_fully_known_best_route_is_recommended_when_a_lower_route_has_a_forecast_gap():
    ranked = best_first(route(low=60, unknown=40), route(duration_s=4000, low=90, moderate=10))

    assert no_recommendation(ranked) is None
    assert reason(ranked) == "The only route with a forecast for every mile."


@pytest.mark.parametrize(
    ("best", "runner_up", "expected"),
    [
        (
            route(low=100),
            route(low=61.75, severe=38.25),
            "Fewest Severe miles: 0 against 38.2 on the next best route.",
        ),
        (
            route(low=88, high=12),
            route(low=60, high=40),
            "Fewest High miles: 12 against 40 on the next best route.",
        ),
        (
            route(low=75, moderate=25),
            route(moderate=100),
            "Lowest average risk: 0.25 against 1 on the next best route.",
        ),
        (
            route(duration_s=3600, low=100),
            route(duration_s=4000, low=100),
            "Same risk as the next best route, with the shorter drive.",
        ),
        (
            route(duration_s=3600, low=100),
            route(duration_s=3600, low=100),
            "Same risk and drive time as the next best route.",
        ),
        (
            route(severe=100),
            route(low=99, no_travel=1),
            "The only route without No Travel conditions.",
        ),
    ],
)
def test_reason_names_the_first_key_that_separates_the_two_best_routes(best, runner_up, expected):
    assert reason([best, runner_up, route(no_travel=100)]) == expected


def test_single_route_is_recommended_as_the_only_one_found():
    assert reason([route(low=100)]) == "The only route found for this trip."
