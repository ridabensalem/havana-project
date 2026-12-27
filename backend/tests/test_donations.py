"""Money and goods, receipts, and what a gift paid for."""

import json
import random
from datetime import timedelta

import pytest
from django.db import DatabaseError, connection, transaction

from modules.access.api import Role
from modules.core import clock, rls
from modules.donations import payments, services
from modules.donations.models import Pledge, Purchase, Receipt, Share
from testing import send, signed_in


@pytest.fixture(autouse=True)
def _ours(settings):
    settings.GIFTS_GO_TO = "ours"


@pytest.fixture
def helena(world):
    return signed_in(world.staff(Role.SHELTER_MANAGER))


def give(client, cents, key=None):
    return send(client, "POST", "public/gifts", {"cents": cents}, key=key)


def bought(client, cents, what="20 litres of milk"):
    return send(client, "POST", "donations/purchases", {"what": what, "cents": cents})


def follow(client, number):
    return client.get(f"/api/v1/public/receipts/{number}").json()


class TestMoney:
    def test_a_gift_gets_a_number_and_no_name(self, world, client):
        made = give(client, 2_500)
        assert made.status_code == 201
        assert made.json()["cents"] == 2_500
        shown = follow(client, made.json()["number"].lower())
        assert (shown["cents"], shown["unused_cents"], shown["paid_for"]) == (2_500, 2_500, [])

    def test_sent_twice_counts_once(self, world, client):
        first, again = give(client, 1_000, "one"), give(client, 1_000, "one")
        assert first.json() == again.json()
        with rls.system():
            assert Receipt.objects.count() == 1

    def test_the_payment_company_may_tell_us_twice(self, world):
        """A receipt comes from a confirmed payment, once, and never before it."""
        with rls.system():
            first = services.paid("payment-1", 1_000)
            assert services.paid("payment-1", 1_000).number == first.number
            assert Receipt.objects.count() == 1

    @pytest.mark.parametrize("cents", [0, 99, -500, 500_001, 10.5, "lots"])
    def test_amounts_that_cannot_be(self, world, client, cents):
        assert give(client, cents).status_code == 400

    def test_no_receipt_without_a_payment(self, world, client, settings, monkeypatch):
        class Slow:
            def start(self, cents, key):
                return payments.Checkout("ref", page="https://pay.example.org/ref", paid=False)

        monkeypatch.setattr(payments, "service", Slow)
        answer = give(client, 1_000).json()
        assert (answer["number"], answer["pay_at"]) == (None, "https://pay.example.org/ref")
        with rls.system():
            assert not Receipt.objects.exists()


