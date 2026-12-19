from datetime import datetime

from routing.domain.weather import HOUR_S, Forecast

NOON = 1_800_000_000


def steady(
    first: datetime,
    wind_mph: float | None = 5.0,
    rain_in_hr: float | None = 0.0,
    snow_in_hr: float | None = 0.0,
    hours: int = 24,
) -> Forecast:
    start = int(first.timestamp()) // HOUR_S * HOUR_S
    return Forecast(
        start, [wind_mph] * hours, [wind_mph] * hours, [rain_in_hr] * hours, [snow_in_hr] * hours
    )


def open_meteo_place(**changes) -> dict:
    hourly = {
        "time": [NOON, NOON + 3600],
        "wind_speed_10m": [12.0, 18.5],
        "wind_gusts_10m": [20.1, 31.0],
        "rain": [0.0, 0.1],
        "showers": [0.004, 0.15],
        "snowfall": [0.0, 0.276],
    }
    units = {
        "time": "unixtime",
        "wind_speed_10m": "mp/h",
        "wind_gusts_10m": "mp/h",
        "rain": "inch",
        "showers": "inch",
        "snowfall": "inch",
    }
    return {"latitude": 41.9, "longitude": -87.6, "hourly_units": units, "hourly": hourly | changes}
