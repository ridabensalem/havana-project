"""What a visitor may never learn or do. These tests came before the code that they protect."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core import mail
from django.core.management import call_command
from django.db import connection
from django.test import Client

from modules.access.api import Role, load_actor
from modules.core import clock, rls
from modules.donations.models import Pledge
from modules.guests.models import Guest, Household
from modules.kitchen.models import Batch, Item, StockMovement
from modules.volunteers.emails import EMAILS
from modules.volunteers.models import Link, Shift, Signup, Volunteer
from modules.volunteers.services import forget_volunteers
from testing import send, signed_in
from tests.test_proof_5_permissions import TABLE

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
PUBLIC = [key for key, who in TABLE.items() if key[1].startswith("public/")]


@pytest.fixture(autouse=True)
def demo(settings):
    """Demo mode shows the link instead of sending an email, which keeps these tests short."""
    settings.DEMO_MODE = True
    settings.DEMO_CLOCK = "running"


def visitor(n=1):
    """Each visitor has an address of their own, because forms are limited by address."""
    return Client(headers={"x-forwarded-for": f"198.51.100.{n}"})


def shift(world, name="Serve dinner", *, hours=24, length=3, places=2, skill="", site=None):
    start = clock.now() + timedelta(hours=hours)
    with rls.system():
        return Shift.objects.create(
            site=site or world.here,
            code=f"shift-{uuid4().hex[:8]}",
            name=name,
            starts_at=start,
            ends_at=start + timedelta(hours=length),
            places=places,
            skill=skill,
            published_by=world.staff(Role.SHELTER_MANAGER),
        )


def ask(found, email="quillon@example.org", *, client=None, name="Quillon Vale", **more):
    body = {"shift": found.code, "name": name, "email": email, "has_skill": False, **more}
    return send(client or visitor(), "POST", "public/signups", body)


def key_of(answer):
    assert answer.status_code == 201, answer.content
    return answer.json()["link"].partition("#")[2]


def press(key, client=None):
    return send(client or visitor(), "POST", "public/my-shifts", {"key": key})


def take(found, email="quillon@example.org", **more):
    answer = press(key_of(ask(found, email, **more)))
    assert answer.status_code == 200, answer.content
    return answer.json()


def stock(world, name="Blankets", *, site=None, amount=3, place=1, daily=10, full=20):
    site = site or world.here
    with rls.system():
        item = Item.objects.create(
            site=site,
            name=name,
            unit="pieces",
            daily_use=daily,
            full_stock=full,
            public_place=place,
        )
        batch = Batch.objects.create(site=site, item=item, code=f"X-{uuid4().hex[:6]}")
        StockMovement.objects.create(
            site=site,
            batch=batch,
            kind="delivery",
            amount=amount,
            at=clock.now(),
            staff=world.staff(),
        )
    return item


def needs():
    return visitor().get("/api/v1/public/needs").json()["needs"]


class TestNothingPrivate:
    def everything(self):
        """Every public answer, by address."""
        client = visitor(9)
        found = Shift.objects.get(name="Serve dinner")
        key = key_of(ask(found, "nobody@example.org", name="New"))
        code = client.get("/api/v1/public/shifts").json()["shifts"][0]["code"]
        need = client.get("/api/v1/public/needs").json()["needs"][0]["code"]
        bodies = {
            "public/pledges": {"need": need, "amount": 1},
            "public/gifts": {"cents": 1_000},
            "public/signups": {
                "shift": code,
                "name": "New",
                "email": "new@example.org",
                "has_skill": True,
            },
            "public/my-shifts": {"key": key},
            "public/my-shifts/give-back": {"key": key, "shift": code},
            "public/my-shifts/new-link": {"email": "mina@example.org"},
        }
        for method, route in PUBLIC:
            address = route.replace("<slug:code>", code).replace("<str:number>", "HH-2048")
            answer = send(client, method, address, bodies.get(route))
            assert answer.status_code in (200, 201), (route, answer.content)
            yield route, answer.content.decode()

    def test_no_answer_holds_a_guest_an_id_a_volunteer_or_a_protected_shelter(self, db, settings):
        settings.DEMO_CLOCK = "frozen"  # The demo shifts have fixed dates, which pass.
        call_command("seed_demo")
        with rls.system():
            private = set(Guest.objects.values_list("nickname", flat=True))
            private |= set(Household.objects.values_list("name", flat=True))
            for name in Volunteer.objects.values_list("name", flat=True):
                private |= set(name.split())
            private |= {"Rowan", "rowan", "mina@example", "otto@example", "ines@example"}
            answers = dict(self.everything())
        assert len(answers) == len(PUBLIC) >= 9
        for route, text in answers.items():
            assert UUID.findall(text) == [], route
            words = set(re.findall(r"[\w@]+", text))
            assert words & private == set(), route

    def test_a_protected_shelter_has_no_public_shift_even_if_one_exists(self, world):
        hidden = shift(world, "Hidden", site=world.there)
        assert visitor().get("/api/v1/public/shifts").json() == {"shifts": []}
        assert visitor().get(f"/api/v1/public/shifts/{hidden.code}").status_code == 404
        assert ask(hidden).status_code == 404

    def test_a_manager_of_a_protected_shelter_cannot_publish(self, world):
        manager = signed_in(world.staff(Role.SHELTER_MANAGER, site=world.there))
        answer = send(manager, "POST", "sites/there/shifts", new_shift())
        assert (answer.status_code, answer.json()["code"]) == (409, "protected_site")

    def test_the_database_refuses_it_too(self, world):
        manager = world.staff(Role.SHELTER_MANAGER, site=world.there)
        start = clock.now()
        with rls.acting(load_actor(manager).context()), connection.cursor() as cursor:
            with pytest.raises(Exception, match="row-level security"):
                cursor.execute(
                    "INSERT INTO volunteers_shift (id, site_id, code, name, starts_at, ends_at, "
                    "places, skill, on_arrival, published_by_id) "
                    "VALUES (%s, %s, 'x', 'x', %s, %s, 1, '', '', %s)",
                    [uuid4(), world.there.pk, start, start + timedelta(hours=1), manager.pk],
                )
            connection.needs_rollback = True

    def test_a_need_does_not_say_which_shelter(self, world):
        stock(world, site=world.there)
        assert needs() == [
            {"code": "blankets", "name": "Blankets", "unit": "pieces", "needed": 17, "promised": 0}
        ]


class TestNeeds:
    def test_only_what_runs_low_is_asked_for(self, world):
        stock(world, "Rice", amount=30, full=40)
        assert needs() == []

    def test_two_shelters_are_added_up(self, world):
        stock(world, amount=3)
        stock(world, amount=8, site=world.there)
        assert needs()[0]["needed"] == 17 + 12

    def test_a_new_item_is_not_public_by_itself(self, world):
        """Someone may type a name that says something about a guest."""
        stock(world, "Medicine for Quillon", place=None)
        assert needs() == []


class TestPledges:
    def promise(self, amount=5, *, client=None, key=None):
        body = {"need": "blankets", "amount": amount}
        return send(client or visitor(), "POST", "public/pledges", body, key=key)

    def test_a_promise_counts_for_seven_days(self, world):
        stock(world)
        assert self.promise().json()["code"].startswith("P-")
        assert needs()[0]["promised"] == 5
        with rls.system():
            Pledge.objects.update(until=clock.now().date())
        assert needs()[0]["promised"] == 0

    def test_nobody_can_promise_more_than_is_needed(self, world):
        stock(world)
        assert self.promise(18).json()["code"] == "too_many"
        assert self.promise(17).status_code == 201
        assert self.promise(1).json()["code"] == "all_promised"

    def test_sent_twice_it_counts_once(self, world):
        stock(world)
        first, again = (self.promise(key="same").json() for _ in range(2))
        assert first == again
        assert needs()[0]["promised"] == 5


class TestTakingAShift:
    def test_it_is_yours_only_after_the_link(self, world):
        found = shift(world)
        key = key_of(ask(found))
        with rls.system():
            assert not Signup.objects.exists()
            assert not Volunteer.objects.exists()
        answer = press(key).json()
        assert answer["news"] == {"shift": "Serve dinner", "outcome": "taken"}
        assert [row["name"] for row in answer["shifts"]] == ["Serve dinner"]

    def test_pressing_twice_changes_nothing(self, world):
        key = key_of(ask(shift(world)))
        assert press(key).json() == press(key).json()
        with rls.system():
            assert Signup.objects.count() == 1

    def test_two_shifts_at_the_same_time(self, world):
        take(shift(world, "First", hours=24, length=3))
        answer = take(shift(world, "Second", hours=26, length=3))
        assert answer["news"] == {"shift": "Second", "outcome": "clash"}
        assert [row["name"] for row in answer["shifts"]] == ["First"]

    def test_one_right_after_the_other(self, world):
        first = shift(world, "First", hours=24, length=3)
        second = shift(world, "Second", length=3)
        with rls.system():
            end = first.ends_at
            Shift.objects.filter(pk=second.pk).update(
                starts_at=end, ends_at=end + timedelta(hours=2)
            )
        take(first)
        assert take(second)["news"]["outcome"] == "taken"

    def test_a_clash_is_found_whatever_the_email_looks_like(self, world):
        take(shift(world, "First"), "Quillon@Example.org")
        assert take(shift(world, "Second"), "quillon@example.org ")["news"]["outcome"] == "clash"

    def test_the_form_never_says_that_someone_volunteers(self, world):
        found = shift(world)
        take(found, "known@example.org")
        known, unknown = ask(found, "known@example.org"), ask(found, "other@example.org")
        assert known.status_code == unknown.status_code == 201
        assert known.json().keys() == unknown.json().keys()

    def test_a_full_shift(self, world):
        found = shift(world, places=1)
        late = key_of(ask(found, "late@example.org"))
        take(found, "first@example.org")
        assert press(late).json()["news"]["outcome"] == "full"
        assert ask(found, "third@example.org").json()["code"] == "full"
        assert visitor().get("/api/v1/public/shifts").json() == {"shifts": []}

    def test_a_skill_must_be_there(self, world):
        found = shift(world, skill="food_hygiene")
        assert ask(found).json()["code"] == "skill_needed"
        row = take(found, has_skill=True)["shifts"][0]
        assert row["bring"] == "food_hygiene"

    def test_a_seen_certificate_need_not_come_again(self, world):
        found = shift(world, skill="food_hygiene")
        key = key_of(ask(found, has_skill=True))
        press(key)
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        person = manager.get("/api/v1/sites/here/shifts").json()["shifts"][0]["people"][0]
        assert person["skill_seen"] is False
        assert send(manager, "POST", f"signups/{person['id']}/skill-seen").status_code == 204
        assert press(key).json()["shifts"][0]["bring"] is None

    def test_giving_it_back_frees_the_place(self, world):
        found = shift(world, places=1)
        key = key_of(ask(found))
        press(key)
        body = {"key": key, "shift": found.code}
        answer = send(visitor(), "POST", "public/my-shifts/give-back", body)
        assert answer.json()["shifts"] == []
        assert take(found, "next@example.org")["news"]["outcome"] == "taken"


class TestLinks:
    def old(self, key):
        answer = press(key)
        return (answer.status_code, answer.json()["code"]) == (404, "old_link")

    def test_an_unknown_link(self, world):
        assert self.old("made-up")

    def test_it_must_be_pressed_within_an_hour(self, world):
        key = key_of(ask(shift(world)))
        with rls.system():
            Link.objects.update(created_at=clock.now() - timedelta(minutes=61))
        assert self.old(key)

    def test_after_that_it_keeps_working(self, world):
        key = key_of(ask(shift(world)))
        press(key)
        with rls.system():
            Link.objects.update(created_at=clock.now() - timedelta(days=5))
        assert press(key).status_code == 200

    def test_the_database_does_not_know_the_key(self, world):
        key = key_of(ask(shift(world)))
        with rls.system():
            assert key not in str(Link.objects.values())

    def test_a_new_link_opens_the_same_shifts(self, world):
        take(shift(world))
        ask_again = {"email": "quillon@example.org"}
        answer = send(visitor(), "POST", "public/my-shifts/new-link", ask_again)
        key = answer.json()["link"].partition("#")[2]
        assert len(press(key).json()["shifts"]) == 1

    def test_names_and_emails_go_30_days_after_the_last_shift(self, world):
        key = key_of(ask(shift(world, hours=24)))
        press(key)
        take(shift(world, hours=24), "other@example.org")
        with rls.system():
            mine = Signup.objects.filter(volunteer__email="quillon@example.org")
            past = clock.now() - timedelta(days=31)
            Shift.objects.filter(signups__in=mine).update(
                starts_at=past - timedelta(hours=3), ends_at=past
            )
        forget_volunteers()
        with rls.system():
            assert list(Volunteer.objects.values_list("email", flat=True)) == ["other@example.org"]
        assert self.old(key)


class TestEmail:
    @pytest.fixture(autouse=True)
    def real(self, settings):
        settings.DEMO_MODE = False
        settings.CELERY_TASK_ALWAYS_EAGER = True

    def test_the_link_comes_only_by_email(
        self, world, settings, django_capture_on_commit_callbacks
    ):
        settings.EMAIL_HOST = "mail.example.org"
        with django_capture_on_commit_callbacks(execute=True):
            answer = ask(shift(world))
        assert answer.json()["link"] is None
        (message,) = mail.outbox
        assert message.to == ["quillon@example.org"]
        key = re.search(r"/my-shifts#(\S+)", message.body)[1]
        assert press(key).json()["news"]["outcome"] == "taken"

    @pytest.mark.parametrize(
        ("language", "start", "words"),
        [("en", "", "not yours yet"), ("ar", "/ar", "ليست لك بعد"), ("fr", "/fr", "pas encore")],
    )
    def test_the_email_speaks_the_language_of_the_form(
        self, world, settings, django_capture_on_commit_callbacks, language, start, words
    ):
        settings.EMAIL_HOST = "mail.example.org"
        found = shift(world, "Serve {link} dinner")
        with django_capture_on_commit_callbacks(execute=True):
            ask(found, language=language)
        (message,) = mail.outbox
        assert words in message.body
        assert "Serve {link} dinner" in message.body
        assert f"{settings.PUBLIC_URL}{start}/my-shifts#" in message.body

        # Later emails come in the same language, although nobody is there to say which one.
        key = re.search(r"/my-shifts#(\S+)", message.body)[1]
        press(key)
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        with django_capture_on_commit_callbacks(execute=True):
            send(manager, "POST", f"shifts/{found.pk}/cancel")
        assert mail.outbox[1].subject == EMAILS[language].cancelled_subject

    def test_an_unknown_language_is_refused(self, world, settings):
        settings.EMAIL_HOST = "mail.example.org"
        assert ask(shift(world), language="xx").status_code == 400

    def test_every_email_has_the_same_parts(self):
        for texts in EMAILS.values():
            for text in vars(texts).values():
                assert text.strip()
            assert "{link}" in texts.shift_text
            assert "{shift}" in texts.shift_text
            assert "{link}" in texts.own_text
            assert "{shift}" in texts.cancelled_text

    def test_one_address_does_not_get_many_emails(
        self, world, settings, django_capture_on_commit_callbacks
    ):
        settings.EMAIL_HOST = "mail.example.org"
        found = shift(world)
        with django_capture_on_commit_callbacks(execute=True):
            answers = [ask(found, client=visitor(n)) for n in range(1, 6)]
        assert {answer.status_code for answer in answers} == {201}
        assert len(mail.outbox) == 3

    def test_without_a_mail_server_nobody_waits_for_an_email(self, world, settings):
        settings.EMAIL_HOST = ""
        answer = ask(shift(world))
        assert (answer.status_code, answer.json()["code"]) == (409, "no_email")
        with rls.system():
            assert not Link.objects.exists()


def test_a_visitor_can_send_ten_forms_an_hour(world):
    found = shift(world)
    codes = [ask(found, client=visitor(5)).status_code for _ in range(11)]
    assert codes == [201] * 10 + [429]
    assert ask(found, client=visitor(6)).status_code == 201


def new_shift(**more):
    day = (clock.now() + timedelta(days=3)).date()
    return {
        "name": "Serve dinner",
        "day": day,
        "starts": "17:00",
        "until": "20:00",
        "places": 5,
        "skill": "",
        "on_arrival": "Ring the bell",
        **more,
    }


class TestManager:
    def test_a_published_shift_is_on_the_public_site(self, world):
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        assert send(manager, "POST", "sites/here/shifts", new_shift()).status_code == 201
        (row,) = visitor().get("/api/v1/public/shifts").json()["shifts"]
        assert (row["name"], row["places_left"], row["site"]) == ("Serve dinner", 5, "Here")

    def test_a_shift_may_end_after_midnight(self, world):
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        late = new_shift(starts="22:00", until="02:00")
        send(manager, "POST", "sites/here/shifts", late)
        with rls.system():
            found = Shift.objects.get()
        assert found.ends_at - found.starts_at == timedelta(hours=4)

    def test_two_with_the_same_name_and_day(self, world):
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        for _ in range(2):
            assert send(manager, "POST", "sites/here/shifts", new_shift()).status_code == 201

    def test_a_shift_in_the_past(self, world):
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        past = new_shift(day=(clock.now() - timedelta(days=1)).date())
        assert send(manager, "POST", "sites/here/shifts", past).status_code == 400

    def test_cancelling_tells_who_must_hear_it(self, world):
        found = shift(world)
        key = key_of(ask(found))
        press(key)
        manager = signed_in(world.staff(Role.SHELTER_MANAGER))
        answer = send(manager, "POST", f"shifts/{found.pk}/cancel").json()
        assert answer == {"name": "Serve dinner", "people": ["Quillon Vale"], "emailed": False}
        assert visitor().get("/api/v1/public/shifts").json() == {"shifts": []}
        assert press(key).json()["shifts"][0]["cancelled"] is True
        # A cancelled shift is no reason to refuse another one.
        assert take(shift(world, "Other"))["news"]["outcome"] == "taken"

    def test_a_manager_sees_only_volunteers_of_their_shelter(self, world):
        take(shift(world))
        other = world.staff(Role.SHELTER_MANAGER, site=world.elsewhere, organisation=world.theirs)
        assert signed_in(other).get("/api/v1/sites/here/shifts").status_code == 404
        for user in (other, world.staff(Role.INTAKE_WORKER)):
            with rls.acting(load_actor(user).context()):
                for model in (Shift, Signup, Volunteer, Link):
                    assert not model.objects.exists(), model


def test_two_people_press_for_the_last_place(committed_world):
    found = shift(committed_world, places=1)
    keys = [key_of(ask(found, f"p{n}@example.org", client=visitor(n))) for n in range(1, 9)]

    def go(key):
        try:
            return press(key).json()["news"]["outcome"]
        finally:
            connection.close()

    with ThreadPoolExecutor(8) as pool:
        outcomes = sorted(pool.map(go, keys))
    assert outcomes == ["full"] * 7 + ["taken"]
