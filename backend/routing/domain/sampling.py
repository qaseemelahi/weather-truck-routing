import math
from dataclasses import dataclass
from itertools import pairwise

from routing.domain.geo import point_at_mile, seconds_at_mile
from routing.domain.route import Point, Route

# An interval checkpoint this close to the end would repeat the checkpoint at the end.
MIN_LAST_GAP_SHARE = 0.1


@dataclass(frozen=True)
class Checkpoint:
    """`seconds` is the drive time from the start. `owned_miles` are the miles nearest to it."""

    mile: float
    point: Point
    seconds: float
    owned_miles: float


def checkpoints(route: Route, interval_mi: int) -> list[Checkpoint]:
    total = route.total_miles
    miles = [float(mile) for mile in range(0, math.ceil(total), interval_mi)]
    if len(miles) > 1 and total - miles[-1] < interval_mi * MIN_LAST_GAP_SHARE:
        miles.pop()
    miles.append(total)
    halfway = [(before + after) / 2 for before, after in pairwise(miles)]
    return [
        Checkpoint(mile, point_at_mile(route, mile), seconds_at_mile(route, mile), end - start)
        for mile, (start, end) in zip(miles, pairwise([0.0, *halfway, total]), strict=True)
    ]
