"""Registering a guest: everything is saved together, and a merge can be undone."""

from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from modules.access.api import Role, load_actor
from modules.access.models import AuditEvent
from modules.beds.models import Allocation, WaitlistEntry
from modules.core import clock, rls
from modules.guests.models import Consent, Guest, Household, Merge
from testing import send, signed_in

SHARES = "bed_and_stay_dates"


@pytest.fixture
def dana(world):
    return signed_in(world.staff(Role.INTAKE_WORKER))


def form(**more):
    return {"site": "here", "nickname": "Sami", "fits": ["men"], **more}


def register(client, **more):
    return send(client, "POST", "guests", form(**more))


def check(client, **more):
    return send(
        client, "POST", "guests/duplicate-check", {"site": "here", "nickname": "Sami", **more}
    )


def rows(model, **filters):
    with rls.system():
        return list(model.objects.filter(**filters))


def logged(world, action):
    """Only an auditor can read these."""
    with rls.acting(load_actor(world.staff(Role.AUDITOR)).context()):
        return list(AuditEvent.objects.filter(action=action))


def everything():
    """Every row that a merge could touch."""
    with rls.system():
        return {
            model.__name__: sorted(
                model.objects.values_list(
                    # The search makes these again by itself. They say nothing new about a guest.
                    *(f.attname for f in model._meta.fields if not f.name.startswith("name_keys"))
                ),
                key=str,
            )
            for model in (Guest, Household, Consent, Allocation, WaitlistEntry)
        }


def stayed(world, guest, bed, *, ago=20, days=1):
    start = clock.now() - timedelta(days=ago)
    with rls.system():
        return Allocation.objects.create(
            bed=bed,
            guest=guest,
            kind="stay",
            period=DateTimeTZRange(start, start + timedelta(days=days)),
        )


def elsewhere(world, name="Samy", *, site=None, consent=True, ends=None, **facts):
    """Someone who stayed at the other shelter before."""
    guest = world.guest(name, waiting=False)
    with rls.system():
        Guest.objects.filter(pk=guest.pk).update(**facts)
        if consent is not None:
            Consent.objects.create(
                guest=guest,
                purpose=SHARES,
                recipient="our_shelters",
                agreed=consent,
                answered_at=clock.now() - timedelta(days=20),
                ends_on=ends or clock.now().date() + timedelta(days=30),
            )
    stayed(world, guest, world.bed("9", site=site or world.there))
    return guest


@pytest.fixture
def open_there(world):
    """The second shelter is not protected in these tests."""
    with rls.system():
        type(world.there).objects.filter(pk=world.there.pk).update(protected=False)
    return world


