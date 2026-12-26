import pytest

from modules.guests.duplicates import Person, reasons


@pytest.mark.parametrize(
    ("new", "known", "found"),
    [
        (("Sami", 1985), ("Samy", 1984), ["name_sounds_the_same", "birth_year_close"]),
        (("Sami", 1985), ("sámi", 1985), ["name_same", "birth_year_same"]),
        (("Sami", None), ("Samy", 1984), ["name_sounds_the_same"]),
        (("Khaled", None), ("Khalid", None), ["name_sounds_the_same"]),
        (("سامي", None), ("Sami", None), ["name_sounds_the_same"]),
        (("Иван", None), ("Ivan", None), ["name_same"]),
        (("Philip", None), ("Filip", None), ["name_sounds_the_same"]),
        (("محمد", None), ("Muhammad", None), ["name_sounds_the_same"]),
        (("Дмитрий", None), ("Dmitri", None), ["name_sounds_the_same"]),
        (("Benjamin", 1982), ("Benjmain", 1982), ["name_similar", "birth_year_same"]),
        (("Robert", None), ("Bob", None), ["name_similar"]),
        (("Ada Winter", None), ("Winter Ada", None), ["name_same"]),
        (("Abdul Rahman", None), ("Abderrahman", None), ["name_sounds_the_same"]),
        # A part of a name says little without the year.
        (("Ada Winter", 1975), ("Ada", 1975), ["name_similar", "birth_year_same"]),
        (("Ada Winter", None), ("Ada", None), []),
        (("Samir", 1985), ("Samira", 1985), []),
        (("سمير", 1985), ("Samira", 1985), []),
        (("Samir", 1985), ("Sami", 1985), []),
        (("محمد", None), ("محمود", None), []),
        (("12", None), ("!!", None), []),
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
