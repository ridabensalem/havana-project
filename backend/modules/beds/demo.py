"""The invented beds, stays and waiting list in design/demo-data.json."""

from datetime import UTC, datetime, timedelta
from typing import Any

from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.utils.text import slugify

from modules.beds.models import (
    Allocation,
    Bed,
    BedState,
    Bunk,
    Checklist,
    Destination,
    Direction,
    ExtraSpace,
    Kind,
    NightCount,
    Room,
    RoomKind,
    WaitlistEntry,
)
from modules.beds.services import BEDS_CHANGED, HOLD_FOR
from modules.core import clock, live
from modules.core.demo import LINDEN_GUESTS, PAST_GUESTS, ROWAN_GUESTS, demo_id


def _sites(data: dict[str, Any]) -> list[Any]:
    return [demo_id("site", site["slug"]) for site in data["sites"]]


def clear(data: dict[str, Any]) -> None:
    """Runs before the guests are replaced, because allocations point at them.

    Also clears shelters that visitors of the demo added.
    """
    ours = demo_id("organisation", slugify(data["organisation"]))
    Checklist.objects.filter(site__organisation_id=ours).delete()
    Allocation.objects.filter(bed__room__site__organisation_id=ours).delete()
    WaitlistEntry.objects.filter(site__organisation_id=ours).delete()
    ExtraSpace.objects.filter(site__organisation_id=ours).delete()
    Bed.objects.filter(room__site__organisation_id=ours).delete()
    Room.objects.filter(site__organisation_id=ours).delete()
    NightCount.objects.filter(site__organisation_id=ours).delete()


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


def _day(day: int, hour: int) -> datetime:
    """A day of December. The evening of the demo is the 25th."""
    return clock.DEMO_EVENING.replace(day=day, hour=hour, minute=0)


def _stay(slug: str, label: str, name: str, first: int, last: int | None) -> None:
    """From the evening of the first day until the morning after the last night."""
    until = None if last is None else _day(last + 1, 8)
    Allocation.objects.create(
        id=demo_id("allocation", f"{slug}/{name}/{first}"),
        bed_id=demo_id("bed", f"{slug}/{label}"),
        guest_id=demo_id("guest", name),
        kind=Kind.STAY,
        period=DateTimeTZRange(_day(first, 18), until),
    )


def _waited(slug: str, who: dict[str, Any], arrived: datetime, minutes: int) -> None:
    WaitlistEntry.objects.create(
        id=demo_id("waited", f"{slug}/{next(iter(who.values()))}"),
        site_id=demo_id("site", slug),
        fits=[],
        since=arrived - timedelta(minutes=minutes),
        closed_at=arrived,
        **who,
    )


def _seed_other_shelters() -> None:
    """The design only says how many beds are free here. Linden House 04 suits Sami."""
    linden = [("Room 1", RoomKind.MEN, range(1, 9)), ("Room 2", RoomKind.WOMEN, range(9, 17))]
    rowan = [("Room 1", RoomKind.WOMEN, range(1, 4)), ("Room 2", RoomKind.WOMEN, range(4, 7))]
    for slug, rooms in (("linden-house", linden), ("rowan-house", rowan)):
        for name, kind, numbers in rooms:
            room = _room(slug, name, kind)
            for number in numbers:
                _bed(slug, room, f"{number:02}")
    came = [18] * 9 + [19, 21, 23]
    for place, (name, day) in enumerate(zip(LINDEN_GUESTS, came, strict=True)):
        _stay("linden-house", f"{place + 5:02}", name, day, None)
        minutes = 25 + (2 * place - 11)
        _waited("linden-house", {"guest_id": demo_id("guest", name)}, _day(day, 18), minutes)
    for place, name in enumerate(ROWAN_GUESTS):
        _stay("rowan-house", f"{place + 3:02}", name, 17, None)


