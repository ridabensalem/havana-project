"""What a phone sends, and what a shelter answers.

A queue can arrive late, twice, in parts and in another order. Each action names itself, the
version that it changed and the unsent actions before it. So the result is always the same.
See docs/decisions/0013-outreach-offline.md.
"""

from collections.abc import Collection, Mapping, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import IntegrityError, connection, transaction
from django.http import Http404

from modules.access.api import Actor, Role, record
from modules.beds import api as beds
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.guests import api as guests
from modules.outreach.models import ActionKind, BedAsk, Contact, SyncAction, Team
from modules.outreach.selectors import my_team, version_shown
from modules.outreach.serializers import AskAgainSerializer, ContactActionSerializer

WORDS = ("name", "place", "gave", "wants_bed")


class _NotAcceptedError(Exception):
    """A record that this phone must change before it can be saved."""


def sync(actor: Actor, actions: Sequence[Any]) -> list[dict[str, Any]]:
    """One answer for each action, in the same order. A refused one does not stop the others."""
    with connection.cursor() as cursor:
        # The same phone may send again while its first try is still on its way.
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [actor.staff_id])
    checked = [_checked(raw) for raw in actions]
    wanted = {item["contact"] for item in checked if isinstance(item, dict)}
    # Always in the same order, so that two phones never wait for each other.
    list(Contact.objects.select_for_update().filter(pk__in=wanted).order_by("pk"))
    return [_answer(actor, raw, item) for raw, item in zip(actions, checked, strict=True)]


def note_seen() -> None:
    """The phone of this team has a connection. Once a minute is enough."""
    team, now = my_team(), clock.now()
    if team:
        with rls.system():
            Team.objects.filter(pk=team.pk).exclude(seen_at__gt=now - timedelta(minutes=1)).update(
                seen_at=now
            )


def _checked(raw: Any) -> dict[str, Any] | str:
    """The action, or the reason why it cannot be saved."""
    kind = raw.get("kind") if isinstance(raw, Mapping) else None
    kinds = {ActionKind.CONTACT: ContactActionSerializer, ActionKind.ASK_AGAIN: AskAgainSerializer}
    if not isinstance(kind, str) or kind not in kinds:
        return "not_understood"
    form = kinds[ActionKind(kind)](data=raw)
    if form.is_valid():
        return dict(form.validated_data)
    for field in ("name", "place"):
        codes = {error.code for error in form.errors.get(field, [])}
        if "max_length" in codes:
            return "too_long"
        if codes & {"blank", "required", "null"}:
            return f"{field}_missing"
    return "not_understood"


def _answer(actor: Actor, raw: Any, action: dict[str, Any] | str) -> dict[str, Any]:
    result, current, problem = "rejected", None, None
    if isinstance(action, str):
        problem = action
    else:
        try:
            with transaction.atomic():
                result, current = _save(actor, action)
        except _NotAcceptedError as error:
            problem = str(error)
    number = raw.get("id") if isinstance(raw, Mapping) else None
    return {
        "id": str(number) if number else None,
        "result": result,
        "problem": problem,
        "current": current,
    }


