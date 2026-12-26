"""Portions, food needs, stock and the week."""

from datetime import timedelta

import pytest
from django.db import DatabaseError, transaction
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.api import Role
from modules.beds.models import Allocation, WaitlistEntry
from modules.core import clock, rls
from modules.guests.models import Household
from modules.kitchen.models import Batch, StockMovement
from testing import send, signed_in


@pytest.fixture
def tomas(world):
    return signed_in(world.staff(Role.KITCHEN_LEAD))


def day(plus=0):
    return str(clock.now().date() + timedelta(days=plus))


def look(client):
    answer = client.get("/api/v1/sites/here/kitchen")
    assert answer.status_code == 200, answer.content
    return answer.json()


def deliver(client, name="Milk", amount=20, *, key=None, **more):
    body = {
        "new_item": {"name": name, "unit": "litres", "daily_use": 4},
        "amount": amount,
        "code": "",
        "use_by": day(9),
        "came_from": "",
        **more,
    }
    if "item" in body:
        del body["new_item"]
    return send(client, "POST", "sites/here/deliveries", body, key=key)


def count(client, **more):
    [row] = look(client)["stock"]
    entry = {"batch": row["batch"], "expected": row["amount"], **more}
    return send(client, "POST", "sites/here/stock-counts", {"counts": [entry]})


class TestPortions:
    def test_guests_in_and_expected_and_spare(self, world, tomas):
        world.stay("One", world.bed("1"))
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        send(desk, "POST", "bed-holds", {"bed": world.bed("2").pk, "guest": world.guest().pk})
        assert (
            send(tomas, "PATCH", f"sites/here/meal-plans/{day()}", {"spare": 3}).status_code == 200
        )
        dinner = look(tomas)["dinner"]
        assert (dinner["guests_in"], dinner["expected"], dinner["spare"]) == (1, 1, 3)
        assert dinner["portions"] == 5

    def test_a_hold_that_ended_is_not_expected(self, world, tomas):
        bed, guest = world.bed("1"), world.guest()
        now = clock.now()
        with rls.system():
            period = DateTimeTZRange(now - timedelta(minutes=20), now - timedelta(minutes=5))
            Allocation.objects.create(bed=bed, guest=guest, kind="hold", period=period)
        assert look(tomas)["dinner"]["portions"] == 0

    @pytest.mark.parametrize(
        ("kinds", "expected"),
        [
            (["stay"] * 4, (4, 0)),  # Each in a bed.
            (["stay"] * 3, (4, 0)),  # A small child sleeps with a parent.
            (["stay"] * 5, (5, 0)),  # More beds than people we know of.
            (["hold"] * 3, (0, 4)),
            (["stay", "hold"], (1, 3)),  # The others are on their way.
        ],
    )
    def test_a_family_counts_every_member(self, world, tomas, kinds, expected):
        now = clock.now()
        with rls.system():
            family = Household.objects.create(
                organisation=world.ours, name="The Quills", adults=2, children=2
            )
        for number, kind in enumerate(kinds):
            bed = world.bed(f"3-{number}", kind="family")
            end = now + timedelta(minutes=5) if kind == "hold" else None
            with rls.system():
                Allocation.objects.create(
                    bed=bed, household=family, kind=kind, period=DateTimeTZRange(now, end)
                )
        dinner = look(tomas)["dinner"]
        assert (dinner["guests_in"], dinner["expected"]) == expected

    @pytest.mark.parametrize("spare", [-1, 1000])
    def test_spare_portions_have_limits(self, tomas, spare):
        answer = send(tomas, "PATCH", f"sites/here/meal-plans/{day()}", {"spare": spare})
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["spare"])


class TestWeek:
    def test_seven_days_from_today(self, tomas):
        week = look(tomas)["week"]
        assert [item["date"] for item in week] == [day(n) for n in range(7)]
        assert {item["cook"] for item in week} == {"nobody"}

    def test_a_day_can_be_planned_and_changed_in_parts(self, tomas):
        address = f"sites/here/meal-plans/{day(3)}"
        body = {"cook": "sponsor", "sponsor": "Corner bakery", "menu": "Stew", "dinner_at": "18:30"}
        assert send(tomas, "PATCH", address, body).status_code == 200
        send(tomas, "PATCH", address, {"menu": "Soup"})
        assert look(tomas)["week"][3] == {"date": day(3), **body, "menu": "Soup"}

    def test_a_sponsor_needs_a_name_and_others_have_none(self, tomas):
        address = f"sites/here/meal-plans/{day()}"
        answer = send(tomas, "PATCH", address, {"cook": "sponsor", "sponsor": " "})
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["sponsor"])
        send(tomas, "PATCH", address, {"cook": "sponsor", "sponsor": "Corner bakery"})
        send(tomas, "PATCH", address, {"cook": "our_kitchen"})
        assert look(tomas)["week"][0]["sponsor"] == ""

    @pytest.mark.parametrize("plus", [-1, 7])
    def test_only_days_of_this_week(self, tomas, plus):
        answer = send(tomas, "PATCH", f"sites/here/meal-plans/{day(plus)}", {"menu": "Soup"})
        assert answer.status_code == 404


