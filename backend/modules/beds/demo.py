"""The invented beds, stays and waiting list in design/demo-data.json."""

from datetime import datetime, timedelta
from typing import Any

from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.beds.models import (
    Allocation,
    Bed,
    BedState,
    Bunk,
    Checklist,
    Destination,
    Direction,
    Kind,
    Room,
    RoomKind,
    WaitlistEntry,
)
from modules.beds.services import BEDS_CHANGED, HOLD_FOR
from modules.core import clock, live
from modules.core.demo import demo_id


def _sites(data: dict[str, Any]) -> list[Any]:
    return [demo_id("site", site["slug"]) for site in data["sites"]]


def clear(data: dict[str, Any]) -> None:
    """Runs before the guests are replaced, because allocations point at them."""
    sites = _sites(data)
    Checklist.objects.filter(site_id__in=sites).delete()
    Allocation.objects.filter(bed__room__site_id__in=sites).delete()
    WaitlistEntry.objects.filter(site_id__in=sites).delete()
    Bed.objects.filter(room__site_id__in=sites).delete()
    Room.objects.filter(site_id__in=sites).delete()


def _room(slug: str, name: str, kind: str) -> Room:
    return Room.objects.create(
        id=demo_id("room", f"{slug}/{name}"), site_id=demo_id("site", slug), name=name, kind=kind
    )


def _bed(slug: str, room: Room, label: str, **more: Any) -> Bed:
    return Bed.objects.create(id=demo_id("bed", f"{slug}/{label}"), room=room, label=label, **more)


def _today(time: str) -> datetime:
    hour, minute = time.split(":")
    return clock.DEMO_EVENING.replace(hour=int(hour), minute=int(minute))


def _seed_draft(draft: dict[str, Any]) -> None:
    """The three beds that the design describes, and the earlier stay of the possible duplicate."""
    for slug, label, facts in (
        ("harbour-street", "1-07", {"bunk": Bunk.LOWER, "near_toilets": True, "quiet": True}),
        ("harbour-street", "1-11", {"bunk": Bunk.UPPER}),
        ("linden-house", "04", {"bunk": Bunk.LOWER}),
    ):
        Bed.objects.filter(id=demo_id("bed", f"{slug}/{label}")).update(**facts)
    known = draft["possible_duplicate"]
    left = datetime.fromisoformat(f"{known['last_stay']['date']}T08:00:00Z")
    Allocation.objects.create(
        id=demo_id("allocation", known["nickname"]),
        bed_id=demo_id("bed", f"{known['last_stay']['site']}/04"),
        kind=Kind.STAY,
        guest_id=demo_id("guest", known["nickname"]),
        period=DateTimeTZRange(left - timedelta(hours=14), left),
    )


def _seed_arrivals(arrivals: dict[str, Any]) -> None:
    site = demo_id("site", "harbour-street")
    for entry in arrivals["check_in"]:
        guest = demo_id("guest", entry["guest"])
        if entry["steps_done"]:
            Checklist.objects.create(
                id=demo_id("steps", entry["guest"]),
                site_id=site,
                guest_id=guest,
                direction=Direction.IN,
                steps=entry["steps_done"],
                changed_at=clock.now(),
            )
        if "expected" in entry:
            WaitlistEntry.objects.filter(guest_id=guest).update(
                expected_at=_today(entry["expected"])
            )
    going_to = {"Jory": Destination.OWN_HOME, "Ada": Destination.FAMILY_OR_FRIENDS}
    for entry in arrivals["check_out"]:
        Allocation.objects.filter(id=demo_id("allocation", entry["bed"])).update(
            leaves_on=clock.DEMO_EVENING.date(), going_to=going_to[entry["guest"]]
        )


def seed(data: dict[str, Any]) -> None:
    harbour = data["harbour_street"]
    # The design gives one arrival date. The others only need to be before tonight.
    rosa_arrived = datetime.fromisoformat(f"{data['case_rosa']['arrived']}T18:00:00Z")
    others_arrived = _today("18:00") - timedelta(days=1)
    for room_data in harbour["rooms"]:
        room = _room("harbour-street", room_data["name"], room_data["kind"])
        household = room_data.get("note") == "One household of four"
        for label, facts in room_data["beds"].items():
            facts = {"status": "occupied", "guest": facts} if isinstance(facts, str) else facts
            status = facts["status"]
            bed = _bed(
                "harbour-street",
                room,
                label,
                state=status if status in BedState.values else BedState.READY,
                closed_reason=facts.get("reason", ""),
            )
            if status == "held":
                ends = clock.now() + timedelta(minutes=facts["ends_in_minutes"])
                kind, period = Kind.HOLD, DateTimeTZRange(ends - HOLD_FOR, ends)
            elif status == "occupied":
                arrived = rosa_arrived if facts["guest"] == "Rosa" else others_arrived
                kind, period = Kind.STAY, DateTimeTZRange(arrived, None)
            else:
                continue
            who = "household" if household else "guest"
            Allocation.objects.create(
                id=demo_id("allocation", label),
                bed=bed,
                kind=kind,
                period=period,
                **{f"{who}_id": demo_id(who, facts["guest"])},
            )
    for entry in harbour["waiting"]:
        who = "guest" if "guest" in entry else "household"
        WaitlistEntry.objects.create(
            id=demo_id("waiting", entry[who]),
            site_id=demo_id("site", "harbour-street"),
            fits=entry["fits"],
            source=entry.get("source", ""),
            since=_today(entry["since"]) if "since" in entry else None,
            coming_by_van=entry.get("coming_by") == "van",
            **{f"{who}_id": demo_id(who, entry[who])},
        )
    # The design only says how many beds are free here. Linden House 04 suits Sami.
    kinds = {"linden-house": RoomKind.MEN, "rowan-house": RoomKind.WOMEN}
    for site in data["sites"]:
        if "free_beds" in site:
            room = _room(site["slug"], "Room 1", kinds[site["slug"]])
            for number in range(1, site["free_beds"] + 1):
                _bed(site["slug"], room, f"{number:02}")
    _seed_arrivals(data["arrivals"])
    _seed_draft(data["drafts"]["new_guest"])
    for site_id in _sites(data):
        live.announce(BEDS_CHANGED, site_id)