def _save(actor: Actor, action: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    known = SyncAction.objects.select_related("contact").filter(pk=action["id"]).first()
    if known:
        if str(known.staff_id) != actor.staff_id or known.contact_id != action["contact"]:
            raise _NotAcceptedError("not_yours")
        if known.result == "conflict" and known.settled_by is None:
            return "conflict", version_shown(known.contact)
        return "already_applied", None
    contact = Contact.objects.filter(pk=action["contact"]).first()
    if action["kind"] == ActionKind.ASK_AGAIN:
        return _ask_again(actor, contact, action)
    if contact is None:
        contact = _first(actor, action)
        _store(actor, contact, action, "applied")
        _follow(actor, contact, wanted=False, before=contact.name)
        return "applied", None

    before = set(action["before"])
    contact.actions.filter(pk__in=before, result="conflict", settled_by=None).update(
        settled_by=action["id"]
    )
    if contact.version == action["base"] or contact.version in before:
        _store(actor, contact, action, "applied")
        wanted, name = contact.wants_bed, contact.name
        for word in WORDS:
            setattr(contact, word, action[word])
        contact.version = action["id"]
        contact.changed_by, contact.changed_at = UUID(actor.staff_id), clock.now()
        contact.save()
        _follow(actor, contact, wanted=wanted, before=name)
        return "applied", None
    if contact.actions.filter(before__contains=[action["id"]]).exists():
        # It comes after a later one that includes it. It belongs in the history only.
        _store(actor, contact, action, "applied")
        return "applied", None
    _store(actor, contact, action, "conflict")
    return "conflict", version_shown(contact)


def _first(actor: Actor, action: dict[str, Any]) -> Contact:
    team = my_team()
    organisation = next(
        held.organisation_id for held in actor.held if held.role == Role.OUTREACH_WORKER
    )
    now = clock.now()
    try:
        with transaction.atomic():
            return Contact.objects.create(
                id=action["contact"],
                organisation_id=team.organisation_id if team else organisation,
                team=team,
                made_by=actor.staff_id,
                met_at=min(action["met_at"], now),
                version=action["id"],
                changed_by=actor.staff_id,
                changed_at=now,
                **{word: action[word] for word in WORDS},
            )
    except IntegrityError:
        # Someone else has a record with this id. Say no more than that.
        raise _NotAcceptedError("not_yours") from None


def _store(actor: Actor, contact: Contact, action: dict[str, Any], result: str) -> None:
    now = clock.now()
    try:
        with transaction.atomic():
            SyncAction.objects.create(
                id=action["id"],
                contact=contact,
                staff_id=actor.staff_id,
                kind=action["kind"],
                number=action["number"],
                at=min(action["at"], now),
                received_at=now,
                base=action.get("base"),
                before=action.get("before", []),
                result=result,
                **{word: action[word] for word in WORDS if word in action},
            )
    except IntegrityError:
        raise _NotAcceptedError("not_yours") from None


def _ask_again(
    actor: Actor, contact: Contact | None, action: dict[str, Any]
) -> tuple[str, dict[str, Any] | None]:
    if contact is None:
        raise _NotAcceptedError("not_yours")
    _store(actor, contact, action, "applied")
    if contact.wants_bed:
        _ask(actor, contact)
    return "applied", None


def _follow(actor: Actor, contact: Contact, *, wanted: bool, before: str) -> None:
    """What a change means for the shelters."""
    if contact.guest_id and contact.name != before:
        with rls.system():
            guests.rename_guest(contact.guest_id, before, contact.name)
    if contact.wants_bed and not wanted:
        _ask(actor, contact)
    elif wanted and not contact.wants_bed:
        contact.asked_at = None
        contact.save(update_fields=["asked_at"])
        with rls.system():
            contact.asks.all().delete()
            if contact.guest_id:
                beds.stop_asking(contact.guest_id)
        _record("bed_request_ended", actor, contact)
    elif contact.wants_bed:
        with rls.system():
            contact.asks.update(name=contact.name, place=contact.place)


def _ask(actor: Actor, contact: Contact) -> None:
    """Every shelter hears it, except one with a secret address. The first held bed answers."""
    open_sites = {
        site.id: site
        for held in actor.held
        if held.role == Role.OUTREACH_WORKER
        and held.organisation_id == str(contact.organisation_id)
        for site in held.sites
        if not site.protected
    }
    now = clock.now()
    with rls.system():
        if contact.guest_id is None:
            # Only a nickname. Nobody has asked for consent yet.
            contact.guest_id = guests.create_guest(
                contact.organisation_id, {"nickname": contact.name}
            )
            _record("guest_registered", actor, contact)
        elif beds.who_has_a_bed([contact.guest_id], now):
            return
        contact.asked_at = now
        contact.bed_before = beds.last_bed(contact.guest_id)
        contact.save(update_fields=["guest", "asked_at", "bed_before"])
        beds.ask_for_bed(contact.guest_id, sorted(open_sites))
        for site_id in sorted(open_sites):
            BedAsk.objects.update_or_create(
                contact=contact,
                site_id=site_id,
                defaults={
                    "guest_id": contact.guest_id,
                    "team_name": contact.team.name if contact.team else "",
                    "name": contact.name,
                    "place": contact.place,
                    "met_at": contact.met_at,
                    "asked_at": now,
                    "declined_at": None,
                    "declined_by": None,
                },
            )
    _record("bed_asked_for", actor, contact)


def _record(action: str, actor: Actor, contact: Contact) -> None:
    record(
        action,
        organisation_id=contact.organisation_id,
        staff_id=actor.staff_id,
        guest_id=contact.guest_id,
    )


def no_bed(actor: Actor, ask_id: UUID) -> None:
    """One shelter has no bed tonight. Repeating it changes nothing."""
    ask = (
        BedAsk.objects.select_related("site")
        .select_for_update(of=("self",))
        .filter(pk=ask_id, site_id__in=actor.site_ids(*beds.BED_ROLES))
        .first()
    )
    if ask is None:
        raise Http404
    if ask.declined_at:
        return
    with rls.system():
        if beds.who_has_a_bed([ask.guest_id], clock.now()):
            raise ApiError("changed_meanwhile", "This changed. Look again.", status=409)
        beds.refuse(ask.guest_id, ask.site_id)
    ask.declined_at, ask.declined_by = clock.now(), UUID(actor.staff_id)
    ask.save(update_fields=["declined_at", "declined_by"])
    record(
        "bed_request_refused",
        organisation_id=ask.site.organisation_id,
        site_id=ask.site_id,
        staff_id=actor.staff_id,
        guest_id=ask.guest_id,
    )


def forget(guest_ids: Collection[UUID]) -> None:
    """Everything that outreach wrote about these guests. Call it as the system."""
    Contact.objects.filter(guest_id__in=guest_ids).delete()


def forget_before(organisation_id: str, moment: Any) -> None:
    """People who never asked for a bed have no guest record that could end. Only the system."""
    Contact.objects.filter(
        organisation_id=organisation_id, guest=None, changed_at__lt=moment
    ).delete()