class TestSaving:
    def test_a_nickname_is_enough(self, world, dana):
        answer = send(dana, "POST", "guests", {"site": "here", "nickname": "Sami"})
        assert answer.status_code == 201, answer.content
        [guest] = rows(Guest)
        assert (guest.nickname, guest.legal_name, guest.birth_year) == ("Sami", "", None)
        assert rows(Consent, agreed=True) == []
        board = dana.get("/api/v1/sites/here/board").json()
        assert [(e["who"]["name"], e["fits"]) for e in board["waiting"]] == [("Sami", [])]

    @pytest.mark.parametrize("nickname", ["", "   ", None])
    def test_without_a_nickname_nothing_is_saved(self, world, dana, nickname):
        answer = register(dana, nickname=nickname)
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["nickname"])
        assert rows(Guest) == []

    def test_every_answer_is_kept(self, world, dana):
        register(
            dana,
            legal_name="Invented Name",
            birth_year=1985,
            birth_year_about=True,
            speaks="Arabic, some English",
            needs=["lower_bunk", "pet"],
        )
        [guest] = rows(Guest)
        assert guest.legal_name == "Invented Name"
        assert (guest.birth_year, guest.birth_year_about) == (1985, True)
        assert (guest.speaks, guest.needs) == ("Arabic, some English", ["lower_bunk", "pet"])

    def test_the_answer_holds_no_names(self, world, dana):
        """It is kept for a day, so that a repeat gets the same answer."""
        answer = register(dana, nickname="Zebulon", beds=[world.bed().pk])
        assert answer.status_code == 201
        assert "Zebulon" not in answer.content.decode()

    def test_save_and_hold(self, world, dana):
        bed = world.bed()
        answer = register(dana, beds=[bed.pk]).json()
        [held] = world.allocations()
        assert (held.kind, held.bed_id, str(held.guest_id)) == ("hold", bed.pk, answer["guest"])
        assert answer["ends_at"] == held.period.upper.isoformat().replace("+00:00", "Z")

    def test_when_the_hold_ends_the_guest_is_waiting(self, world, dana, monkeypatch):
        register(dana, beds=[world.bed().pk])
        board = "/api/v1/sites/here/board"
        assert dana.get(board).json()["waiting"] == []
        later = clock.now() + timedelta(minutes=16)
        monkeypatch.setattr(clock, "now", lambda: later)
        assert len(dana.get(board).json()["waiting"]) == 1

    def test_if_the_bed_is_gone_nothing_is_saved(self, world, dana):
        bed, other = world.bed("1-01"), world.bed("1-02")
        send(dana, "POST", "bed-holds", {"bed": bed.pk, "guest": world.guest("First").pk})
        before = everything()
        body = form(beds=[bed.pk], consents=[{"purpose": SHARES, "agreed": True}])
        answer = send(dana, "POST", "guests", body, key="one-key")
        assert (answer.status_code, answer.json()["code"]) == (409, "bed_taken")
        assert everything() == before
        # The same form, with another bed.
        assert (
            send(dana, "POST", "guests", {**body, "beds": [other.pk]}, key="one-key").status_code
            == 201
        )

    def test_sending_twice_saves_once(self, world, dana):
        answers = [send(dana, "POST", "guests", form(), key="same") for _ in range(2)]
        assert answers[0].json() == answers[1].json()
        assert len(rows(Guest)) == 1

    def test_someone_who_already_waits_is_completed_and_not_doubled(self, world, dana):
        waiting = world.guest("Sami")
        answer = register(dana, guest=waiting.pk, speaks="Arabic")
        assert answer.json()["guest"] == str(waiting.pk)
        [guest] = rows(Guest)
        assert guest.speaks == "Arabic"
        assert len(rows(WaitlistEntry)) == 1

    def test_a_guest_of_another_shelter_cannot_be_completed(self, world, dana):
        hidden = world.guest("Hidden", site=world.there)
        assert register(dana, guest=hidden.pk).status_code == 404

    def test_choosing_another_bed_needs_a_reason_and_records_it(self, world, dana):
        first, other = world.bed("1-01"), world.bed("1-02")
        body = {"beds": [other.pk], "first_suggestion": first.pk}
        answer = register(dana, **body)
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["why_not_first"])
        register(dana, **body, why_not_first="Wants to sleep near a friend")
        [event] = logged(world, "suggestion_not_followed")
        assert event.reason == "Wants to sleep near a friend"

    def test_only_at_the_own_shelter(self, world, dana):
        for site in ("there", "elsewhere"):
            assert register(dana, site=site).status_code == 404

    def test_everything_is_logged(self, world, dana):
        register(dana, consents=[{"purpose": SHARES, "agreed": True}])
        [guest] = rows(Guest)
        assert {event.guest_id for event in logged(world, "guest_registered")} == {guest.pk}


class TestConsent:
    def test_what_with_whom_and_until_when_is_saved(self, world, dana):
        start = clock.now().date()
        register(
            dana,
            consents=[
                {"purpose": SHARES, "agreed": True},
                {"purpose": "food_needs_without_name", "agreed": True},
                {"purpose": "health_details", "agreed": False},
            ],
        )
        saved = {item.purpose: item for item in rows(Consent)}
        assert saved[SHARES].recipient == "our_shelters"
        assert timedelta(days=88) < saved[SHARES].ends_on - start < timedelta(days=93)
        assert saved["food_needs_without_name"].ends_on is None
        assert (saved["health_details"].agreed, saved["health_details"].ends_on) == (False, None)

    def test_options_of_the_demo_evening(self, client, db, settings):
        settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
        call_command("seed_demo")
        client.post("/api/v1/demo/login", {"persona": "dana"}, content_type="application/json")
        assert client.get("/api/v1/consent-options").json() == {
            "shelters": 3,
            "options": [
                {"purpose": SHARES, "recipient": "our_shelters", "ends_on": "2027-03-25"},
                {"purpose": "food_needs_without_name", "recipient": "kitchen", "ends_on": None},
                {
                    "purpose": "health_details",
                    "recipient": "partner_clinic",
                    "ends_on": "2027-01-25",
                },
            ],
        }


