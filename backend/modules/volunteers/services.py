"""Taking and giving back shifts, and publishing them.

A visitor gives a name and an email. Nothing is theirs until they press the link in the email.
So nobody can take a shift for someone else, or find out who volunteers.
"""

import hashlib
import secrets
from collections.abc import Collection, Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.db.models import Max
from django.http import Http404
from django.utils.text import slugify
from rest_framework.serializers import ValidationError

from modules.access.api import Actor, SiteName
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.volunteers import selectors
from modules.volunteers.emails import EMAILS
from modules.volunteers.models import HeldSkill, Language, Link, Outcome, Shift, Signup, Volunteer
from modules.volunteers.tasks import send_email

LINK_LASTS = timedelta(hours=1)
KEEP_FOR = timedelta(days=30)
EMAILS_PER_HOUR = 3
OLD_LINK = ApiError("old_link", "This link does not work any more.", status=404)


def _fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _email(to: str, subject: str, text: str) -> None:
    transaction.on_commit(lambda: send_email.delay(to, subject, text))


def can_email() -> bool:
    return bool(settings.EMAIL_HOST) and not settings.DEMO_MODE


def _send_link(email: str, subject: str, text: str, language: str, **more: Any) -> str | None:
    """Email a link. Only the demo, which has no mail server, answers with it."""
    now = clock.now()
    recent = Link.objects.filter(
        email=email, created_at__gt=now - LINK_LASTS, is_offer=False
    ).count()
    is_offer = more.get("is_offer", False)
    if not settings.DEMO_MODE and not is_offer and recent >= EMAILS_PER_HOUR:
        return None  # The visitor sees the same answer, and nobody's mailbox fills up.
    key = secrets.token_urlsafe(24)
    Link.objects.create(
        fingerprint=_fingerprint(key), email=email, language=language, created_at=now, **more
    )
    start = "" if language == Language.ENGLISH else f"/{language}"
    address = f"{start}/my-shifts#{key}"
    if settings.DEMO_MODE:
        return address
    # The link goes in first. A manager typed the name of the shift, and it could hold "{link}".
    text = text.replace("{link}", settings.PUBLIC_URL + address)
    shift = more.get("shift")
    _email(email, subject, text.replace("{shift}", shift.name) if shift else text)
    return None


def _need_email() -> None:
    if not settings.DEMO_MODE and not can_email():
        raise ApiError("no_email", "We cannot send emails now. Please call us.", status=409)


def ask_for_shift(body: Mapping[str, Any]) -> dict[str, Any]:
    shift = selectors.public_shift(body["shift"])
    if shift.skill and not body["has_skill"]:
        raise ApiError("skill_needed", "This shift needs a certificate or a licence.")
    if shift.places_left <= 0:  # type: ignore[attr-defined]
        raise ApiError("full", "This shift has enough people.", status=409)
    _need_email()
    texts = EMAILS[body["language"]]
    email = body["email"].lower()
    link = _send_link(
        email,
        texts.shift_subject,
        texts.shift_text,
        body["language"],
        name=body["name"],
        shift=shift,
        has_skill=body["has_skill"],
    )
    return {"link": link}


def ask_for_link(email: str, language: str) -> dict[str, Any]:
    """The answer is the same if we do not know this address."""
    _need_email()
    email = email.lower()
    if not Volunteer.objects.filter(email=email).exists():
        return {"link": None}
    texts = EMAILS[language]
    return {"link": _send_link(email, texts.own_subject, texts.own_text, language)}


def _take(shift_id: UUID, volunteer: Volunteer) -> Outcome:
    """The shift is locked, so two people never get the last place."""
    shift = Shift.objects.select_for_update().get(pk=shift_id)
    if shift.cancelled_at or shift.starts_at <= clock.now():
        return Outcome.OVER
    active = Signup.objects.filter(shift=shift, ended_at=None)
    if active.filter(volunteer=volunteer).exists():
        return Outcome.TAKEN
    if active.count() >= shift.places:
        return Outcome.FULL
    try:
        with transaction.atomic():
            Signup.objects.create(
                shift=shift,
                volunteer=volunteer,
                period=DateTimeTZRange(shift.starts_at, shift.ends_at),
            )
    except IntegrityError:
        return Outcome.CLASH
    if shift.skill:
        HeldSkill.objects.get_or_create(volunteer=volunteer, skill=shift.skill)
    return Outcome.TAKEN


def _open(key: str) -> tuple[Volunteer, Link]:
    link = (
        Link.objects.select_for_update(of=("self",))
        .select_related("shift")
        .filter(fingerprint=_fingerprint(key))
        .first()
    )
    now = clock.now()
    if link is None or (
        link.used_at is None and not link.is_offer and now - link.created_at > LINK_LASTS
    ):
        raise OLD_LINK
    if link.used_at is None:
        if link.shift_id:
            Volunteer.objects.bulk_create(
                [Volunteer(email=link.email, name=link.name, created_at=now)],
                ignore_conflicts=True,
            )
            volunteer = Volunteer.objects.get(email=link.email)
            if volunteer.language != link.language:
                volunteer.language = link.language
                volunteer.save(update_fields=["language"])
            link.outcome = _take(link.shift_id, volunteer)
        link.used_at = now
        link.save(update_fields=["used_at", "outcome"])
    found = Volunteer.objects.filter(email=link.email).first()
    if found is None:
        raise OLD_LINK
    return found, link


def open_link(key: str) -> dict[str, Any]:
    volunteer, link = _open(key)
    return selectors.my_shifts(volunteer, link)