class TestDeliveries:
    def test_a_delivery_adds_stock(self, tomas):
        answer = deliver(tomas, came_from="Corner bakery")
        assert answer.status_code == 201, answer.content
        assert answer.json()["code"] == "M-001"
        [row] = look(tomas)["stock"]
        assert (row["item"], row["amount"], row["unit"], row["days"]) == ("Milk", 20, "litres", 5)
        [shown] = tomas.get("/api/v1/sites/here/deliveries").json()["deliveries"]
        assert (shown["from"], shown["by"], shown["taken_back_at"]) == (
            "Corner bakery",
            "Invented",
            None,
        )

    def test_the_same_packets_go_into_the_same_batch(self, tomas):
        deliver(tomas, code="M-7")
        [item] = look(tomas)["items"]
        deliver(tomas, item=item["id"], code="m-7")
        [row] = look(tomas)["stock"]
        assert (row["code"], row["amount"]) == ("M-7", 40)

    def test_one_batch_has_one_date(self, tomas):
        deliver(tomas, code="M-7")
        [item] = look(tomas)["items"]
        answer = deliver(tomas, item=item["id"], code="M-7", use_by=day(12))
        assert (answer.status_code, answer.json()["code"]) == (409, "batch_has_other_date")

    def test_a_retry_adds_nothing(self, tomas):
        first, again = deliver(tomas, key="same"), deliver(tomas, key="same")
        assert first.json() == again.json()
        assert look(tomas)["stock"][0]["amount"] == 20

    def test_an_item_exists_once(self, tomas):
        deliver(tomas)
        answer = deliver(tomas, name=" milk")
        assert (answer.status_code, answer.json()["code"]) == (409, "item_exists")

    @pytest.mark.parametrize(
        ("change", "field"),
        [
            ({"amount": 0}, "amount"),
            ({"amount": -1}, "amount"),
            ({"use_by": day(-1)}, "use_by"),
            ({"new_item": {"name": "Milk", "unit": "litres", "daily_use": 0}}, "new_item"),
            ({"new_item": None}, "item"),
        ],
    )
    def test_what_must_be_right(self, tomas, change, field):
        answer = deliver(tomas, **change)
        assert (answer.status_code, list(answer.json()["fields"])) == (400, [field])

    def test_a_wrong_delivery_is_taken_back_but_stays_visible(self, tomas):
        made = deliver(tomas).json()
        address = f"deliveries/{made['id']}/take-back"
        assert send(tomas, "POST", address).status_code == 204
        assert send(tomas, "POST", address).status_code == 204  # Pressing twice does no harm.
        assert look(tomas)["stock"] == []
        [shown] = tomas.get("/api/v1/sites/here/deliveries").json()["deliveries"]
        assert shown["taken_back_at"]
        with rls.system():
            amounts = StockMovement.objects.order_by("amount").values_list("amount", flat=True)
            assert list(amounts) == [-20, 20]

    def test_not_if_some_of_it_is_used(self, tomas):
        made = deliver(tomas).json()
        count(tomas, counted=15, reason="used")
        answer = send(tomas, "POST", f"deliveries/{made['id']}/take-back")
        assert (answer.status_code, answer.json()["code"]) == (409, "already_used")

    def test_only_a_delivery_can_be_taken_back(self, tomas):
        deliver(tomas)
        count(tomas, counted=15, reason="used")
        with rls.system():
            used = StockMovement.objects.get(kind="used")
        assert send(tomas, "POST", f"deliveries/{used.pk}/take-back").status_code == 404

    def test_older_ones_on_request(self, tomas, monkeypatch):
        now = clock.now()
        monkeypatch.setattr(clock, "now", lambda: now - timedelta(days=8))
        deliver(tomas, use_by=None)
        monkeypatch.setattr(clock, "now", lambda: now)
        shown = tomas.get("/api/v1/sites/here/deliveries").json()
        assert (len(shown["deliveries"]), shown["older"]) == (1, False)  # Better than nothing.
        deliver(tomas, name="Rice")
        shown = tomas.get("/api/v1/sites/here/deliveries").json()
        assert (len(shown["deliveries"]), shown["older"]) == (1, True)
        shown = tomas.get("/api/v1/sites/here/deliveries?all=true").json()
        assert (len(shown["deliveries"]), shown["older"]) == (2, False)


