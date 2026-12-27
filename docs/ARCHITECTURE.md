# Architecture

One Angular workspace, one Django application and one PostgreSQL database. Slow work runs in a background worker. One developer can run all of it with Docker.

```mermaid
flowchart LR
  subgraph Browser
    P[Public site<br/>/]
    S[Staff console<br/>/staff/]
    O[Outreach app<br/>/outreach/<br/>works offline]
  end
  P & S & O --> C[Caddy<br/>one address]
  C --> A[Django API<br/>ASGI]
  A --> D[(PostgreSQL)]
  A <--> R[(Redis)]
  W[Celery worker<br/>and scheduler] <--> R
  W --> D
  A -. live bed changes .-> S
  W --> X[Weather, email, SMS<br/>test mode]
```

## Versions

Checked on 25 December 2026. Use the newest patch release of each line.

| Part | Version | Why |
| --- | --- | --- |
| Angular, CLI, CDK, service worker | 22 | Current release, supported until June 2028 |
| TypeScript | 6.0 | Angular 22 accepts 6.0 only, not 7 |
| Node.js | 24 (24.15 or newer) | Accepted by Angular 22 |
| Django | 5.2 LTS | Security fixes until April 2028. Django 6.1 is newer, but django-celery-beat 2.9 does not accept it yet |
| Python | 3.13 | Works with every package below |
| Django REST Framework | 3.18 | API |
| drf-spectacular | 0.30 | Writes the OpenAPI description |
| django-allauth | 65 | Login and two-step login, headless mode |
| Celery with django-celery-beat | 5.7 and 2.9 | Background and scheduled jobs |
| psycopg | 3 | PostgreSQL driver |
| PostgreSQL | 17 | Exclusion constraints, row-level security, `pg_trgm`, `btree_gist` |
| Redis | 7 or newer | Queue and live updates |

## Folders

```
CLAUDE.md
docker-compose.yml          db, redis, api, worker, scheduler, web
.github/workflows/ci.yml
backend/
  pyproject.toml            dependencies, ruff, pytest, import rules
  config/                   settings, urls, asgi, celery
  modules/
    core/                   clock, errors, idempotency, outbox, row-level security, live events, demo
    access/                 A1 A2   organisation, site, staff_user, role_assignment, audit_event
    guests/                 G1-G4   guest, guest_alias, household, consent
    beds/                   B1-B4   room, bed, allocation, waitlist_entry
    cases/                  C1-C3   case, goal, task, note, document, referral, home, application, tenancy, visit
    outreach/               O1-O3   contact, team, bed_ask, cold_plan, trip, sync_action
    kitchen/                M1-M2   meal_plan, item, batch, stock_movement
    records/                how long records stay, a copy for a guest, deleting on request
    volunteers/             V1-V2   volunteer, skill, shift, signup
    donations/              D1-D2   donation, receipt, need, pledge
    reports/                R1-R2   read-only queries across modules
frontend/
  angular.json
  projects/
    ui/                     tokens, icons, shared components, app shell
    api/                    generated client, session, live events
    staff/                  staff console
    outreach/               installable phone app
    public/                 public site
design/                     approved design. Only approved new screens may be added
docs/
```

Each backend module has the same shape:

| File | Holds |
| --- | --- |
| `models.py` | Tables, constraints. Private to the module |
| `services.py` | Everything that changes data |
| `selectors.py` | Everything that reads data |
| `api.py` | The functions other modules may call. The only file they may import |
| `views.py`, `serializers.py`, `urls.py` | HTTP. No business rules |
| `tasks.py` | Celery jobs. Each one is safe to run twice |
| `tests/` | |

`import-linter` enforces the `api.py` rule in CI. `reports` may read other modules through their `api.py` only. `core` imports no other module.

## Beds: one table for holds and stays

This is the most important decision in the system. A hold and a stay both occupy a bed, so they share one table. Two tables could not be protected by one database constraint.

`beds_allocation`

