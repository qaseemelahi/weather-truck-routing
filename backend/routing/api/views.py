from urllib.parse import quote

from django.core.cache import cache
from rest_framework.decorators import api_view, throttle_scope
from rest_framework.request import Request
from rest_framework.response import Response

from routing.api.serializers import PlanRequestSerializer
from routing.providers import photon
from routing.services.plan import build_plan

PLACES_CACHE_SECONDS = 24 * 60 * 60
MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 80


@api_view(["GET"])
def health(request: Request) -> Response:
    # Plans and place searches need the cache, so a folder that cannot be written fails here.
    cache.set("health", True, 60)
    return Response({"ok": True})


@api_view(["GET"])
@throttle_scope("places")
def places(request: Request) -> Response:
    query = request.query_params.get("q", "").strip().lower()[:MAX_QUERY_LENGTH]
    if len(query) < MIN_QUERY_LENGTH:
        return Response([])
    return Response(
        cache.get_or_set(
            f"places:{quote(query)}", lambda: photon.search(query), PLACES_CACHE_SECONDS
        )
    )


@api_view(["POST"])
@throttle_scope("plan")
def plan(request: Request) -> Response:
    serializer = PlanRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    trip = serializer.validated_data
    return Response(
        build_plan(
            origin=(trip["origin"]["lat"], trip["origin"]["lon"]),
            destination=(trip["destination"]["lat"], trip["destination"]["lon"]),
            depart_at=trip["depart_at"],
            load_lb=trip["load_lb"],
            interval_mi=trip["interval_mi"],
        )
    )
