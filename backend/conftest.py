import pytest
from django.db import connection
from django.test import Client, TransactionTestCase

from config.settings import database


def _sign_in_to_database_as(role):
    connection.close()
    connection.settings_dict.update({key: database(role)[key] for key in ("USER", "PASSWORD")})


@pytest.fixture(scope="session")
def django_db_setup(django_test_environment, django_db_blocker):
    """The owner makes the test database. Tests then use it as the restricted app user.

    So row-level security applies in every test, exactly as in the running system.
    """
    from django.test.utils import setup_databases, teardown_databases

    with django_db_blocker.unblock():
        _sign_in_to_database_as("owner")
        created = setup_databases(verbosity=0, interactive=False)
        _sign_in_to_database_as("app")
    yield
    with django_db_blocker.unblock():
        _sign_in_to_database_as("owner")
        teardown_databases(created, verbosity=0)


@pytest.fixture(autouse=True)
def private_cache(settings, request):
    """Each test gets an empty cache, so tests never touch the running system's Redis cache."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": request.node.nodeid,
        }
    }


@pytest.fixture
def client():
    """Requests arrive through one proxy, as they do behind Caddy."""
    return Client(headers={"x-forwarded-for": "203.0.113.5"})


@pytest.fixture
def world(db):
    from testing import World

    return World()


@pytest.fixture
def committed_world(transactional_db, monkeypatch):
    """For tests with several connections, which only see committed rows.

    Emptying the tables afterwards needs the owner. The app user may not empty audit events.
    """
    from testing import World

    empty_tables = TransactionTestCase._fixture_teardown

    def as_owner(case):
        _sign_in_to_database_as("owner")
        try:
            empty_tables(case)
        finally:
            _sign_in_to_database_as("app")

    monkeypatch.setattr(TransactionTestCase, "_fixture_teardown", as_owner)
    return World()
