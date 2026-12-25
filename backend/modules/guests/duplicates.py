"""Could these two records be one person? A plain function with visible reasons.

This is the simple version. Step 14 improves it and keeps the same inputs and outputs.
Only a person decides. See `merge` in services.py.
"""

import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

YEARS_CLOSE = 3
SIMILAR = 0.8
SHORTEST_SIMILAR = 5

# ruff: noqa: RUF001  The table below is about letters that look alike.
_LETTERS = str.maketrans(
    {
        **dict(
            zip(
                "ابتجدرزسصشطظعغفقكلمنهوي",
                "a b t j d r z s s sh t z a gh f q k l m n h w y".split(),
                strict=True,
            )
        ),
        **{"ث": "th", "ح": "h", "خ": "kh", "ذ": "dh", "ض": "d", "ة": "a", "ى": "a", "ء": ""},
        **{"پ": "p", "چ": "ch", "ژ": "zh", "گ": "g", "ک": "k", "ی": "y"},
        **dict(zip("абвгдезиклмнопрстуфы", "abvgdeziklmnoprstufy", strict=True)),
        **{"ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ь": ""},
        **{"э": "e", "ю": "yu", "я": "ya", "і": "i", "ß": "ss", "ø": "o", "ł": "l", "ı": "i"},
    }
)
_SOUNDS = (
    ("ph", "f"), ("ck", "k"), ("kh", "k"), ("ou", "u"), ("oo", "u"), ("ee", "i"),
    ("ie", "i"), ("y", "i"), ("w", "v"), ("q", "k"), ("c", "k"), ("z", "s"),
)  # fmt: skip


@dataclass(frozen=True)
class Person:
    # The nickname, earlier nicknames and the legal name, as far as they are known.
    names: tuple[str, ...]
    birth_year: int | None


@lru_cache(maxsize=100_000)
def spelled(name: str) -> str:
    """Small Latin letters without accents, from any of the alphabets above."""
    plain = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(letter for letter in plain if not unicodedata.combining(letter))
    return "".join(letter for letter in plain.translate(_LETTERS) if letter.isalnum())


@lru_cache(maxsize=100_000)
def sound(name: str) -> str:
    text = spelled(name)
    for written, heard in _SOUNDS:
        text = text.replace(written, heard)
    return "".join(b for a, b in zip(" " + text, text, strict=False) if a != b)


def _name_reason(a: str, b: str) -> str | None:
    one, two = spelled(a), spelled(b)
    if not one or not two:
        return None
    if one == two:
        return "name_same"
    if sound(a) == sound(b):
        return "name_sounds_the_same"
    if min(len(one), len(two)) < SHORTEST_SIMILAR:
        return None
    alike = SequenceMatcher(None, one, two)
    # The first check is much cheaper and never too strict.
    if alike.quick_ratio() >= SIMILAR and alike.ratio() >= SIMILAR:
        return "name_similar"
    return None


STRENGTH = ("name_same", "name_sounds_the_same", "name_similar")


def reasons(new: Person, known: Person) -> list[str]:
    """Why this may be the same person. Empty if it probably is not."""
    apart = None
    if new.birth_year and known.birth_year:
        apart = abs(new.birth_year - known.birth_year)
        if apart > YEARS_CLOSE:
            return []
    found = {_name_reason(a, b) for a in new.names for b in known.names}
    name = next((reason for reason in STRENGTH if reason in found), None)
    if name is None:
        return []
    if apart is None:
        return [name]
    return [name, "birth_year_same" if apart == 0 else "birth_year_close"]
