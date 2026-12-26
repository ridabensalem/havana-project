"""A guest asks what we know about them, or asks us to delete it.

The manager of the shelter does it. The views have checked the role. The system reads and
deletes, because the records of one guest can be at several shelters.
"""

from typing import Any
from uuid import UUID

from django.http import Http404

from modules.access.api import Actor, SiteName, other_sites, record
from modules.beds import api as beds
from modules.cases import api as cases
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.guests import api as guests
from modules.outreach import api as outreach
from modules.records.keeping import delete as delete_records

FOUND_AT_MOST = 10


def find(site: SiteName, text: str) -> dict[str, Any]:
    """Only guests who are or were at this shelter."""
    with rls.system():
        names = guests.search(site.organisation_id, text)
        here = beds.find_here(site, names)
    rows = [
        {
            "id": item.who_id,
            "name": names[item.who_id],
            "is_family": item.is_household,
            "bed": item.bed,
            "since": item.since,
            "last_night": item.last_night,
        }
        for item in here
    ]
    rows.sort(key=lambda row: (str(row["name"]).casefold() != text.casefold(), str(row["name"])))
    return {"found": rows[:FOUND_AT_MOST], "more": len(rows) > FOUND_AT_MOST}


def _name(site: SiteName, who_id: UUID) -> str:
    name = guests.name_of(site.organisation_id, who_id)
    if name is None or not beds.find_here(site, [who_id]):
        raise Http404
    return name


def copy(actor: Actor, site: SiteName, who_id: UUID) -> dict[str, Any]:
    """What this shelter may know. Nothing says that a guest was at a protected shelter."""
    with rls.system():
        name = _name(site, who_id)
        ids = guests.with_members(who_id)
        open_sites = [site, *(item for item in other_sites(site.id) if not item.protected)]
        answer = {
            "made_at": clock.now(),
            "timezone": site.timezone,
            "name": name,
            "people": guests.answers(ids),
            "stays": beds.stays_of(ids, open_sites),
            "met": outreach.met(ids),
            "plans": cases.plans_of(ids, open_sites),
        }
    _note("guest_data_copied", actor, site, who_id)
    return answer


def delete(actor: Actor, site: SiteName, who_id: UUID, typed: str) -> None:
    with rls.system():
        name = _name(site, who_id)
        if typed.strip().casefold() != name.casefold():
            raise ApiError("wrong_name", "This is not the name of the guest.")
        ids = guests.with_members(who_id)
        if beds.sleeps_somewhere(ids):
            here = any(item.bed for item in beds.find_here(site, ids))
            code = "sleeps_here" if here else "not_now"
            raise ApiError(code, "This guest has a bed now.", status=409)
        delete_records(
            site.organisation_id, (site, *other_sites(site.id)), frozenset(ids), frozenset()
        )
    _note("guest_deleted_on_request", actor, site, who_id)


def _note(action: str, actor: Actor, site: SiteName, who_id: UUID) -> None:
    record(
        action,
        organisation_id=site.organisation_id,
        site_id=site.id,
        staff_id=actor.staff_id,
        guest_id=who_id,
    )