class TestDuplicateCheck:
    def test_someone_of_the_own_shelter_is_found(self, world, dana):
        known = world.guest("Samy")
        [match] = check(dana).json()["matches"]
        assert (match["guest"], match["nickname"]) == (str(known.pk), "Samy")
        assert match["reasons"] == ["name_sounds_the_same"]
        assert (match["here"], match["last_stay"]) == ("waiting", None)

    def test_someone_elsewhere_is_found_if_they_agreed_to_share(self, open_there, dana):
        elsewhere(open_there, birth_year=1984, birth_year_about=True, speaks="Arabic")
        [match] = check(dana, birth_year=1985).json()["matches"]
        assert match["last_stay"]["site"] == "There"
        assert match["reasons"] == ["name_sounds_the_same", "birth_year_close"]

    @pytest.mark.parametrize("consent", [False, None])
    def test_not_if_they_did_not_agree(self, open_there, dana, consent):
        elsewhere(open_there, consent=consent)
        assert check(dana).json()["matches"] == []

    def test_not_if_the_consent_has_ended(self, open_there, dana):
        elsewhere(open_there, ends=date(2020, 1, 1))
        assert check(dana).json()["matches"] == []

    def test_the_newest_answer_counts(self, open_there, dana):
        guest = elsewhere(open_there)
        with rls.system():
            Consent.objects.create(
                guest=guest,
                purpose=SHARES,
                recipient="our_shelters",
                agreed=False,
                answered_at=clock.now(),
            )
        assert check(dana).json()["matches"] == []

    def test_a_protected_shelter_is_never_shown(self, world, dana):
        elsewhere(world)
        assert check(dana).json()["matches"] == []

    def test_someone_who_is_at_a_protected_shelter_now_is_not_shown(self, world, dana):
        """Even if they stayed here before. The answer 'already has a bed' would give them away."""
        guest = world.guest("Samy", waiting=False)
        stayed(world, guest, world.bed("1"))
        assert len(check(dana).json()["matches"]) == 1
        stayed(world, guest, world.bed("9", site=world.there), ago=0, days=2)
        answer = check(dana)
        assert answer.json()["matches"] == []
        refused = register(dana, same_as=guest.pk)
        assert refused.status_code == 404

    def test_another_organisation_is_never_searched(self, world, dana):
        elsewhere(world, site=world.elsewhere)
        with rls.system():
            Guest.objects.update(organisation=world.theirs)
        assert check(dana).json()["matches"] == []

    def test_each_shown_record_is_logged(self, world, dana):
        known = world.guest("Samy")
        for _ in range(3):
            check(dana)
        [event] = logged(world, "guest_viewed")
        assert event.guest_id == known.pk

    def test_it_changes_nothing(self, world, dana):
        world.guest("Samy")
        before = everything()
        check(dana)
        assert everything() == before