| Column | Meaning |
| --- | --- |
| `bed` | |
| `guest` or `household` | Exactly one is set. A household is used while its members are not registered yet |
| `kind` | `hold` or `stay` |
| `period` | `tstzrange`. A hold is `[now, now + 15 minutes)`. A stay is `[checked in, checked out)`, open-ended until check out |
| `cancelled_at` | Set when staff release a hold |

```sql
EXCLUDE USING gist (bed_id WITH =, period WITH &&) WHERE (cancelled_at IS NULL)
EXCLUDE USING gist (guest_id WITH =, period WITH &&) WHERE (cancelled_at IS NULL)
```

- **A hold expires by itself.** Its range ends, so a new allocation no longer overlaps. No job is needed to free the bed. A scheduled job only announces the change to open screens.
- **Check in** changes the same row from `hold` to `stay` and opens the end of its range, in one transaction with a lock on the row. If the hold has ended, it creates a new allocation and lets the constraint decide.
- **Check out** closes the range and sets the bed to `cleaning`.
- **Bed state** is `ready`, `cleaning` or `closed` on the bed. Free, held and occupied are calculated from allocations. Lock the bed row before allocating, and refuse a bed that is not ready.
- **One action holds one bed**, as on the approved board. When several beds are allocated together for a household, do it in one transaction and lock the beds in id order so two workers cannot deadlock.
- **Losing the race** returns `409` with code `bed_taken` and up to three fresh suggestions, so the worker can choose again immediately.

## Time

All business code asks `core.clock.now()`. Never use `timezone.now()`, `datetime.now()` or the database's `now()` directly. This makes the demo clock and time-based tests possible. The API returns server time so that countdowns do not depend on the computer's clock.

## Login and permissions

- **django-allauth in headless browser mode** gives the API for email, password and a code from an authenticator app. The Angular sign-in screen stays exactly as designed, which a separate login server would replace with its own page.
- **Session cookie**, `HttpOnly`, `Secure` and `SameSite=Lax`, with Django's CSRF protection. No tokens in browser storage. All three apps and the API share one address, so CORS stays off.
- **Shared computer** ticked: the session ends after 10 minutes without activity. The Angular app returns to sign in and clears what is on screen.
- **Roles** are assigned per site or per organisation, with a start and an end date.
- **Object rules** live in one policy file per module. Each endpoint declares the policy it uses, and a test fails if an endpoint has none.
- **Emergency access** to a case needs a written reason, lasts one hour, is audited and alerts the manager.

**Row-level security is the second lock.** Two database users exist: an owner for migrations, and an app user that does not own tables and cannot bypass policies. A base API view sets the staff id, organisation, sites and roles with `set_config(..., true)` after login is checked and inside the request transaction, so nothing leaks between pooled connections. The worker sets its own context for each job. Without a context, policies return no rows.

**Field-level privacy** uses a separate serializer for each audience, such as `BedForIntake` and `FoodNeedsForKitchen`. Never remove private fields in the frontend.

**Audit events** record who, what, which guest, when and why, for reads and changes. The app user has permission to insert and select, not to update or delete.

## API conventions

- Base path `/api/v1/`. Generated OpenAPI at `/api/v1/schema/`. `frontend/projects/api` is generated from it with `ng-openapi-gen`, and CI fails if it is out of date.
- Send codes and times, not sentences: `{"source": "at_door", "since": "…"}`. The frontend writes "Waiting at the door since 18:25" in the reader's language.
- Create calls require an `Idempotency-Key` header. The same key and body return the first answer. The same key with another body returns `409`.
- Lists use cursors.
- Every error has one shape:

```json
{ "code": "bed_taken", "message": "Someone else took this bed.", "fields": {}, "details": {} }
```

