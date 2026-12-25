# 1. Two database users, and who gets the owner's password

## Context

Row-level security is the second lock on guest data. PostgreSQL does not apply it to superusers or, by default, to the user that owns a table. Migrations and test databases still need an owner.

## Choice

- `havana_owner` creates tables and test databases. It is not a superuser.
- `havana_app` runs the API, worker and scheduler. It owns nothing, cannot create tables and cannot skip policies.
- The first `core` migration gives `havana_app` the right to read and write rows in every table the owner makes. A module that needs less, such as audit events, takes rights away in its own migration.
- The API container migrates when it starts, then drops the owner's password before it answers requests. This keeps the system at six services.
- Tests run as the owner, because they create a database. Tests about access must open a second connection as `havana_app`. See `modules/core/tests/test_database_users.py`.

## Consequences

- A test that uses only the normal connection does not prove anything about row-level security.
- The owner's password is still in the API container's configuration. A public installation should run migrations as a separate job, so the API container never has it. Do this in step 17.
- The users are created only when the database volume is empty. After changing their names or passwords in `.env`, change them in PostgreSQL too, or start with a new volume.
