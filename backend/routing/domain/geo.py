import math
from bisect import bisect_left
from itertools import pairwise

from routing.domain.route import Point, Route

EARTH_RADIUS_MI = 3958.8
MILES_PER_DEGREE = math.radians(1) * EARTH_RADIUS_MI


def haversine_miles(a: Point, b: Point) -> float:
    lat_a, lat_b = math.radians(a[0]), math.radians(b[0])
    half_dlat = (lat_b - lat_a) / 2
    half_dlon = math.radians(b[1] - a[1]) / 2
    h = math.sin(half_dlat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_dlon) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(math.sqrt(h))


def cumulative_miles(points: list[Point]) -> list[float]:
    miles = [0.0]
    for previous, current in pairwise(points):
        miles.append(miles[-1] + haversine_miles(previous, current))
    return miles


def point_at_mile(route: Route, mile: float) -> Point:
    i, share = _span_at_mile(route, mile)
    (lat_a, lon_a), (lat_b, lon_b) = route.points[i], route.points[i + 1]
    return (lat_a + (lat_b - lat_a) * share, lon_a + (lon_b - lon_a) * share)


def seconds_at_mile(route: Route, mile: float) -> float:
    i, share = _span_at_mile(route, mile)
    return route.seconds[i] + (route.seconds[i + 1] - route.seconds[i]) * share


def _span_at_mile(route: Route, mile: float) -> tuple[int, float]:
    """Index of the point before `mile`, and how far `mile` is on the way to the next point."""
    i = bisect_left(route.miles, mile)
    if i == 0:
        return 0, 0.0
    if i == len(route.miles):
        return i - 2, 1.0
    start, end = route.miles[i - 1], route.miles[i]
    return i - 1, (mile - start) / (end - start)


def sample_every(route: Route, step_mi: float) -> list[Point]:
    count = max(1, round(route.total_miles / step_mi))
    return [point_at_mile(route, route.total_miles * i / count) for i in range(count + 1)]


def simplify(points: list[Point], tolerance_mi: float) -> list[Point]:
    """Douglas-Peucker: drop points that sit within the tolerance of the line through the rest."""
    lon_scale = math.cos(math.radians(points[0][0]))
    flat = [(lon * lon_scale * MILES_PER_DEGREE, lat * MILES_PER_DEGREE) for lat, lon in points]
    keep = {0, len(points) - 1}
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        if last - first < 2:
            continue
        distance, farthest = max(
            (_distance_to_segment(flat[i], flat[first], flat[last]), i)
            for i in range(first + 1, last)
        )
        if distance > tolerance_mi:
            keep.add(farthest)
            spans += [(first, farthest), (farthest, last)]
    return [points[i] for i in sorted(keep)]


def _distance_to_segment(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    along = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared
    along = min(1.0, max(0.0, along))
    return math.hypot(point[0] - start[0] - along * dx, point[1] - start[1] - along * dy)


def offset_point(a: Point, b: Point, fraction: float, sideways_mi: float) -> Point:
    """Positive `sideways_mi` is left of the direction of travel."""
    lat = a[0] + (b[0] - a[0]) * fraction
    lon = a[1] + (b[1] - a[1]) * fraction
    lon_scale = math.cos(math.radians(lat))
    north = b[0] - a[0]
    east = (b[1] - a[1]) * lon_scale
    length = math.hypot(north, east)
    shift = sideways_mi / MILES_PER_DEGREE
    return (lat + east / length * shift, lon - north / length * shift / lon_scale)