class TestMergeAndUndo:
    def merge(self, world, dana, **more):
        known = elsewhere(world, birth_year=1984, birth_year_about=True, speaks="Arabic")
        answer = register(dana, same_as=known.pk, beds=[world.bed("1-07").pk], **more)
        assert answer.status_code == 201, answer.content
        return known, answer.json()

    def test_a_merge_keeps_the_earlier_record_with_everything_of_both(self, open_there, dana):
        known, answer = self.merge(open_there, dana, legal_name="Invented", needs=["pet"])
        assert answer["guest"] == str(known.pk)
        [kept] = rows(Guest, merged_into=None)
        assert kept.pk == known.pk
        assert (kept.nickname, kept.legal_name, kept.needs) == ("Sami", "Invented", ["pet"])
        assert (kept.birth_year, kept.speaks) == (1984, "Arabic")
        assert len(rows(Allocation, guest=known)) == 2
        assert len(rows(WaitlistEntry, guest=known)) == 1
        # The earlier name still finds them.
        assert check(dana, nickname="Samy").json()["matches"][0]["guest"] == str(known.pk)

    def test_undo_restores_everything(self, open_there, dana):
        """The same rows as if the worker had pressed 'Different person'."""
        known, answer = self.merge(
            open_there,
            dana,
            legal_name="Invented",
            speaks="Farsi",
            consents=[{"purpose": SHARES, "agreed": False}],
        )
        assert send(dana, "DELETE", f"merges/{answer['merge']}").status_code == 204
        with rls.system():
            old, new = Guest.objects.get(pk=known.pk), Guest.objects.exclude(pk=known.pk).get()
        assert (old.nickname, old.legal_name, old.birth_year, old.speaks) == (
            "Samy",
            "",
            1984,
            "Arabic",
        )
        assert (new.nickname, new.legal_name, new.speaks) == ("Sami", "Invented", "Farsi")
        assert old.merged_into_id is new.merged_into_id is None
        for guest, kinds, agreed in ((old, ["stay"], [True]), (new, ["hold"], [False])):
            assert [a.kind for a in rows(Allocation, guest=guest)] == kinds
            assert [c.agreed for c in rows(Consent, guest=guest)] == agreed
        assert [e.guest_id for e in rows(WaitlistEntry)] == [new.pk]
        with rls.system():
            assert old.aliases.count() == 0

    def test_undo_puts_back_exactly_the_same_rows(self, open_there, dana):
        from modules.guests.api import merge

        known = elsewhere(open_there)
        new = open_there.guest("Sami")
        stayed(open_there, new, open_there.bed("1"), ago=5)
        before = everything()
        with rls.system():
            done = merge(
                kept_id=known.pk, merged_id=new.pk, site_id=open_there.here.pk, staff_id=None
            )
        assert everything() != before
        assert send(dana, "DELETE", f"merges/{done}").status_code == 204
        assert everything() == before

    def test_what_happened_after_the_merge_stays(self, open_there, dana):
        known, answer = self.merge(open_there, dana)
        [held] = rows(Allocation, kind="hold")
        send(dana, "POST", "stays", {"hold": held.pk})
        with rls.system():
            Guest.objects.filter(pk=known.pk).update(speaks="Arabic and French")
        send(dana, "DELETE", f"merges/{answer['merge']}")
        [new] = rows(Guest, nickname="Sami")
        [stay] = rows(Allocation, pk=held.pk)
        assert (stay.guest_id, stay.kind) == (new.pk, "stay")
        assert rows(Guest, pk=known.pk)[0].speaks == "Arabic and French"

    def test_undo_twice_is_harmless(self, open_there, dana):
        _, answer = self.merge(open_there, dana)
        send(dana, "DELETE", f"merges/{answer['merge']}")
        before = everything()
        assert send(dana, "DELETE", f"merges/{answer['merge']}").status_code == 204
        assert everything() == before

    def test_merges_are_undone_newest_first(self, open_there, dana):
        _, first = self.merge(open_there, dana)
        other = open_there.guest("Samie")
        with rls.system():
            from modules.guests.api import merge

            merge(
                kept_id=other.pk,
                merged_id=first["guest"],
                site_id=open_there.here.pk,
                staff_id=None,
            )
        answer = send(dana, "DELETE", f"merges/{first['merge']}")
        assert (answer.status_code, answer.json()["code"]) == (409, "merged_again")

    def test_two_people_with_a_bed_each_are_not_one_person(self, world, dana):
        known = world.guest("Samy")
        send(dana, "POST", "bed-holds", {"bed": world.bed("1").pk, "guest": known.pk})
        before = everything()
        answer = register(dana, same_as=known.pk, beds=[world.bed("2").pk])
        assert (answer.status_code, answer.json()["code"]) == (409, "guest_has_bed")
        assert everything() == before

    def test_someone_who_already_waits_here_is_shown_once(self, world, dana):
        known = world.guest("Samy")
        register(dana, same_as=known.pk)
        waiting = dana.get("/api/v1/sites/here/board").json()["waiting"]
        assert [entry["who"]["name"] for entry in waiting] == ["Sami"]

    def test_a_merge_of_another_shelter_cannot_be_undone(self, open_there, dana):
        _, answer = self.merge(open_there, dana)
        other = signed_in(open_there.staff(Role.INTAKE_WORKER, site=open_there.there))
        assert send(other, "DELETE", f"merges/{answer['merge']}").status_code == 404
        assert rows(Merge)[0].undone_at is None

    def test_both_steps_are_logged(self, open_there, dana):
        known, answer = self.merge(open_there, dana)
        send(dana, "DELETE", f"merges/{answer['merge']}")
        for action in ("guests_merged", "merge_undone"):
            assert [e.guest_id for e in logged(open_there, action)] == [known.pk]


