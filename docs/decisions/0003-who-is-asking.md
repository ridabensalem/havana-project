# 3. How the database knows who is asking

## Context

Row-level security decides per row. All requests share one database user, so PostgreSQL must be told which person is asking and what they may do.

## Choice

- `modules/core/rls.py` sets a few values for the length of one transaction: the person, their organisations, their sites, and each role with the places where it applies. Policies read them through functions such as `app_sites_as('shelter_manager')`.
- Roles keep their place. A manager at one shelter who leads the kitchen at another is not a manager at both.
- Without these values there are no rows. Forgetting them shows an empty page, never too much.
- `StaffView` sets them for every staff endpoint, before the endpoint's own policy runs. An error answer undoes the whole transaction.
- `rls.system()` is for work without a person: signing in, background jobs and demo data.
- Policies cover organisations, sites, role assignments and audit events. Staff accounts are protected in the API only, because sign-in must find an account before anyone is known.
- The app user has no right to change, delete or empty audit events.

## Consequences

- `rls.system()` gets past the policies. Each use needs a reason in review.
- Row-level security stops mistakes in our queries. It does not stop someone who can run their own SQL as `havana_app`, because they could set the values themselves.
- Every new table with guest data needs policies in its own migration, and a test like those in `modules/access/tests/test_row_level_security.py`.
