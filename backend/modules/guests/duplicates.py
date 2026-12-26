"""Could these two records be one person? A plain function with visible reasons.

Only a person decides. See `merge` in services.py. docs/results.md says how often this is
right, and where it is not.
"""

# ruff: noqa: RUF001  This file is about letters that look alike.

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from itertools import permutations, product

YEARS_CLOSE = 3
# A similar name says less, so the years must be closer.
YEARS_CLOSE_IF_SIMILAR = 2
YEARS_CLOSE_IF_PART = 1
SHORTEST_TYPO = 5
PARTS_AT_MOST = 4
# Add one after every change to a rule or a key. Then all keys are made again.
KEYS_VERSION = 1
STRENGTH = ("name_same", "name_sounds_the_same", "name_similar")

_CYRILLIC = {
    **dict(zip("абвгґдезиіклмнопрстуфыў", "abvggdeziiklmnoprstufiv", strict=True)),
    **{"ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ь": ""},
    **{"э": "e", "ю": "yu", "я": "ya", "є": "ye", "ё": "yo", "й": "y", "ї": "yi"},
}
_GREEK = {
    **dict(zip("αβγδεζηικλμνοπρσςτυφω", "avgdeziiklmnoprsstifo", strict=True)),
    **{"θ": "th", "ξ": "x", "χ": "ch", "ψ": "ps"},
}
_OTHER = {"ß": "ss", "ø": "o", "ł": "l", "ı": "i", "đ": "d", "æ": "ae", "œ": "oe"}
_LATIN = str.maketrans({**_CYRILLIC, **_GREEK, **_OTHER})
_ONE_ARABIC = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ک": "ك", "ی": "ي", "ى": "ي", "ة": "ه", "ـ": ""}
)
# Arabic mostly leaves out short vowels. So each letter is a pattern for the Latin sounds.
_V = "[AEIU]*"
_ARABIC = {
    **{"ب": "b", "ت": "t", "ث": "[ts]", "ج": "[jg]", "ح": "h", "خ": "[kh]", "د": "d"},
    **{"ذ": "[ds]", "ر": "r", "ز": "s", "س": "s", "ش": "x", "ص": "s", "ض": "[ds]", "ط": "t"},
    **{"ظ": "[ds]", "غ": "g", "ف": "f", "ق": "[kg]", "ك": "k", "ل": "l", "م": "m", "ن": "n"},
    **{"ه": "h?", "پ": "p", "چ": "x", "ژ": "j", "گ": "g", "ع": "", "ء": "", "ئ": "", "ؤ": ""},
}

# Letters that several languages write or say differently. Each may stand for several sounds.
_HEARD: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("shch", ("x",)), ("sch", ("x",)), ("tch", ("x",)), ("sh", ("x",)), ("ch", ("x", "k", "h")),
    ("dj", ("j",)), ("zh", ("j",)), ("kh", ("k", "h")), ("gh", ("g",)), ("ph", ("f",)),
    ("th", ("t",)), ("dh", ("d",)), ("ck", ("k",)), ("ks", ("ks",)), ("x", ("ks", "x")),
    ("j", ("j", "y")), ("q", ("k",)), ("c", ("k",)), ("z", ("s",)), ("w", ("v", "")),
)  # fmt: skip
_AT_THE_START = (("ge", ("j", "g")), ("gi", ("j", "g", "y")), ("ga", ("g", "j")))
_AT_MOST_WAYS = 16

# The usual short forms. Only what people commonly know, so rare ones are missed.
_SHORT_FORMS = """
alexander alexandra sasha sascha alex sandra sandro xander shura
robert bob bobby rob robbie bert
william bill billy will willy liam
elizabeth liz lizzy beth betty lisa elsa
catherine katherine ekaterina katarina kate katie katya kathy kati
michael mikhail mike mick mischa misha
mohammed momo hamoudi hamudi mo
fernando nando
ferdinand ferdi nando
benjamin ben benny
benedict ben
thomas tom tommy
richard rick dick ricky
edward ed eddie ted ned
james jim jimmy jamie
john jack johnny
johannes hans hannes
joseph jo joe josef sepp pepe
jose pepe
francisco paco pancho
ivan vanya
vladimir vova volodya
volodymyr vova volodya
dmitri dima mitya
sergei seryozha serge
nikolai kolya niko
pyotr petya
natalia natasha nata
tatiana tanya
maria masha marusya
anastasia nastya stacy
evgeni zhenya
yevgenia zhenya
yuri yura
margaret maggie peggy meg greta
anthony tony
andrew andy drew
daniel dan danny
samuel sam sammy
matthew matt
christopher chris kit
christina chris tina
susanna susan sue
victoria vicky vika
abdullah abdu abdul
ibrahim ibo brahim
mustafa mus
""".split("\n")


@dataclass(frozen=True)
class Person:
    # The nickname, earlier nicknames and the legal name, as far as they are known.
    names: tuple[str, ...]
    birth_year: int | None


def _plain(name: str) -> str:
    text = unicodedata.normalize("NFC", name.casefold()).translate(_LATIN)
    text = "".join(one for one in unicodedata.normalize("NFKD", text) if _is_base(one))
    return text.translate(_LATIN).translate(_ONE_ARABIC)


