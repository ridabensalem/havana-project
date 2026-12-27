import pytest

from modules.core import clock, demo

pytestmark = pytest.mark.django_db

URL = "/api/v1/demo/reset"


def test_reset_answers_204_in_demo_mode_without_a_csrf_token(settings):
    from django.test import Client

    settings.DEMO_MODE = True
    response = Client(enforce_csrf_checks=True).post(URL, {}, content_type="application/json")
    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.parametrize("method", ["get", "post"])
def test_reset_does_not_exist_outside_demo_mode(client, settings, method):
    settings.DEMO_MODE = False
    response = getattr(client, method)(URL)
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_reset_can_only_be_called_so_often(client, settings, monkeypatch):
    # Loading the data 130 times can take longer than the minute that the limit counts.
    monkeypatch.setattr("modules.core.demo.reset", lambda: None)
    settings.DEMO_MODE = True
    codes = {client.post(URL).status_code for _ in range(130)}
    assert codes == {204, 429}


@pytest.fixture
def running(settings, monkeypatch):
    settings.DEMO_MODE, settings.DEMO_CLOCK = True, "running"
    resets = []
    monkeypatch.setattr(demo, "reset", lambda: resets.append(clock.demo_round()))
    return resets


def test_a_running_demo_begins_again_once_each_round(running, monkeypatch):
    for number in (7, 7, 8, 8):
        monkeypatch.setattr(clock, "demo_round", lambda number=number: number)
        demo.begin_again()
    assert running == [7, 8]


def test_a_failed_beginning_is_tried_again(running, monkeypatch):
    monkeypatch.setattr(demo, "reset", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        demo.begin_again()
    monkeypatch.setattr(demo, "reset", lambda: running.append("again"))
    demo.begin_again()
    assert running == ["again"]


@pytest.mark.parametrize(("mode", "clock_is"), [(False, "running"), (True, "frozen")])
def test_nothing_begins_again_by_itself_elsewhere(running, settings, mode, clock_is):
    settings.DEMO_MODE, settings.DEMO_CLOCK = mode, clock_is
    demo.begin_again()
    assert running == []
