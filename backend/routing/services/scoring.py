from dataclasses import dataclass
from datetime import datetime

from routing.domain.ranking import Summary, summarize
from routing.domain.risk import Level, classify
from routing.domain.route import Point, Route
from routing.domain.sampling import Checkpoint
from routing.domain.weather import Conditions, Forecast, conditions_at

FORECAST_GRID_DECIMALS = 1


@dataclass(frozen=True)
class ScoredCheckpoint:
    """`level` is None when the weather there is not known."""

    checkpoint: Checkpoint
    conditions: Conditions
    level: Level | None
    cause: str


@dataclass(frozen=True)
class ScoredRoute:
    id: str
    label: str
    route: Route
    checkpoints: list[ScoredCheckpoint]
    summary: Summary


def places(sampled: list[list[Checkpoint]]) -> list[Point]:
    """Checkpoints are moved to a 0.1 degree grid (about 7 miles), so routes that share a
    road ask for its forecast once."""
    return list(dict.fromkeys(_place(stop.point) for stops in sampled for stop in stops))


def score_routes(
    routes: list[Route],
    labels: list[str],
    sampled: list[list[Checkpoint]],
    forecast_at: dict[Point, Forecast],
    depart_at: datetime,
    load_lb: int,
) -> list[ScoredRoute]:
    departs = depart_at.timestamp()
    return [
        _score(f"r{number}", label, route, stops, forecast_at, departs, load_lb)
        for number, (label, route, stops) in enumerate(zip(labels, routes, sampled, strict=True), 1)
    ]


def _place(point: Point) -> Point:
    return (round(point[0], FORECAST_GRID_DECIMALS), round(point[1], FORECAST_GRID_DECIMALS))


def _score(
    route_id: str,
    label: str,
    route: Route,
    stops: list[Checkpoint],
    forecast_at: dict[Point, Forecast],
    departs: float,
    load_lb: int,
) -> ScoredRoute:
    scored = [
        _score_checkpoint(stop, forecast_at[_place(stop.point)], departs, load_lb) for stop in stops
    ]
    summary = summarize(
        [stop.level for stop in scored],
        [stop.checkpoint.owned_miles for stop in scored],
        route.total_seconds,
    )
    return ScoredRoute(route_id, label, route, scored, summary)


def _score_checkpoint(
    stop: Checkpoint, forecast: Forecast, departs: float, load_lb: int
) -> ScoredCheckpoint:
    found = conditions_at(forecast, departs + stop.seconds)
    level, cause = classify(found.wind_mph, found.rain_in_hr, found.snow_in_hr, load_lb)
    return ScoredCheckpoint(stop, found, level, cause)
