import logging
import re
from collections import defaultdict
from collections.abc import Iterator
from itertools import batched, pairwise

import httpx

from routing.domain.geo import cumulative_miles, haversine_miles
from routing.domain.route import Point, Route
from routing.providers.errors import NoRouteError, ProviderError

URL = "https://valhalla1.openstreetmap.de/route"
MAX_ALTERNATES = 2
# The public server refuses a trip when its straight-line legs add up to more than 1,500 km.
MAX_STRAIGHT_LINE_MI = 932
MIN_ROAD_SHARE = 0.05
DIRECTION_SUFFIX = re.compile(r" (North|South|East|West)$")
POLYLINE_PRECISION = 6

logger = logging.getLogger(__name__)

_client = httpx.Client(
    transport=httpx.HTTPTransport(retries=1),
    headers={"User-Agent": "weather-truck-routing"},
)


def fetch_routes(
    origin: Point, destination: Point, weight_kg: float, timeout_s: float, via: Point | None = None
) -> list[Route]:
    stops = [origin, destination] if via is None else [origin, via, destination]
    if sum(haversine_miles(a, b) for a, b in pairwise(stops)) > MAX_STRAIGHT_LINE_MI:
        raise NoRouteError(
            "This trip is longer than the routing service allows "
            f"(about {MAX_STRAIGHT_LINE_MI} miles in a straight line)."
        )
    locations = [{"lat": lat, "lon": lon} for lat, lon in stops]
    body: dict = {
        "locations": locations,
        "costing": "truck",
        "costing_options": {"truck": {"weight": round(weight_kg / 1000, 2)}},
        "units": "miles",
    }
    if via is None:
        body["alternates"] = MAX_ALTERNATES
    else:
        # Alternates are not available with a via point. "through" keeps the trip in one leg,
        # and snapping to highways stops the detour from looping through side streets.
        locations[1] |= {"type": "through", "search_filter": {"min_road_class": "trunk"}}

    try:
        response = _client.post(URL, json=body, timeout=timeout_s)
    except httpx.HTTPError as error:
        logger.warning("Valhalla did not answer: %s", type(error).__name__)
        raise ProviderError("The routing service did not respond. Try again.") from error
    if response.status_code != 200:
        raise _refusal(response)
    try:
        return parse_routes(response.json())
    except (ValueError, KeyError, IndexError, TypeError) as error:
        logger.warning("Valhalla sent a reply that could not be parsed: %r", error)
        raise ProviderError("The routing service sent a reply that could not be read.") from error


def _refusal(response: httpx.Response) -> ProviderError:
    logger.warning("Valhalla answered HTTP %s: %.200s", response.status_code, response.text)
    # Valhalla uses 4xx for a request it cannot carry out and 5xx for passing server trouble.
    if response.status_code == 429 or response.status_code >= 500:
        return ProviderError("The routing service is busy. Try again in a moment.")
    return NoRouteError("The routing service could not find a truck route for this trip.")


def parse_routes(payload: dict) -> list[Route]:
    trips = [payload["trip"], *(alternate["trip"] for alternate in payload.get("alternates", []))]
    return [_parse_trip(trip) for trip in trips]


def _parse_trip(trip: dict) -> Route:
    (leg,) = trip["legs"]
    points = decode_polyline(leg["shape"])
    miles = cumulative_miles(points)
    return Route(
        roads=_roads(leg["maneuvers"], miles[-1]),
        points=points,
        miles=miles,
        seconds=_cumulative_seconds(leg["maneuvers"], miles),
    )


def _cumulative_seconds(maneuvers: list[dict], miles: list[float]) -> list[float]:
    """Valhalla gives time per maneuver, not per shape point."""
    seconds = [0.0] * len(miles)
    elapsed = 0.0
    for maneuver in maneuvers:
        begin, end = maneuver["begin_shape_index"], maneuver["end_shape_index"]
        span = miles[end] - miles[begin]
        for i in range(begin + 1, end + 1):
            done = (miles[i] - miles[begin]) / span if span else 1.0
            seconds[i] = elapsed + maneuver["time"] * done
        elapsed += maneuver["time"]
    return seconds


def _roads(maneuvers: list[dict], total_miles: float) -> list[str]:
    miles_by_road: defaultdict[str, float] = defaultdict(float)
    for maneuver in maneuvers:
        for name in maneuver.get("street_names", [])[:1]:
            miles_by_road[DIRECTION_SUFFIX.sub("", name)] += maneuver["length"]
    longest_first = sorted(miles_by_road, key=miles_by_road.__getitem__, reverse=True)
    return [road for road in longest_first if miles_by_road[road] >= total_miles * MIN_ROAD_SHARE]


def decode_polyline(encoded: str) -> list[Point]:
    points: list[Point] = []
    lat = lon = 0
    for dlat, dlon in batched(_polyline_deltas(encoded), 2):
        lat += dlat
        lon += dlon
        points.append((lat / 10**POLYLINE_PRECISION, lon / 10**POLYLINE_PRECISION))
    return points


def _polyline_deltas(encoded: str) -> Iterator[int]:
    value = shift = 0
    for char in encoded:
        chunk = ord(char) - 63
        value |= (chunk & 0x1F) << shift
        shift += 5
        if chunk < 0x20:
            yield ~(value >> 1) if value & 1 else value >> 1
            value = shift = 0
