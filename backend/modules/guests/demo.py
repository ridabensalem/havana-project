"""The invented guests and households in design/demo-data.json."""

from typing import Any

from django.utils.text import slugify

from modules.core.demo import demo_id
from modules.guests.models import Guest, Household


def seed(data: dict[str, Any]) -> None:
    organisation = demo_id("organisation", slugify(data["organisation"]))
    # Also removes guests that visitors of the demo added.
    Guest.objects.filter(organisation_id=organisation).delete()
    Household.objects.filter(organisation_id=organisation).delete()

    harbour = data["harbour_street"]
    names = [entry["guest"] for entry in harbour["waiting"] if "guest" in entry]
    for room in harbour["rooms"]:
        if room["name"] != "Room 3":  # One household of four
            for bed in room["beds"].values():
                name = bed if isinstance(bed, str) else bed.get("guest")
                names += [name] if name else []
    Guest.objects.bulk_create(
        Guest(id=demo_id("guest", name), organisation_id=organisation, nickname=name)
        for name in names
    )
    for name, adults, children in [("Noor", 2, 2), ("The Haddad family", 2, 1)]:
        Household.objects.create(
            id=demo_id("household", name),
            organisation_id=organisation,
            name=name,
            adults=adults,
            children=children,
        )
