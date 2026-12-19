import logging
import time
from datetime import UTC, datetime, timedelta

import httpx

from routing import clock
from routing.domain.route import Point
from routing.domain.weather import Forecast
from routing.providers.errors import DailyLimitError, ProviderError

URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
RETRY_TIMEOUT_S = 6
UNITS = {
    "time": "unixtime",
    "wind_speed_10m": "mp/h",
    "wind_gusts_10m": "mp/h",
    "rain": "inch",
    "showers": "inch",
    "snowfall": "inch",
}

logger = logging.getLogger(__name__)

_client = httpx.Client(
    transport=httpx.HTTPTransport(retries=1),
    headers={"User-Agent": "weather-truck-routing"},
)


def fetch_forecasts(
    points: list[Point], first: datetime, last: datetime, timeout_s: float
) -> list[Forecast]:
    """One forecast per point, in the order given, for the whole hours around `first` and `last`.
    A request that gets no answer is tried once more within `timeout_s`."""
    params = {
        "latitude": ",".join(str(lat) for lat, _ in points),
        "longitude": ",".join(str(lon) for _, lon in points),
        "hourly": "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "start_hour": _whole_hour(first),
        # An hour past the last forecast day makes Open-Meteo refuse the whole request.
        "end_hour": _whole_hour(min(last + timedelta(hours=1), _last_forecast_hour())),
    }
    response = _answer(params, timeout_s)
    if response.status_code != 200:
        raise _refusal(response)
    try:
        forecasts = parse_forecasts(response.json())
        if len(forecasts) != len(points):
            raise ValueError(f"{len(forecasts)} forecasts for {len(points)} points")
    except (ValueError, KeyError, IndexError, TypeError) as error:
        logger.warning("Open-Meteo sent a reply that could not be parsed: %r", error)
        raise ProviderError("The weather service sent a reply that could not be read.") from error
    return forecasts


def _refusal(response: httpx.Response) -> ProviderError:
    logger.warning("Open-Meteo answered HTTP %s: %.200s", response.status_code, response.text)
    if response.status_code == 429:
        # The header gives the length in seconds of the limit that ran out. The sentence is
        # read as well, because not every refusal carries the header.
        window = response.headers.get("X-RateLimit-Window")
        if window == "86400" or "Daily" in response.text:
            return DailyLimitError("The weather service has reached its daily limit.")
        if window == "3600" or "Hourly" in response.text:
            return ProviderError(
                "The weather service has reached its hourly limit. Try again within the hour."
            )
        return ProviderError("The weather service is busy. Try again in a minute.")
    if response.status_code >= 500:
        return ProviderError("The weather service is busy. Try again in a moment.")
    return ProviderError("The weather service refused the request for this trip.")


def _answer(params: dict, timeout_s: float) -> httpx.Response:
    # A dropped connection or a stalled answer is usually gone on the second try, which gets
    # the time the first one left and no less than RETRY_TIMEOUT_S.
    started = time.monotonic()
    try:
        return _client.get(URL, params=params, timeout=timeout_s - RETRY_TIMEOUT_S)
    except httpx.HTTPError as error:
        logger.warning("Open-Meteo did not answer, asking again: %s", type(error).__name__)
    left_s = timeout_s - (time.monotonic() - started)
    try:
        return _client.get(URL, params=params, timeout=max(RETRY_TIMEOUT_S, left_s))
    except httpx.HTTPError as error:
        logger.warning("Open-Meteo did not answer: %s", type(error).__name__)
        raise ProviderError("The weather service did not respond. Try again.") from error


def parse_forecasts(payload: dict | list[dict]) -> list[Forecast]:
    # A request for a single point is answered with one object instead of a list.
    places = payload if isinstance(payload, list) else [payload]
    return [_parse_place(place) for place in places]


def _parse_place(place: dict) -> Forecast:
    if place["hourly_units"] != UNITS:
        raise ValueError(f"unexpected units: {place['hourly_units']}")
    hourly = place["hourly"]
    return Forecast(
        start=hourly["time"][0],
        wind_mph=hourly["wind_speed_10m"],
        gust_mph=hourly["wind_gusts_10m"],
        rain_in_hr=[
            _rain(rain, showers)
            for rain, showers in zip(hourly["rain"], hourly["showers"], strict=True)
        ],
        snow_in_hr=hourly["snowfall"],
    )


def _rain(rain: float | None, showers: float | None) -> float | None:
    if rain is None or showers is None:
        return None
    # Both come with three decimals; rounding keeps 0.01 + 0.09 on the 0.10 edge.
    return round(rain + showers, 3)


def _whole_hour(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:00")


def _last_forecast_hour() -> datetime:
    today = clock.now().replace(hour=23, minute=0, second=0, microsecond=0)
    return today + timedelta(days=FORECAST_DAYS - 1)
