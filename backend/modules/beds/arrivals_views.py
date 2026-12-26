from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import SiteName, actor_of
from modules.beds import arrivals, registration, services
from modules.beds.registration_views import shown
from modules.beds.selectors import BED_ROLES
from modules.beds.serializers import (
    ArrivalsQuerySerializer,
    ArrivalsSerializer,
    FoodAnswersSerializer,
    SaveFoodSerializer,
    StepSerializer,
    StepsSerializer,
    SuggestionsSerializer,
    read,
)
from modules.beds.views import BedView


def my_site(request: Request, slug: str) -> SiteName:
    site = actor_of(request).site(slug, *BED_ROLES)
    if site is None:
        raise Http404
    return site


class ArrivalsView(BedView):
    @extend_schema(
        operation_id="arrivals",
        summary="Who comes and who leaves today, with the steps that are done",
        parameters=[ArrivalsQuerySerializer],
        responses={200: ArrivalsSerializer},
        tags=["arrivals"],
    )
    def get(self, request: Request, slug: str) -> Response:
        site = my_site(request, slug)
        query = read(ArrivalsQuerySerializer, request.query_params)
        services.note_view(actor_of(request), site, "arrivals")
        return Response(ArrivalsSerializer(arrivals.shown(site, query.get("stay"))).data)


class StepsView(BedView):
    @extend_schema(
        operation_id="saveStep",
        summary="Tick or clear one step of a guest or household. Repeating it does no harm",
        request=StepSerializer,
        responses={200: StepsSerializer},
        tags=["arrivals"],
    )
    def patch(self, request: Request, who_id: UUID) -> Response:
        body = read(StepSerializer, request.data)
        site = my_site(request, body.pop("site"))
        steps = arrivals.save_step(actor_of(request), site, who_id, **body)
        return Response({"steps": steps})


class FoodNeedsView(BedView):
    @extend_schema(
        operation_id="saveFoodNeeds",
        summary="What a guest needs to eat, and if the kitchen may count it. Safe to repeat",
        request=SaveFoodSerializer,
        responses={200: FoodAnswersSerializer},
        tags=["arrivals"],
    )
    def put(self, request: Request, who_id: UUID) -> Response:
        body = read(SaveFoodSerializer, request.data)
        site = my_site(request, body.pop("site"))
        return Response(arrivals.save_food(actor_of(request), site, who_id, **body))


class OtherBedsView(BedView):
    @extend_schema(
        operation_id="suggestOtherBeds",
        summary="Other beds at this shelter for someone on the list, with reasons",
        responses={200: SuggestionsSerializer},
        tags=["arrivals"],
    )
    def get(self, request: Request, slug: str, who_id: UUID) -> Response:
        site = my_site(request, slug)
        found = [shown(item, site, site) for item in registration.suggest_for(site, who_id)]
        return Response(SuggestionsSerializer({"suggestions": found}).data)
