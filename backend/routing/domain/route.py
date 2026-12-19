from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class Route:
    """`miles` and `seconds` are cumulative, one value per point. `roads` is longest first."""

    roads: list[str]
    points: list[Point]
    miles: list[float]
    seconds: list[float]

    @property
    def total_miles(self) -> float:
        return self.miles[-1]

    @property
    def total_seconds(self) -> float:
        return self.seconds[-1]