class TestFamily:
    def test_everyone_gets_a_bed_in_one_step(self, world, dana):
        mina = world.guest("Mina", fits=("women",))
        beds = [world.bed(f"4-{n}", kind="family").pk for n in range(3)]
        answer = register(
            dana, family=[{"guest": mina.pk}, {"nickname": "Nour", "is_child": True}], beds=beds
        )
        assert answer.status_code == 201, answer.content
        assert len(world.allocations(kind="hold")) == 3
        guests = {guest.nickname: guest for guest in rows(Guest)}
        assert set(guests) == {"Sami", "Mina", "Nour"}
        assert len({guest.household_id for guest in guests.values()}) == 1
        assert [name for name, guest in guests.items() if guest.is_child] == ["Nour"]
        [household] = rows(Household)
        assert (household.adults, household.children) == (2, 1)

    def test_one_bed_gone_means_no_beds_and_no_family(self, world, dana):
        beds = [world.bed(f"4-{n}", kind="family") for n in range(2)]
        send(dana, "POST", "bed-holds", {"bed": beds[1].pk, "guest": world.guest("First").pk})
        before = everything()
        family = [{"nickname": "Nour", "is_child": True}]
        answer = register(dana, family=family, beds=[bed.pk for bed in beds])
        assert answer.json()["code"] == "bed_taken"
        assert everything() == before

    def test_the_number_of_beds_must_be_right(self, world, dana):
        family = [{"nickname": "Nour", "is_child": True}]
        answer = register(dana, family=family, beds=[world.bed().pk])
        assert (answer.status_code, answer.json()["code"]) == (409, "beds_do_not_match")

    def test_someone_who_has_a_bed_keeps_it(self, world, dana):
        rosa = world.guest("Rosa")
        send(dana, "POST", "bed-holds", {"bed": world.bed("1").pk, "guest": rosa.pk})
        answer = register(dana, family=[{"guest": rosa.pk}], beds=[world.bed("2").pk])
        assert answer.status_code == 201, answer.content
        assert len(world.allocations()) == 2

    def test_the_family_grows(self, world, dana):
        mina = world.guest("Mina")
        register(dana, family=[{"guest": mina.pk}])
        register(dana, nickname="Tarek", family=[{"guest": mina.pk}])
        [household] = rows(Household)
        assert len(rows(Guest, household=household)) == household.adults == 3

    @pytest.mark.parametrize("known_is_child", [False, True])
    def test_a_linked_record_counts_once_in_its_family(self, world, dana, known_is_child):
        """The kitchen cooks for this number."""
        mina, samy = world.guest("Mina"), world.guest("Samy")
        register(dana, nickname="Tarek", family=[{"guest": mina.pk}, {"guest": samy.pk}])
        with rls.system():
            Guest.objects.filter(pk=samy.pk).update(is_child=known_is_child)
        done = register(dana, same_as=samy.pk, family=[{"guest": mina.pk}]).json()

        def size():
            [household] = rows(Household)
            return household.adults, household.children

        assert size() == (3, 0)
        assert send(dana, "DELETE", f"merges/{done['merge']}").status_code == 204
        assert size() == ((3, 1) if known_is_child else (4, 0))

    def test_nobody_is_their_own_family(self, world, dana):
        known = world.guest("Samy")
        answer = register(dana, family=[{"guest": known.pk}], same_as=known.pk)
        assert (answer.status_code, list(answer.json()["fields"])) == (400, ["same_as"])
        assert register(dana, guest=known.pk, family=[{"guest": known.pk}]).status_code == 404

    def test_a_guest_of_another_shelter_cannot_be_linked(self, world, dana):
        hidden = world.guest("Hidden", site=world.there)
        assert register(dana, family=[{"guest": hidden.pk}]).status_code == 404


