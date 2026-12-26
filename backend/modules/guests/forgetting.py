"""Finding, copying and deleting what we know about a guest. Only for the system."""

from collections.abc import Collection
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import ProtectedError, Q

from modules.guests.models import Guest, Household
from modules.guests.services import count_members

ANSWERS = ("nickname", "legal_name", "birth_year", "birth_year_about", "speaks", "is_child")


def search(organisation_id: UUID | str, text: str) -> dict[UUID, str]:
    """Guests and families whose name or earlier name has this text in it."""
    guests = Guest.objects.filter(
        Q(nickname__icontains=text) | Q(aliases__nickname__icontains=text),
        organisation_id=organisation_id,
        merged_into=None,
    )
    families = Household.objects.filter(organisation_id=organisation_id, name__icontains=text)
    return {
        **dict(families.values_list("pk", "name")),
        **dict(guests.values_list("pk", "nickname")),
    }


def name_of(organisation_id: UUID | str, who_id: UUID) -> str | None:
    guest = Guest.objects.filter(organisation_id=organisation_id, pk=who_id, merged_into=None)
    family = Household.objects.filter(organisation_id=organisation_id, pk=who_id)
    return (
        guest.values_list("nickname", flat=True).first()
        or family.values_list("name", flat=True).first()
    )


def with_members(who_id: UUID) -> list[UUID]:
    """The guest alone, or a family with everyone in it. Takes the locks of the guests."""
    members = Guest.objects.select_for_update().filter(Q(pk=who_id) | Q(household_id=who_id))
    return sorted({who_id, *members.order_by("pk").values_list("pk", flat=True)})


def answers(ids: Collection[UUID]) -> list[dict[str, Any]]:
    """What a person told us, for each guest."""
    found = Guest.objects.filter(pk__in=ids, merged_into=None).order_by("nickname", "pk")
    return [
        {
            **{name: getattr(guest, name) for name in ANSWERS},
            "needs": guest.needs,
            "food_needs": guest.food_needs,
            "earlier_names": [alias.nickname for alias in guest.aliases.order_by("nickname")],
            "written_down_at": guest.created_at,
            "consents": list(
                guest.consents.order_by("answered_at", "purpose").values(
                    "purpose", "recipient", "agreed", "answered_at", "ends_on"
                )
            ),
        }
        for guest in found.prefetch_related("aliases", "consents")
    ]


def written_down_before(organisation_id: UUID | str, moment: datetime) -> dict[UUID, UUID | None]:
    """Each guest and family from before this moment, with the family that a guest is in."""
    old = Q(organisation_id=organisation_id, created_at__lt=moment)
    guests = dict(Guest.objects.filter(old, merged_into=None).values_list("pk", "household_id"))
    families = Household.objects.filter(old).exclude(members__isnull=False)
    return {**guests, **dict.fromkeys(families.values_list("pk", flat=True))}


def forget(ids: Collection[UUID]) -> None:
    """Delete the guests, linked records and consents. Other modules must have deleted theirs."""
    names = set(Guest.objects.filter(pk__in=ids).values_list("nickname", flat=True))
    families = list(
        Household.objects.filter(members__in=ids).distinct().values_list("pk", flat=True)
    )
    Guest.objects.filter(pk__in=ids).delete()
    Household.objects.filter(pk__in=ids).delete()
    for family in Household.objects.filter(pk__in=families):
        rest = family.members.filter(merged_into=None).order_by("nickname").first()
        if rest is None:
            try:
                with transaction.atomic():
                    family.delete()
                continue
            except ProtectedError:  # The family still has a bed or waits for one.
                continue
        if family.name in names:  # A family gets the name of its first guest.
            Household.objects.filter(pk=family.pk).update(name=rest.nickname)
        count_members([family.pk])
