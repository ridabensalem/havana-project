# Havana Home Residence

A management system for homeless shelters:

- **Staff console** for beds, guests, meals and case plans
- **Outreach app** for phones, which keeps working without a connection
- **Public site** for volunteers and donors

This is a portfolio project. **All people and data are invented.** Never add real guest records.

It is being built step by step from [docs/PROMPTS.md](docs/PROMPTS.md). **Done so far: steps 1 to 16.** [docs/results.md](docs/results.md) shows how well it works, and where it does not. A guest can be registered, get a bed, check in and check out, and make a plan with a case worker. The kitchen knows how much to cook. Visitors see what is needed, promise something or take a shift. Outreach teams write down whom they meet and ask for a bed, also without a connection. On a cold night the forecast opens a plan, and managers see who asked for a bed and who got one. Case workers follow a guest into a home of their own and visit them there. Anyone can give money, without a name, and see what it paid for. Managers and auditors see reports, and an admin looks after staff and shelters. All three apps speak English, Arabic and French. The Arabic and French texts are drafts that [a native speaker still has to check](docs/TRANSLATIONS-TO-CHECK.md).

## What works now

| | |
| --- | --- |
| ![Sign-in page with six demo buttons](docs/screenshots/sign-in.png) | ![Bed board with rooms, beds and a panel for the chosen bed](docs/screenshots/bed-board.png) |
| **Sign in** with a password and a code, or try the demo as one of six people. Each sees the menu of their role. | **Live bed board.** Open it in two browsers, hold a bed in one, and watch the other. 200 requests for one bed give it to exactly one guest. |
| ![Form for a new guest with a possible earlier record and suggested beds](docs/screenshots/new-guest.png) | ![Arrivals page with the steps for checking in a guest](docs/screenshots/arrivals.png) |
| **New guest** with a nickname only, or with consent, family, a check for earlier records and suggested beds. [Open the example](http://localhost:8080/staff/guests/new?draft=demo). | **Arrivals and departures** with steps that are saved as they are ticked, so another worker can continue. |
| ![Case plan with goals, steps, private notes and who opened the record](docs/screenshots/case-plan.png) | ![Bed board with a notice that someone opened a case, and why](docs/screenshots/manager-told.png) |
| **Case plans** with goals, reminders, referrals, private notes and encrypted identity papers. Only the case team can open one. | **Emergency access.** Anyone else needs a written reason and gets one hour. The manager and the team are told. |
| ![Kitchen with portions, food needs as numbers, stock and the week](docs/screenshots/kitchen.png) | ![Counting stock, with a reason for each difference](docs/screenshots/count-stock.png) |
| **Kitchen.** Portions follow from the beds. Food needs are numbers only, and with few guests not even those. | **Stock.** A count adds a line with a reason. Old lines can never be changed. |
| ![Public site with a house at night, some windows lit](docs/screenshots/public-site.png) | ![A manager's list of shifts and who comes](docs/screenshots/volunteers.png) |
| **Public site.** What runs low in the stock room, evenings that need people, and what a gift paid for. The first page works without JavaScript. | **Volunteers.** They take a shift with a link from an email, without an account. A manager publishes shifts and checks certificates. |
| ![Beds taken, dinners and waiting time for each shelter](docs/screenshots/reports.png) | ![The audit trail, with codes in place of guests](docs/screenshots/audit.png) |
| **Reports.** Beds, dinners and waiting time. Groups of fewer than 5 guests are hidden. | **Audit trail.** An auditor reads who did what, and can change nothing. Guests are codes, never names. |

| <img src="docs/screenshots/outreach-tonight.png" width="300" alt="Phone without a connection, with two records that wait"> | <img src="docs/screenshots/outreach-saved.png" width="300" alt="Phone that says: saved, but no bed is confirmed yet"> |
| **Outreach app.** It opens and saves without a connection, also after a restart, and sends later. Nothing is lost or sent twice. | **Honest about beds.** A request only looks confirmed after a shelter holds a bed. |

| ![The cold night plan with four numbers, a temperature chart, beds and teams](docs/screenshots/cold-night.png) | ![The same page when one person was turned away](docs/screenshots/turned-away.png) |
| --- | --- |
| **Cold night plan.** The forecast opens it once, and everyone on duty is told once. Weather, SMS and email to staff are invented. | **Honest about failure.** If someone was sent away, the page says it first. Nobody can edit that number. |

| ![A guest in a home of their own, with visits and rent help](docs/screenshots/home.png) | ![Gifts, what they paid for and what is left](docs/screenshots/donations.png) |
| --- | --- |
| **A home.** Nobody moves in before the landlord said yes. Four visits follow, and rent help ends on a day that everyone knows. | **Gifts.** Every cent of a purchase comes from a gift, and each giver sees their part. No money moves in this demo. |

The other pages behind the menu are not built yet.

## Run it

You need [Docker](https://www.docker.com/products/docker-desktop/).

```
cp .env.example .env
docker compose up --build
```

| Address | What |
| --- | --- |
| http://localhost:8080 | Public site |
| http://localhost:8080/staff/ | Staff console, opens the sign-in screen |
| http://localhost:8080/outreach/ | Outreach app |
| http://localhost:8080/api/v1/health | Says whether the database and Redis answer |
| http://localhost:8080/api/v1/schema/ | API description (OpenAPI) |

`./infra/smoke-test.sh` checks all of these at once. `docker compose down` stops the system, and adding `--volumes` also deletes its data.

### Sign in

In demo mode, press one of the "Try the demo as" buttons. No password is needed. The demo data comes back each time the API starts, or with `docker compose exec api python manage.py seed_demo`.

To sign in with a password and a code, first create an invented account. The command asks for a password of at least 8 characters:

```
docker compose exec api python manage.py create_staff name@example.org "Invented Name" intake_worker --site harbour-street
```

Then sign in at http://localhost:8080/staff/ and follow the steps with an authenticator app. `docker compose exec api python manage.py create_staff --help` lists the roles.

If you copied `.env` before step 3, add `TWO_STEP_KEY` from `.env.example`. Before step 8, also add `PAPERS_KEY`.

An outreach worker also needs a team. After `create_staff name@example.org "Invented Name" outreach_worker` and signing in once on the staff page:

```
docker compose exec api python manage.py put_in_team name@example.org "Team Station"
```

To keep two guests in different rooms, give the beds where they sleep now. `--end` stops it:

```
docker compose exec api python manage.py keep_apart harbour-street 1-01 1-02
```

For cold nights, say where a shelter can put extra beds, and what a team hands out:

```
docker compose exec api python manage.py extra_space linden-house "Day room" 6
docker compose exec api python manage.py team_tonight "Team North" --back 20:30 --gives blanket hot_drink
```

`COLD_PLAN_OPENS_AT` and `COLD_PLAN_CLOSES_ABOVE` in `.env` change the two temperatures.

Giving money is a test: no money moves and no card is asked for. `GIFTS_GO_TO` in `.env` says which organisation gets the gifts.

### The outreach app on your own phone

Phone and computer must be in the same Wi-Fi, at home and not in a public place: the demo is open to that network without a password.

1. Run `./infra/phone.sh`. It prints two addresses.
2. On the phone, open the first one, `http://…:8081/havana.crt`, and install the certificate.
   - **iPhone** (in Safari): allow the download. Then *Settings > General > VPN & Device Management > Havana Home phone test > Install*, and *Settings > General > About > Certificate Trust Settings*, switch it on.
   - **Android:** *Settings*, search for "CA certificate", *Install anyway*, choose `havana.crt`. The names differ a little from phone to phone.
3. Open the second one, `https://…:8443/outreach/`, and press "Outreach worker".
4. Put it on the home screen: *Share > Add to Home Screen* on an iPhone, *⋮ > Add to home screen* on Android. Open it from there once. On an iPhone, sign in there again, because the home screen app keeps its own data.
5. Wait until the bar at the top says "Connected. The 2 example records stay on this phone." Then switch on airplane mode. Meet someone new, tick the bed and save. Close the app completely and open it again: the record is still there.
6. Switch airplane mode off. The record is sent. On the computer, open the bed board as intake worker and hold a bed for them. The phone says "Bed confirmed" within 30 seconds.

**Afterwards, remove the certificate.** iPhone: *Settings > General > VPN & Device Management > Havana Home phone test > Remove Profile*. Android: *Settings*, search for "User credentials" or "Trusted credentials", *User*, remove "Havana Home phone test". Then delete the app from the home screen and run `./infra/phone.sh stop` on the computer.

If the phone cannot open the address, the Wi-Fi may keep devices apart, or the computer has more than one network. Then try `PHONE_HOST=192.168.… ./infra/phone.sh` with the right address.

### Email

Volunteers get a link by email. The demo sends none and shows the link on the page. For a real installation, set `PUBLIC_URL` and the `EMAIL_` values in `.env`. Without them nobody can take a shift.

## Work on it

The frontend also needs Node.js 24.15 or newer, or 26.

```
cd frontend
npm ci
npm start -- staff      http://localhost:4200/staff/, using the API on port 8080
```

The API restarts by itself when a Python file changes. After changing a job, a dependency or a migration, restart by hand:

```
docker compose restart worker scheduler      changed jobs
docker compose restart api                   new migrations
docker compose up --build                    changed dependencies
```

### Checks

```
docker compose exec api pytest                                  all backend tests
docker compose exec api pytest -k test_proof_1_last_bed         200 requests for the last bed
docker compose exec api pytest -s -k proof_3                    duplicate guests: how many are found, and how many warnings are wrong
docker compose exec api pytest -s -k proof_4                    fair suggestions: what each group of guests gets
docker compose exec api pytest -k proof_5                       every role against every type of record
docker compose exec api pytest -k "proof_6 or simulated"        the cold night plan, and a whole cold night
docker compose exec api pytest -k "homes or donations"          nobody moves in without a yes, and gifts add up to the cent
docker compose exec -e TEST_PART=_2 api pytest tests            a second run at the same time, with its own database
docker compose exec api ruff check .
docker compose exec api ruff format --check .
docker compose exec api mypy .
docker compose exec api lint-imports
cd frontend && npm test
cd frontend && npm run lint
cd frontend && npm run api       writes the API client again
cd frontend && npm run e2e       browser tests: keyboard, accessibility, real sign-in, live beds, new guest, arrivals,
                                 cases, kitchen, public site, admin pages, outreach offline, cold nights, homes and gifts, and one guest from registration to check out
cd design/check && npm run check -- sign-in      compares a screen with the design
```

The last three need the running system. The last two also need a browser: run `npx playwright install chromium` once in each folder, or set `CHROME_PATH` to an installed Chrome.

GitHub Actions runs all of these.

## Read more

- [Architecture](docs/ARCHITECTURE.md)
- [What it must do](docs/REQUIREMENTS-TECHNICAL.md) and [why](docs/REQUIREMENTS-BUSINESS.md)
- [Design guide](design/DESIGN.md)
- [Threat model](docs/THREAT-MODEL.md), so far for the outreach phone
- [Decisions](docs/decisions)