class TestBedsElsewhere:
    def test_a_bed_at_another_shelter_can_be_held(self, open_there, dana):
        bed = open_there.bed("04", site=open_there.there)
        assert register(dana, beds=[bed.pk]).status_code == 201
        theirs = signed_in(open_there.staff(Role.INTAKE_WORKER, site=open_there.there))
        shown = theirs.get("/api/v1/sites/there/board").json()["rooms"][0]["beds"][0]
        assert shown["allocation"]["who"]["name"] == "Sami"
        assert dana.get("/api/v1/sites/here/board").json()["waiting"] == []
        send(theirs, "POST", "stays", {"hold": shown["allocation"]["id"]})
        assert [entry.closed_at is None for entry in rows(WaitlistEntry)] == [False]

    def test_never_at_a_protected_shelter_or_another_organisation(self, world, dana):
        for site in (world.there, world.elsewhere):
            answer = register(dana, beds=[world.bed("04", site=site).pk])
            assert answer.status_code == 404
        assert rows(Guest) == []


class TestSuggestions:
    def ask(self, client, **more):
        return send(client, "POST", "bed-suggestions", form(**more)).json()["suggestions"]

    def test_only_free_or_nearly_free_beds(self, world, dana):
        world.bed("closed", state="closed"), world.bed("dirty", state="cleaning")
        taken = world.bed("taken")
        send(dana, "POST", "bed-holds", {"bed": taken.pk, "guest": world.guest("First").pk})
        world.bed("free")
        found = self.ask(dana)
        assert [item["beds"][0]["label"] for item in found] == ["free", "dirty"]
        assert [item["ready"] for item in found] == [True, False]

    def test_a_protected_shelter_is_never_suggested(self, world, dana):
        world.bed("04", site=world.there)
        assert self.ask(dana) == []

    def test_the_demo_shows_the_beds_of_the_design(self, client, db, settings):
        settings.DEMO_MODE, settings.DEMO_CLOCK = True, "frozen"
        call_command("seed_demo")
        client.post("/api/v1/demo/login", {"persona": "dana"}, content_type="application/json")
        board = client.get("/api/v1/sites/harbour-street/board").json()
        body = {
            "site": "harbour-street",
            "nickname": "Sami",
            "birth_year": 1985,
            "speaks": "Arabic, some English",
            "needs": ["lower_bunk"],
            "fits": ["men", "step_free"],
            "guest": board["waiting"][0]["who"]["id"],
        }
        [match] = send(client, "POST", "guests/duplicate-check", body).json()["matches"]
        assert match["nickname"] == "Samy"
        assert match["last_stay"] == {"site": "Linden House", "on": "2026-12-02"}
        found = send(client, "POST", "bed-suggestions", body).json()["suggestions"]
        short = [
            (
                item["beds"][0]["label"],
                [reason["code"] for reason in item["good"]],
                [reason["code"] for reason in item["bad"]],
            )
            for item in found
        ]
        assert short == [
            ("1-07", ["lower_bunk", "near_toilets", "quiet_spot"], []),
            ("04", ["lower_bunk", "stayed_before"], ["minutes_away"]),
            ("1-11", ["same_language"], ["cleaning", "upper_bunk"]),
        ]


@pytest.mark.parametrize("role", [Role.KITCHEN_LEAD, Role.OUTREACH_WORKER, Role.VOLUNTEER])
def test_database_shows_consents_and_merges_to_nobody_else(world, dana, role):
    register(dana, consents=[{"purpose": SHARES, "agreed": True}])
    with rls.acting(load_actor(world.staff(role)).context()):
        for model in (Guest, Consent, Merge, Household, WaitlistEntry):
            assert model.objects.count() == 0, model


def test_names_stay_out_of_the_log(world, dana, caplog):
    for body in ({"beds": ["nonsense"]}, {"birth_year": 3000}, {}, {"same_as": world.bed().pk}):
        register(dana, nickname="Zebulon", **body)
        check(dana, nickname="Zebulon", **body)
    assert "Zebulon" not in caplog.text
