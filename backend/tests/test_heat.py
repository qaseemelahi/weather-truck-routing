from itertools import product

import pytest

from routing.domain.heat import heat
from routing.domain.risk import classify
from routing.services.heatmap import STEPS_PER_LEVEL, UNKNOWN

WINDS = [mph / 2 for mph in range(0, 161)]
RAINS = [0, 0.05, 0.1, 0.25, 0.5, 0.999, 1.0, 1.001, 2.0, None]
SNOWS = [0, 0.4, 0.5, 1.0, 2.0, 2.999, 3.0, 3.01, 5.0, None]
LOADS = [0, 30_000, 30_001, 40_000, 40_001, 80_000]


@pytest.mark.parametrize(
    ("wind_mph", "rain_in_hr", "snow_in_hr", "expected"),
    [
        (0, 0, 0, 0.0),
        (20, 0, 0, 0.8),
        (25, 0, 0, 1.0),
        (30, 0, 0, 1.5),
        (50, 0, 0, 3.5),
        (55, 0, 0, 4.99),
        (90, 0, 0, 4.99),
        (0, 0.05, 0, 0.5),
        (0, 0.175, 0, 1.5),
        (0, 0.75, 0, 3.5),
        (0, 1.2, 0, 4.99),
        (0, 0, 0.25, 0.5),
        (0, 0, 1.5, 2.5),
        (0, 0, 2.5, 3.5),
        (0, 0, 3.5, 4.99),
    ],
)
def test_heat_is_the_level_plus_the_share_of_the_way_to_the_next_level(
    wind_mph, rain_in_hr, snow_in_hr, expected
):
    assert heat(wind_mph, rain_in_hr, snow_in_hr, load_lb=0) == pytest.approx(expected)


def test_worst_reading_sets_the_heat():
    assert heat(30, 0.4, 0.1, load_lb=0) == pytest.approx(2.6)


def test_level_raised_by_a_load_rule_sits_at_the_top_of_its_band():
    assert heat(40, 0, 0, load_lb=40_000) == pytest.approx(2.5)
    assert heat(40, 0, 0, load_lb=40_001) == pytest.approx(3.99)
    assert heat(50, 0, 0, load_lb=30_001) == pytest.approx(4.99)


def test_rain_and_snow_on_their_top_edge_are_at_the_top_of_severe():
    assert heat(0, 0.999, 0, load_lb=0) == heat(0, 1.0, 0, load_lb=0) == pytest.approx(3.99)
    assert heat(0, 0, 3.0, load_lb=0) == pytest.approx(3.99)
    assert heat(0, 1.001, 0, load_lb=0) == pytest.approx(4.99)


def test_missing_reading_gives_no_heat_unless_a_known_one_is_high_or_worse():
    assert heat(None, 0, 0, load_lb=0) is None
    assert heat(30, None, 0, load_lb=0) is None
    assert heat(50, None, 0, load_lb=0) == pytest.approx(3.5)


@pytest.mark.parametrize("load_lb", LOADS)
def test_stored_byte_names_the_level_the_rules_give(load_lb):
    for wind, rain, snow in product(WINDS, RAINS, SNOWS):
        level, _ = classify(wind, rain, snow, load_lb)
        value = heat(wind, rain, snow, load_lb)
        if level is None:
            assert value is None
        else:
            stored = int(value * STEPS_PER_LEVEL)
            assert stored // STEPS_PER_LEVEL == level
            assert stored < UNKNOWN
