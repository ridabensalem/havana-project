from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet

from modules.guests.consent import Purpose, is_active
from modules.guests.duplicates import KEYS_VERSION, STRENGTH, Person, keys, reasons
from modules.guests.models import Consent, FoodNeed, Guest, Household, KeptApart, Need

KEYS_AT_ONCE = 2_000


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
    everyone = Guest.objects.filter(organisation_id=organisation_id, merged_into=None)
    _write_missing_keys(everyone)
    without_keys = Q(name_keys=None) | ~Q(name_keys_version=KEYS_VERSION)
    rows = everyone.filter(Q(name_keys__overlap=keys(new.names)) | without_keys)
    if but_not:
        rows = rows.exclude(pk=but_not)
    found = []
    for guest in rows.order_by("pk").prefetch_related("aliases"):
        why = reasons(new, Person(names=_names(guest), birth_year=guest.birth_year))
        if why:
            found.append(_known(guest, why))
    return sorted(found, key=lambda item: (STRENGTH.index(item.reasons[0]), -len(item.reasons)))


def _names(guest: Guest) -> tuple[str, ...]:
    return (guest.nickname, guest.legal_name, *(item.nickname for item in guest.aliases.all()))


def _write_missing_keys(guests: QuerySet[Guest]) -> None:
    """Whoever is new, renamed, or has keys of older rules. Someone else's lock is not awaited."""
    missing = guests.filter(Q(name_keys=None) | ~Q(name_keys_version=KEYS_VERSION))
    with transaction.atomic():
        rows = list(
            missing.select_for_update(skip_locked=True)
            .order_by("pk")
            .prefetch_related("aliases")[:KEYS_AT_ONCE]
        )
        for guest in rows:
            guest.name_keys = keys(_names(guest))
            guest.name_keys_version = KEYS_VERSION
        Guest.objects.bulk_update(rows, ["name_keys", "name_keys_version"], batch_size=500)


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


def members(household_id: UUID) -> list[UUID]:
    found = Guest.objects.filter(household_id=household_id, merged_into=None)
    return list(found.order_by("pk").values_list("pk", flat=True))


def who_needs_no_stairs(ids: Iterable[UUID]) -> set[UUID]:
    """Which of these guests and households. One person is enough for a household."""
    wanted = set(ids)
    rows = Guest.objects.filter(
        Q(pk__in=wanted) | Q(household_id__in=wanted),
        needs__contains=[Need.STEP_FREE],
        merged_into=None,
    ).values_list("pk", "household_id")
    return wanted & {who for pair in rows for who in pair if who}


def kept_apart(ids: Iterable[UUID]) -> dict[UUID, set[UUID]]:
    """For each guest or household, the guests and households they must not share a room with.

    A family stays together, so what counts for one of them counts for all. Call it as the
    system, and never show whom it is about.
    """
    wanted = set(ids)
    homes = _homes(wanted)
    rows = KeptApart.objects.filter(Q(one__in=homes) | Q(other__in=homes))
    pairs = list(rows.values_list("one_id", "other_id"))
    everyone = homes | _homes({guest for pair in pairs for guest in pair})
    families: dict[UUID, set[UUID]] = {}
    for guest, home in everyone.items():
        families.setdefault(home or guest, set()).update({guest, home or guest})
    against: dict[UUID, set[UUID]] = {who: set() for who in wanted}
    for pair in pairs:
        one, other = (families[everyone[guest] or guest] for guest in pair)
        for mine, theirs in ((one, other), (other, one)):
            for who in mine & wanted:
                against[who] |= theirs
    return against


def _homes(ids: Collection[UUID]) -> dict[UUID, UUID | None]:
    """These guests and everyone in their families, each with their household."""
    asked = Guest.objects.filter(Q(pk__in=ids) | Q(household_id__in=ids))
    homes = {home for home in asked.values_list("household_id", flat=True) if home}
    everyone = Guest.objects.filter(Q(pk__in=ids) | Q(household_id__in=homes))
    return dict(everyone.values_list("pk", "household_id"))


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