class TestCounting:
    def test_a_count_adds_a_line_with_the_reason(self, world, tomas):
        deliver(tomas)
        answer = count(tomas, counted=17.5, reason="thrown_away")
        assert (answer.status_code, answer.json()) == (201, {"counted": 1, "changed": 1})
        assert look(tomas)["stock"][0]["amount"] == 17.5
        with rls.system():
            lines = StockMovement.objects.order_by("at", "amount")
            assert {(line.kind, float(line.amount)) for line in lines} == {
                ("delivery", 20.0),
                ("thrown_away", -2.5),
            }

    def test_the_same_number_changes_nothing(self, tomas):
        deliver(tomas)
        assert count(tomas, counted=20).json() == {"counted": 1, "changed": 0}

    @pytest.mark.parametrize(
        ("counted", "reason"),
        [(15, None), (25, None), (15, "delivery_not_recorded"), (25, "used"), (25, "thrown_away")],
    )
    def test_a_difference_needs_a_reason_that_fits(self, tomas, counted, reason):
        deliver(tomas)
        answer = count(tomas, counted=counted, **({"reason": reason} if reason else {}))
        assert (answer.status_code, answer.json()["code"]) == (400, "reason_needed")
        assert look(tomas)["stock"][0]["amount"] == 20

    def test_someone_else_counted_meanwhile(self, tomas):
        deliver(tomas)
        answer = count(tomas, expected=22, counted=15, reason="used")
        assert (answer.status_code, answer.json()["code"]) == (409, "changed_meanwhile")

    def test_all_or_nothing(self, tomas):
        deliver(tomas)
        deliver(tomas, name="Rice")
        rows = look(tomas)["stock"]
        entries = [
            {"batch": rows[0]["batch"], "expected": 20, "counted": 1, "reason": "used"},
            {"batch": rows[1]["batch"], "expected": 20, "counted": 1},
        ]
        assert (
            send(tomas, "POST", "sites/here/stock-counts", {"counts": entries}).status_code == 400
        )
        assert {row["amount"] for row in look(tomas)["stock"]} == {20}

    def test_a_batch_once_per_count(self, tomas):
        deliver(tomas)
        [row] = look(tomas)["stock"]
        entry = {"batch": row["batch"], "expected": 20, "counted": 20}
        answer = send(tomas, "POST", "sites/here/stock-counts", {"counts": [entry, entry]})
        assert answer.status_code == 400


def test_stock_lines_can_never_be_changed(world, tomas):
    """Also not by the system. The app's database user has no right to it."""
    deliver(tomas)
    with rls.system():
        with pytest.raises(DatabaseError), transaction.atomic():
            StockMovement.objects.update(amount=1)
        assert not hasattr(Batch, "amount")  # The sum is never stored.


class TestAskingAtTheDesk:
    def test_the_answer_is_shown_again(self, world):
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        guest = world.guest()
        send(desk, "POST", "bed-holds", {"bed": world.bed().pk, "guest": guest.pk})

        def shown():
            return desk.get("/api/v1/sites/here/arrivals").json()["check_in"][0]["food"]

        assert shown() == {"needs": [], "agreed": False}
        body = {"site": "here", "needs": ["soft_food", "no_pork"], "agreed": True}
        answer = send(desk, "PUT", f"arrivals/{guest.pk}/food-needs", body)
        assert answer.json() == shown() == {"needs": ["no_pork", "soft_food"], "agreed": True}

    def test_unknown_needs_and_strangers_are_refused(self, world):
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        guest, hidden = world.guest(), world.guest(site=world.there)
        body = {"site": "here", "needs": ["cake"], "agreed": True}
        assert send(desk, "PUT", f"arrivals/{guest.pk}/food-needs", body).status_code == 400
        body = {"site": "here", "needs": [], "agreed": True}
        assert send(desk, "PUT", f"arrivals/{hidden.pk}/food-needs", body).status_code == 404

    def test_a_family_with_one_booking_has_no_single_answer(self, world):
        desk = signed_in(world.staff(Role.INTAKE_WORKER))
        with rls.system():
            family = Household.objects.create(organisation=world.ours, name="Quills", adults=2)
            WaitlistEntry.objects.create(site=world.here, household=family, fits=["family"])
        body = {"bed": world.bed(kind="family").pk, "household": family.pk}
        assert send(desk, "POST", "bed-holds", body).status_code == 201
        [entry] = desk.get("/api/v1/sites/here/arrivals").json()["check_in"]
        assert entry["food"] is None
        body = {"site": "here", "needs": [], "agreed": True}
        assert send(desk, "PUT", f"arrivals/{family.pk}/food-needs", body).status_code == 404
