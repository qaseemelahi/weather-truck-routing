import pytest

from routing.domain.weather import Conditions, Forecast, conditions_at

NOON = 1_800_000_000
HOUR = 3600
FORECAST = Forecast(
    start=NOON,
    wind_mph=[10.0, 20.0, 40.0],
    gust_mph=[15.0, 30.0, 55.0],
    rain_in_hr=[0.0, 0.2, 0.6],
    snow_in_hr=[0.0, 1.0, 2.5],
)


def test_wind_is_read_between_the_two_hours_around_the_time():
    assert conditions_at(FORECAST, NOON + HOUR * 0.25).wind_mph == 12.5
    assert conditions_at(FORECAST, NOON + HOUR * 1.5).wind_mph == 30.0


def test_gust_rain_and_snow_come_from_the_hour_that_contains_the_time():
    assert conditions_at(FORECAST, NOON + HOUR * 0.25) == Conditions(12.5, 30.0, 0.2, 1.0)
    assert conditions_at(FORECAST, NOON + HOUR * 1.75) == Conditions(35.0, 55.0, 0.6, 2.5)


def test_time_exactly_on_the_hour_uses_that_hours_readings():
    assert conditions_at(FORECAST, NOON + HOUR) == Conditions(20.0, 30.0, 0.2, 1.0)


def test_time_outside_the_forecast_has_no_readings():
    nothing = Conditions(None, None, None, None)

    assert conditions_at(FORECAST, NOON - HOUR - 1) == nothing
    assert conditions_at(FORECAST, NOON + HOUR * 2 + 1) == nothing


def test_missing_hour_leaves_only_the_readings_that_need_it_empty():
    gaps = Forecast(NOON, [10.0, None, 40.0], [15.0, 30.0, 55.0], [0.0, None, 0.6], [0.0, 1.0, 2.5])

    assert conditions_at(gaps, NOON + HOUR * 0.5) == Conditions(None, 30.0, None, 1.0)
    assert conditions_at(gaps, NOON + HOUR * 2) == Conditions(40.0, 55.0, 0.6, 2.5)


def test_interpolated_wind_is_not_rounded_up_to_the_next_level():
    forecast = Forecast(NOON, [24.9, 25.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0])

    wind_mph = conditions_at(forecast, NOON + HOUR * 0.96).wind_mph

    assert wind_mph == pytest.approx(24.996)
    assert wind_mph < 25
