import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client_with_frontend(settings, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "index-abc123.js").write_text("page()")
    settings.WHITENOISE_ROOT = tmp_path
    # The middleware reads its settings when a client makes its first request.
    return APIClient()


def test_page_is_served_at_the_root(client_with_frontend):
    response = client_with_frontend.get("/")

    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"<title>page</title>"


def test_page_is_checked_again_on_every_load(client_with_frontend):
    response = client_with_frontend.get("/")

    assert response["Cache-Control"] == "max-age=0, public"


def test_hashed_asset_may_be_kept_forever(client_with_frontend):
    response = client_with_frontend.get("/assets/index-abc123.js")

    assert response.status_code == 200
    assert "immutable" in response["Cache-Control"]


def test_api_still_reaches_django(client_with_frontend):
    assert client_with_frontend.get("/api/health").json() == {"ok": True}


def test_unknown_address_still_gets_the_json_error(client_with_frontend):
    assert client_with_frontend.get("/nothing-here").json()["error"]["code"] == "not_found"


def test_root_is_an_unknown_address_without_a_built_frontend(settings):
    settings.WHITENOISE_ROOT = None

    assert APIClient().get("/").status_code == 404
