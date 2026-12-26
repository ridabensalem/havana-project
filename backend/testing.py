"""Invented data and signed-in clients for the tests of every module."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client

from modules.access.models import Organisation, Role, RoleAssignment, Site
from modules.access.sessions import TWO_STEPS_DONE
from modules.core import clock, rls

LONG_AGO = datetime(2020, 1, 1, tzinfo=UTC)
PASSWORD = "an-invented-long-password"
ORGANISATION_WIDE = {Role.ORGANISATION_ADMIN, Role.AUDITOR, Role.OUTREACH_WORKER}


class World:
    """Two organisations. The first has two sites, one of them protected."""

    def __init__(self):
        with rls.system():
            self.ours = Organisation.objects.create(slug="ours", name="Ours")
            self.theirs = Organisation.objects.create(slug="theirs", name="Theirs")
            self.here = Site.objects.create(organisation=self.ours, slug="here", name="Here")
            self.there = Site.objects.create(
                organisation=self.ours, slug="there", name="There", protected=True
            )
            self.elsewhere = Site.objects.create(
                organisation=self.theirs, slug="elsewhere", name="Elsewhere"
            )

    def staff(self, role=None, *, organisation=None, site=None, **dates):
        organisation = organisation or self.ours
        email = f"staff{get_user_model().objects.count()}@example.org"
        user = get_user_model().objects.create_user(email, PASSWORD, name="Invented Person")
        if role:
            wide = role in ORGANISATION_WIDE
            with rls.system():
                RoleAssignment.objects.create(
                    staff=user,
                    role=role,
                    organisation=organisation,
                    site=None if wide else site or self.here,
                    **{"starts_at": LONG_AGO, **dates},
                )
        return user

    def bed(self, label="1-01", *, site=None, kind="men", state="ready"):
        from modules.beds.models import Bed, Room

        with rls.system():
            room, _ = Room.objects.get_or_create(
                site=site or self.here, name=f"Room for {kind}", kind=kind
            )
            return Bed.objects.create(room=room, label=label, state=state)

    def guest(self, nickname="Invented", *, site=None, fits=("men",), waiting=True):
        """Someone on the waiting list, because staff only see guests of their own shelter."""
        from modules.beds.models import WaitlistEntry
        from modules.guests.models import Guest

        site = site or self.here
        with rls.system():
            guest = Guest.objects.create(organisation=site.organisation, nickname=nickname)
            if waiting:
                WaitlistEntry.objects.create(
                    site=site, guest=guest, fits=list(fits), source="at_door", since=LONG_AGO
                )
        return guest

    def stay(self, nickname, bed):
        """A guest who sleeps in this bed since now."""
        from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

        from modules.beds.models import Allocation

        with rls.system():
            site = bed.room.site
        guest = self.guest(nickname, site=site, waiting=False)
        with rls.system():
            Allocation.objects.create(
                bed=bed, guest=guest, kind="stay", period=DateTimeTZRange(clock.now(), None)
            )
        return guest

    def allocations(self, **filters):
        from modules.beds.models import Allocation

        with rls.system():
            return list(Allocation.objects.filter(**filters).order_by("period", "id"))


def send(client, method, path, body=None, *, key=None):
    return client.generic(
        method,
        f"/api/v1/{path}",
        data=json.dumps(body or {}, default=str),
        content_type="application/json",
        headers={"idempotency-key": key or str(uuid4())},
    )


def signed_in(user, *, two_steps=True):
    client = Client(headers={"x-forwarded-for": "203.0.113.5"})
    client.force_login(user)
    if two_steps:
        session = client.session
        session[TWO_STEPS_DONE] = str(user.pk)
        session.save()
    return client
