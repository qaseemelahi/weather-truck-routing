import importlib
import logging

import pytest

from config import settings


@pytest.fixture
def reload_settings(monkeypatch):
    def reload(**env):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        return importlib.reload(settings)

    yield reload
    monkeypatch.undo()
    importlib.reload(settings)


def test_local_names_are_allowed_next_to_the_public_host(reload_settings):
    loaded = reload_settings(DJANGO_ALLOWED_HOSTS="trucks.example.com")

    assert loaded.ALLOWED_HOSTS == ["trucks.example.com", "localhost", "127.0.0.1"]


def test_empty_proxy_count_means_no_proxy(reload_settings):
    loaded = reload_settings(NUM_PROXIES="")

    assert loaded.REST_FRAMEWORK["NUM_PROXIES"] == 0


def test_outbound_urls_are_not_logged():
    assert logging.getLogger("httpx").getEffectiveLevel() == logging.WARNING
