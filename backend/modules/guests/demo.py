"""The invented guests and households in design/demo-data.json."""

from datetime import UTC, date, datetime, time
from typing import Any

from django.utils.text import slugify

from modules.core.demo import demo_id
from modules.guests.consent import Purpose, Recipient, end_date
from modules.guests.models import Consent, Guest, Household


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

    draft = data["drafts"]["new_guest"]
    # The design says that some guests in Room 1 speak this. It does not say who.
    Guest.objects.filter(id__in=[demo_id("guest", name) for name in ("Kofi", "Yusuf")]).update(
        speaks=draft["possible_duplicate"]["speaks"]
    )
    rosa = data["case_rosa"]
    Guest.objects.filter(id=demo_id("guest", rosa["guest"])).update(speaks=rosa["speaks"])
    known = draft["possible_duplicate"]
    earlier = Guest.objects.create(
        id=demo_id("guest", known["nickname"]),
        organisation_id=organisation,
        nickname=known["nickname"],
        birth_year=known["born_about"],
        birth_year_about=True,
        speaks=known["speaks"],
    )
    # Without this consent, staff of another shelter would not learn about the earlier stay.
    last_day = date.fromisoformat(known["last_stay"]["date"])
    Consent.objects.create(
        id=demo_id("consent", known["nickname"]),
        guest=earlier,
        purpose=Purpose.BED_AND_STAY_DATES,
        recipient=Recipient.OUR_SHELTERS,
        agreed=True,
        answered_at=datetime.combine(last_day, time(8), UTC),
        ends_on=end_date(Purpose.BED_AND_STAY_DATES, last_day),
    )
