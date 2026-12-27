import secrets
from collections.abc import Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import connection
from django.http import Http404
from django.utils.text import slugify

from modules.access.api import Actor, SiteName, record
from modules.core import clock, rls
from modules.core.errors import ApiError
from modules.donations import payments, selectors
from modules.donations.models import Pledge, Purchase, Receipt, Share
from modules.kitchen import api as kitchen

LASTS = timedelta(days=7)
# Without letters and digits that look or sound alike.
SIGNS = "3479ACDEFHJKMNPQRTUVWXY"


def _code() -> str:
    while True:
        code = "P-" + "".join(secrets.choice(SIGNS) for _ in range(4))
        if not Pledge.objects.filter(code=code).exists():
            return code


def _check_key(key: str) -> None:
    if not 0 < len(key) <= 100:
        raise ApiError("key_needed", "Send an Idempotency-Key header of up to 100 characters.")


def _wait_for_others(what: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [what])


def promise(need: str, amount: int, key: str) -> Pledge:
    _check_key(key)
    # Promises for the same thing wait for each other, so they never pass what is needed.
    _wait_for_others(f"pledge {need}")
    before = Pledge.objects.filter(request_key=key).first()
    if before:
        return before
    found = next((row for row in selectors.needs() if row.code == need), None)
    if found is None:
        raise Http404
    left = found.needed - found.promised
    if left <= 0:
        raise ApiError("all_promised", "Others promised everything already.", status=409)
    if amount > left:
        raise ApiError("too_many", "This is more than we need.", status=409, details={"left": left})
    now = clock.now()
    return Pledge.objects.create(
        code=_code(),
        need=need,
        amount=amount,
        created_at=now,
        until=now.date() + LASTS,
        request_key=key,
    )


def _number() -> str:
    """Numbers count up, so they can be guessed. That is why the answer names nobody."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval('donations_receipt_number')")
        return f"HH-{cursor.fetchone()[0]}"


def paid(payment_ref: str, cents: int) -> Receipt:
    """The payment arrived. The payment company may say so more than once."""
    _wait_for_others(f"payment {payment_ref}")
    before = Receipt.objects.filter(payment_ref=payment_ref).first()
    if before:
        if before.cents != cents:
            raise ApiError("key_used", "This key belongs to another gift.", status=409)
        return before
    organisation_id, today = selectors.public_organisation()
    return Receipt.objects.create(
        number=_number(),
        organisation_id=organisation_id,
        cents=cents,
        payment_ref=payment_ref,
        given_on=today,
        made_at=clock.now(),
    )


def give(cents: int, key: str) -> dict[str, Any]:
    _check_key(key)
    checkout = payments.service().start(cents, key)
    made = paid(checkout.ref, cents) if checkout.paid else None
    return {
        "number": made and made.number,
        "cents": cents,
        "given_on": made and made.given_on,
        "pay_at": checkout.page,
    }


def unused(organisation_id: UUID | str) -> int:
    """Cents that nobody used yet."""
    return sum(left for _, left in selectors.gifts_left(organisation_id))


def buy(
    organisation_id: UUID | str, site_id: UUID | str, staff_id: UUID | str, what: str, cents: int
) -> Purchase:
    """The oldest gift pays first. Every cent of the price comes from a gift."""
    _wait_for_others(f"gifts {organisation_id}")
    gifts = selectors.gifts_left(organisation_id)
    left = sum(rest for _, rest in gifts)
    if cents > left:
        text = "There is not enough money from gifts."
        raise ApiError("not_enough", text, status=409, details={"left": left})
    purchase = Purchase.objects.create(
        organisation_id=organisation_id,
        site_id=site_id,
        what=what,
        cents=cents,
        bought_on=selectors.today(organisation_id),
        made_by_id=staff_id,
    )
    for number, rest in gifts:
        part = min(rest, cents)
        if part:
            Share.objects.create(purchase=purchase, receipt_id=number, cents=part)
            cents -= part
    return purchase


def bought(actor: Actor, site: SiteName, what: str, cents: int) -> Purchase:
    with rls.system():
        made = buy(site.organisation_id, site.id, actor.staff_id, what, cents)
    _log("gifts_used", actor, site)
    return made


def _log(action: str, actor: Actor, site: SiteName) -> None:
    record(action, organisation_id=site.organisation_id, site_id=site.id, staff_id=actor.staff_id)


def brought(actor: Actor, site: SiteName, form: Mapping[str, Any]) -> Receipt:
    """Someone stands at the door with something, maybe because they promised it."""
    code = form["promise"].strip().upper()
    pledge = None
    with rls.system():
        if code:
            pledge = Pledge.objects.select_for_update().filter(code=code).first()
            if pledge is None:
                raise ApiError("no_promise", "We do not know this promise.", status=409)
            if pledge.delivered_at:
                raise ApiError("brought_already", "This has a receipt already.", status=409)
            pledge.delivered_at = clock.now()
            pledge.save(update_fields=["delivered_at"])
        need = pledge.need if pledge else slugify(form["what"])
        known = kitchen.public_items().get(need)
        made = Receipt.objects.create(
            number=_number(),
            organisation_id=site.organisation_id,
            what=form["what"],
            amount=form["amount"],
            unit=known.unit if known else kitchen.Unit.PIECES,
            pledge=pledge,
            given_on=selectors.today(site.organisation_id),
            made_at=clock.now(),
            received_by_id=actor.staff_id,
        )
    kitchen.put_on_shelf(actor, site, need, form["amount"])
    _log("goods_received", actor, site)
    return made
