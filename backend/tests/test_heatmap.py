import base64
from datetime import UTC, datetime

from routing.domain.corridor import Grid
from routing.domain.weather import Forecast
from routing.services.heatmap import HOURS, heatmap_body

ONE_PM = datetime(2027, 1, 15, 13, 0, tzinfo=UTC)
GRID = Grid(0.5, [(41.25, -88.75), (41.25, -88.25)])


def forecast(wind_mph: list[float | None], start: datetime = ONE_PM) -> Forecast:
    calm = [0.0] * len(wind_mph)
    return Forecast(int(start.timestamp()), wind_mph, calm, calm, calm)


def risk_bytes(body: dict) -> bytes:
    return base64.b64decode(body["risk"])


def test_bytes_run_cell_by_cell_within_each_hour():
    forecasts = [forecast([0.0, 10.0, 25.0]), forecast([30.0, 50.0, 60.0])]

    risk = risk_bytes(heatmap_body(GRID, forecasts, ONE_PM, load_lb=0))

    assert list(risk[:4]) == [10, 125, 35, 200]


def test_hours_the_forecast_does_not_cover_are_unknown_not_calm():
    forecasts = [forecast([0.0, 0.0, 0.0, 0.0]), forecast([0.0, 0.0, None, 0.0])]

    risk = risk_bytes(heatmap_body(GRID, forecasts, ONE_PM, load_lb=0))

    assert len(risk) == HOURS * 2
    assert list(risk[:6]) == [0, 0, 0, 255, 0, 255]
    assert set(risk[6:]) == {255}


def test_hour_zero_is_the_whole_hour_of_the_departure_read_at_half_past():
    forecasts = [forecast([10.0, 30.0]), forecast([10.0, 30.0])]

    body = heatmap_body(GRID, forecasts, ONE_PM.replace(minute=40), load_lb=0)

    assert body["start"] == ONE_PM
    assert list(risk_bytes(body)[:2]) == [40, 40]


def test_rain_shows_in_the_hour_it_falls_in():
    calm = [0.0, 0.0, 0.0]
    rain_from_one_to_two = Forecast(int(ONE_PM.timestamp()), calm, calm, [0.0, 0.3, 0.0], calm)

    risk = risk_bytes(heatmap_body(GRID, [rain_from_one_to_two] * 2, ONE_PM, load_lb=0))

    assert list(risk[:4]) == [110, 110, 0, 0]


def test_load_rule_shows_in_the_heat():
    forecasts = [forecast([50.0, 50.0]), forecast([50.0, 50.0])]

    light = risk_bytes(heatmap_body(GRID, forecasts, ONE_PM, load_lb=30_000))
    heavy = risk_bytes(heatmap_body(GRID, forecasts, ONE_PM, load_lb=30_001))

    assert (light[0], heavy[0]) == (175, 200)


def test_cells_are_sent_as_longitude_then_latitude():
    body = heatmap_body(GRID, [forecast([0.0])] * 2, ONE_PM, load_lb=0)

    assert body["cells"] == [[-88.75, 41.25], [-88.25, 41.25]]
    assert (body["cell_deg"], body["hours"]) == (0.5, 49)
