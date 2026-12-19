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
    # Whole hours and the seconds past them, so the wind between two hours comes out the same
    # whichever hour the forecast starts at.
    whole, past_s = divmod(at - forecast.start, HOUR_S)
    before = int(whole)
    hour_ending = before + (past_s > 0)
    earlier, later = _reading(forecast.wind_mph, before), _reading(forecast.wind_mph, hour_ending)
    return Conditions(
        wind_mph=(
            None
            if earlier is None or later is None
            else earlier + (later - earlier) * (past_s / HOUR_S)
        ),
        gust_mph=_reading(forecast.gust_mph, hour_ending),
        rain_in_hr=_reading(forecast.rain_in_hr, hour_ending),
        snow_in_hr=_reading(forecast.snow_in_hr, hour_ending),
    )


def _reading(series: Series, hour: int) -> float | None:
    return series[hour] if 0 <= hour < len(series) else None
