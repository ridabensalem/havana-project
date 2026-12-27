"""Registering a guest: who it may be, which beds suit, and saving it all in one step."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Q
from django.http import Http404
from rest_framework.exceptions import ValidationError

from modules.access.api import Actor, SiteName, other_sites, record
from modules.beds import suggestions
from modules.beds.arrivals import find_who
from modules.beds.models import Allocation, Bed, BedState, Kind, RoomKind, Source, WaitlistEntry
from modules.beds.selectors import active, who_has_a_bed
from modules.beds.services import RECORD_VIEW_EVERY, hold_for, lock_beds_anywhere
from modules.core import clock, live, rls
from modules.core.errors import ApiError
from modules.guests import api as guests

MATCHES_AT_MOST = 3
Form = Mapping[str, Any]


@dataclass(frozen=True)
class Match:
    known: guests.Known
    here: str | None  # "waiting" or "staying", at this shelter
    last_stay: datetime | None
    last_site: SiteName | None


def _today(site: SiteName) -> Any:
    return clock.now().astimezone(ZoneInfo(site.timezone)).date()


def _may_know(site: SiteName, found: list[guests.Known]) -> list[Match]:
    """Leaves out everyone whom this shelter should not learn about. Runs as the system.

    Known here: always. Known elsewhere: only with their consent, and only a stay at a shelter
    that is not protected. Someone at a protected shelter now is never shown, even if they
    stayed here before: "already has a bed" would give them away.
    """
    now = clock.now()
    ids = [item.guest_id for item in found]
    sites = {UUID(item.id): item for item in [site, *other_sites(site.id)]}
    here = UUID(site.id)
    stays: dict[UUID, list[Allocation]] = defaultdict(list)
    rows = Allocation.objects.filter(guest_id__in=ids, cancelled_at=None)
    for row in rows.select_related("bed__room").order_by("-period"):
        assert row.guest_id  # noqa: S101 The filter above asks for guests.
        stays[row.guest_id].append(row)
    waiting: dict[UUID, set[UUID]] = defaultdict(set)
    for guest_id, site_id in WaitlistEntry.objects.filter(
        guest_id__in=ids, closed_at=None
    ).values_list("guest_id", "site_id"):
        if guest_id:
            waiting[guest_id].add(site_id)
    waited_here = set(
        WaitlistEntry.objects.filter(guest_id__in=ids, site_id=here).values_list(
            "guest_id", flat=True
        )
    )
    shares = guests.who_shares(ids, guests.Purpose.BED_AND_STAY_DATES, _today(site))

    def is_secret(site_id: UUID) -> bool:
        return site_id != here and (site_id not in sites or sites[site_id].protected)

    matches = []
    for item in found:
        mine = stays[item.guest_id]
        now_at = {
            row.bed.room.site_id
            for row in mine
            if row.period.lower <= now and (row.period.upper is None or row.period.upper > now)
        }
        if any(is_secret(site_id) for site_id in now_at | waiting[item.guest_id]):
            continue
        past = [
            row
            for row in mine
            if row.kind == Kind.STAY and row.period.upper and row.period.upper <= now
            if row.bed.room.site_id == here
            or (item.guest_id in shares and not is_secret(row.bed.room.site_id))
        ]
        known_here = item.guest_id in waited_here or any(
            row.bed.room.site_id == here for row in mine
        )
        if not known_here and not past:
            continue
        last = past[0] if past else None
        at_this_shelter = "staying" if here in now_at else None
        if at_this_shelter is None and here in waiting[item.guest_id]:
            at_this_shelter = "waiting"
        matches.append(
            Match(
                known=item,
                here=at_this_shelter,
                last_stay=last.period.upper if last else None,
                last_site=sites[last.bed.room.site_id] if last else None,
            )
        )
    return matches[:MATCHES_AT_MOST]


def _matches(site: SiteName, form: Form) -> list[Match]:
    names = tuple(name for name in (form.get("nickname"), form.get("legal_name")) if name)
    if not names:
        return []
    new = guests.Person(names=names, birth_year=form.get("birth_year"))
    with rls.system():
        found = guests.similar_guests(site.organisation_id, new, but_not=form.get("guest"))
        return _may_know(site, found) if found else []


def duplicate_check(actor: Actor, site: SiteName, form: Form) -> list[Match]:
    matches = _matches(site, form)
    for match in matches:
        # The form asks while someone types, so one record covers a while.
        key = f"match-viewed:{actor.staff_id}:{match.known.guest_id}"
        if cache.add(key, 1, timeout=int(RECORD_VIEW_EVERY.total_seconds())):
            _log("guest_viewed", actor, site, match.known.guest_id)
    return matches


def _log(action: str, actor: Actor, site: SiteName, guest_id: UUID | str, reason: str = "") -> None:
    record(
        action,
        organisation_id=site.organisation_id,
        site_id=site.id,
        staff_id=actor.staff_id,
        guest_id=guest_id,
        reason=reason,
    )


def _linked(site: SiteName, form: Form) -> list[UUID]:
    """Family members who are already registered. They must be at this shelter now."""
    ids = [member["guest"] for member in form.get("family", []) if member.get("guest")]
    now = clock.now()
    here = set(
        Allocation.objects.filter(
            active(now), bed__room__site_id=site.id, guest_id__in=ids
        ).values_list("guest_id", flat=True)
    ) | set(
        WaitlistEntry.objects.filter(site_id=site.id, closed_at=None, guest_id__in=ids).values_list(
            "guest_id", flat=True
        )
    )
    if set(ids) - here or form.get("guest") in ids or len(set(ids)) != len(ids):
        raise Http404
    return ids


def _fits(form: Form) -> list[str]:
    """A family can always have a family room."""
    fits = list(form.get("fits", []))
    if form.get("family") and RoomKind.FAMILY not in fits:
        fits.append(RoomKind.FAMILY)
    return fits


def _places(
    site: SiteName,
    sites: dict[UUID, SiteName],
    speaks_text: str,
    family: set[UUID],
    before: str | None,
    who: Iterable[UUID],
) -> tuple[list[suggestions.Place], str | None]:
    """Every bed that is free or being cleaned, and the room where the family sleeps."""
    now = clock.now()
    speaks = {word.casefold(): word for word in guests.spoken(speaks_text)}
    with rls.system():
        occupied = {
            row.bed_id: row
            for row in Allocation.objects.filter(
                active(now), bed__room__site_id__in=sites
            ).select_related("bed")
        }
        beds = Bed.objects.filter(room__site_id__in=sites).exclude(
            Q(state=BedState.CLOSED) | Q(pk__in=occupied)
        )
        apart = set().union(*guests.kept_apart(who).values())
        apart_rooms = {row.bed.room_id for row in occupied.values() if row.who_id in apart}
        roommates: dict[UUID, list[UUID]] = defaultdict(list)
        family_room = None
        for row in occupied.values():
            if row.guest_id:
                roommates[row.bed.room_id].append(row.guest_id)
                if row.guest_id in family:
                    family_room = str(row.bed.room_id)
        places = []
        shared: dict[UUID, str] = {}
        for bed in beds.select_related("room").order_by("label"):
            elsewhere = bed.room.site_id != UUID(site.id)
            if bed.room_id not in shared:
                # What guests of another shelter speak is not ours to tell.
                heard = set() if elsewhere else guests.languages(roommates[bed.room_id])
                shared[bed.room_id] = next((speaks[word] for word in speaks if word in heard), "")
            places.append(
                suggestions.Place(
                    bed=str(bed.pk),
                    label=bed.label,
                    room=str(bed.room_id),
                    room_name=bed.room.name,
                    site=str(bed.room.site_id),
                    kind=bed.room.kind,
                    bunk=bed.bunk,
                    near_toilets=bed.near_toilets,
                    quiet=bed.quiet,
                    cleaning=bed.state == BedState.CLEANING,
                    minutes_away=(
                        (sites[bed.room.site_id].minutes_by_van or 0) if elsewhere else None
                    ),
                    same_language=shared[bed.room_id],
                    stayed_before=elsewhere and str(bed.room.site_id) == before,
                    apart=bed.room_id in apart_rooms,
                )
            )
    return places, family_room


def suggest(site: SiteName, form: Form) -> list[tuple[suggestions.Suggestion, SiteName]]:
    now = clock.now()
    linked = _linked(site, form)
    matches = _matches(site, form)
    before = next((match.last_site.id for match in matches if match.last_site), None)
    # A protected shelter is never offered. Staff call there instead.
    others = [item for item in other_sites(site.id) if not item.protected]
    sites = {UUID(item.id): item for item in [site, *others]}
    with rls.system():
        have_bed = who_has_a_bed(linked, now)
    # If this may be someone we know, it is safer to act as if it is them.
    who = [*linked, *(match.known.guest_id for match in matches)]
    who += [form["guest"]] if form.get("guest") else []
    places, family_room = _places(site, sites, form.get("speaks", ""), have_bed, before, who)
    wishes = suggestions.Wishes(
        fits=frozenset(_fits(form)),
        needs=tuple(form.get("needs", [])),
        people=1 + len(form.get("family", [])) - len(have_bed),
        family_room=family_room,
    )
    return [(item, sites[UUID(item.beds[0].site)]) for item in suggestions.suggest(places, wishes)]


def suggest_for(site: SiteName, who_id: UUID) -> list[suggestions.Suggestion]:
    """Other beds at this shelter for someone who has a bed here, had one or is expected."""
    guest_id, _ = find_who(site, who_id)
    who = Q(guest_id=who_id) | Q(household_id=who_id)
    entry = WaitlistEntry.objects.filter(who, site_id=site.id).order_by("closed_at").last()
    last = (
        Allocation.objects.filter(who, bed__room__site_id=site.id, cancelled_at=None)
        .select_related("bed__room")
        .order_by("period")
        .last()
    )
    fits = set(entry.fits) if entry else set()
    if last:
        fits.update({last.bed.room.kind} - {RoomKind.EXTRA})
    with rls.system():
        facts = guests.facts(guest_id) if guest_id else guests.Facts()
        family = who_has_a_bed(facts.family, clock.now())
    places, family_room = _places(site, {UUID(site.id): site}, facts.speaks, family, None, [who_id])
    wishes = suggestions.Wishes(frozenset(fits), facts.needs, family_room=family_room)
    others = [place for place in places if last is None or place.bed != str(last.bed_id)]
    return suggestions.suggest(others, wishes)


def _wait(site: SiteName, guest_id: UUID, fits: list[str]) -> None:
    WaitlistEntry.objects.create(
        site_id=site.id, guest_id=guest_id, fits=fits, source=Source.AT_DOOR, since=clock.now()
    )


def register(actor: Actor, site: SiteName, form: Form) -> dict[str, Any]:
    """Save everything or nothing. Runs in the transaction of the request.

    Everyone gets a place on the waiting list too. While they have a bed it is hidden, and it
    is what lets staff of this shelter see the guest.
    """
    beds: list[UUID] = form.get("beds", [])
    first = form.get("first_suggestion")
    why = form.get("why_not_first", "").strip()
    if beds and first and first not in beds and not why:
        raise ValidationError({"why_not_first": ["Say why in a few words."]})

    # Beds before guests, as everywhere. See services.py.
    locked = lock_beds_anywhere(actor, beds) if beds else {}
    linked = _linked(site, form)
    same_as = form.get("same_as")
    if same_as in linked:
        raise ValidationError({"same_as": ["A guest cannot be their own family."]})
    guests.lock_guests([item for item in (form.get("guest"), same_as, *linked) if item])
    now = clock.now()
    fits = _fits(form)

    if guest_id := form.get("guest"):
        entry = WaitlistEntry.objects.filter(site_id=site.id, guest_id=guest_id, closed_at=None)
        if not entry.exists():
            raise Http404
        guests.complete_guest(guest_id, form)
        if fits:
            entry.update(fits=fits)
        _log("guest_completed", actor, site, guest_id)
    else:
        guest_id = guests.create_guest(site.organisation_id, form)
        _wait(site, guest_id, fits)
        _log("guest_registered", actor, site, guest_id)
    guests.save_consents(guest_id, form.get("consents", []), _today(site))

    family = [guest_id, *linked]
    for member in form.get("family", []):
        if not member.get("guest"):
            new_id = guests.create_guest(
                site.organisation_id,
                {"nickname": member["nickname"]},
                is_child=member.get("is_child", False),
            )
            _wait(site, new_id, fits)
            _log("guest_registered", actor, site, new_id)
            family.append(new_id)
    if len(family) > 1:
        guests.link_family(site.organisation_id, family)
        for item in WaitlistEntry.objects.filter(guest_id__in=linked, closed_at=None):
            if RoomKind.FAMILY not in item.fits:
                item.fits = [*item.fits, RoomKind.FAMILY]
                item.save(update_fields=["fits"])

    ends_at = None
    if beds:
        with rls.system():
            have_bed = who_has_a_bed(family, now)
        need_bed = [person for person in family if person not in have_bed]
        if guest_id in have_bed:
            raise ApiError("guest_has_bed", "This guest already has a bed.", status=409)
        if len(set(beds)) != len(need_bed):
            raise ApiError("beds_do_not_match", "Each person needs one bed.", status=409)
        ends_at = hold_for(actor, locked, dict(zip(beds, need_bed, strict=True)))
        if first and first not in beds:
            _log("suggestion_not_followed", actor, site, guest_id, reason=why)

    merge_id = None
    if same_as:
        merge_id = _merge(actor, site, same_as, guest_id)
        guest_id = same_as
    live.announce("beds_changed", site.id)  # The waiting list is part of the board.
    return {
        "guest": str(guest_id),
        "merge": merge_id and str(merge_id),
        "beds": [str(bed) for bed in beds],
        "ends_at": ends_at,
    }


def _merge(actor: Actor, site: SiteName, kept_id: UUID, merged_id: UUID) -> UUID:
    """Only with a record that the duplicate check may show to this person."""
    with rls.system():
        known = guests.known_guest(site.organisation_id, kept_id)
        allowed = _may_know(site, [known]) if known else []
    if not allowed:
        raise Http404
    merge_id = guests.merge(
        kept_id=kept_id, merged_id=merged_id, site_id=site.id, staff_id=actor.staff_id
    )
    _log("guests_merged", actor, site, kept_id)
    return merge_id