class TestWhatItPaidFor:
    def test_the_oldest_gift_goes_first_and_every_cent_is_there(self, world, client, helena):
        old, new = give(client, 6_000).json()["number"], give(client, 10_000).json()["number"]
        assert bought(helena, 3_800, "20 kg of red lentils").status_code == 201
        assert bought(helena, 3_401).status_code == 201
        first, second = follow(client, old), follow(client, new)
        assert [(p["what"], p["cents"], p["whole"]) for p in first["paid_for"]] == [
            ("20 kg of red lentils", 3_800, True),
            ("20 litres of milk", 2_200, False),
        ]
        assert [(p["cents"], p["whole"]) for p in second["paid_for"]] == [(1_201, False)]
        assert (first["unused_cents"], second["unused_cents"]) == (0, 8_799)
        page = helena.get("/api/v1/donations").json()
        assert (page["unused_cents"], page["month_cents"]) == (8_799, 16_000)

    def test_never_more_than_was_given(self, world, client, helena):
        give(client, 1_000)
        refused = bought(helena, 1_001)
        assert (refused.status_code, refused.json()["code"]) == (409, "not_enough")
        assert refused.json()["details"] == {"left": 1_000}

    def test_random_gifts_and_purchases_always_add_up(self, world):
        chance = random.Random(16)  # noqa: S311 The same numbers each time.
        with rls.system():
            staff = world.staff(Role.SHELTER_MANAGER)
            for turn in range(120):
                if chance.random() < 0.5:
                    services.paid(f"p{turn}", chance.randint(100, 9_999))
                else:
                    left = services.unused(world.ours.pk)
                    if left:
                        cents = chance.randint(1, left)
                        services.buy(world.ours.pk, world.here.pk, staff.pk, "Milk", cents)
            given = sum(Receipt.objects.values_list("cents", flat=True))
            spent = sum(Purchase.objects.values_list("cents", flat=True))
            shares = list(Share.objects.values_list("receipt_id", "purchase_id", "cents"))
            assert sum(cents for *_, cents in shares) == spent
            assert services.unused(world.ours.pk) == given - spent
            for receipt in Receipt.objects.all():
                used = sum(cents for number, _, cents in shares if number == receipt.pk)
                assert used <= receipt.cents
            assert spent > 0

    def test_the_database_refuses_money_that_does_not_add_up(self, world):
        with rls.system():
            receipt = services.paid("p", 1_000)
            staff = world.staff(Role.SHELTER_MANAGER)
        values = {
            "organisation": world.ours, "site": world.here, "what": "Milk",
            "bought_on": clock.now().date(), "made_by": staff,
        }  # fmt: skip
        with pytest.raises(DatabaseError, match="add up"), transaction.atomic(), rls.system():
            Purchase.objects.create(cents=500, **values)
            _check_now()
        with pytest.raises(DatabaseError, match="add up"), transaction.atomic(), rls.system():
            purchase = Purchase.objects.create(cents=1_500, **values)
            Share.objects.create(purchase=purchase, receipt=receipt, cents=1_500)
            _check_now()

    def test_a_gift_never_says_who_received_it(self, world, client, helena):
        world.stay("Rosa", world.bed("2-02"))
        number = give(client, 5_000).json()["number"]
        bought(helena, 1_000)
        text = json.dumps(follow(client, number))
        for secret in ("Rosa", "2-02", "Here", "There", str(world.here.pk), "Invented Person"):
            assert secret not in text
        assert set(follow(client, number)) == {
            *("number", "cents", "goods", "given_on", "paid_for", "unused_cents", "dinners"),
        }


def _check_now():
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class TestGoods:
    def pledge(self, amount=5):
        now = clock.now()
        with rls.system():
            return Pledge.objects.create(
                code="P-7K4M", need="blankets", amount=amount, created_at=now,
                until=now.date() + timedelta(days=7), request_key="k",
            )  # fmt: skip

    def test_a_promise_that_arrives_gets_a_receipt(self, world, client, helena):
        self.pledge()
        assert [p["code"] for p in helena.get("/api/v1/donations").json()["promised"]] == ["P-7K4M"]
        body = {"promise": "p-7k4m", "what": "Blankets", "amount": 4}
        number = send(helena, "POST", "donations/goods", body).json()["number"]
        shown = follow(client, number)
        assert (shown["cents"], shown["goods"]) == (
            None,
            {"what": "Blankets", "amount": 4, "unit": "pieces"},
        )
        page = helena.get("/api/v1/donations").json()
        assert page["promised"] == []
        assert page["gifts"][0]["promise"] == "P-7K4M"
        twice = send(helena, "POST", "donations/goods", body)
        assert (twice.status_code, twice.json()["code"]) == (409, "brought_already")

    def test_a_wrong_number_and_no_number(self, world, helena):
        body = {"promise": "P-NONE", "what": "Coats", "amount": 2}
        assert send(helena, "POST", "donations/goods", body).json()["code"] == "no_promise"
        assert send(helena, "POST", "donations/goods", {**body, "promise": ""}).status_code == 201

    def test_goods_are_not_money(self, world, helena):
        send(helena, "POST", "donations/goods", {"promise": "", "what": "Coats", "amount": 2})
        assert helena.get("/api/v1/donations").json()["unused_cents"] == 0
        assert bought(helena, 1).json()["code"] == "not_enough"


def test_numbers_go_up_and_are_used_once(world, client):
    numbers = [give(client, 100).json()["number"] for _ in range(3)]
    values = [int(number.removeprefix("HH-")) for number in numbers]
    assert values == list(range(values[0], values[0] + 3))
