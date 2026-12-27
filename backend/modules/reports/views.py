from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView, actor_of
from modules.reports import selectors

Plain = serializers.Serializer[Any]


class ReportQuerySerializer(Plain):
    nights = serializers.ChoiceField(choices=selectors.PERIODS, default=7)


class ReportColumnSerializer(Plain):
    """One night, or the average night of one week. Empty numbers are hidden, not zero."""

    first = serializers.DateField()
    last = serializers.DateField()
    beds = serializers.IntegerField(allow_null=True)
    dinners = serializers.IntegerField(allow_null=True)


class ReportWaitSerializer(Plain):
    few_guests = serializers.BooleanField()
    guests = serializers.IntegerField(allow_null=True)
    minutes = serializers.IntegerField(allow_null=True)


class ReportHomesSerializer(Plain):
    few_guests = serializers.BooleanField()
    moved_in = serializers.IntegerField(allow_null=True)
    still_home = serializers.IntegerField(allow_null=True)
    days = serializers.IntegerField(allow_null=True)


class ReportShelterSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    protected = serializers.BooleanField()
    beds = serializers.IntegerField()
    first = serializers.DateField()
    last = serializers.DateField()
    no_numbers = serializers.BooleanField()
    percent = serializers.IntegerField(allow_null=True)
    dinners = serializers.IntegerField(allow_null=True)
    columns = ReportColumnSerializer(many=True)
    wait = ReportWaitSerializer()
    homes = ReportHomesSerializer()


class ReportSerializer(Plain):
    now = serializers.DateTimeField()
    nights = serializers.IntegerField()
    shelters = ReportShelterSerializer(many=True)


class ForecastNightSerializer(Plain):
    night = serializers.DateField()
    low = serializers.IntegerField()
    likely = serializers.IntegerField()
    high = serializers.IntegerField()


class ForecastShelterSerializer(Plain):
    slug = serializers.CharField()
    name = serializers.CharField()
    beds = serializers.IntegerField()
    few_guests = serializers.BooleanField()
    # Empty when the past is too short, or a night had few guests.
    nights = ForecastNightSerializer(many=True)
    # Otherwise it is the same night last week, because that was closer here.
    uses_model = serializers.BooleanField()
    model_error = serializers.FloatField(allow_null=True)
    same_night_error = serializers.FloatField(allow_null=True)


class NextNightsSerializer(Plain):
    now = serializers.DateTimeField()
    # On how many past nights both ways were tried, and how many nights that needs.
    tries = serializers.IntegerField()
    enough = serializers.IntegerField()
    shelters = ForecastShelterSerializer(many=True)


class ReportsView(StaffView):
    policy = HasRole(*selectors.READERS)

    @extend_schema(
        operation_id="reports",
        summary="Beds, dinners, waiting time and homes by shelter. Small numbers are hidden",
        parameters=[ReportQuerySerializer],
        responses={200: ReportSerializer},
        tags=["reports"],
    )
    def get(self, request: Request) -> Response:
        query = ReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        found = selectors.report(actor_of(request), int(query.validated_data["nights"]))
        return Response(ReportSerializer(found).data)


class NextNightsView(StaffView):
    policy = HasRole(Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="nextNights",
        summary="How many people may need a bed on the next 7 nights, as a range",
        responses={200: NextNightsSerializer},
        tags=["reports"],
    )
    def get(self, request: Request) -> Response:
        return Response(NextNightsSerializer(selectors.next_nights(actor_of(request))).data)
