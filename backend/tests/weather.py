from datetime import UTC, datetime, timedelta

import httpx

from routing import clock
from routing.domain.weather import HOUR_S, Forecast
from routing.providers import open_meteo

NOON = 1_800_000_000


def steady(
    first: datetime,
    last: datetime,
    wind_mph: float | None = 5.0,
    rain_in_hr: float | None = 0.0,
    snow_in_hr: float | None = 0.0,
) -> Forecast:
    """The hours Open-Meteo sends for a request from `first` to `last`: each whole hour from
    the one of `first` to the one after `last`, and no more."""
    start = int(first.timestamp()) // HOUR_S * HOUR_S
    hours = (int(last.timestamp()) // HOUR_S * HOUR_S - start) // HOUR_S + 2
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


def recorded_requests(monkeypatch, handler) -> list[httpx.QueryParams]:
    asked = []

    def record(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.params)
        return handler(request)

    monkeypatch.setattr(open_meteo, "_client", httpx.Client(transport=httpx.MockTransport(record)))
    return asked


def hours_asked_for(request: httpx.Request) -> httpx.Response:
    """Answers as Open-Meteo does: calm weather for each hour from `start_hour` to `end_hour`,
    and a refusal when that is past the last day it has a forecast for."""
    asked = request.url.params
    start, end = (
        datetime.fromisoformat(asked[name]).replace(tzinfo=UTC)
        for name in ("start_hour", "end_hour")
    )
    last_day = clock.now().replace(hour=23, minute=0, second=0, microsecond=0) + timedelta(days=15)
    if end > last_day:
        return httpx.Response(400, json={"error": True, "reason": "end_hour is out of range"})
    hours = int((end - start).total_seconds() // HOUR_S) + 1
    times = [int(start.timestamp()) + hour * HOUR_S for hour in range(hours)]
    calm = {name: [0.0] * hours for name in open_meteo.UNITS if name != "time"}
    place = open_meteo_place(time=times, **calm)
    return httpx.Response(200, json=[place] * len(asked["latitude"].split(",")))
