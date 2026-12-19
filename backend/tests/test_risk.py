import pytest

from routing.domain.risk import Level, classify

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Level


@pytest.mark.parametrize(
    ("wind_mph", "level"),
    [
        (0, LOW),
        (24.9, LOW),
        (25, MODERATE),
        (34.9, MODERATE),
        (35, HIGH),
        (44.9, HIGH),
        (45, SEVERE),
        (54.9, SEVERE),
        (55, NO_TRAVEL),
        (80, NO_TRAVEL),
    ],
)
def test_wind_level_starts_at_each_lower_edge(wind_mph, level):
    assert classify(wind_mph, 0, 0, load_lb=0)[0] == level


@pytest.mark.parametrize(
    ("rain_in_hr", "level"),
    [
        (0, LOW),
        (0.099, LOW),
        (0.10, MODERATE),
        (0.249, MODERATE),
        (0.25, HIGH),
        (0.499, HIGH),
        (0.50, SEVERE),
        (1.00, SEVERE),
        (1.001, NO_TRAVEL),
    ],
)
def test_rain_level_starts_at_each_lower_edge_and_one_inch_is_still_severe(rain_in_hr, level):
    assert classify(0, rain_in_hr, 0, load_lb=0)[0] == level


@pytest.mark.parametrize(
    ("snow_in_hr", "level"),
    [
        (0, LOW),
        (0.499, LOW),
        (0.5, MODERATE),
        (0.999, MODERATE),
        (1.0, HIGH),
        (1.999, HIGH),
        (2.0, SEVERE),
        (3.0, SEVERE),
        (3.001, NO_TRAVEL),
    ],
)
def test_snow_level_starts_at_each_lower_edge_and_three_inches_is_still_severe(snow_in_hr, level):
    assert classify(0, 0, snow_in_hr, load_lb=0)[0] == level


@pytest.mark.parametrize(
    ("wind_mph", "rain_in_hr", "snow_in_hr", "expected"),
    [
        (10, 0.05, 0.1, (LOW, "none")),
        (30, 0.05, 0.1, (MODERATE, "wind")),
        (30, 0.6, 0.1, (SEVERE, "rain")),
        (30, 0.6, 3.5, (NO_TRAVEL, "snow")),
        (40, 0.3, 1.5, (HIGH, "wind")),
        (10, 0.3, 1.5, (HIGH, "rain")),
    ],
)
def test_worst_condition_sets_the_level_and_is_named_as_the_cause(
    wind_mph, rain_in_hr, snow_in_hr, expected
):
    assert classify(wind_mph, rain_in_hr, snow_in_hr, load_lb=0) == expected


@pytest.mark.parametrize(
    ("wind_mph", "load_lb", "expected"),
    [
        (44.9, 80_000, (SEVERE, "load_rule")),
        (45, 30_000, (SEVERE, "wind")),
        (45, 30_001, (NO_TRAVEL, "load_rule")),
        (54.9, 30_001, (NO_TRAVEL, "load_rule")),
        (34.9, 80_000, (MODERATE, "wind")),
        (35, 40_000, (HIGH, "wind")),
        (35, 40_001, (SEVERE, "load_rule")),
        (44.9, 40_001, (SEVERE, "load_rule")),
        (55, 0, (NO_TRAVEL, "wind")),
    ],
)
def test_load_rules_raise_the_wind_level_only_above_each_weight(wind_mph, load_lb, expected):
    assert classify(wind_mph, 0, 0, load_lb) == expected


def test_load_rule_never_lowers_a_level_set_by_rain_or_snow():
    assert classify(40, 0, 3.5, load_lb=45_000) == (NO_TRAVEL, "snow")


@pytest.mark.parametrize(
    "readings",
    [
        (None, 0, 0),
        (10, None, 0),
        (10, 0, None),
        (None, None, None),
        (30, None, 0),
        (10, 0.2, None),
    ],
)
def test_missing_reading_makes_a_low_or_moderate_level_unknown_not_calm(readings):
    assert classify(*readings, load_lb=0) == (None, "none")


@pytest.mark.parametrize(
    ("readings", "load_lb", "expected"),
    [
        ((35, None, 0), 0, (HIGH, "wind")),
        ((None, 0.25, None), 0, (HIGH, "rain")),
        ((50, None, 0), 0, (SEVERE, "wind")),
        ((None, 0.6, 0), 0, (SEVERE, "rain")),
        ((10, None, 2.5), 0, (SEVERE, "snow")),
        ((40, None, None), 40_001, (SEVERE, "load_rule")),
        ((60, None, None), 0, (NO_TRAVEL, "wind")),
        ((None, 1.5, None), 0, (NO_TRAVEL, "rain")),
        ((50, None, 0), 30_001, (NO_TRAVEL, "load_rule")),
    ],
)
def test_known_reading_at_high_or_worse_stands_when_another_reading_is_missing(
    readings, load_lb, expected
):
    assert classify(*readings, load_lb) == expected
