import base64
from datetime import UTC, datetime

from routing.domain.corridor import Grid
from routing.domain.heat import heat
from routing.domain.weather import HOUR_S, Forecast, conditions_at

HOURS = 49
STEPS_PER_LEVEL = 50
UNKNOWN = 255


def heatmap_body(grid: Grid, forecasts: list[Forecast], depart_at: datetime, load_lb: int) -> dict:
    """Hour 0 is the whole hour of the departure, and each hour is read at its middle: the
    wind at half past, the rain and snow that fall during it. `risk` holds one byte per cell
    for hour 0, then one per cell for hour 1, and so on: the heat times STEPS_PER_LEVEL, or
    UNKNOWN."""
    start = int(depart_at.timestamp()) // HOUR_S * HOUR_S
    risk = bytes(
        _byte(forecast, start + hour * HOUR_S + HOUR_S // 2, load_lb)
        for hour in range(HOURS)
        for forecast in forecasts
    )
    return {
        "start": datetime.fromtimestamp(start, UTC),
        "hours": HOURS,
        "cell_deg": grid.cell_deg,
        "cells": [[lon, lat] for lat, lon in grid.centres],
        "risk": base64.b64encode(risk).decode(),
    }


def _byte(forecast: Forecast, at: int, load_lb: int) -> int:
    found = conditions_at(forecast, at)
    value = heat(found.wind_mph, found.rain_in_hr, found.snow_in_hr, load_lb)
    return UNKNOWN if value is None else int(value * STEPS_PER_LEVEL)
