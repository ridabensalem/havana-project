"""Row-level security only works if the application user cannot get around it."""

import pytest
from django.conf import settings
from django.db import DatabaseError, connection, transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def app_connection():
    """The ordinary connection. conftest.py makes sure that tests use the app user."""
    with connection.cursor() as cursor:
        yield cursor


def test_tests_run_as_the_app_user(app_connection):
    app_connection.execute("SELECT current_user")
    assert app_connection.fetchone() == (settings.DB_APP_USER,)


def test_app_user_has_no_special_powers(app_connection):
    app_connection.execute(
        "SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole"
        " FROM pg_roles WHERE rolname = current_user"
    )
    row = app_connection.fetchone()
    assert row == (False, False, False, False)


def test_app_user_owns_no_tables(app_connection):
    app_connection.execute("SELECT count(*) FROM pg_tables WHERE tableowner = current_user")
    row = app_connection.fetchone()
    assert row == (0,)


def test_app_user_can_use_tables_but_not_create_them(app_connection):
    app_connection.execute("SELECT count(*) FROM access_staffuser")
    with pytest.raises(DatabaseError, match="permission denied"), transaction.atomic():
        app_connection.execute("CREATE TABLE public.sneaky (id int)")


def test_running_system_connects_as_the_app_user():
    from config import settings as running

    assert running.database("app")["USER"] == settings.DB_APP_USER
    assert running.database("app")["USER"] != running.database("owner")["USER"]
