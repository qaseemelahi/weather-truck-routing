import time
from datetime import datetime, timedelta

from routing.domain.geo import simplify
from routing.domain.route import Point, Route
from routing.providers import valhalla
from routing.providers.errors import ProviderError
from routing.services import alternatives

EMPTY_TRUCK_LB = 33_000
MAX_GROSS_LB = 80_000
KG_PER_LB = 0.45359237
PLAN_DEADLINE_S = 20
MAIN_CALL_TIMEOUT_S = 15
DETOUR_CALL_TIMEOUT_S = 6
GEOMETRY_TOLERANCE_MI = 0.0125


def build_plan(
    origin: Point, destination: Point, depart_at: datetime, load_lb: int, interval_mi: int
) -> dict:
    deadline = time.monotonic() + PLAN_DEADLINE_S
    # The router is given the gross weight, capped at the US legal maximum.
    weight_kg = min(load_lb + EMPTY_TRUCK_LB, MAX_GROSS_LB) * KG_PER_LB

    def fetch_via(via: Point) -> Route | None:
        try:
            return valhalla.fetch_routes(
                origin, destination, weight_kg, DETOUR_CALL_TIMEOUT_S, via=via
            )[0]
        except ProviderError:
            return None

    routes = alternatives.fill_with_detours(
        valhalla.fetch_routes(origin, destination, weight_kg, MAIN_CALL_TIMEOUT_S),
        origin,
        destination,
        fetch_via,
        deadline,
    )
    routes.sort(key=lambda route: route.total_seconds)

    warnings = []
    if len(routes) < alternatives.WANTED_ROUTES:
        noun = "route" if len(routes) == 1 else "routes"
        warnings.append(f"Only {len(routes)} distinct {noun} found for this trip.")

    return {
        "depart_at": depart_at,
        "interval_mi": interval_mi,
        "load_lb": load_lb,
        "recommended_route_id": None,
        "recommendation_reason": None,
        "warnings": warnings,
        "routes": [
            _route_summary(f"r{number}", label, route, depart_at)
            for number, (label, route) in enumerate(zip(_labels(routes), routes, strict=True), 1)
        ],
        "heatmap": None,
    }


def _labels(routes: list[Route]) -> list[str]:
    """Each route is named after its longest road that no earlier route drives."""
    labels: list[str] = []
    taken: set[str] = set()
    for number, route in enumerate(routes, 1):
        road = next((road for road in route.roads if road not in taken), None)
        labels.append(f"via {road}" if road else f"Route {number}")
        taken.update(route.roads)
    return labels


def _route_summary(route_id: str, label: str, route: Route, depart_at: datetime) -> dict:
    distance_mi = round(route.total_miles, 1)
    return {
        "id": route_id,
        "label": label,
        "rank": None,
        "status": "ok",
        "distance_mi": distance_mi,
        "duration_s": round(route.total_seconds),
        "arrive_at": depart_at + timedelta(seconds=route.total_seconds),
        "geometry": [
            [round(lon, 5), round(lat, 5)]
            for lat, lon in simplify(route.points, GEOMETRY_TOLERANCE_MI)
        ],
        "miles_by_level": {
            "low": 0,
            "moderate": 0,
            "high": 0,
            "severe": 0,
            "no_travel": 0,
            "unknown": distance_mi,
        },
        "avg_risk": None,
        "worst_level": "unknown",
        "segments": [{"from_mi": 0, "to_mi": distance_mi, "level": "unknown"}],
        "checkpoints": [],
    }
