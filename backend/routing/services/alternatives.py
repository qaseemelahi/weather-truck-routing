import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait

from routing.domain.geo import haversine_miles, offset_point, sample_every
from routing.domain.route import Point, Route

WANTED_ROUTES = 3
MAX_SHARED = 0.85
SHARED_WITHIN_MI = 1.0
MAX_SLOWDOWN = 1.6
COMPARED_POINTS = 40
BACKTRACK_STEP_MI = 0.5
BACKTRACK_CELL_DEG = 0.01
BACKTRACK_MIN_GAP_MI = 5.0
# Short trips only leave the main road with a wide push; long ones need a narrow one.
SIDEWAYS_SHARES = (0.08, 0.15, 0.30)
VIA_FRACTIONS = (1 / 3, 2 / 3)


def fill_with_detours(
    routes: list[Route],
    origin: Point,
    destination: Point,
    fetch_via: Callable[[Point], Route | None],
    deadline: float,
) -> list[Route]:
    """`deadline` is a `time.monotonic()` value; routes kept by then are returned as they are."""
    kept = _add_distinct([], routes)
    pool = ThreadPoolExecutor(len(VIA_FRACTIONS) * 2)
    try:
        for share in SIDEWAYS_SHARES:
            remaining_s = deadline - time.monotonic()
            if len(kept) == WANTED_ROUTES or remaining_s <= 0:
                break
            calls = [pool.submit(fetch_via, via) for via in via_points(origin, destination, share)]
            answered, _ = wait(calls, timeout=remaining_s)
            detours = [call.result() for call in calls if call in answered]
            kept = _add_distinct(
                kept, [detour for detour in detours if detour and not doubles_back(detour)]
            )
    finally:
        # Leaving a `with` block would wait for calls that are still running past the deadline.
        pool.shutdown(wait=False, cancel_futures=True)
    return kept


def via_points(origin: Point, destination: Point, share: float) -> list[Point]:
    sideways_mi = haversine_miles(origin, destination) * share
    return [
        offset_point(origin, destination, fraction, side * sideways_mi)
        for fraction in VIA_FRACTIONS
        for side in (1, -1)
    ]


def _add_distinct(kept: list[Route], candidates: list[Route]) -> list[Route]:
    kept = list(kept)
    by_time = sorted(candidates, key=lambda route: route.total_seconds)
    fastest_s = min(route.total_seconds for route in [*kept, *by_time])
    for candidate in by_time:
        if len(kept) == WANTED_ROUTES:
            break
        too_slow = candidate.total_seconds > fastest_s * MAX_SLOWDOWN
        if not too_slow and all(shared_share(candidate, route) <= MAX_SHARED for route in kept):
            kept.append(candidate)
    return kept


def doubles_back(route: Route) -> bool:
    """A via point off the natural path makes the router drive out to it and straight back."""
    first_visit_mi: dict[tuple[int, int], float] = {}
    points = sample_every(route, BACKTRACK_STEP_MI)
    for i, (lat, lon) in enumerate(points):
        mile = route.total_miles * i / (len(points) - 1)
        cell = (round(lat / BACKTRACK_CELL_DEG), round(lon / BACKTRACK_CELL_DEG))
        if mile - first_visit_mi.setdefault(cell, mile) > BACKTRACK_MIN_GAP_MI:
            return True
    return False


def shared_share(candidate: Route, other: Route) -> float:
    other_points = sample_every(other, SHARED_WITHIN_MI)
    sampled = sample_every(candidate, candidate.total_miles / COMPARED_POINTS)
    shared = sum(
        any(haversine_miles(point, near) <= SHARED_WITHIN_MI for near in other_points)
        for point in sampled
    )
    return shared / len(sampled)
