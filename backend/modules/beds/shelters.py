"""Shelters, rooms and beds, for an organisation admin. Admins see beds, and nobody in them."""

import re
from collections import Counter
from collections.abc import Collection, Mapping
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404

from modules.access.api import Actor, SiteName, add_site, admin_sites, record
from modules.beds.models import Allocation, Bed, BedState, Room, RoomKind
from modules.beds.selectors import active
from modules.beds.services import BEDS_CHANGED
from modules.core import clock, live, rls
from modules.core.errors import ApiError

ROOM_AT_MOST = 60


def count_beds(site_ids: Collection[str]) -> dict[str, int]:
    """Closed beds too, but no extra beds of a cold night. Call it as the system."""
    regular = Bed.objects.exclude(room__kind=RoomKind.EXTRA)
    rows = regular.filter(room__site_id__in=site_ids).order_by()
    counts = rows.values_list("room__site_id").annotate(Count("id"))
    return {str(site_id): number for site_id, number in counts}


def _site(actor: Actor, slug: str) -> SiteName:
    site = next((item for item in admin_sites(actor) if item.slug == slug), None)
    if site is None:
        raise Http404
    return site


def shelters(actor: Actor) -> dict[str, Any]:
    sites = admin_sites(actor)
    ids = [site.id for site in sites]
    rooms = Counter(str(key) for key in _rooms(ids).values_list("site_id", flat=True))
    closed = Bed.objects.filter(room__in=_rooms(ids), state=BedState.CLOSED)
    closed_at = Counter(str(key) for key in closed.values_list("room__site_id", flat=True))
    beds = count_beds(ids)
    rows = [
        {
            "slug": site.slug,
            "name": site.name,
            "protected": site.protected,
            "rooms": rooms[site.id],
            "beds": beds.get(site.id, 0),
            "closed": closed_at[site.id],
        }
        for site in sites
    ]
    zone = sites[0].timezone if sites else "UTC"
    return {"now": clock.now(), "timezone": zone, "shelters": rows}


def _rooms(site_ids: Collection[str]) -> Any:
    """The manager looks after the extra beds of a cold night, not the admin."""
    return Room.objects.filter(site_id__in=site_ids).exclude(kind=RoomKind.EXTRA)


def shelter(actor: Actor, slug: str) -> dict[str, Any]:
    site = _site(actor, slug)
    rooms = _rooms([site.id]).prefetch_related("beds").order_by("name")
    return {
        "slug": site.slug,
        "name": site.name,
        "protected": site.protected,
        "rooms": [
            {
                "id": room.pk,
                "name": room.name,
                "kind": room.kind,
                "beds": [
                    {"id": bed.pk, "label": bed.label, "closed_reason": bed.closed_reason or None}
                    if bed.state == BedState.CLOSED
                    else {"id": bed.pk, "label": bed.label, "closed_reason": None}
                    for bed in sorted(room.beds.all(), key=lambda bed: bed.label)
                ],
                "next_label": _next_label(room.name, [bed.label for bed in room.beds.all()]),
            }
            for room in rooms
        ],
    }


def _next_label(room: str, labels: Collection[str]) -> str:
    """After 1-08 comes 1-09. The first bed of Room 6 is 6-01."""
    if labels:
        front, number = re.fullmatch(r"(.*?)(\d*)", max(labels)).groups()  # type: ignore[union-attr]
        return f"{front}{int(number or 0) + 1:02}"
    found = re.search(r"\d+", room)
    return f"{found.group()}-01" if found else "01"


def _changed(action: str, actor: Actor, site: SiteName, reason: str = "") -> None:
    live.announce(BEDS_CHANGED, site.id)
    record(
        action,
        organisation_id=site.organisation_id,
        site_id=site.id,
        staff_id=actor.staff_id,
        reason=reason,
    )


def add_shelter(actor: Actor, body: Mapping[str, Any]) -> dict[str, Any]:
    known = admin_sites(actor)
    if any(site.name.casefold() == body["name"].casefold() for site in known):
        raise ApiError("name_taken", "There is a shelter with this name.", status=409)
    zone = body["timezone"] or (known[0].timezone if known else "UTC")
    return {"slug": add_site(actor, {**body, "timezone": zone}).slug}


def add_room(actor: Actor, slug: str, body: Mapping[str, Any]) -> dict[str, Any]:
    site = _site(actor, slug)
    try:
        with transaction.atomic():
            room = Room.objects.create(site_id=site.id, name=body["name"], kind=body["kind"])
    except IntegrityError:
        raise ApiError("name_taken", "There is a room with this name.", status=409) from None
    labels: list[str] = []
    for _ in range(body["beds"]):
        labels.append(_next_label(room.name, labels))
    # Every bed on the board of a shelter needs a label of its own.
    if Bed.objects.filter(room__site_id=site.id, label__in=labels).exists():
        labels = [f"{room.name[:14]}-{number:02}" for number in range(1, body["beds"] + 1)]
    Bed.objects.bulk_create(Bed(room=room, label=label) for label in labels)
    _changed("room_added", actor, site, room.name)
    return {"id": str(room.pk)}


def _site_of(actor: Actor, site_id: UUID) -> SiteName:
    site = next((item for item in admin_sites(actor) if item.id == str(site_id)), None)
    if site is None:
        raise Http404
    return site


def add_bed(actor: Actor, room_id: UUID, label: str) -> dict[str, Any]:
    room = Room.objects.exclude(kind=RoomKind.EXTRA).filter(pk=room_id).first()
    if room is None:
        raise Http404
    site = _site_of(actor, room.site_id)
    beds = Bed.objects.filter(room=room)
    if beds.count() >= ROOM_AT_MOST:
        raise ApiError("room_full", "This room has enough beds.", status=409)
    if Bed.objects.filter(room__site_id=site.id, label__iexact=label).exists():
        raise ApiError("name_taken", "There is a bed with this name.", status=409)
    bed = Bed.objects.create(room=room, label=label)
    _changed("bed_added", actor, site, label)
    return {"id": str(bed.pk)}


def _lock(actor: Actor, bed_id: UUID) -> tuple[Bed, SiteName]:
    bed = (
        Bed.objects.select_related("room").select_for_update(of=("self",)).filter(pk=bed_id).first()
    )
    if bed is None:
        raise Http404
    return bed, _site_of(actor, bed.room.site_id)


def close_bed(actor: Actor, bed_id: UUID, reason: str) -> None:
    """The lock is the one that `hold` takes, so nobody gets the bed at the same moment."""
    bed, site = _lock(actor, bed_id)
    if bed.state == BedState.CLOSED:
        return
    with rls.system():  # An admin may not read who has which bed.
        taken = Allocation.objects.filter(Q(bed=bed), active(clock.now())).exists()
    if taken:
        raise ApiError("bed_taken", "A guest has this bed.", status=409)
    bed.state, bed.closed_reason = BedState.CLOSED, reason
    bed.save(update_fields=["state", "closed_reason"])
    _changed("bed_closed", actor, site, bed.label)


def open_bed(actor: Actor, bed_id: UUID) -> None:
    bed, site = _lock(actor, bed_id)
    if bed.state == BedState.CLOSED:
        bed.state, bed.closed_reason = BedState.READY, ""
        bed.save(update_fields=["state", "closed_reason"])
        _changed("bed_opened", actor, site, bed.label)