def _is_base(letter: str) -> bool:
    return not unicodedata.combining(letter)


@lru_cache(maxsize=100_000)
def _parts(name: str) -> tuple[str, ...]:
    """ "Yara al-Amin" is yara and amin. "Abdul Rahman" is one name, and so is عبد الله."""
    text = re.sub(r"\babd[aeiou]?l?[\s-]?(?=\w{3})", "abd", _plain(name))
    text = re.sub(r"\bعبد\s?ال", "عبد", text)
    text = re.sub(r"\b(al|el)[\s-]+(?=\w)|\bال(?=\w{3})", "", text)
    text = text.replace("'", "").replace("’", "")
    return tuple(re.findall(r"[^\W_]+", text))


def spelled(name: str) -> str:
    """Small letters without accents. Cyrillic and Greek become Latin."""
    return "".join(_parts(name))


def _is_arabic(text: str) -> bool:
    return any("\u0600" <= letter <= "\u06ff" for letter in text)


def _vowels(run: str) -> str:
    """A run of vowels as one sound, because "ei", "ai" and "ay" are the same in names."""
    if run[:2] in ("ai", "ay", "ei", "ey"):
        return "E" + ("A" if run[2:].strip("iye") else "")
    first = {"a": "A", "e": "E", "i": "I", "y": "I", "o": "U", "u": "U"}[run[0]]
    if run in ("ee", "ie"):
        return "I"
    return first + ("A" if first == "I" and run[-1] in "ae" else "")


@lru_cache(maxsize=100_000)
def _sounds(part: str) -> frozenset[str]:
    """The ways to say a name. Small letters are consonants, large ones vowels."""
    ways = [""]
    rest = re.sub(r"^(ye|je)(?=\w{3})", "e", part)
    at_the_start = True
    while rest:
        rules = (*_AT_THE_START, *_HEARD) if at_the_start else _HEARD
        found = next((rule for rule in rules if rest.startswith(rule[0])), None)
        written, heard = found or (rest[0], (rest[0],))
        rest = rest[1 if written in ("ge", "gi", "ga") else len(written) :]
        ways = [way + one for way, one in product(ways, heard)][:_AT_MOST_WAYS]
        at_the_start = False
    return frozenset(_finish(way) for way in ways)


def _finish(way: str) -> str:
    text = re.sub(r"(.)\1+", lambda match: match[0][:2] if match[1] in "aeiouy" else match[1], way)
    text = re.sub(r"(?<=[aeiouy])h$", "", text)
    return re.sub(r"[aeiouy]+", lambda match: _vowels(match[0]), text)


@lru_cache(maxsize=100_000)
def _arabic_pattern(part: str) -> re.Pattern[str]:
    pattern = ""
    for place, letter in enumerate(part):
        first, last = place == 0, place == len(part) - 1
        if letter == "ا":
            pattern += "[AEIU]+" if first else "[AE]+"
        elif letter == "و":
            pattern += "v" + _V if first else f"(U|{_V}v){_V}"
        elif letter == "ي":
            pattern += "[IEA]+" if last else f"[IE]{_V}"
        elif letter == "ه" and last:
            pattern += "([AE]+|h)?"
        else:
            pattern += ("[AEIU]+" if first and letter == "ع" else _ARABIC.get(letter, "")) + (
                "" if last else _V
            )
    return re.compile(pattern)


def _bones(sound: str) -> str:
    return re.sub(r"[A-Z]", "", sound)


def _vowels_agree(one: str, two: str) -> bool:
    """ "Hussein" and "Husain" agree. In a short name one vowel makes another name."""
    if one == two:
        return True
    if len(_bones(one)) < 3 or len(one) != len(two):
        return False
    return all(a == b or {a, b} in ({"A", "E"}, {"E", "I"}) for a, b in zip(one, two, strict=True))


def _sounds_alike(one: str, two: str) -> bool:
    if _is_arabic(one) != _is_arabic(two):
        arabic, latin = (one, two) if _is_arabic(one) else (two, one)
        pattern = _arabic_pattern(arabic)
        return any(pattern.fullmatch(way) for way in _sounds(latin))
    if _is_arabic(one):
        return one == two
    return any(_vowels_agree(a, b) for a in _sounds(one) for b in _sounds(two))


def _letters(part: str) -> str:
    """For slips of the hand: double letters are one."""
    text = part.replace("ck", "k").replace("ph", "f").replace("x", "ks").replace("y", "i")
    return re.sub(r"(.)\1", r"\1", text)


def _is_slip(one: str, two: str) -> bool:
    """One letter missing, or two letters turned around."""
    a, b = sorted((_letters(one), _letters(two)), key=len)
    if len(a) < SHORTEST_TYPO - 1 or len(b) < SHORTEST_TYPO or a[0] != b[0]:
        return False
    if a.endswith("a") != b.endswith("a"):  # Samir and Samira are two people.
        return False
    if len(a) == len(b):
        wrong = [n for n in range(len(a)) if a[n] != b[n]]
        return (
            len(wrong) == 2
            and wrong[1] == wrong[0] + 1
            and a[wrong[0]] == b[wrong[1]]
            and (a[wrong[1]] == b[wrong[0]])
        )
    # Sami and Samir are two people, and a missing long vowel makes another name in Arabic.
    if len(b) != len(a) + 1 or _is_arabic(a) or _is_arabic(b):
        return False
    return any(b[:n] + b[n + 1 :] == a for n in range(len(b) - 1))


