import os
import secrets
import tempfile
from pathlib import Path

DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
# Nothing here is signed (no sessions, cookies or tokens), so a key made at start is enough
# until something is.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)


def _listed(name: str, default: str) -> list[str]:
    return [entry.strip() for entry in os.environ.get(name, default).split(",") if entry.strip()]


# The local names are always served, so the container's health check needs no Host header.
ALLOWED_HOSTS = [*_listed("DJANGO_ALLOWED_HOSTS", ""), "localhost", "127.0.0.1"]

INSTALLED_APPS = ["rest_framework"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# The built frontend, served from the same origin as the API when the folder is named.
WHITENOISE_ROOT = os.environ.get("FRONTEND_DIR")
WHITENOISE_INDEX_FILE = True
WHITENOISE_USE_FINDERS = False
# Vite puts a content hash in the name of every file under /assets/.
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/"
# index.html is checked on every load, so an open tab never asks for chunks a release removed.
WHITENOISE_MAX_AGE = 0

DATABASES = {}
# Files, so forecasts outlive a restart and are shared by the workers.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": os.environ.get("CACHE_DIR")
        or Path(tempfile.gettempdir()) / "weather-truck-routing-cache",
        "OPTIONS": {"MAX_ENTRIES": 2_000},
        # Raise it when the shape of any cached value changes.
        "VERSION": 1,
    }
}

USE_TZ = True
TIME_ZONE = "UTC"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES") or 0),
    "DEFAULT_THROTTLE_RATES": {"plan": "20/min", "places": "120/min"},
    "EXCEPTION_HANDLER": "routing.api.errors.error_response",
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    # At INFO httpx logs every URL it calls, which includes what visitors type into the search.
    "loggers": {"httpx": {"level": "WARNING"}},
}
