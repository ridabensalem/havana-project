"""Everything that changes a guest."""

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet

from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.guests.consent import BY_PURPOSE, Purpose, end_date
from modules.guests.duplicates import spelled
from modules.guests.models import Consent, FoodNeed, Guest, GuestAlias, Household, KeptApart, Merge
from modules.guests.selectors import agrees_to_food_count

ANSWERS = ("nickname", "legal_name", "birth_year", "birth_year_about", "speaks", "needs")
Id = UUID | str


def lock_guests(guest_ids: Iterable[Id]) -> None:
    """Always in the same order, so that two workers never wait for each other."""
    with rls.system():
        list(
            Guest.objects.select_for_update()
            .filter(pk__in=set(guest_ids))
            .order_by("pk")
            .values_list("pk")
        )


def create_guest(
    organisation_id: Id, answers: Mapping[str, Any], *, is_child: bool = False
) -> UUID:
    known = {name: answers[name] for name in ANSWERS if name in answers}
    return Guest.objects.create(organisation_id=organisation_id, is_child=is_child, **known).pk


def complete_guest(guest_id: Id, answers: Mapping[str, Any]) -> None:
    """Add the answers to a record that has only a nickname so far."""
    known = {name: answers[name] for name in ANSWERS if name in answers}
    Guest.objects.filter(pk=guest_id).update(**known)


def rename_guest(guest_id: Id, before: str, after: str) -> None:
    """A better description from outreach. A name that the desk wrote stays."""
    Guest.objects.filter(pk=guest_id, nickname=before, legal_name="").update(nickname=after)


def save_consents(guest_id: Id, answers: Iterable[Mapping[str, Any]], today: date) -> None:
    now = clock.now()
    Consent.objects.bulk_create(
        Consent(
            guest_id=guest_id,
            purpose=answer["purpose"],
            recipient=BY_PURPOSE[Purpose(answer["purpose"])].recipient,
            agreed=answer["agreed"],
            answered_at=now,
            ends_on=end_date(Purpose(answer["purpose"]), today) if answer["agreed"] else None,
        )
        for answer in answers
    )


def answer_food_needs(guest_id: Id, needs: Iterable[str], *, agreed: bool, today: date) -> None:
    """The needs, and whether the kitchen may count them. Repeating it changes nothing."""
    wanted = set(needs)
    Guest.objects.filter(pk=guest_id).update(
        food_needs=[need.value for need in FoodNeed if need in wanted]
    )
    if agreed != agrees_to_food_count(guest_id):
        save_consents(guest_id, [{"purpose": Purpose.FOOD_NEEDS, "agreed": agreed}], today)


def end_stay(guest_id: Id, today: date) -> None:
    """What a guest agreed to "while staying" ends now. Next time we ask again."""
    with rls.system():
        Consent.objects.filter(guest_id=guest_id, agreed=True, ends_on=None).update(ends_on=today)


def count_members(household_ids: Iterable[UUID | None]) -> None:
    """Members can change by linking two records. The kitchen cooks for this number."""
    for household_id in {item for item in household_ids if item}:
        members = Guest.objects.filter(household_id=household_id, merged_into=None)
        children = members.filter(is_child=True).count()
        Household.objects.filter(pk=household_id).update(
            adults=members.count() - children, children=children
        )


def link_family(organisation_id: Id, guest_ids: list[UUID]) -> None:
    """Put these guests in one household. A household that one of them has grows.

    Runs as the system, because some members may be at another shelter and still count. The
    caller has checked that this person may see the guests.
    """
    with rls.system():
        guests = {guest.pk: guest for guest in Guest.objects.filter(pk__in=guest_ids)}
        known = {guest.household_id for guest in guests.values() if guest.household_id}
        if len(known) > 1:
            raise ApiError("two_families", "These guests belong to two families.", status=409)
        household_id = (
            known.pop()
            if known
            else Household.objects.create(
                organisation_id=organisation_id, name=guests[guest_ids[0]].nickname, adults=0
            ).pk
        )
        Household.objects.select_for_update().get(pk=household_id)
        Guest.objects.filter(pk__in=guest_ids).update(household_id=household_id)
        count_members([household_id])


def keep_apart(one: Id, other: Id) -> None:
    """These two never get a bed in one room by a suggestion. Repeating it changes nothing."""
    with rls.system():
        if not _pair(one, other).exists():
            KeptApart.objects.create(one_id=one, other_id=other)


def end_keep_apart(one: Id, other: Id) -> None:
    with rls.system():
        _pair(one, other).delete()


