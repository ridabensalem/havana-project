import pytest

from modules.core import selectors

URL = "/api/v1/health"


@pytest.mark.django_db
def test_health_checks_the_real_database_and_redis(client):
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


@pytest.mark.django_db
def test_health_reports_a_broken_redis_without_details(client, settings):
    settings.REDIS_URL = "redis://:secret@127.0.0.1:1/0"
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "ok", "redis": "error"}
    assert "secret" not in response.content.decode()


def test_health_reports_a_broken_database(client, monkeypatch):
    monkeypatch.setattr(selectors, "database_works", lambda: False)
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json()["database"] == "error"
