import math
import time
from datetime import datetime, timedelta
from itertools import groupby

from django.core.cache import cache

from routing.domain.corridor import grid_near
from routing.domain.geo import simplify
from routing.domain.ranking import no_recommendation, reason, rounded_miles, sort_key
from routing.domain.risk import Level
from routing.domain.route import Point, Route
from routing.domain.sampling import checkpoints
from routing.providers import valhalla
from routing.providers.errors import NoRouteError, ProviderError
from routing.services import alternatives, scoring
from routing.services.forecasts import forecasts_for
from routing.services.heatmap import HOURS, heatmap_body
from routing.services.scoring import ScoredCheckpoint, ScoredRoute

EMPTY_TRUCK_LB = 33_000
MAX_GROSS_LB = 80_000
KG_PER_LB = 0.45359237
PLAN_DEADLINE_S = 20
ROUTING_BUDGET_S = 14
MAIN_CALL_TIMEOUT_S = 10
DETOUR_CALL_TIMEOUT_S = 6
# Room for two tries of the weather call.
MIN_WEATHER_TIMEOUT_S = 12
CACHE_SECONDS = 10 * 60
GEOMETRY_TOLERANCE_MI = 0.0125


def build_plan(
    origin: Point, destination: Point, depart_at: datetime, load_lb: int, interval_mi: int
) -> dict:
    """Routes, forecasts and plans are cached apart, so a retry after a weather failure or a
    change of load, spacing or departure asks for as little as possible again."""
    started = time.monotonic()
    deadline = started + PLAN_DEADLINE_S
    trip = f"{origin[0]},{origin[1]};{destination[0]},{destination[1]}"
    routes_key = f"routes:{trip};{load_lb}"
    plan_key = f"plan:{routes_key};{depart_at.timestamp()};{interval_mi}"
    plan = cache.get(plan_key)
    if plan is not None:
        return plan

    routes = cache.get(routes_key)
    in_time = True
    if routes is None:
        routing_deadline = started + ROUTING_BUDGET_S
        routes, detours_answered = _distinct_routes(origin, destination, load_lb, routing_deadline)
        # A set cut short by the deadline or a failed call is not kept: the next request may
        # find all three.
        in_time = len(routes) == alternatives.WANTED_ROUTES or (
            detours_answered and time.monotonic() < routing_deadline
        )
        if in_time:
            cache.set(routes_key, routes, CACHE_SECONDS)

    sampled = [checkpoints(route, interval_mi) for route in routes]
    places = scoring.places(sampled)
    grid = grid_near(routes)
    last_arrival = depart_at + timedelta(seconds=max(route.total_seconds for route in routes))
    forecast_at, complete = forecasts_for(
        places + grid.centres,
        depart_at,
        max(last_arrival, depart_at + timedelta(hours=HOURS)),
        max(MIN_WEATHER_TIMEOUT_S, deadline - time.monotonic()),
    )
    scored = scoring.score_routes(routes, _labels(routes), sampled, forecast_at, depart_at, load_lb)
    heatmap = heatmap_body(
        grid, [forecast_at[centre] for centre in grid.centres], depart_at, load_lb
    )
    plan = _plan_body(scored, heatmap, complete, depart_at, load_lb, interval_mi)
    if in_time and complete:
        cache.set(plan_key, plan, CACHE_SECONDS)
    return plan


def _distinct_routes(
    origin: Point, destination: Point, load_lb: int, deadline: float
) -> tuple[list[Route], bool]:
    # The router is given the gross weight, capped at the US legal maximum.
    weight_kg = min(load_lb + EMPTY_TRUCK_LB, MAX_GROSS_LB) * KG_PER_LB

    failed_detours = []

    def fetch_via(via: Point) -> Route | None:
        try:
            return valhalla.fetch_routes(
                origin, destination, weight_kg, DETOUR_CALL_TIMEOUT_S, via=via
            )[0]
        except NoRouteError:
            return None
        except ProviderError as error:
            failed_detours.append(error)
            return None

    routes = alternatives.fill_with_detours(
        valhalla.fetch_routes(origin, destination, weight_kg, MAIN_CALL_TIMEOUT_S),
        origin,
        destination,
        fetch_via,
        deadline,
    )
    return sorted(routes, key=lambda route: route.total_seconds), not failed_detours


