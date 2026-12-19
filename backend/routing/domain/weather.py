import math
from dataclasses import dataclass

HOUR_S = 3600

Series = list[float | None]


@dataclass(frozen=True)
class Forecast:
    """Hourly readings for one place, the first at `start` (unix seconds).

    Wind is the speed on the hour. Gust, rain and snow cover the hour that ends there.
    """

    start: int
    wind_mph: Series
    gust_mph: Series
    rain_in_hr: Series
    snow_in_hr: Series


@dataclass(frozen=True)
class Conditions:
    wind_mph: float | None
    gust_mph: float | None
    rain_in_hr: float | None
    snow_in_hr: float | None


def conditions_at(forecast: Forecast, at: float) -> Conditions:
    """`at` is unix seconds. A reading the forecast does not have is None."""
    hours = (at - forecast.start) / HOUR_S
    hour_ending = math.ceil(hours)
    return Conditions(
        wind_mph=_between_hours(forecast.wind_mph, hours),
        gust_mph=_reading(forecast.gust_mph, hour_ending),
        rain_in_hr=_reading(forecast.rain_in_hr, hour_ending),
        snow_in_hr=_reading(forecast.snow_in_hr, hour_ending),
    )


def _reading(series: Series, hour: int) -> float | None:
    return series[hour] if 0 <= hour < len(series) else None


def _between_hours(series: Series, hours: float) -> float | None:
    before = math.floor(hours)
    earlier, later = _reading(series, before), _reading(series, math.ceil(hours))
    if earlier is None or later is None:
        return None
    return earlier + (later - earlier) * (hours - before)
