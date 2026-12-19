import pytest
from django.core.cache import cache

from routing.providers import valhalla
from tests.plans import set_weather
from tests.routes import eastbound


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def three_routes(monkeypatch) -> list[tuple]:
    """Fakes the router and returns the arguments of every call made to it."""
    routes = [
        eastbound(40.0, seconds=4000),
        eastbound(40.2, seconds=3600),
        eastbound(40.4, seconds=5000),
    ]
    calls = []

    def fetch_routes(*args, **kwargs):
        calls.append(args)
        return routes

    monkeypatch.setattr(valhalla, "fetch_routes", fetch_routes)
    return calls


@pytest.fixture
def calm_weather(monkeypatch):
    return set_weather(monkeypatch, {})
