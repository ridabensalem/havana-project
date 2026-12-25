# Havana Home Residence: technical requirements

Version of 25 December 2026.

## System overview

Havana Home is a management system that runs several shelters from one platform: beds, guests, meals, stock, outreach, housing, volunteers and donations. It is a portfolio project, so it uses invented data only and never real guest records.

The business goals are in the [business requirements](REQUIREMENTS-BUSINESS.md).

**Apps**

- **Staff console:** a web app for daily shelter work and management
- **Outreach app:** an installable web app for phones that keeps working without a connection
- **Public site:** volunteering, donations and live need lists, with no guest information

**Roles**

| Role | Can do | Cannot do |
| --- | --- | --- |
| Intake worker | Register guests, assign beds, check in and out | Read case notes |
| Case worker | Manage plans, notes and housing for assigned guests | Open other workers’ cases without a recorded reason |
| Outreach worker | Record contacts, request beds and transport | Browse the full guest list |
| Kitchen and stock lead | Plan meals, manage stock and see dietary counts | See guest names |
| Volunteer | Choose shifts and see own tasks | See guest records |
| Shelter manager | Manage one site, its staff and reports | Change other sites |
| Organisation admin | Manage sites, roles and settings | Read case notes by default |
| Auditor | Read the audit trail and anonymous reports | Change anything |

## Architecture

The system is one deployable API with strict module boundaries, plus a background worker. This keeps bed and guest changes in one database transaction and is realistic for one developer to run.

See the diagram in [ARCHITECTURE.md](ARCHITECTURE.md).

Each module owns its tables and is used only through its public interface. Changes that trigger alerts are first saved to an outbox table in the same transaction, so an alert is not lost if the queue is down. The worker also writes its results to the database.

**Chosen stack**

| Part | Choice | Reason |
| --- | --- | --- |
| Apps | Angular | One workspace holds all three apps and shared components; its service worker supports offline outreach |
| API and worker | Django, Django REST Framework and Celery | One Django app per module; the API description generates the typed Angular client |
| Database | PostgreSQL | Exclusion constraints, row-level security and text search |
| Queue and cache | Redis with Celery | Scheduled jobs and retries |
| Login | django-allauth with two-step login | Keeps the designed sign-in screen and avoids running a second server |
| Live updates | Server-sent events | The bed board only needs updates from the server; Django runs in ASGI mode to hold the connections open |
| Running it | Docker, GitHub Actions and OpenTelemetry | Repeatable setup, automatic checks and tracing |

## Functional requirements

The system has eight modules. Phase numbers match the build plan below.

