from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView
from modules.outreach import selectors
from modules.outreach.serializers import CurrentPlanSerializer


class CurrentPlanView(StaffView):
    policy = HasRole(Role.INTAKE_WORKER, Role.SHELTER_MANAGER, Role.OUTREACH_WORKER)

    @extend_schema(
        operation_id="currentColdPlan",
        summary="The cold night plan that is open now, if there is one",
        responses={200: CurrentPlanSerializer},
        tags=["cold nights"],
    )
    def get(self, request: Request) -> Response:
        return Response(CurrentPlanSerializer({"plan": selectors.current_plan()}).data)
