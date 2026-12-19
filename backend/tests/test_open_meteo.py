from datetime import UTC, datetime, timedelta

import httpx
import pytest

from routing import clock
from routing.domain.weather import Forecast
from routing.providers import open_meteo
from routing.providers.errors import DailyLimitError, ProviderError
from routing.providers.open_meteo import parse_forecasts
from tests.weather import NOON, open_meteo_place, recorded_requests

POINTS = [(41.9, -87.6), (40.5, -96.0)]
NOW = datetime(2026, 12, 19, 23, 50, tzinfo=UTC)
DEPART = datetime(2026, 12, 20, 10, 20, tzinfo=UTC)
ARRIVE = DEPART + timedelta(hours=5)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)


def fetch(last: datetime = ARRIVE):
    return open_meteo.fetch_forecasts(POINTS, DEPART, last, timeout_s=12)


def answer(*places: dict):
    return lambda request: httpx.Response(200, json=list(places))


def test_rain_is_rain_plus_showers_and_the_other_readings_are_kept_as_sent():
    (forecast,) = parse_forecasts([open_meteo_place()])

    assert forecast == Forecast(
        start=NOON,
        wind_mph=[12.0, 18.5],
        gust_mph=[20.1, 31.0],
        rain_in_hr=[0.004, 0.25],
        snow_in_hr=[0.0, 0.276],
    )


def test_hour_without_a_value_stays_empty_instead_of_becoming_zero():
    place = open_meteo_place(
        wind_speed_10m=[None, 18.5], showers=[None, 0.15], snowfall=[0.0, None]
    )

    (forecast,) = parse_forecasts([place])

    assert forecast.wind_mph == [None, 18.5]
    assert forecast.rain_in_hr == [None, 0.25]
    assert forecast.snow_in_hr == [0.0, None]


def test_rain_sum_is_rounded_back_onto_the_edge_it_belongs_to():
    place = open_meteo_place(rain=[0.01, 0.0], showers=[0.09, 0.0])

    (forecast,) = parse_forecasts([place])

    assert 0.01 + 0.09 < 0.1
    assert forecast.rain_in_hr[0] == 0.1


def test_reply_for_a_single_point_is_read_like_a_list_of_one():
    assert parse_forecasts(open_meteo_place()) == parse_forecasts([open_meteo_place()])


def test_all_points_go_out_in_one_request_with_us_units_and_whole_hours(monkeypatch):
    asked = recorded_requests(monkeypatch, answer(open_meteo_place(), open_meteo_place()))

    forecasts = fetch()

    assert len(forecasts) == 2
    (params,) = asked
    assert params["latitude"] == "41.9,40.5"
    assert params["longitude"] == "-87.6,-96.0"
    assert params["hourly"] == "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"
    assert params["timeformat"] == "unixtime"
    assert params["start_hour"] == "2026-12-20T10:00"
    assert params["end_hour"] == "2026-12-20T16:00"


def test_request_stops_at_the_last_hour_open_meteo_has_a_forecast_for(monkeypatch):
    asked = recorded_requests(monkeypatch, answer(open_meteo_place(), open_meteo_place()))

    fetch(last=DEPART + timedelta(days=30))

    assert asked[0]["end_hour"] == "2027-01-03T23:00"


@pytest.mark.parametrize(
    "units",
    [{"wind_speed_10m": "km/h"}, {"rain": "mm"}, {"snowfall": "cm"}, {"time": "iso8601"}],
)
def test_reply_in_other_units_is_refused(monkeypatch, units):
    place = open_meteo_place()
    place["hourly_units"] = place["hourly_units"] | units
    recorded_requests(monkeypatch, answer(place, open_meteo_place()))

    with pytest.raises(ProviderError, match="could not be read"):
        fetch()


@pytest.mark.parametrize(
    "reply",
    [
        {"text": "<html>maintenance</html>"},
        {"json": [{"latitude": 41.9}, {"latitude": 40.5}]},
        {"json": [open_meteo_place()]},
        {"json": [open_meteo_place(showers=[0.0]), open_meteo_place()]},
    ],
    ids=["html", "no hourly data", "a point missing", "uneven series"],
)
def test_reply_that_cannot_be_parsed_is_a_provider_error(monkeypatch, reply):
    recorded_requests(monkeypatch, lambda request: httpx.Response(200, **reply))

    with pytest.raises(ProviderError, match="could not be read"):
        fetch()


@pytest.mark.parametrize("status", [429, 500, 503])
def test_busy_weather_service_is_reported_as_worth_trying_again(monkeypatch, status):
    refusal = {"error": True, "reason": "Minutely API request limit exceeded."}
    recorded_requests(monkeypatch, lambda request: httpx.Response(status, json=refusal))

    with pytest.raises(ProviderError, match="busy") as raised:
        fetch()
    assert not isinstance(raised.value, DailyLimitError)


@pytest.mark.parametrize(
    "reply",
    [
        {"headers": {"X-RateLimit-Window": "86400"}, "text": "limit"},
        {
            "json": {
                "error": True,
                "reason": "Daily API request limit exceeded. Please try again tomorrow.",
            }
        },
    ],
    ids=["by header", "by sentence"],
)
def test_daily_limit_is_told_apart_from_a_busy_minute(monkeypatch, reply):
    recorded_requests(monkeypatch, lambda request: httpx.Response(429, **reply))

    with pytest.raises(DailyLimitError):
        fetch()


def test_hourly_limit_says_when_to_try_again(monkeypatch):
    refusal = httpx.Response(429, headers={"X-RateLimit-Window": "3600"}, text="limit")
    recorded_requests(monkeypatch, lambda request: refusal)

    with pytest.raises(ProviderError, match="within the hour"):
        fetch()


def test_request_the_weather_service_rejects_is_not_reported_as_busy(monkeypatch):
    refusal = {"error": True, "reason": "Parameter 'end_hour' is out of allowed range"}
    recorded_requests(monkeypatch, lambda request: httpx.Response(400, json=refusal))

    with pytest.raises(ProviderError, match="refused the request"):
        fetch()


def test_weather_service_that_never_answers_is_asked_twice_and_the_second_try_gets_the_rest(
    monkeypatch,
):
    timeouts = []

    def time_out(request):
        timeouts.append(request.extensions["timeout"]["read"])
        raise httpx.ReadTimeout("timed out")

    recorded_requests(monkeypatch, time_out)

    with pytest.raises(ProviderError, match="did not respond"):
        fetch()
    assert timeouts == [6, pytest.approx(12, abs=1)]


def test_dropped_connection_is_tried_again_and_the_forecast_returned(monkeypatch):
    replies = iter([httpx.RemoteProtocolError("server disconnected"), None])

    def drop_once(request):
        if failure := next(replies):
            raise failure
        return answer(open_meteo_place(), open_meteo_place())(request)

    asked = recorded_requests(monkeypatch, drop_once)

    forecasts = fetch()

    assert len(asked) == 2
    assert len(forecasts) == 2


def test_busy_weather_service_is_not_asked_again(monkeypatch):
    asked = recorded_requests(monkeypatch, lambda request: httpx.Response(429, text="slow down"))

    with pytest.raises(ProviderError, match="busy"):
        fetch()
    assert len(asked) == 1
