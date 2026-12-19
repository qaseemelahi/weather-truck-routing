from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from routing.providers import open_meteo
from routing.providers.errors import ProviderError
from tests.weather import steady

client = APIClient()


def trip(**changes) -> dict:
    return {
        "origin": {"label": "Start", "lat": 40.0, "lon": -90.0},
        "destination": {"label": "End", "lat": 40.0, "lon": -89.0},
        "depart_at": (timezone.now() + timedelta(hours=1)).isoformat(),
        "load_lb": 42000,
        "interval_mi": 25,
        **changes,
    }


def set_weather(monkeypatch, by_latitude: dict[float, dict]) -> list[list]:
    """Readings per route latitude; everywhere else is calm. Returns the points of each request."""
    requests = []

    def fetch_forecasts(points, first, last, timeout_s):
        requests.append(points)
        hours = int((last - first).total_seconds() // 3600) + 3
        return [steady(first, hours=hours, **by_latitude.get(lat, {})) for lat, _ in points]

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)
    return requests


def plan_for(**changes) -> dict:
    return client.post("/api/plan", trip(**changes), format="json").json()


def ranked_ids(plan: dict) -> list[str]:
    return [route["id"] for route in plan["routes"]]


def failing_weather(monkeypatch):
    def fetch_forecasts(points, first, last, timeout_s):
        raise ProviderError("The weather service is busy. Try again in a moment.")

    monkeypatch.setattr(open_meteo, "fetch_forecasts", fetch_forecasts)
