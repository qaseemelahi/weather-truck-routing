import math
from dataclasses import dataclass

from routing.domain.geo import MILES_PER_DEGREE, haversine_miles, sample_every
from routing.domain.route import Point, Route

CELL_SIZES_DEG = (0.05, 0.1, 0.25, 0.5, 1.0)
MAX_CELLS = 200
MIN_REACH_MI = 8
MAX_REACH_MI = 45
SAMPLE_STEP_MI = 8


@dataclass(frozen=True)
class Grid:
    """Square cells of `cell_deg` degrees, each given by its centre."""

    cell_deg: float
    centres: list[Point]


def grid_near(routes: list[Route]) -> Grid:
    """The land near the routes in the finest cells that keep the count at MAX_CELLS or less;
    the coarsest size is used as it comes. A short trip reaches less far to the side."""
    reach_mi = reach(routes)
    samples = [point for route in routes for point in sample_every(route, SAMPLE_STEP_MI)]
    for cell_deg in CELL_SIZES_DEG:
        centres = _centres_near(samples, cell_deg, reach_mi)
        if len(centres) <= MAX_CELLS:
            break
    return Grid(cell_deg, centres)


def reach(routes: list[Route]) -> float:
    longest_mi = max(route.total_miles for route in routes)
    return min(MAX_REACH_MI, max(MIN_REACH_MI, longest_mi / 2))


def _centres_near(samples: list[Point], cell_deg: float, reach_mi: float) -> list[Point]:
    """Cells with a route point inside them, or with their centre within reach of one."""
    cells: set[tuple[int, int]] = set()
    for lat, lon in samples:
        row, column = math.floor(lat / cell_deg), math.floor(lon / cell_deg)
        cells.add((row, column))
        rows = math.ceil(reach_mi / MILES_PER_DEGREE / cell_deg)
        columns = math.ceil(rows / math.cos(math.radians(lat)))
        for near_row in range(row - rows, row + rows + 1):
            for near_column in range(column - columns, column + columns + 1):
                centre = _centre(near_row, near_column, cell_deg)
                if haversine_miles(centre, (lat, lon)) <= reach_mi:
                    cells.add((near_row, near_column))
    return [_centre(row, column, cell_deg) for row, column in sorted(cells)]


def _centre(row: int, column: int, cell_deg: float) -> Point:
    # Rounded so the float noise of the multiplication does not travel to the weather request.
    return (round((row + 0.5) * cell_deg, 3), round((column + 0.5) * cell_deg, 3))
