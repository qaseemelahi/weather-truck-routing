import httpx
from rest_framework.test import APIClient

from routing.providers import photon

client = APIClient()


def feature(name, state, country="US", lon=-87.62, lat=41.88) -> dict:
    return {
        "geometry": {"coordinates": [lon, lat]},
        "properties": {"name": name, "state": state, "countrycode": country},
    }


def test_places_are_labelled_with_city_and_state():
    places = photon.parse_places({"features": [feature("Chicago", "Illinois")]})

    assert places == [{"label": "Chicago, Illinois", "lat": 41.88, "lon": -87.62}]


def test_places_outside_the_us_and_repeats_are_left_out():
    payload = {
        "features": [
            feature("Windsor", "Ontario", country="CA"),
            feature("Chicago", "Illinois"),
            feature("Chicago", "Illinois", lon=-87.7),
        ]
    }

    assert [place["label"] for place in photon.parse_places(payload)] == ["Chicago, Illinois"]


def test_at_most_five_places_are_returned():
    payload = {"features": [feature(f"Town {i}", "Ohio") for i in range(8)]}

    assert len(photon.parse_places(payload)) == 5


def test_search_is_cached_per_query(monkeypatch):
    queries = []

    def search(query):
        queries.append(query)
        return [{"label": "Chicago, Illinois", "lat": 41.88, "lon": -87.62}]

    monkeypatch.setattr(photon, "search", search)

    first = client.get("/api/places", {"q": "Chic"})
    second = client.get("/api/places", {"q": "chic "})

    assert (
        first.json()
        == second.json()
        == [{"label": "Chicago, Illinois", "lat": 41.88, "lon": -87.62}]
    )
    assert queries == ["chic"]


def test_query_shorter_than_two_letters_is_not_searched(monkeypatch):
    monkeypatch.setattr(photon, "search", lambda query: 1 / 0)

    assert client.get("/api/places", {"q": "c"}).json() == []


def test_reply_that_cannot_be_parsed_becomes_a_502(monkeypatch):
    html = httpx.MockTransport(lambda request: httpx.Response(200, text="<html></html>"))
    monkeypatch.setattr(photon, "_client", httpx.Client(transport=html))

    response = client.get("/api/places", {"q": "chicago"})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "upstream_failed"