@lru_cache(maxsize=1)
def _families() -> dict[str, frozenset[int]]:
    """Every way to say a short form or its long name, and the lines where it stands."""
    lines: dict[str, set[int]] = {}
    for number, line in enumerate(_SHORT_FORMS):
        for name in line.split():
            for way in _sounds(name):
                lines.setdefault(way, set()).add(number)
    return {way: frozenset(found) for way, found in lines.items()}


@lru_cache(maxsize=100_000)
def _family(part: str) -> frozenset[int]:
    known = _families()
    if _is_arabic(part):
        pattern = _arabic_pattern(part)
        return frozenset(n for way, found in known.items() if pattern.fullmatch(way) for n in found)
    return frozenset(n for way in _sounds(part) for n in known.get(way, ()))


def _part_reason(one: str, two: str) -> str | None:
    if one == two:
        return "name_same"
    if _sounds_alike(one, two):
        return "name_sounds_the_same"
    if _is_slip(one, two) or _family(one) & _family(two):
        return "name_similar"
    return None


def _is_initial(one: str, two: str) -> bool:
    return min(len(one), len(two)) == 1 and one[0] == two[0]


def _weakest(found: list[str]) -> str:
    return max(found, key=STRENGTH.index)


@lru_cache(maxsize=100_000)
def _name_reason(a: str, b: str) -> tuple[str | None, bool]:
    """The reason, and whether only a part of the name is the same."""
    one, two = sorted((_parts(a), _parts(b)), key=len)
    if not one:
        return None, False
    whole = _part_reason("".join(one), "".join(two))
    if whole:
        return whole, False
    if len(two) == 1 or len(two) > PARTS_AT_MOST:
        return None, False
    for order in permutations(two, len(one)):
        found = [_part_reason(x, y) for x, y in zip(one, order, strict=True)]
        real = [reason for reason in found if reason]
        short = [_is_initial(x, y) for x, y in zip(one, order, strict=True)]
        if not real or not all(reason or short[n] for n, reason in enumerate(found)):
            continue
        if len(one) == len(two):
            return (_weakest(real) if len(real) == len(found) else "name_similar"), False
        if _weakest(real) != "name_similar":
            return "name_similar", True
    return None, False


def reasons(new: Person, known: Person) -> list[str]:
    """Why this may be the same person. Empty if it probably is not."""
    apart = None
    if new.birth_year and known.birth_year:
        apart = abs(new.birth_year - known.birth_year)
        if apart > YEARS_CLOSE:
            return []
    found = set()
    for a in new.names:
        for b in known.names:
            reason, only_a_part = _name_reason(a, b)
            # Many people are called Omar. A part of a name needs the year as well.
            if only_a_part and (apart is None or apart > YEARS_CLOSE_IF_PART):
                continue
            if reason == "name_similar" and (apart or 0) > YEARS_CLOSE_IF_SIMILAR:
                continue
            found.add(reason)
    name = next((reason for reason in STRENGTH if reason in found), None)
    if name is None:
        return []
    if apart is None:
        return [name]
    return [name, "birth_year_same" if apart == 0 else "birth_year_close"]


def _bones_of_arabic(part: str) -> set[str]:
    """Every consonant row that the pattern of this name allows."""
    ways = {""}
    for place, letter in enumerate(part):
        written = _ARABIC.get(letter, "")
        choices = [""] if letter in "اي" else list(written.strip("[]?"))
        if letter == "و":
            choices = ["v"] if place == 0 else ["", "v"]
        if letter == "ه" and place == len(part) - 1:
            choices = ["", "h"]
        ways = {way + one for way in ways for one in choices or [""]}
        if len(ways) > 64:
            break
    # The sounds are compared with double letters as one.
    return {re.sub(r"(.)\1+", r"\1", way) for way in ways}


@lru_cache(maxsize=100_000)
def _keys_of_part(part: str) -> frozenset[str]:
    bones = _bones_of_arabic(part) if _is_arabic(part) else {_bones(way) for way in _sounds(part)}
    keys = {f"s:{re.sub(r'(.)\1+', r'\1', one)}" for one in bones}
    keys |= {f"f:{number}" for number in _family(part)}
    letters = _letters(part)
    keys |= {f"t:{letters[:n] + letters[n + 1 :]}" for n in range(len(letters))}
    return frozenset(keys | {f"t:{letters}"})


def keys(names: Iterable[str]) -> list[str]:
    """Two names with a reason always share a key, so a search only has to look at those."""
    found: set[str] = set()
    for name in names:
        parts = _parts(name)
        for part in {"".join(parts), *(parts if len(parts) <= PARTS_AT_MOST else ())} - {""}:
            found |= _keys_of_part(part)
    return sorted(found)
