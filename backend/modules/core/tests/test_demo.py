import pytest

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
