"""The Warm Night Promise: what became of everyone who asked for a bed tonight.

Nobody can type these numbers. See docs/decisions/0016-cold-night-plan.md.
"""

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, time, timedelta
from uuid import UUID

from modules.beds import api as beds
from modules.core import clock, rls
from modules.outreach.models import BedAsk, ColdPlan, Contact, NightResult

# A van can be late. After this, the people in it wait again.
VAN_IS_LATE = timedelta(hours=1)
MORNING = time(9)


@dataclass(frozen=True)
class Gone:
    """Someone who asked, and got no bed and no ride."""

    name: str
    place: str
    # When the last shelter said no. Empty when the plan closed first.
    refused_at: datetime | None
    team: str


@dataclass(frozen=True)
class Numbers:
    asked: int = 0
    have_bed: int = 0
    on_the_way: int = 0
    turned_away: int = 0
    waiting: int = 0
    gone: list[Gone] = field(default_factory=list)


def morning_after(start: datetime) -> datetime:
    return datetime.combine(start + timedelta(days=1), MORNING, start.tzinfo)


def who_asked(organisation_id: str, start: datetime) -> list[Contact]:
    """In the order in which they asked. Row-level security looks at who is reading."""
    rows = Contact.objects.filter(
        organisation_id=organisation_id,
        wants_bed=True,
        asked_at__gte=start,
        asked_at__lt=start + timedelta(days=1),
    )
    return list(rows.select_related("team", "ride_with", "trip").order_by("asked_at", "pk"))


def is_on_the_way(contact: Contact, now: datetime) -> bool:
    return bool(contact.ride_with_id and contact.ride_at and contact.ride_at + VAN_IS_LATE > now)


def _last_no(contacts: Sequence[Contact]) -> dict[UUID, datetime]:
    """When the last shelter refused, for those whom every shelter refused."""
    answers: dict[UUID, list[datetime | None]] = {}
    with rls.system():
        for contact_id, declined in BedAsk.objects.filter(contact__in=contacts).values_list(
            "contact_id", "declined_at"
        ):
            answers.setdefault(contact_id, []).append(declined)
    return {
        contact_id: max(at for at in all_answers if at)
        for contact_id, all_answers in answers.items()
        if all(all_answers)
    }


def count(
    contacts: Sequence[Contact],
    now: datetime,
    *,
    is_over: bool,
    waiters: Iterable[beds.Waiter] = (),
) -> Numbers:
    """`is_over` means that nobody looks for a bed any more. Then waiting is turned away.

    `waiters` are the people at the doors and on the lists. They count only in the morning.
    """
    people: dict[UUID, Contact] = {}
    for contact in contacts:  # Two teams can meet the same guest.
        people[contact.guest_id or contact.pk] = contact
    asked = {key: row.asked_at for key, row in people.items() if row.guest_id and row.asked_at}
    others = [item for item in waiters if item.who not in people]
    with rls.system():
        in_bed = beds.had_a_bed({**asked, **{item.who: item.since for item in others}}, now)
    refused = _last_no(contacts)

    have_bed = on_the_way = waiting = 0
    gone = []
    for key, contact in people.items():
        if key in in_bed:
            have_bed += 1
        elif is_on_the_way(contact, now):
            on_the_way += 1
        elif is_over or contact.pk in refused:
            team = contact.team.name if contact.team else ""
            gone.append(Gone(contact.name, contact.place, refused.get(contact.pk), team))
        else:
            waiting += 1
    more_in_bed = sum(item.people for item in others if item.who in in_bed)
    more_gone = sum(item.people for item in others if item.who not in in_bed)
    return Numbers(
        asked=len(people) + more_in_bed + more_gone,
        have_bed=have_bed + more_in_bed,
        on_the_way=on_the_way,
        turned_away=len(gone) + more_gone,
        waiting=waiting,
        gone=gone,
    )


def result_of(organisation_id: str, start: datetime) -> NightResult | None:
    return NightResult.objects.filter(organisation_id=organisation_id, night=start.date()).first()


def close_night(organisation_id: str, site_ids: Sequence[str], start: datetime) -> None:
    """Counts a cold night once, at nine in the morning, with everyone who still waited."""
    morning = morning_after(start)
    if clock.now() < morning or result_of(organisation_id, start):
        return
    with rls.system():
        was_cold = (
            ColdPlan.objects.filter(organisation_id=organisation_id, opened_at__lt=morning)
            .exclude(closed_at__lte=start)
            .exists()
        )
        if not was_cold:
            return
        found = count(
            who_asked(organisation_id, start),
            morning,
            is_over=True,
            waiters=beds.waiters_at(site_ids, morning),
        )
        numbers = asdict(found)
        NightResult.objects.create(
            organisation_id=organisation_id,
            night=start.date(),
            counted_at=clock.now(),
            **{name: numbers[name] for name in ("asked", "have_bed", "on_the_way", "turned_away")},
        )
