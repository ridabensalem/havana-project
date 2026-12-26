from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from modules.guests.consent import Purpose, is_active
from modules.guests.duplicates import STRENGTH, Person, reasons
from modules.guests.models import Consent, FoodNeed, Guest, GuestAlias, Household


@dataclass(frozen=True)
class HouseholdName:
    name: str
    adults: int
    children: int


def nicknames(ids: Iterable[UUID]) -> dict[UUID, str]:
    return dict(Guest.objects.filter(pk__in=set(ids)).values_list("pk", "nickname"))


def households(ids: Iterable[UUID]) -> dict[UUID, HouseholdName]:
    return {
        item.pk: HouseholdName(item.name, item.adults, item.children)
        for item in Household.objects.filter(pk__in=set(ids))
    }


def lock_guest(guest_id: UUID) -> bool:
    """Makes two actions about one guest wait for each other. False if there is no such guest."""
    return Guest.objects.select_for_update().filter(pk=guest_id).first() is not None


def household_exists(household_id: UUID) -> bool:
    return Household.objects.filter(pk=household_id).exists()


def spoken(text: str) -> list[str]:
    """ "Arabic, some English" is Arabic and English."""
    words = (part.strip().removeprefix("some ").strip() for part in text.split(","))
    return [word for word in words if word]


def languages(ids: Iterable[UUID]) -> set[str]:
    """What at least one of these guests speaks, in small letters."""
    texts = Guest.objects.filter(pk__in=set(ids)).values_list("speaks", flat=True)
    return {word.casefold() for text in texts for word in spoken(text)}


@dataclass(frozen=True)
class Known:
    """What a match may show. Never a legal name."""

    guest_id: UUID
    nickname: str
    birth_year: int | None
    birth_year_about: bool
    speaks: str
    reasons: tuple[str, ...]


def _known(guest: Guest, why: Iterable[str] = ()) -> Known:
    return Known(
        guest_id=guest.pk,
        nickname=guest.nickname,
        birth_year=guest.birth_year,
        birth_year_about=guest.birth_year_about,
        speaks=guest.speaks,
        reasons=tuple(why),
    )


def known_guest(organisation_id: UUID | str, guest_id: UUID) -> Known | None:
    """One guest who is not part of another record. Call it as the system, like the next one."""
    guest = Guest.objects.filter(
        pk=guest_id, organisation_id=organisation_id, merged_into=None
    ).first()
    return _known(guest) if guest else None


def similar_guests(
    organisation_id: UUID | str, new: Person, *, but_not: UUID | None
) -> list[Known]:
    """Everyone in the organisation who may be this person, the most likely first.

    Call it as the system, and show only those whom the person asking may know about.
    """
    aliases: dict[UUID, list[str]] = defaultdict(list)
    for guest_id, nickname in GuestAlias.objects.values_list("guest_id", "nickname"):
        aliases[guest_id].append(nickname)
    found = []
    rows = Guest.objects.filter(organisation_id=organisation_id, merged_into=None)
    if but_not:
        rows = rows.exclude(pk=but_not)
    for guest in rows.order_by("pk").iterator():
        names = (guest.nickname, guest.legal_name, *aliases[guest.pk])
        why = reasons(new, Person(names=names, birth_year=guest.birth_year))
        if why:
            found.append(_known(guest, why))
    return sorted(found, key=lambda item: (STRENGTH.index(item.reasons[0]), -len(item.reasons)))


def food_answers(ids: Iterable[UUID]) -> dict[UUID, tuple[list[str], bool]]:
    """The food needs of each guest, and whether the kitchen may count them during this stay."""
    ids = set(ids)
    agreed: dict[UUID, bool] = {}
    answers = Consent.objects.filter(guest_id__in=ids, purpose=Purpose.FOOD_NEEDS)
    for answer in answers.order_by("answered_at"):
        # A yes gets its end when the guest leaves.
        agreed[answer.guest_id] = answer.agreed and answer.ends_on is None
    return {
        guest_id: (needs, agreed.get(guest_id, False))
        for guest_id, needs in Guest.objects.filter(pk__in=ids).values_list("pk", "food_needs")
    }


def agrees_to_food_count(guest_id: UUID | str) -> bool:
    known = food_answers([UUID(str(guest_id))])
    return any(agreed for _, agreed in known.values())


def count_food_needs(ids: Iterable[UUID]) -> dict[str, int]:
    """How many of these guests have each need. Call it as the system, and give out no ids."""
    counts = dict.fromkeys(FoodNeed.values, 0)
    for needs, agreed in food_answers(ids).values():
        for need in needs if agreed else ():
            counts[need] += 1
    return counts


def who_shares(ids: Iterable[UUID], purpose: Purpose, today: date) -> set[UUID]:
    """Guests whose newest answer is a yes that has not ended. For consents with an end date."""
    newest: dict[UUID, Consent] = {}
    answers = Consent.objects.filter(guest_id__in=set(ids), purpose=purpose)
    for answer in answers.order_by("answered_at"):
        newest[answer.guest_id] = answer
    return {
        guest_id
        for guest_id, answer in newest.items()
        if is_active(agreed=answer.agreed, ends_on=answer.ends_on, today=today, staying=False)
    }


@dataclass(frozen=True)
class Facts:
    """What matters for a bed."""

    speaks: str = ""
    needs: tuple[str, ...] = ()
    family: tuple[UUID, ...] = ()


def facts(guest_id: UUID) -> Facts:
    """Call it as the system. The family may include guests of another shelter."""
    guest = Guest.objects.get(pk=guest_id)
    family = Guest.objects.none()
    if guest.household_id:
        family = Guest.objects.filter(household_id=guest.household_id, merged_into=None)
    ids = family.exclude(pk=guest_id).values_list("pk", flat=True)
    return Facts(speaks=guest.speaks, needs=tuple(guest.needs), family=tuple(ids))
