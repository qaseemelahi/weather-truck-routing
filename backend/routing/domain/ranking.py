import math
from dataclasses import dataclass

from routing.domain.risk import Level


@dataclass(frozen=True)
class Summary:
    """`unknown_miles` are the miles of the route that have no forecast."""

    miles_by_level: dict[Level, float]
    unknown_miles: float
    duration_s: float

    @property
    def avg_risk(self) -> float | None:
        known_miles = sum(self.miles_by_level.values())
        if known_miles == 0:
            return None
        return sum(level * miles for level, miles in self.miles_by_level.items()) / known_miles

    @property
    def worst_level(self) -> Level | None:
        return max((level for level, miles in self.miles_by_level.items() if miles), default=None)

    @property
    def has_no_travel(self) -> bool:
        return self.miles_by_level[Level.NO_TRAVEL] > 0

    @property
    def has_unknown(self) -> bool:
        return self.unknown_miles > 0


def summarize(levels: list[Level | None], owned_miles: list[float], duration_s: float) -> Summary:
    miles_by_level = dict.fromkeys(Level, 0.0)
    unknown_miles = 0.0
    for level, miles in zip(levels, owned_miles, strict=True):
        if level is None:
            unknown_miles += miles
        else:
            miles_by_level[level] += miles
    return Summary(miles_by_level, unknown_miles, duration_s)


def rounded_miles(summary: Summary, level: Level) -> float:
    return round(summary.miles_by_level[level], 1)


def rounded_avg_risk(summary: Summary) -> float:
    avg_risk = summary.avg_risk
    return math.inf if avg_risk is None else round(avg_risk, 2)


# The brief's risk keys in order, each with the words used when it decides the recommendation.
# Values are rounded to what the page shows, so two routes that read the same rank the same.
RISK_KEYS = (
    ("Fewest Severe miles", lambda summary: rounded_miles(summary, Level.SEVERE)),
    ("Fewest High miles", lambda summary: rounded_miles(summary, Level.HIGH)),
    ("Lowest average risk", rounded_avg_risk),
)


def sort_key(summary: Summary) -> tuple:
    """Best route first: routes with No Travel miles last, then routes with a forecast gap,
    then the brief's keys and the drive time."""
    return (
        summary.has_no_travel,
        rounded_miles(summary, Level.NO_TRAVEL),
        summary.has_unknown,
        *(value(summary) for _, value in RISK_KEYS),
        summary.duration_s,
    )


def no_recommendation(ranked: list[Summary]) -> tuple[str, str] | None:
    """Why the best route cannot be recommended, as a code and a sentence, or None when it can."""
    if ranked[0].has_no_travel:
        return "no_travel", "No route avoids No Travel conditions, so none is recommended."
    if ranked[0].has_unknown:
        return (
            "forecast_gap",
            "The forecast does not cover every mile of the best route, so none is recommended.",
        )
    return None


def reason(ranked: list[Summary]) -> str:
    """Why the first route beats the second: the first key on which they differ."""
    if len(ranked) == 1:
        return "The only route found for this trip."
    best, runner_up = ranked[0], ranked[1]
    if runner_up.has_no_travel:
        return "The only route without No Travel conditions."
    if runner_up.has_unknown:
        return "The only route with a forecast for every mile."
    for name, value in RISK_KEYS:
        mine, theirs = value(best), value(runner_up)
        if mine != theirs:
            return f"{name}: {mine:g} against {theirs:g} on the next best route."
    if best.duration_s < runner_up.duration_s:
        return "Same risk as the next best route, with the shorter drive."
    return "Same risk and drive time as the next best route."
