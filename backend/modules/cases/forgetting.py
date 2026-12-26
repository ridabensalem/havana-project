"""Copying and deleting the cases of a guest. Only for the system."""

from collections.abc import Collection, Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q

from modules.access.api import SiteName
from modules.cases.models import Case, EmergencyAccess, NoteVersion


def plans_of(guest_ids: Collection[UUID], sites: Iterable[SiteName]) -> list[dict[str, Any]]:
    """The plan only. Notes, referrals and papers stay with the case team."""
    names = {UUID(site.id): site.name for site in sites}
    cases = Case.objects.filter(guest_id__in=guest_ids, site_id__in=names).order_by("started_at")
    return [
        {
            "site": names[case.site_id],
            "started_at": case.started_at,
            "stage": case.stage,
            "goals": [
                {
                    "area": goal.area,
                    "text": goal.text,
                    "steps": list(
                        goal.tasks.order_by("place", "pk").values("text", "due", "done_on")
                    ),
                }
                for goal in case.goal_set.order_by("area").prefetch_related("tasks")
            ],
        }
        for case in cases
    ]


def closed_before(organisation_id: UUID | str, moment: datetime) -> dict[UUID, UUID]:
    """Case and guest."""
    cases = Case.objects.filter(organisation_id=organisation_id, closed_at__lt=moment)
    return dict(cases.values_list("pk", "guest_id"))


def cases_of(guest_ids: Collection[UUID]) -> set[UUID]:
    return set(Case.objects.filter(guest_id__in=guest_ids).values_list("pk", flat=True))


def helped_since(organisation_id: UUID | str, moment: datetime) -> set[UUID]:
    """Guests whom a case worker still helps: a new case, or a note since this moment."""
    noted = NoteVersion.objects.filter(saved_at__gte=moment).values("case_id")
    cases = Case.objects.filter(organisation_id=organisation_id)
    recent = cases.filter(Q(started_at__gte=moment) | Q(pk__in=noted))
    return set(recent.values_list("guest_id", flat=True))


def forget(case_ids: Collection[UUID]) -> None:
    """The case with its plan, notes, referrals and papers, and who opened it with a reason."""
    EmergencyAccess.objects.filter(case_id__in=case_ids).delete()
    Case.objects.filter(pk__in=case_ids).delete()