def give_back(key: str, code: str) -> dict[str, Any]:
    volunteer, link = _open(key)
    now = clock.now()
    signup = (
        Signup.objects.select_for_update(of=("self",))
        .select_related("shift__site")
        .filter(volunteer=volunteer, shift__code=code, shift__starts_at__gt=now, ended_at=None)
        .first()
    )
    if signup:
        signup.ended_at = now
        signup.save(update_fields=["ended_at"])
        if selectors.is_at_night(signup.shift, signup.shift.site.timezone):
            _look_for_someone(signup.shift, volunteer)
    return selectors.my_shifts(volunteer, link)


def _look_for_someone(shift: Shift, cannot_come: Volunteer) -> None:
    """A night needs its people. Asks every volunteer who can and is free. The first one has it."""
    if not can_email():
        return
    period = DateTimeTZRange(shift.starts_at, shift.ends_at)
    busy = Signup.objects.filter(ended_at=None, period__overlap=period).values("volunteer_id")
    # An open question is enough. Nobody gets the same one twice.
    asked = Link.objects.filter(shift=shift, is_offer=True, used_at=None).values("email")
    free = (
        Volunteer.objects.filter(signups__shift__site__organisation_id=shift.site.organisation_id)
        .exclude(pk=cannot_come.pk)
        .exclude(pk__in=busy)
        .exclude(email__in=asked)
        .distinct()
    )
    if shift.skill:
        free = free.filter(skills__skill=shift.skill)
    starts = shift.starts_at.astimezone(ZoneInfo(shift.site.timezone))
    for person in free:
        texts = EMAILS[person.language]
        text = texts.offer_text.replace("{time}", f"{starts:%H:%M}")
        _send_link(
            person.email,
            texts.offer_subject,
            text.replace("{day}", f"{starts:%d.%m.%Y}"),
            person.language,
            name=person.name,
            shift=shift,
            has_skill=bool(shift.skill),
            is_offer=True,
        )


def code_for(name: str, start: datetime) -> str:
    """serve-dinner-26-dec, and serve-dinner-26-dec-2 for another one that day."""
    first = f"{slugify(name)[:90].strip('-') or 'shift'}-{start.day}-{start:%b}".lower()
    code, number = first, 1
    with rls.system():  # Codes of other shelters count too, and the manager cannot see those.
        while Shift.objects.filter(code=code).exists():
            number += 1
            code = f"{first}-{number}"
    return code


def publish(actor: Actor, site: SiteName, body: Mapping[str, Any]) -> Shift:
    if site.protected:
        raise ApiError(
            "protected_site", "This shelter has a secret address. It has no shifts.", status=409
        )
    zone = ZoneInfo(site.timezone)
    start = datetime.combine(body["day"], body["starts"], zone)
    end = datetime.combine(body["day"], body["until"], zone)
    if body["until"] <= body["starts"]:
        end = datetime.combine(body["day"] + timedelta(days=1), body["until"], zone)
    if start <= clock.now():
        raise ValidationError({"day": ["This moment has passed."]})
    return Shift.objects.create(
        site_id=site.id,
        code=code_for(body["name"], start),
        name=body["name"],
        starts_at=start,
        ends_at=end,
        places=body["places"],
        skill=body["skill"],
        on_arrival=body["on_arrival"],
        published_by_id=actor.staff_id,
    )


def cancel(site_ids: Collection[str], shift_id: UUID) -> dict[str, Any]:
    """Says who must hear it. Doing it twice changes nothing."""
    shift = Shift.objects.select_for_update().filter(pk=shift_id, site_id__in=site_ids).first()
    if shift is None:
        raise Http404
    now = clock.now()
    signups = Signup.objects.filter(shift=shift, ended_at=None).select_related("volunteer")
    people = [row.volunteer for row in signups.order_by("volunteer__name")]
    if shift.cancelled_at is None:
        signups.update(ended_at=now)
        shift.cancelled_at = now
        shift.save(update_fields=["cancelled_at"])
    emailed = can_email() and bool(people)
    if emailed:
        for person in people:
            texts = EMAILS[person.language]
            text = texts.cancelled_text.replace("{shift}", shift.name)
            _email(person.email, texts.cancelled_subject, text)
    return {"name": shift.name, "people": [person.name for person in people], "emailed": emailed}


def see_skill(actor: Actor, site_ids: Collection[str], signup_id: UUID) -> None:
    signup = (
        Signup.objects.select_related("shift")
        .filter(pk=signup_id, shift__site_id__in=site_ids, ended_at=None)
        .first()
    )
    if signup is None or not signup.shift.skill:
        raise Http404
    HeldSkill.objects.filter(
        volunteer_id=signup.volunteer_id, skill=signup.shift.skill, seen_at=None
    ).update(seen_at=clock.now(), seen_by=actor.staff_id)


def forget_volunteers() -> None:
    """Removes names and emails 30 days after the last shift, as the form promises."""
    limit = clock.now() - KEEP_FOR
    with rls.system():
        old = Volunteer.objects.annotate(last=Max("signups__shift__ends_at")).filter(
            created_at__lt=clock.now()
        )
        gone = [person for person in old if (person.last or person.created_at) < limit]
        Link.objects.filter(email__in=[person.email for person in gone]).delete()
        Volunteer.objects.filter(pk__in=[person.pk for person in gone]).delete()
        unused = Link.objects.filter(used_at=None)
        unused.filter(is_offer=False, created_at__lt=clock.now() - LINK_LASTS).delete()
        unused.filter(is_offer=True, shift__starts_at__lt=clock.now()).delete()