def _plan_body(
    scored: list[ScoredRoute],
    heatmap: dict,
    forecasts_complete: bool,
    depart_at: datetime,
    load_lb: int,
    interval_mi: int,
) -> dict:
    warnings = []
    if not forecasts_complete:
        warnings.append(
            {
                "code": "weather_limit",
                "message": "The weather service has reached its daily limit, so forecasts are "
                "missing until it starts counting again. No route is recommended until then.",
            }
        )
    if len(scored) < alternatives.WANTED_ROUTES:
        noun = "route" if len(scored) == 1 else "routes"
        warnings.append(
            {
                "code": "few_routes",
                "message": f"Only {len(scored)} distinct {noun} found for this trip.",
            }
        )

    best_first = sorted(scored, key=lambda route: sort_key(route.summary))
    summaries = [route.summary for route in best_first]
    not_recommended = no_recommendation(summaries)
    # Under the daily limit the missing forecast is already explained by its own warning.
    if not_recommended and (forecasts_complete or not_recommended[0] == "no_travel"):
        code, message = not_recommended
        warnings.append({"code": code, "message": message})
    recommend = forecasts_complete and not not_recommended

    return {
        "depart_at": depart_at,
        "interval_mi": interval_mi,
        "load_lb": load_lb,
        "recommended_route_id": best_first[0].id if recommend else None,
        "recommendation_reason": reason(summaries) if recommend else None,
        "warnings": warnings,
        "routes": [_route_body(rank, route, depart_at) for rank, route in enumerate(best_first, 1)],
        "heatmap": heatmap,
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


def _route_body(rank: int, scored: ScoredRoute, depart_at: datetime) -> dict:
    route, summary = scored.route, scored.summary
    miles_by_level = {_level_name(level): rounded_miles(summary, level) for level in Level}
    miles_by_level["unknown"] = round(summary.unknown_miles, 1)
    return {
        "id": scored.id,
        "label": scored.label,
        "rank": rank,
        "status": "no_travel" if summary.has_no_travel else "ok",
        "distance_mi": round(route.total_miles, 1),
        "duration_s": round(route.total_seconds),
        "arrive_at": depart_at + timedelta(seconds=route.total_seconds),
        "geometry": [
            [round(lon, 5), round(lat, 5)]
            for lat, lon in simplify(route.points, GEOMETRY_TOLERANCE_MI)
        ],
        "miles_by_level": miles_by_level,
        "avg_risk": None if summary.avg_risk is None else round(summary.avg_risk, 2),
        "worst_level": _level_name(summary.worst_level),
        "segments": _segments(scored.checkpoints),
        "checkpoints": [
            _checkpoint_body(index, stop, depart_at)
            for index, stop in enumerate(scored.checkpoints)
        ],
    }


def _checkpoint_body(index: int, scored: ScoredCheckpoint, depart_at: datetime) -> dict:
    stop, found = scored.checkpoint, scored.conditions
    return {
        "index": index,
        "mile": round(stop.mile, 1),
        "lat": round(stop.point[0], 5),
        "lon": round(stop.point[1], 5),
        "eta": depart_at + timedelta(seconds=stop.seconds),
        "wind_mph": _cut_to_tenth(found.wind_mph),
        "gust_mph": found.gust_mph,
        "rain_in_hr": found.rain_in_hr,
        "snow_in_hr": found.snow_in_hr,
        "level": _level_name(scored.level),
        "cause": scored.cause,
        "owned_miles": round(stop.owned_miles, 2),
    }


def _cut_to_tenth(wind_mph: float | None) -> float | None:
    """The exact wind is scored. Cutting, not rounding, keeps 24.96 mph from reading 25.0
    next to a level that starts at 25."""
    return None if wind_mph is None else math.floor(wind_mph * 10) / 10


def _level_name(level: Level | None) -> str:
    return "unknown" if level is None else level.name.lower()


def _segments(checkpoints: list[ScoredCheckpoint]) -> list[dict]:
    """Stretches of the route at one level, made of the miles each checkpoint owns."""
    segments = []
    from_mi = 0.0
    for level, stretch in groupby(checkpoints, key=lambda stop: stop.level):
        to_mi = from_mi + sum(stop.checkpoint.owned_miles for stop in stretch)
        segments.append(
            {"from_mi": round(from_mi, 1), "to_mi": round(to_mi, 1), "level": _level_name(level)}
        )
        from_mi = to_mi
    return segments
