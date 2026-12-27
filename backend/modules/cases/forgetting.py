"""Copying and deleting the cases of a guest. Only for the system."""

from collections.abc import Collection, Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q

from modules.access.api import SiteName
from modules.cases.models import Case, EmergencyAccess, Home, NoteVersion, RentHelp, Tenancy
from modules.core import clock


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
            "homes": [
                {
                    "address": row.home.address,
                    "starts_on": row.starts_on,
                    "ended_on": row.ended_on,
                    "rent_cents": row.rent_cents,
                    "help": list(row.renthelp_set.order_by("from_on").values("cents", "until")),
                }
                for row in case.tenancy_set.order_by("starts_on").select_related("home")
            ],
        }
        for case in cases
    ]


def closed_before(organisation_id: UUID | str, moment: datetime) -> dict[UUID, UUID]:
    """Case and guest. While we still pay rent help, the case stays."""
    cases = Case.objects.filter(organisation_id=organisation_id, closed_at__lt=moment)
    helped = RentHelp.objects.filter(until__gte=clock.now().date())
    cases = cases.exclude(pk__in=helped.values("case_id"))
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
    # Someone lives there. Without the case nobody would know, and we would offer the home again.
    lived_in = Tenancy.objects.filter(case_id__in=case_ids, ended_on=None).values("home_id")
    Home.objects.filter(pk__in=lived_in, gone_at=None).update(gone_at=clock.now())
    Case.objects.filter(pk__in=case_ids).delete()
