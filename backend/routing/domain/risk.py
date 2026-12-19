from bisect import bisect_right
from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


WIND_MPH = (25, 35, 45, 55)
RAIN_IN_HR = (0.10, 0.25, 0.50)
RAIN_NO_TRAVEL_ABOVE = 1.00
SNOW_IN_HR = (0.5, 1.0, 2.0)
SNOW_NO_TRAVEL_ABOVE = 3.0
NO_TRAVEL_IN_SEVERE_WIND_ABOVE_LB = 30_000
SEVERE_IN_HIGH_WIND_ABOVE_LB = 40_000


def classify(
    wind_mph: float | None, rain_in_hr: float | None, snow_in_hr: float | None, load_lb: int
) -> tuple[Level | None, str]:
    """With a reading missing, the level is None unless a known reading is already High or worse."""
    found: list[tuple[Level, str]] = []
    if wind_mph is not None:
        by_table = Level(bisect_right(WIND_MPH, wind_mph))
        with_load = _with_load(by_table, load_lb)
        found.append((with_load, "wind" if with_load == by_table else "load_rule"))
    if rain_in_hr is not None:
        found.append((_precipitation(rain_in_hr, RAIN_IN_HR, RAIN_NO_TRAVEL_ABOVE), "rain"))
    if snow_in_hr is not None:
        found.append((_precipitation(snow_in_hr, SNOW_IN_HR, SNOW_NO_TRAVEL_ABOVE), "snow"))

    level, cause = max(found, key=lambda reading: reading[0], default=(None, "none"))
    if level is None or (len(found) < 3 and level < Level.HIGH):
        return None, "none"
    return level, "none" if level == Level.LOW else cause


def _with_load(wind_level: Level, load_lb: int) -> Level:
    """The two load rules cover the same wind bands as the High and Severe rows of the table."""
    if wind_level == Level.SEVERE and load_lb > NO_TRAVEL_IN_SEVERE_WIND_ABOVE_LB:
        return Level.NO_TRAVEL
    if wind_level == Level.HIGH and load_lb > SEVERE_IN_HIGH_WIND_ABOVE_LB:
        return Level.SEVERE
    return wind_level


def _precipitation(per_hour: float, edges: tuple[float, ...], no_travel_above: float) -> Level:
    if per_hour > no_travel_above:
        return Level.NO_TRAVEL
    return Level(bisect_right(edges, per_hour))