| Screen | Main calls |
| --- | --- |
| Sign in | `/_allauth/browser/v1/…`, `GET /me` |
| Bed board | `GET /sites/{slug}/board`, `POST /bed-holds`, `DELETE /bed-holds/{id}`, `POST /beds/{id}/ready`, `GET /live` |
| New guest | `POST /guests/duplicate-check`, `POST /bed-suggestions`, `POST /guests`, `POST /guests/{id}/merges`, `DELETE /merges/{id}` |
| Arrivals | `GET /sites/{slug}/arrivals`, `PATCH /arrivals/{id}/steps`, `POST /stays`, `POST /stays/{id}/check-out` |
| Case plan | `GET /cases/{id}`, `PATCH /tasks/{id}`, `POST /cases/{id}/notes`, `POST /cases/{id}/referrals`, `POST /cases/{id}/emergency-access` |
| Kitchen | `GET /sites/{slug}/kitchen`, `PATCH /meal-plans/{id}`, `POST /stock-movements` |
| Cold night | `GET /cold-plans/tonight`, `POST /cold-plans`, `POST /cold-plans/{id}/override`, `GET` and `POST /cold-plans/rides/{team}`, `GET`, `PUT` and `DELETE /cold-plans/extra-beds/{slug}`, `POST /cold-plans/extra-beds/{slug}/show` |
| Outreach | `GET /outreach/tonight`, `POST /sync/actions` |
| Outreach requests at the desk | `GET /outreach/requests`, `POST /outreach/requests/{id}/no-bed` |
| Homes | `GET` and `POST /homes`, `GET` and `PUT /homes/{id}`, `POST /homes/{id}/applications`, `POST /applications/{id}/sent`, `/answer`, `/stop` and `/tenancy`, `GET /tenancies/{id}`, `PUT /tenancies/{id}/rent-help`, `POST /follow-ups/{id}` |
| Donations | `GET /donations`, `POST /donations/purchases`, `POST /donations/goods` |
| Public | `GET /public/needs`, `GET /public/shifts`, `POST /public/pledges`, `POST /public/signups`, `POST /public/gifts`, `GET /public/receipts/{number}` |

Signs of a bad public endpoint: it needs a login, returns an internal id, or names a protected site.

## Live bed board

`GET /api/v1/live?site=…` is a server-sent event stream from an async Django view, served by Uvicorn.

1. A service changes a bed and writes an event to the outbox in the same transaction.
2. After commit, the event is published to Redis. A worker job publishes any that were missed.
3. The stream sends only `{"type": "beds_changed", "site": "…", "version": 1042}`. It never contains guest data.
4. The board fetches fresh data through the normal API, so normal permissions apply.

The stream sends a heartbeat every 20 seconds and closes after 5 minutes. The browser reconnects, which checks the session and permissions again. It must not hold a database connection while waiting. After a reconnect the board always fetches once. If live updates stop, the board says so.

## Outreach without a connection

- `@angular/service-worker` stores the app, fonts and icons. Its scope is `/outreach/` only.
- **Dexie** stores contacts and a queue of actions in IndexedDB. Each action has a UUID, a sequence number, the time on the phone and the version of the record it changed.
- **Encrypted on the phone** with AES-GCM through WebCrypto. The key is derived from a PIN chosen at the start of the shift, kept in memory only and never stored. A short PIN slows down someone who finds the phone but does not stop an expert with a copy of its storage, so write that limit in the threat model.
- `POST /sync/actions` accepts a batch and returns a result for each action: `applied`, `already_applied`, `conflict` or `rejected`. A unique constraint on the action UUID makes repeats harmless. The batch names the staff member it belongs to, and anyone else gets `someone_else`. The answer also holds the newest list, which the phone stores in the same step as it deletes what was sent.
- A conflict is shown to a person. Nothing is overwritten silently.
- **Bed request states** are `waiting_on_phone`, `sent`, `confirmed`, `declined`, `lapsed` (the hold ended) and `closed` (nobody is looking any more, without saying why). Only the server can set the last four.
- See `docs/decisions/0013-outreach-offline.md` for the reasons and `docs/THREAT-MODEL.md` for the limits.
- Records are removed from the phone 24 hours after they are synced, and all of them on sign out. Warn before signing out with unsent records.
- Background sync is not available in every browser. Send when the app opens, when the connection returns and every 30 seconds while open.

