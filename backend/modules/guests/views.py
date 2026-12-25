from uuid import UUID

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView, actor_of, record
from modules.core import live
from modules.guests import services

ROLES = (Role.INTAKE_WORKER, Role.SHELTER_MANAGER)


class MergeView(StaffView):
    policy = HasRole(*ROLES)

    @extend_schema(
        operation_id="undoMerge",
        summary="Separate two linked records again",
        responses={204: None},
        tags=["guests"],
    )
    def delete(self, request: Request, merge_id: UUID) -> Response:
        actor = actor_of(request)
        merge = services.undo_merge(merge_id, site_ids=actor.site_ids(*ROLES))
        if merge is None:
            raise Http404
        record(
            "merge_undone",
            organisation_id=merge.kept.organisation_id,
            site_id=merge.site_id,
            staff_id=actor.staff_id,
            guest_id=merge.kept_id,
        )
        live.announce("beds_changed", merge.site_id)
        return Response(status=204)
