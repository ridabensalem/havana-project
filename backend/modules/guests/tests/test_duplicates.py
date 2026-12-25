import pytest

from modules.guests.duplicates import Person, reasons


@pytest.mark.parametrize(
    ("new", "known", "found"),
    [
        (("Sami", 1985), ("Samy", 1984), ["name_sounds_the_same", "birth_year_close"]),
        (("Sami", 1985), ("sámi", 1985), ["name_same", "birth_year_same"]),
        (("Sami", None), ("Samy", 1984), ["name_sounds_the_same"]),
        (("Khaled", None), ("Khalid", None), ["name_similar"]),
        (("سامي", None), ("Sami", None), ["name_sounds_the_same"]),
        (("Иван", None), ("Ivan", None), ["name_same"]),
        (("Philip", None), ("Filip", None), ["name_sounds_the_same"]),
        # Same name, but clearly another age.
        (("Sami", 1985), ("Sami", 1960), []),
        (("Sam", None), ("Kim", None), []),
        (("Mina", None), ("Nina", None), []),
        (("Emre", None), ("Emil", None), []),
        (("", None), ("", None), []),
    ],
)
def test_reasons(new, known, found):
    def person(facts):
        return Person(names=(facts[0],), birth_year=facts[1])

    assert reasons(person(new), person(known)) == found


def test_an_earlier_or_legal_name_counts_too():
    known = Person(names=("Big Ben", "Samy"), birth_year=None)
    assert reasons(Person(names=("Sami",), birth_year=None), known) == ["name_sounds_the_same"]
