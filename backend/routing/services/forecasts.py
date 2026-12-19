import math
from datetime import UTC, datetime, timedelta

from django.core.cache import cache

from routing import clock
from routing.domain.route import Point
from routing.domain.weather import Forecast
from routing.providers import open_meteo
from routing.providers.errors import DailyLimitError

CACHE_SECONDS = 3 * 60 * 60
# A departure in the last minute of a day reads its heatmap into the third day after it.
WINDOW_DAYS = 3
LIMIT_PAUSE_SECONDS = 10 * 60
LIMIT_KEY = "forecasts:daily-limit"
NO_FORECAST = Forecast(0, [], [], [], [])


def forecasts_for(
    places: list[Point], first: datetime, last: datetime, timeout_s: float
) -> tuple[dict[Point, Forecast], bool]:
    """Forecasts for whole UTC days: the day of `first` and the WINDOW_DAYS after it, or up to
    the day of `last` when that is later, so every departure on a day reads the same ones.
    Only the places not kept yet go to Open-Meteo, in one request.

    The second value is False when Open-Meteo's daily limit is reached: places without a kept
    forecast then get NO_FORECAST."""
    places = list(dict.fromkeys(places))
    first_day = _day(first)
    last_day = max(first_day + timedelta(days=WINDOW_DAYS), _day(last)).replace(hour=23)
    # Forecasts are kept until the end of the clock's block of CACHE_SECONDS, so all of them
    # are replaced together and none is older than one block.
    keep_s = CACHE_SECONDS - int(clock.now().timestamp()) % CACHE_SECONDS
    kept_in = f"forecasts:{first_day:%Y%m%d}-{last_day:%Y%m%d}"
    tile_of = {
        place: f"{kept_in}:{math.floor(place[0])},{math.floor(place[1])}" for place in places
    }
    tiles: dict[str, dict[Point, Forecast]] = cache.get_many(set(tile_of.values()))
    found = {
        place: tiles[tile][place] for place, tile in tile_of.items() if place in tiles.get(tile, {})
    }
    missing = [place for place in places if place not in found]
    if missing and not cache.get(LIMIT_KEY):
        try:
            fetched = open_meteo.fetch_forecasts(missing, first_day, last_day, timeout_s)
        except DailyLimitError:
            # Asking again before the count restarts only gets the same refusal.
            cache.set(LIMIT_KEY, True, LIMIT_PAUSE_SECONDS)
        else:
            changed: dict[str, dict[Point, Forecast]] = {}
            for place, forecast in zip(missing, fetched, strict=True):
                tile = tile_of[place]
                changed.setdefault(tile, dict(tiles.get(tile, {})))[place] = forecast
            cache.set_many(changed, keep_s)
            found |= dict(zip(missing, fetched, strict=True))
            missing = []
    return {place: found.get(place, NO_FORECAST) for place in places}, not missing


def _day(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
