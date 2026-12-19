from routing.domain.geo import cumulative_miles
from routing.domain.route import Route

POINTS = 101


def eastbound(lat: float, seconds: float = 3600) -> Route:
    points = [(lat, -90 + i * 0.01) for i in range(POINTS)]
    return Route(
        roads=[f"lat {lat}"],
        points=points,
        miles=cumulative_miles(points),
        seconds=[seconds * i / (POINTS - 1) for i in range(POINTS)],
    )