## Bed suggestions and duplicates

Both are plain functions with no database access, so they are easy to test and explain.

- **Suggestions:** fixed rules first (bed ready, room type, accessibility, household together, safety separation), then a score. The function returns the bed, reasons for and reasons against. Choosing another bed asks for a few words and records them.
- **Duplicates:** normalise and transliterate names, then compare sound, spelling, aliases and birth year. An index of search keys keeps it quick (`docs/decisions/0015-duplicates-offers-and-keeping-apart.md`). The result includes its reasons. A merge moves links to the kept record and stores what it moved, so undo restores it.

The screens for both are in step 6, before the full versions planned for phase 3. Step 6 builds simple versions with the same inputs and outputs. Step 14 improves them without changing the screen.

## Cold night plan

A scheduled job fetches the forecast every 30 minutes. The rule opens the plan at or below one temperature and closes it above a higher one, with a minimum duration. The decision is a plain function from (forecast, current state, time) to (new state, reason). Each person gets one alert per opening, enforced by a unique constraint. A manual override needs a reason and wins until the plan closes.

## Traces, logs and backups

- **Traces:** the app sends a random `traceparent`, the API continues it down to each query. Names of spans come from fixed lists, never from data. `infra/tracing.yml` shows them.
- **Logs:** `modules/core/logs.py` writes the kind and place of an error, never its words.
- **Backups:** `infra/backup/` adds a daily copy and the log of the database, encrypted. `infra/backup-test.sh` destroys a database and brings it back.
- See `docs/decisions/0019-traces-and-logs.md` and `0020-speed-backups-and-demo.md`.

## Demo mode

Exists only when `DEMO_MODE=1`. Otherwise these addresses answer 404.

| Address | Does |
| --- | --- |
| `POST /api/v1/demo/reset` | Restores the data in `design/demo-data.json` |
| `POST /api/v1/demo/login` with `{"persona": "dana"}` | Signs in as an invented staff member, without a code |

- Both accept a request without a CSRF token, because the design check calls them directly. Limit how often they can be called.
- `DEMO_CLOCK=running` is for a public demo. The clock runs from 18:40, and every `DEMO_ROUND_MINUTES` it begins again and a job restores the data. Visitors can then reset only 6 times an hour and cannot upload files. See `docs/decisions/0020-speed-backups-and-demo.md`.
- `?draft=demo` opens the new guest or new contact form with the example answers from `demo-data.json`. The normal form starts empty.
- In the outreach app, signing in as the demo worker also places the two unsent example records on the phone. Sync ignores those two, so the first screen looks like the design.

## Frontend conventions

- Standalone components, signals, `OnPush`, typed reactive forms, lazy routes, built-in control flow (`@if`, `@for`).
- Pages fetch data. Components in `ui` receive inputs and send outputs, and never call the API.
- No global state library. Each page has a small signal store as a service.
- **Transloco** for translations, because staff switch language without reloading. Every visible sentence has a key, including `aria-label` text.
- Dates, numbers and plurals go through one shared formatter that uses the site's time zone.
- CSS logical properties (`margin-inline-start`, not `margin-left`) so Arabic mirrors correctly.
- Set `data-ready="true"` on `<html>` after a page shows its first data. The design check waits for it.

## Tests

| Kind | Tool | Covers |
| --- | --- | --- |
| Rules | pytest | Suggestions, duplicates, cold plan, permissions |
| Database | pytest on real PostgreSQL | Constraints, row-level security, parallel requests |
| Roles | pytest | Every role against every endpoint, from one table in the test |
| Components | Vitest | Components with logic |
| Whole flows | Playwright | One flow per role |
| Accessibility | axe with Playwright | Every page |
| Design | `design/check` | Every approved screen |

The seven proofs in `REQUIREMENTS-TECHNICAL.md` under "Hard technical problems" are required tests. Name them `test_proof_1_last_bed` to `test_proof_7_forecast`, so that a visitor can find them.
