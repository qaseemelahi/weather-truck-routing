import httpx

from routing.providers.errors import ProviderError

URL = "https://photon.komoot.io/api/"
CONTIGUOUS_US_BBOX = "-125,24,-66,50"
MAX_PLACES = 5

_client = httpx.Client(timeout=5, headers={"User-Agent": "weather-truck-routing"})


def search(query: str) -> list[dict]:
    params = {
        "q": query,
        "lang": "en",
        "layer": "city",
        "bbox": CONTIGUOUS_US_BBOX,
        "limit": MAX_PLACES * 2,
    }
    try:
        response = _client.get(URL, params=params)
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise ProviderError("Place search is not responding. Try again.") from error
    try:
        return parse_places(response.json())
    except (ValueError, KeyError, TypeError) as error:
        raise ProviderError("Place search sent a reply that could not be read.") from error


def parse_places(payload: dict) -> list[dict]:
    places: dict[str, dict] = {}
    for feature in payload["features"]:
        properties = feature["properties"]
        if properties.get("countrycode") != "US" or "name" not in properties:
            continue
        label = ", ".join(filter(None, [properties["name"], properties.get("state")]))
        lon, lat = feature["geometry"]["coordinates"]
        places.setdefault(label, {"label": label, "lat": lat, "lon": lon})
    return list(places.values())[:MAX_PLACES]
