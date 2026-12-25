from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from modules.guests.models import Guest, Household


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
