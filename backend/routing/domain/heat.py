from bisect import bisect_right

from routing.domain.risk import (
    RAIN_IN_HR,
    RAIN_NO_TRAVEL_ABOVE,
    SNOW_IN_HR,
    SNOW_NO_TRAVEL_ABOVE,
    WIND_MPH,
    Level,
    classify,
)

RAIN_EDGES = (*RAIN_IN_HR, RAIN_NO_TRAVEL_ABOVE)
SNOW_EDGES = (*SNOW_IN_HR, SNOW_NO_TRAVEL_ABOVE)
TOP_OF_BAND = 0.99


def heat(
    wind_mph: float | None, rain_in_hr: float | None, snow_in_hr: float | None, load_lb: int
) -> float | None:
    """The risk level plus how far the worst reading is on the way to the next level.

    20 mph of wind is 0.8: Low, and four fifths of the way to Moderate. None is unknown.
    """
    level, _ = classify(wind_mph, rain_in_hr, snow_in_hr, load_lb)
    if level is None:
        return None
    positions = (
        _position(wind_mph, WIND_MPH),
        _position(rain_in_hr, RAIN_EDGES),
        _position(snow_in_hr, SNOW_EDGES),
    )
    # A reading in a lower band, or a level raised by a load rule, adds nothing. Rain and snow
    # on their top edge are still Severe, so they stop at the top of that band.
    share = max((at - level for at in positions if at >= level), default=0.0)
    return level + min(share, TOP_OF_BAND) if level < Level.NO_TRAVEL else float(level)


def _position(reading: float | None, edges: tuple[float, ...]) -> float:
    if reading is None:
        return -1.0
    band = bisect_right(edges, reading)
    if band == len(edges):
        return float(band)
    lower = edges[band - 1] if band else 0.0
    return band + (reading - lower) / (edges[band] - lower)
