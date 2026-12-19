from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import serializers

from routing.domain.geo import haversine_miles

MAX_LOAD_LB = 80_000
INTERVALS_MI = (10, 25, 50)
DEPARTURE_WINDOW_DAYS = 14
SAME_PLACE_MI = 1.0
CLOCK_SKEW_GRACE = timedelta(hours=1)


class PlaceSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=120)
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    depart_at = serializers.DateTimeField()
    load_lb = serializers.IntegerField(min_value=0, max_value=MAX_LOAD_LB)
    interval_mi = serializers.ChoiceField(choices=INTERVALS_MI)

    def validate_depart_at(self, depart_at: datetime) -> datetime:
        now = timezone.now()
        if depart_at < now - CLOCK_SKEW_GRACE:
            raise serializers.ValidationError("Departure is in the past.", code="too_early")
        if depart_at > now + timedelta(days=DEPARTURE_WINDOW_DAYS):
            raise serializers.ValidationError(
                f"Departure must be within the next {DEPARTURE_WINDOW_DAYS} days, "
                "where a forecast exists.",
                code="too_late",
            )
        return depart_at

    def validate(self, data: dict) -> dict:
        origin = (data["origin"]["lat"], data["origin"]["lon"])
        destination = (data["destination"]["lat"], data["destination"]["lon"])
        if haversine_miles(origin, destination) < SAME_PLACE_MI:
            raise serializers.ValidationError(
                {"destination": "Destination is the same place as the origin."}, code="same_place"
            )
        return data
