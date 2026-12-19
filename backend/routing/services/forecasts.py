from datetime import datetime

from django.core.cache import cache

from routing.domain.route import Point
from routing.domain.weather import HOUR_S, Forecast
from routing.providers import open_meteo

CACHE_SECONDS = 30 * 60


def forecasts_for(
    places: list[Point], first: datetime, last: datetime, timeout_s: float
) -> dict[Point, Forecast]:
    """Forecasts for the whole hours around `first` and `last`. Each place is kept on its own,
    so only the places not asked for lately go to Open-Meteo, in one request."""
    hours = f"{int(first.timestamp()) // HOUR_S}-{int(last.timestamp()) // HOUR_S}"
    keys = {place: f"forecast:{place[0]},{place[1]};{hours}" for place in places}
    found = cache.get_many(keys.values())
    missing = [place for place, key in keys.items() if key not in found]
    if missing:
        fetched = open_meteo.fetch_forecasts(missing, first, last, timeout_s)
        fresh = {keys[place]: forecast for place, forecast in zip(missing, fetched, strict=True)}
        cache.set_many(fresh, CACHE_SECONDS)
        found |= fresh
    return {place: found[key] for place, key in keys.items()}
