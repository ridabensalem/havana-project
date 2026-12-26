"""What visitors, volunteers and managers see of shifts."""

from datetime import timedelta
from typing import Any

from django.db.models import Count, F, Q, QuerySet
from django.http import Http404

from modules.access.api import SiteName
from modules.core import clock
from modules.volunteers.models import HeldSkill, Link, Shift, Signup, Volunteer

NEWS_FOR = timedelta(minutes=10)


def public_shifts(*, with_places: bool = False) -> QuerySet[Shift]:
    """Never one of a protected shelter, also if its protection came later."""
    taken = Count("signups", filter=Q(signups__ended_at=None))
    found = (
        Shift.objects.filter(site__protected=False, cancelled_at=None, starts_at__gt=clock.now())
        .select_related("site")
        .annotate(places_left=F("places") - taken)
        .order_by("starts_at", "code")
    )
    return found.filter(places_left__gt=0) if with_places else found


def public_shift(code: str) -> Shift:
    found = public_shifts().filter(code=code).first()
    if found is None:
        raise Http404
    return found


def my_shifts(volunteer: Volunteer, link: Link) -> dict[str, Any]:
    now = clock.now()
    seen = set(volunteer.skills.exclude(seen_at=None).values_list("skill", flat=True))
    rows = (
        Signup.objects.filter(volunteer=volunteer, shift__ends_at__gt=now)
        # A cancelled shift stays, so that nobody comes for nothing.
        .filter(Q(ended_at=None) | Q(ended_at=F("shift__cancelled_at")))
        .filter(shift__site__protected=False)
        .select_related("shift__site")
        .order_by("shift__starts_at")
    )
    shifts = [
        {
            "code": row.shift.code,
            "name": row.shift.name,
            "starts_at": row.shift.starts_at,
            "ends_at": row.shift.ends_at,
            "site": row.shift.site.name,
            "timezone": row.shift.site.timezone,
            "on_arrival": row.shift.on_arrival,
            "bring": row.shift.skill if row.shift.skill and row.shift.skill not in seen else None,
            "cancelled": row.shift.cancelled_at is not None,
        }
        for row in rows
    ]
    news = None
    if link.shift and link.used_at and now - link.used_at < NEWS_FOR:
        mine = {row["code"] for row in shifts if not row["cancelled"]}
        if link.outcome != "taken" or link.shift.code in mine:
            news = {"shift": link.shift.name, "outcome": link.outcome}
    return {"first_name": volunteer.name.split()[0], "news": news, "shifts": shifts}


def site_shifts(site: SiteName) -> dict[str, Any]:
    """For the manager: what is coming, and who comes."""
    now = clock.now()
    shifts = Shift.objects.filter(site_id=site.id, cancelled_at=None, ends_at__gt=now)
    signups = (
        Signup.objects.filter(shift__in=shifts, ended_at=None)
        .select_related("volunteer")
        .order_by("volunteer__name", "pk")
    )
    seen = set(
        HeldSkill.objects.filter(volunteer__signups__in=signups)
        .exclude(seen_at=None)
        .values_list("volunteer_id", "skill")
    )
    people: dict[Any, list[dict[str, Any]]] = {}
    skills = dict(shifts.values_list("pk", "skill"))
    for row in signups:
        skill = skills[row.shift_id]
        people.setdefault(row.shift_id, []).append(
            {
                "id": row.pk,
                "name": row.volunteer.name,
                "email": row.volunteer.email,
                "skill_seen": (row.volunteer_id, skill) in seen if skill else None,
            }
        )
    return {
        "site": {
            "slug": site.slug,
            "name": site.name,
            "timezone": site.timezone,
            "protected": site.protected,
        },
        "now": now,
        "shifts": [
            {
                "id": shift.pk,
                "name": shift.name,
                "starts_at": shift.starts_at,
                "ends_at": shift.ends_at,
                "places": shift.places,
                "skill": shift.skill,
                "people": people.get(shift.pk, []),
            }
            for shift in shifts.order_by("starts_at", "code")
        ],
    }
