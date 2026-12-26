"""Invented evenings at a shelter like the one of the demo, to compare groups of guests.

The numbers of people and beds are made up. The rules are the real ones: `offer` decides who
is asked first when a bed is free, and `suggest` decides which of several beds.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from random import Random
from statistics import median

from modules.beds.offers import Waiter, offer
from modules.beds.suggestions import Place, Wishes, suggest

FIVE = datetime(2026, 12, 25, 17, tzinfo=UTC)
LAST = 360  # Minutes. Nobody is offered a bed after 23:00.
ROOMS = {
    **{"Room 1": ("men", 12), "Room 2": ("women", 8), "Room 3": ("family", 4)},
    **{"Room 4": ("family", 4), "Room 5": ("step_free", 2)},
}
SPOKEN = {"English": 40, "Arabic": 20, "French": 15, "Spanish": 12, "Tigrinya": 4, "Pashto": 4}
SOURCES = {"at_door": 50, "outreach": 25, "waiting_list": 25}


@dataclass
class Person:
    number: int
    room: str  # The kind that suits them: men, women or family
    age: str
    language: str
    source: str
    arrives: int
    needs: tuple[str, ...]
    size: int = 1
    asked: bool = True
    bed_at: int | None = None
    bed: Place | None = None

    @property
    def step_free(self) -> bool:
        return "step_free" in self.needs

    @property
    def fits(self) -> frozenset[str]:
        if not self.asked:
            return frozenset()
        # As in the data of the design: a man may also sleep in the step-free room.
        return frozenset({self.room} if self.room == "family" else {self.room, "step_free"})

    @property
    def needs_met(self) -> bool:
        if self.bed is None:
            return False
        lower = "lower_bunk" not in self.needs or self.bed.bunk == "lower"
        return lower and ("quiet_spot" not in self.needs or self.bed.quiet)


Offer = Callable[[str, str, Iterable[Waiter]], list[Waiter]]


def _pick(random: Random, weights: dict[str, int]) -> str:
    return random.choices(list(weights), list(weights.values()))[0]


def _person(random: Random, number: int) -> Person:
    age = _pick(random, {"under 25": 20, "25 to 59": 60, "60 or older": 20})
    room = _pick(random, {"men": 60, "women": 28, "family": 12})
    is_old = age == "60 or older"
    chances = {
        "step_free": 0.25 if is_old else 0.05,
        "lower_bunk": 0.5 if is_old else 0.12,
        "quiet_spot": 0.1,
    }
    needs = tuple(need for need, chance in chances.items() if random.random() < chance)
    source = _pick(random, SOURCES)
    if room == "family":
        needs = ()  # No room is for families and step-free too. docs/results.md says so.
    return Person(
        number=number,
        room=room,
        age=age,
        language=_pick(random, SPOKEN),
        source=source,
        # Whoever is on the list was there before the evening began.
        arrives=0 if source == "waiting_list" else random.randrange(300),
        needs=needs,
        size=random.randint(2, 4) if room == "family" else 1,
        asked=source != "outreach" or random.random() < 0.5,
    )


def evening(seed: int, order: Offer = offer) -> list[Person]:
    random = Random(seed)  # noqa: S311 Nothing here is a secret.
    people = [_person(random, number) for number in range(random.randint(8, 16))]
    beds: list[tuple[int, Place]] = []
    for name, (kind, count) in ROOMS.items():
        together = kind == "family" and random.random() < 0.4  # A family room empties at once.
        moment = random.randrange(LAST) if random.random() < 0.5 else 0
        speaks = {_pick(random, SPOKEN) for _ in range(4)}
        for number in range(count):
            if kind == "family" and not together:
                continue
            free_at = moment if together else random.choice([0, random.randrange(LAST)])
            if together or random.random() < 0.3:
                place = Place(
                    bed=f"{name}-{number}", label=f"{name}-{number}", room=name, room_name=name,
                    site="here", kind=kind, bunk=("lower", "upper")[number % 2],
                    quiet=number == count - 1, same_language=" ".join(speaks),
                )  # fmt: skip
                beds.append((free_at, place))
    moments = sorted({at for at, _ in beds} | {person.arrives for person in people})
    for now in moments:
        while _one_offer(now, people, beds, order):
            pass
    return people


def _one_offer(now: int, people: list[Person], beds: list[tuple[int, Place]], order: Offer) -> bool:
    """The first person who can be given a free bed gets the best one in that room."""
    waiting = {p.number: p for p in people if p.bed is None and p.arrives <= now}
    free = [place for at, place in beds if at <= now]
    for room in sorted({place.room for place in free}):
        here = [place for place in free if place.room == room]
        kind = here[0].kind
        waiters = [
            Waiter(p.number, p.fits, p.step_free, p.source, FIVE + timedelta(minutes=p.arrives))
            for p in waiting.values()
        ]
        for waiter in order(room, kind, waiters):
            person = waiting[waiter.who]
            person.asked = True  # Staff ask before they give someone a bed.
            wishes = Wishes(person.fits, person.needs, person.size)
            known = [
                replace(
                    place,
                    same_language=person.language
                    if person.language in place.same_language.split()
                    else "",
                )
                for place in here
            ]
            found = suggest(known, wishes)
            if not found:
                continue
            person.bed_at, person.bed = now, found[0].beds[0]
            taken = {place.bed for place in found[0].beds}
            beds[:] = [item for item in beds if item[1].bed not in taken]
            return True
    return False


@dataclass(frozen=True)
class Result:
    people: int
    got_a_bed: float
    minutes: float  # Median wait of those who got one
    needs_met: float  # Of those who got one


def compare(people: list[Person], group: Callable[[Person], str]) -> dict[str, Result]:
    groups: dict[str, list[Person]] = {}
    for person in people:
        groups.setdefault(group(person), []).append(person)
    results = {}
    for name, members in sorted(groups.items()):
        lucky = [person for person in members if person.bed is not None]
        waits = [person.bed_at - person.arrives for person in lucky]
        results[name] = Result(
            people=len(members),
            got_a_bed=len(lucky) / len(members),
            minutes=median(waits) if waits else 0,
            needs_met=sum(person.needs_met for person in lucky) / max(len(lucky), 1),
        )
    return results
