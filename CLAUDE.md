# Havana Home Residence

A management system for homeless shelters: a staff console, an offline outreach phone app and a public site. Angular in front, Django behind. It is a portfolio project, so all data is invented. Never add real people or real guest records.

## Read before you work

| When | Read |
| --- | --- |
| Every task | This file and the task's section in `docs/REQUIREMENTS-TECHNICAL.md` |
| Building a step from `docs/PROMPTS.md` | Only that step. The later ones show what is still to come |
| Any screen | `design/DESIGN.md`, then the screen's file in `design/screens/` and its pictures in `design/shots/` |
| Any backend work | `docs/ARCHITECTURE.md` |
| Why the project exists | `docs/REQUIREMENTS-BUSINESS.md` |

If two files disagree: `design/` decides how things look and what they say, `docs/ARCHITECTURE.md` decides how they are built, and `docs/REQUIREMENTS-TECHNICAL.md` decides what they do. Tell the user about the conflict.

## The design is fixed

The user approved these screens and wants them followed exactly.

- Copy layout, sizes, spacing, colours, corner radii, icons and wording from `design/screens/*.html`. Do not improve, simplify or modernise them.
- Do not use Angular Material, Tailwind, Bootstrap or any other visual library. Angular CDK is fine for behaviour.
- Use the tokens in `design/tokens.css`. No raw colour values in components.
- A screen is finished only when its design check passes (below). Never raise the limit, edit a reference screen, or edit `design/shots/` to make it pass. The only allowed change in `design/` is adding a new screen the user has approved, as `design/DESIGN.md` describes. If you believe the reference is wrong, stop and ask.
- Some screens are needed but not drawn. `design/DESIGN.md` lists them. Build a static version from existing parts, show the user a screenshot, and wait for a yes before connecting it to data.

## Rules that protect guests

- An unsent bed request must never look confirmed.
- The kitchen never receives guest names, not even in an API response it does not display.
- Intake workers never receive case notes.
- A protected site's address never appears in any response, export, log or error.
- Only a person merges guests, and every merge can be undone.
- Bed suggestions show their reasons. Staff decide.
- Consent boxes start empty for a new guest. The ticked ones in the design are example data.
- No guest details in logs, URLs, error reports or test names.
- Permissions are enforced in the API and again by row-level security. Hiding a button is not a permission.

## How to work

1. Start by saying what you will build and which files you will touch. For anything larger than one screen or one module, write a plan and wait for a yes.
2. Work on one step at a time, on a branch. Do not start the next step.
3. Write the test for a rule before the code that enforces it.
4. Finish only when the "Definition of done" holds. Show the real output of the checks. If something fails or was skipped, say so plainly.
5. Record any decision that a later reader would question in `docs/decisions/NNNN-title.md`: context, choice, consequences, in under a page.
6. Look up the current documentation for the installed version before using an API you are not certain about, especially Angular, django-allauth and Django async views.

## Definition of done

- Backend tests, frontend tests, lint, type checks and import rules pass.
- The generated API client is up to date with the backend.
- Every screen you touched passes its design check.
- You used the feature in the running app with the keyboard only, and an automatic accessibility check finds no WCAG 2.2 AA violations.
- `README.md` still describes how to run the project.

## Commands

Create these in the first step and keep this list correct.

```
docker compose up --build                             whole system at http://localhost:8080
docker compose exec api pytest                        backend tests
docker compose exec api ruff check .                  backend lint
docker compose exec api ruff format --check .         backend formatting
docker compose exec api mypy .                        backend types
docker compose exec api lint-imports                  module boundaries
docker compose exec api python manage.py seed_demo    load the invented data again
./infra/smoke-test.sh                                 is the running system answering?
./infra/load-test.sh                                  speed with 50,000 guests, in a system of its own
./infra/backup-test.sh                                destroy and restore a database of its own
./infra/phone.sh                                      outreach app on your own phone, `stop` ends it
cd frontend && npm test                               frontend tests
cd frontend && npm run lint                           lint, formatting, types, and copies of the design tokens
cd frontend && npm run build                          build and type check the three apps
cd frontend && npm run e2e                            browser tests: keyboard, accessibility, whole flows
cd frontend && npm run api                            regenerate the API client
cd frontend && npm run translations                   write docs/TRANSLATIONS-TO-CHECK.md again
cd design/check && npm install && npx playwright install chromium     once
cd design/check && npm run check -- bed-board         compare one screen with the design
cd design/check && npm run check                      compare all screens
```

If Playwright's browser is not installed, set `CHROME_PATH` to an installed Chrome for `e2e` and `check`.

Failed design checks leave three pictures in `design/check/results/`: the design, the app and the difference. Open all three.

## Writing style in the interface

Plain words a tired night worker understands. Short sentences, sentence case, no exclamation marks, no jargon. Say "guest", never "client", "case" or "homeless person" as a label for someone. The approved screens are the example to follow.
