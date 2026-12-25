"""Row-level security only works if the application user cannot get around it."""

import psycopg
import pytest
from django.conf import settings
from django.db import connection

pytestmark = pytest.mark.django_db


@pytest.fixture
def app_connection():
    with psycopg.connect(
        host=settings.DATABASES["default"]["HOST"],
        dbname=connection.settings_dict["NAME"],
        user=settings.DB_APP_USER,
        password=settings.DB_APP_PASSWORD,
    ) as app:
        yield app


def test_app_user_has_no_special_powers(app_connection):
    row = app_connection.execute(
        "SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole"
        " FROM pg_roles WHERE rolname = current_user"
    ).fetchone()
    assert row == (False, False, False, False)


def test_app_user_owns_no_tables(app_connection):
    row = app_connection.execute(
        "SELECT count(*) FROM pg_tables WHERE tableowner = current_user"
    ).fetchone()
    assert row == (0,)


def test_app_user_can_use_tables_but_not_create_them(app_connection):
    app_connection.execute("SELECT count(*) FROM access_staffuser")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_connection.execute("CREATE TABLE public.sneaky (id int)")


def test_running_system_connects_as_the_app_user():
    from config import settings as running

    assert running.database("app")["USER"] == settings.DB_APP_USER
    assert running.database("app")["USER"] != running.database("owner")["USER"]