Canada’s [HIFIS](https://housing-infrastructure.canada.ca/homelessness-sans-abri/hifis-sisa/index-eng.html) already covers intake, case management, housing matching and reporting for real providers. We use it as a reference for the domain, then add offline outreach, weather response, kitchen stock and volunteer planning.

| ID | Module | The system must | Phase |
| --- | --- | --- | --- |
| G1 | Guests and intake | Register a guest with a nickname only; legal name and papers are optional | 1 |
| G2 | Guests and intake | Record what each guest agrees to share, with whom and until when | 1 |
| G3 | Guests and intake | Warn about possible duplicate guests before saving | 3 |
| G4 | Guests and intake | Link family members so they are placed together | 1 |
| B1 | Beds and stays | Show live beds by site, room, type and accessibility | 1 |
| B2 | Beds and stays | Hold, assign, move, check in and check out without double booking | 1 |
| B3 | Beds and stays | Suggest suitable beds and explain each suggestion | 3 |
| B4 | Beds and stays | Keep a waiting list and offer a bed when one is released | 3 |
| C1 | Cases and housing | Create a personal plan with goals, tasks, documents and reminders | 2 |
| C2 | Cases and housing | Keep case notes private to the assigned team | 2 |
| C3 | Cases and housing | Track homes, applications, rent help and follow-up visits | 4 |
| O1 | Outreach | Record a contact and request a bed while offline, then sync later | 3 |
| O2 | Outreach | Plan team routes and transport on cold nights | 4 |
| O3 | Outreach | Open the cold-night plan when the forecast meets a site’s rule | 4 |
| M1 | Meals and stock | Plan meals from guest numbers and dietary needs | 2 |
| M2 | Meals and stock | Track stock by batch and expiry date, and warn when it runs low | 2 |
| V1 | Volunteers | Publish shifts, check required skills and prevent clashes | 2 |
| V2 | Volunteers | Find a replacement when someone cancels | 4 |
| D1 | Donations | Record money and goods, issue receipts and show what they funded | 4 |
| D2 | Donations | Publish a live need list based on low stock | 4 |
| A1 | Access and audit | Manage organisations, sites, staff, roles and login | 1 |
| A2 | Access and audit | Record who viewed or changed each guest record | 1 |
| R1 | Reports, across modules | Show occupancy, meals, waiting time and housing results by site | 2 |
| R2 | Reports, across modules | Forecast bed demand for the next 7 nights | 5 |

## Hard technical problems

These seven problems make the project more than forms over a database. Each one ends in a test that can be shown in the portfolio.

| Problem | Approach | Proof |
| --- | --- | --- |
| Two workers assign the last bed at once | A PostgreSQL exclusion constraint blocks overlapping stays for the same bed; the loser gets fresh options | 200 parallel requests for one bed produce exactly one stay |
| Outreach phones lose connection | Actions are saved in an encrypted local queue with unique IDs; the server ignores repeats and flags edit conflicts. An offline bed request is never shown as confirmed | Replaying, reordering and repeating the queue loses nothing and duplicates nothing |
| The same guest is registered twice | Compare names, aliases, birth year and spelling in different alphabets; a person confirms every merge, and it can be undone | Precision and recall measured on a labelled invented dataset |
| Bed matching must be fair | Fixed rules first (safety, accessibility, family), then a score with visible reasons; staff decide and record overrides | Tests for every rule, plus a report comparing results across groups |
| Staff see only what they should | Role, site, assignment and guest consent are checked in the API and again by row-level security in the database | Automated tests try every role against every type of record |
| Forecasts change near the limit | Separate start and stop limits, a minimum duration and a manual override prevent the plan switching on and off | Replaying a changing forecast opens the plan once and sends one alert per person |
| Bed demand must be predicted | Compare a model with a simple “same night last week” baseline; show a range, not one number | The model is used only if its error is lower than the baseline |

Forecast results on invented data show the method, not real-world accuracy.

## Data model and API

Every record belongs to an organisation, and most belong to a site, so one installation can serve many shelters safely.

| Area | Main tables | Key rule |
| --- | --- | --- |
| Structure | organisation, site, room, bed | A closed bed cannot be assigned |
| People | guest, guest\_alias, household, consent | Each consent has a purpose, recipient and end date |
| Stays | bed\_hold, stay, waitlist\_entry | Holds expire; stays for one bed cannot overlap |
| Cases | case, goal, note, document, referral | Edited notes keep their earlier versions |
| Housing | home, application, tenancy, visit | A tenancy starts only from an accepted application |
| Outreach | contact, cold\_plan, trip, sync\_action | Each offline action is applied once |
| Kitchen | meal\_plan, item, batch, stock\_movement | Stock is the sum of its movements and is never edited directly |
| Community | volunteer, skill, shift, donation, receipt | Money is stored in the smallest currency unit |
| Control | staff\_user, role\_assignment, audit\_event, outbox | Audit events can be added but not changed |

**Example API calls**

```
GET  /v1/sites/{siteId}/beds?status=free
POST /v1/bed-holds
POST /v1/stays
POST /v1/stays/{stayId}/check-out
POST /v1/guests/duplicate-check
POST /v1/sync/actions
POST /v1/cold-plans/{planId}/override
GET  /v1/reports/occupancy?from=&to=
```

The API is described in OpenAPI. Create calls accept an idempotency key, lists use cursors, and errors share one format.

## Security, privacy and quality

Guest safety comes first: a leaked name or location could put someone in danger.

**Security and privacy**

- Two-step login for every staff account, and short sessions on shared computers
- Encryption in transit and at rest, with a separate key for identity papers
- Emergency access to a case needs a written reason and alerts the manager
- Protected sites, such as a women’s shelter, never show their address in public pages, messages or exports
- Retention dates per record type, plus export and deletion on request
- Reports hide small groups so that one guest cannot be identified
- A threat model and a self-check against [OWASP ASVS 5.0.0](https://asvs.owasp.org/), the current stable version

**Quality targets**

These are proposed targets, measured on a dataset of 20 sites, 1,000 beds and 50,000 invented guests.

| Area | Target |
| --- | --- |
| Speed | 95% of common reads under 300 ms and bed assignments under 500 ms, with 200 active users |
| Live updates | A bed change appears on other screens within 2 seconds |
| Offline | A full 12-hour outreach shift works without a connection |
| Recovery | Restore from backup in under 1 hour, losing at most 15 minutes of data |
| Accessibility | [WCAG 2.2](https://w3.org/WAI/standards-guidelines/wcag/new-in-22/) level AA |
| Languages | At least three, including one written right to left |
| Testing | Every “Proof” test above runs automatically before release |
| Monitoring | Each request can be traced from app to database, with no guest details in logs |

## Build plan

Each phase ends with something that works and can be shown, so the portfolio is useful before the whole system is finished.

**Design comes first.** The UI/UX design of the main screens is reviewed and approved before any development starts.

1. **Core shelter.** Login, roles, sites, guests, consent, live beds and audit. Done when the last-bed test passes and a guest can go from intake to check-out.
2. **Daily operations.** Cases, meals, stock, volunteer shifts and reports. Done when one invented shelter can run a full simulated week.
3. **Smart and offline.** Outreach app, sync, duplicate detection, bed matching and waiting list. Done when the offline replay and matching tests pass.
4. **Whole network.** Several sites, cold-night plan, transport, housing and donations. Done when a simulated cold night runs across three shelters.
5. **Forecast and polish.** Demand forecast, load test, security review and public demo. Done when every quality target has a published result.

**What the portfolio shows**

- A live demo with a login for each role and a button to reset the invented data
- A short video of a simulated cold night
- The code, automated checks and test results
- Decision records explaining the main technical choices
- A case study covering the problem, trade-offs and what did not work

## Choices to confirm

- [ ] Are you building it alone or with a team, and how many hours a week?
- [ ] Should the portfolio highlight full-stack, backend, data or design skills?
- [ ] Which languages should the interface support?