def _seed_past() -> None:
    """The week before tonight, as the reports show it. Older nights are only numbers."""
    slug = "harbour-street"
    here = [
        row
        for row in Allocation.objects.filter(
            bed__room__site_id=demo_id("site", slug), kind=Kind.STAY
        ).order_by("bed__label")
    ]
    came: dict[Any, datetime] = {}
    who: dict[Any, dict[str, Any]] = {}
    for row in here:
        came[row.who_id] = row.period.lower
        who[row.who_id] = (
            {"guest_id": row.guest_id} if row.guest_id else {"household_id": row.household_id}
        )
    # Four stay until this morning. The others leave before those who are here now arrive.
    for name, label in zip(PAST_GUESTS[:4], ("1-07", "1-11", "2-04", "4-01"), strict=True):
        _stay(slug, label, name, 17, 24)
    old = [row.bed.label for row in here if row.bed.label not in ("1-08", "2-02")]
    runs = [[(18, 23)]] * 14 + [[(19, 20), (22, 23)], [(20, 20), (22, 23)], [(20, 20), (23, 23)]]
    for name, label, nights in zip(PAST_GUESTS[4:], old, runs, strict=False):
        for first, last in nights:
            _stay(slug, label, name, first, last)
    _stay(slug, "1-08", PAST_GUESTS[21], 21, 23)
    for name in PAST_GUESTS[4:18]:
        guest = demo_id("guest", name)
        came[guest], who[guest] = _day(18, 18), {"guest_id": guest}
    for place, (person, arrived) in enumerate(came.items()):
        _waited(slug, who[person], arrived, 12 + (place * 7 % 31) * 2)

    counts = []
    for back in range(8, 91):
        night = (clock.DEMO_EVENING - timedelta(days=back)).date()
        for name, beds, waits in (
            ("harbour-street", 16 + (back * 5 % 7) - back // 30, [38, 44, 51]),
            ("linden-house", 9 + back * 3 % 4, [21, 29]),
            ("rowan-house", 3 + back % 2, []),
        ):
            counts.append(
                NightCount(
                    id=demo_id("night", f"{name}/{night}"),
                    site_id=demo_id("site", name),
                    night=night,
                    beds=beds,
                    people=beds,
                    waits=waits,
                )
            )
    NightCount.objects.bulk_create(counts)


def _seed_old_records() -> None:
    """One who left two years ago, and one whose case closed a year ago."""
    for name, left in (
        ("Quill", datetime(2024, 11, 21, 8, tzinfo=UTC)),
        ("Rune", datetime(2025, 9, 20, 8, tzinfo=UTC)),
    ):
        Allocation.objects.create(
            id=demo_id("allocation", name),
            bed_id=demo_id("bed", "harbour-street/1-01"),
            guest_id=demo_id("guest", name),
            kind=Kind.STAY,
            period=DateTimeTZRange(left - timedelta(hours=14), left),
        )


def _seed_extra_space(data: dict[str, Any]) -> None:
    """Harbour Street has its beds ready, but not on the bed board yet."""
    harbour = data["harbour_street"]
    spaces = {
        "harbour-street": (harbour["extra_beds_place"], harbour["extra_beds_open"], True),
        **{
            row["slug"]: ("Day room", row["extra_beds_available"], False)
            for row in data["sites"]
            if row.get("extra_beds_available")
        },
    }
    for slug, (place, at_most, is_ready) in spaces.items():
        ExtraSpace.objects.create(
            site_id=demo_id("site", slug),
            place=place,
            at_most=at_most,
            ready=at_most if is_ready else 0,
        )


def seed(data: dict[str, Any]) -> None:
    _seed_extra_space(data)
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
    _seed_other_shelters()
    _seed_past()
    _seed_old_records()
    _seed_arrivals(data["arrivals"])
    _seed_draft(data["drafts"]["new_guest"])
    for site_id in _sites(data):
        live.announce(BEDS_CHANGED, site_id)
