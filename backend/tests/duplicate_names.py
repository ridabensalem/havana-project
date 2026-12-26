"""The invented names for proof 3, split into a part to work with and a part kept unseen."""

import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from modules.guests.duplicates import Person

FILE = Path(__file__).parent / "data" / "duplicate_names.txt"
ALPHABETS = ("LATIN", "ARABIC", "CYRILLIC", "GREEK")


@dataclass(frozen=True)
class Written:
    """One record as a worker wrote it."""

    line: int
    kind: str
    name: str
    alphabet: str
    person: Person
    unseen: bool


def _is_unseen(line: str) -> bool:
    """The hash of the text decides, so nobody can choose which names stay unseen."""
    return sha256(line.encode()).digest()[0] % 5 < 2


def _alphabet(name: str) -> str:
    letter = unicodedata.name(next(one for one in name if one.isalpha()))
    return next(item for item in ALPHABETS if letter.startswith(item)).lower()


def everyone() -> list[Written]:
    found = []
    for number, line in enumerate(FILE.read_text("utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        kind, rest = line.split(maxsplit=1)
        unseen = _is_unseen(line)
        for text in rest.split("|"):
            name, year = text.strip().rsplit(maxsplit=1)
            born = None if year == "-" else int(year.removeprefix("~"))
            found.append(
                Written(number, kind, name, _alphabet(name), Person((name,), born), unseen)
            )
    return found


def part(*, unseen: bool) -> list[Written]:
    return [item for item in everyone() if item.unseen == unseen]


@dataclass(frozen=True)
class Score:
    """Pairs of records: one person written twice, or two people."""

    found: int
    missed: list[tuple[Written, Written]]
    wrong: list[tuple[Written, Written]]
    # New guests, among all, who would see at least one warning about somebody else.
    disturbed: int
    records: int

    @property
    def recall(self) -> float:
        return self.found / (self.found + len(self.missed))

    @property
    def precision(self) -> float:
        return self.found / (self.found + len(self.wrong))


def score(records: Sequence[Written], rules: Callable[[Person, Person], list[str]]) -> Score:
    found, missed, wrong = 0, [], []
    for a, b in combinations(records, 2):
        warned = bool(rules(a.person, b.person))
        if a.line != b.line:
            wrong += [(a, b)] if warned else []
        elif warned:
            found += 1
        else:
            missed.append((a, b))
    disturbed = {id(item) for pair in wrong for item in pair}
    return Score(found, missed, wrong, len(disturbed), len(records))