def _pair(one: Id, other: Id) -> QuerySet[KeptApart]:
    return KeptApart.objects.filter(Q(one=one, other=other) | Q(one=other, other=one))


def _links() -> Iterable[Any]:
    """Every field in any module that points at a guest, also those of later steps."""
    for relation in Guest._meta.related_objects:
        if relation.related_model not in (Guest, Merge):
            yield relation.field


def merge(*, kept_id: Id, merged_id: Id, site_id: Id, staff_id: Id | None) -> UUID:
    """Make two records one, after a person decided it. The newest answers win.

    Runs as the system, because the kept record may belong to another shelter. The caller
    has checked that this person may see both.
    """
    with rls.system():
        both = Guest.objects.select_for_update().filter(pk__in=[kept_id, merged_id])
        guests = {str(guest.pk): guest for guest in both.order_by("pk")}
        kept, merged = guests[str(kept_id)], guests[str(merged_id)]
        if (
            kept.merged_into_id
            or merged.merged_into_id
            or kept == merged
            or _pair(kept_id, merged_id).exists()
        ):
            raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)

        changes = {
            "nickname": merged.nickname,
            "legal_name": merged.legal_name or kept.legal_name,
            "speaks": merged.speaks or kept.speaks,
            "needs": merged.needs,
            # Both lists together. Losing an allergy is worse than one need too many.
            "food_needs": [
                need.value for need in FoodNeed if need in {*kept.food_needs, *merged.food_needs}
            ],
            "is_child": merged.is_child,
            "household_id": merged.household_id or kept.household_id,
        }
        if merged.birth_year:
            changes["birth_year"] = merged.birth_year
            changes["birth_year_about"] = merged.birth_year_about
        fields = {
            name: [getattr(kept, name), value]
            for name, value in changes.items()
            if getattr(kept, name) != value
        }

        moved: dict[str, list[str]] = {}
        try:
            with transaction.atomic():
                for field in _links():
                    rows = field.model._base_manager.filter(**{field.name: merged})
                    ids = [str(pk) for pk in rows.values_list("pk", flat=True)]
                    if ids:
                        moved[f"{field.model._meta.label}.{field.name}"] = ids
                        rows.update(**{field.name: kept})
        except IntegrityError as error:
            rule = getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)
            if rule != "guest_has_bed":
                raise
            raise ApiError("guest_has_bed", "This guest already has a bed.", status=409) from None

        alias = None
        if spelled(kept.nickname) != spelled(merged.nickname):
            alias = GuestAlias.objects.create(guest=kept, nickname=kept.nickname).pk
        Guest.objects.filter(pk=kept.pk).update(**changes)
        Guest.objects.filter(pk=merged.pk).update(merged_into=kept)
        count_members([kept.household_id, merged.household_id])
        done = Merge.objects.create(
            kept=kept,
            merged=merged,
            site_id=site_id,
            made_by=staff_id,
            made_at=clock.now(),
            moved={"links": moved, "fields": fields, "alias": alias},
        )
        return done.pk


def undo_merge(merge_id: Id, *, site_ids: Iterable[str]) -> Merge | None:
    """Put back what the merge moved. What was added or changed later stays.

    Returns None if there is no such merge at these sites.
    """
    with rls.system():
        found = (
            Merge.objects.select_related("kept")  # The view needs it after the system is done.
            .select_for_update(of=("self",))
            .filter(pk=merge_id, site_id__in=site_ids)
            .first()
        )
        if found is None or found.undone_at:
            return found
        kept = Guest.objects.select_for_update().get(pk=found.kept_id)
        household_id = kept.household_id
        newer = Merge.objects.filter(kept=kept, undone_at=None, made_at__gt=found.made_at)
        if kept.merged_into_id or newer.exists():
            raise ApiError("merged_again", "Undo the newer link first.", status=409)

        for field in _links():
            ids = found.moved["links"].get(f"{field.model._meta.label}.{field.name}", [])
            rows = field.model._base_manager.filter(pk__in=ids, **{field.name: kept})
            rows.update(**{field.name: found.merged_id})
        for name, (before, after) in found.moved["fields"].items():
            now = getattr(kept, name)
            if (str(now) if name == "household_id" and now else now) == after:
                setattr(kept, name, before)
        kept.save()
        GuestAlias.objects.filter(pk=found.moved["alias"]).delete()
        merged = Guest.objects.filter(pk=found.merged_id)
        merged.update(merged_into=None)
        count_members([household_id, kept.household_id, merged.get().household_id])
        found.undone_at = clock.now()
        found.save(update_fields=["undone_at"])
        return found
