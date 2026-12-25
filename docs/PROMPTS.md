# Prompts for Claude Code

Paste one prompt at a time, in order. Each one ends with something you can open and look at.

**Between steps:** look at the result, merge the branch, then type `/clear` in Claude Code. It reads the project files again, so it does not need the old conversation.

| Step | Builds | Phase |
| --- | --- | --- |
| 0 | Nothing. Claude Code reads and explains the plan | |
| 1 to 7 | Login, bed board, new guest, check in and check out | 1, core shelter |
| 8 to 11 | Case plans, kitchen, public site, reports | 2, daily operations |
| 12 to 14 | Outreach phone app, languages, smart suggestions | 3, smart and offline |
| 15 to 16 | Cold night plan, housing, donations | 4, whole network |
| 17 | Forecast, security, speed, publishing | 5, polish |

After step 7 you already have a working demo for your portfolio.

---

## Step 0. Read and explain

```
Read CLAUDE.md, docs/ARCHITECTURE.md, docs/REQUIREMENTS-TECHNICAL.md and design/DESIGN.md. Then open these pictures: design/shots/sign-in.start.console.png, bed-board.start.console.png, new-guest.start.console.png and outreach-contact.saved.phone.png.

Do not write any code yet. Tell me in plain words:
1. What we are building and for whom.
2. What the yellow windows and the dashed outlines mean.
3. How you will prove that a screen matches the design.
4. Anything in the files that contradicts something else, is missing, or that you would question.
5. Which tools on this computer are missing or have the wrong version: Git, Docker, Node.js 24.

Then wait.
```

## Step 1. Empty system that runs

```
Build step 1: the project skeleton from docs/ARCHITECTURE.md, with no features.

- docker-compose.yml with db, redis, api, worker, scheduler and web. Web is Caddy, serving the three built Angular apps and passing /api and /_allauth to the API, all on http://localhost:8080.
- The Django project with the listed modules as empty apps, both database users, the core clock, the shared error format, a health check and OpenAPI. Create the custom staff user model now, before the first migration.
- The Angular workspace with the ui and api libraries and the staff, outreach and public apps, each showing a blank page.
- POST /api/v1/demo/reset, which only answers 204 for now, and only when DEMO_MODE=1.
- Lint, type checks, import rules, and one passing test on each side.
- GitHub Actions running all of it.
- README.md: what the project is, that all data is invented, and how to run it.

Show me the plan first and wait for my yes.

Done when: a fresh copy starts with "cp .env.example .env" and "docker compose up --build", all three apps open, the health check reports the database and Redis as working, and every check passes. Update the command list in CLAUDE.md if anything differs.
```

## Step 2. Design foundations and sign-in screen

```
Build step 2: the ui library and the sign-in screen, following design/DESIGN.md.

- Copy design/tokens.css and design/fonts into the ui library.
- Build the shared parts needed now: logo, icons, headings, card, both buttons, text field, checkbox, chip, choice card, house drawing, and the app shell with its side menu.
- Build /staff/sign-in from design/screens/sign-in.html. Read the HTML for exact values. Do not work from the picture alone.
- Set up translations and put every sentence in them.
- The buttons may stay unconnected until step 3.

Done when: "npm run check -- sign-in" passes at both sizes, you have shown me the app and the design side by side, and the page works with the keyboard only.
```

## Step 3. Login, roles and records of who saw what

```
Build step 3: requirements A1 and A2.

- Organisations, sites, staff, role assignments and the eight roles in docs/REQUIREMENTS-TECHNICAL.md.
- django-allauth headless with email, password and a code from an authenticator app. Shared computers sign out after 10 minutes without activity.
- Permission policies, row-level security with the restricted database user, and audit events that cannot be changed or deleted.
- The five personas in design/demo-data.json, and POST /api/v1/demo/login. Connect the four "Try the demo as" buttons.
- The side menu shows only what the role may use.
- A test table with every role against every endpoint. It must fail when someone adds an endpoint without a policy.

The code screen is not drawn. Before connecting it, build it as a static page from the existing parts, show me a screenshot and wait for my yes.

Write the permission tests first. Include one that proves the database itself refuses another site's rows when the API check is skipped.

Done when: I can sign in with a password and a code, each demo button opens the right first page, and all permission tests pass.
```

## Step 4. Beds that cannot be booked twice

```
Build step 4: the backend for requirements B1 and B2. No screens.

Follow "Beds: one table for holds and stays" in docs/ARCHITECTURE.md exactly.

Write these tests first, on a real PostgreSQL database, and show me that they fail before you write the code:
- test_proof_1_last_bed: 200 parallel requests for one bed produce exactly one allocation, and the others get 409 with fresh options. Use separate database connections, not one shared transaction.
- A hold ends after 15 minutes without any job running.
- Checking in keeps the same allocation.
- A bed that is closed or being cleaned is refused.
- Repeating a request with the same idempotency key creates nothing new.

Then build rooms, beds, guests with a nickname only, allocations, the waiting list data, the board endpoint, and the demo data for Harbour Street, Linden House and Rowan House.

Done when: all tests pass three times in a row, and the board endpoint returns 30 beds: 6 free, 2 held, 20 occupied, 1 cleaning and 1 closed.
```

## Step 5. Live bed board

```
Build step 5: /staff/beds, from design/screens/bed-board.html, connected to the API from step 4.

- All five bed looks, the filters, the selected bed panel for every state, "Who is it for?", "Other shelters tonight" and the cold night line.
- Hold, release and mark as ready.
- Live updates as described in docs/ARCHITECTURE.md.
- When someone else takes the bed first, explain it in the side panel and offer other beds. This, loading, an empty shelter and a lost connection are not drawn: show me screenshots before you finish them.

Done when: "npm run check -- bed-board" passes in all states. In an automatic test, two open browsers show the same change within 2 seconds, and a kitchen worker cannot open the page or its data.
```

## Step 6. New guest and consent

```
Build step 6: /staff/guests/new, from design/screens/new-guest.html. Requirements G1, G2 and G4, with simple first versions of G3 and B3.

- Only a nickname is required.
- Consent records what, with whom and until when. All boxes start empty. ?draft=demo opens the example from the design.
- A simple duplicate check with visible reasons, "Same person", "Different person" and "Undo". Undo must restore everything.
- Simple bed suggestions with reasons for and against. Choosing another bed asks why and records the answer.
- "Save and hold" and "Save without a bed". If the bed was taken meanwhile, keep everything the worker typed.
- "Link a family member" is not drawn. Show me a static version first.

Done when: "npm run check -- new-guest" passes in all states, a guest can be registered with the keyboard only, and tests cover consent dates, merge and undo.
```

## Step 7. Check in and check out

```
Build step 7: /staff/arrivals, from design/screens/arrivals.html.

- Check in and check out with their steps, saved as they are ticked, so another worker can continue.
- Checking out sets the bed to cleaning, and the bed board shows it.
- Leaving asks where the guest is going and accepts "Prefers not to say".
- "Choose another bed" is not drawn. Show me a static version first.

Then close phase 1:
- One automatic test follows an invented guest from registration to check out through the real screens.
- Run every check in CLAUDE.md, including the design check for sign-in, bed-board, new-guest and arrivals.
- Read your own code from steps 1 to 7 as a strict reviewer. Fix real problems, and list what you decided not to fix and why.
- Update README.md with screenshots.

Done when: all of that passes and you have shown me the output.
```

## Step 8. Case plans

```
Build step 8: requirements C1 and C2, from design/screens/case-plan.html.

- Plan, goals, tasks, reminders, referrals and private notes. Earlier versions of a note are kept.
- Only the assigned team can open a case. Anyone else needs a written reason, gets one hour, and the manager is told.
- "Who opened this record" shows real audit events.
- Identity papers are encrypted with their own key.
- Not drawn: the list of cases, reminders, add a note, make a referral and emergency access. Show me static versions of all of them together before connecting them.

Write the privacy tests first: an intake worker gets no notes from any endpoint, and an unassigned case worker gets nothing without a reason.

Done when: "npm run check -- case-plan" passes, and so do the privacy tests.
```

## Step 9. Kitchen and stock

```
Build step 9: requirements M1 and M2, from design/screens/kitchen.html.

- Portions from guests in the house, expected guests and spare portions.
- Food needs as numbers only. Test that no kitchen endpoint ever contains a guest name or id.
- Stock is the sum of its movements and is never edited directly. Batches, use-by dates, "Lasts", "Running low" and "Use first".
- The week of cooks and menus.
- Not drawn: count stock, record a delivery and the deliveries page. Show me static versions first.

Decide what to show when so few guests are staying that a number could reveal who has a need. Explain your choice to me and record it in docs/decisions.

Done when: "npm run check -- kitchen" passes and the tests pass.
```

## Step 10. Public site and volunteer shifts

```
Build step 10: the public site from design/screens/public-site.html, and requirement V1.

- The need list comes from low stock. Shifts come from the volunteers module, with required skills and no overlapping shifts for one person.
- "Take this shift" and a volunteer's own shifts are not drawn. Show me static versions first.
- "Promise some" and "Show my gift" may use simple data until step 16.
- Public endpoints never include guest data, internal ids or the address of a protected site. Test this.
- Limit how often a visitor can send forms.
- Good results for page speed, link previews and page titles.

Done when: "npm run check -- public-site" passes at both sizes and the tests pass.
```

## Step 11. Reports, admin and auditor

```
Build step 11: requirement R1, and the admin and auditor areas.

None of these screens is drawn. First design them as static pages from the shared parts: occupancy, meals and waiting time by site, staff and roles, sites and rooms, and the audit trail. Show me all of them together. Offer two versions of the reports page, because it is the least certain one. Wait for my choice.

After my yes, add them to the design folder as design/DESIGN.md explains, then connect them.

- Reports hide groups that are small enough to identify one guest.
- An auditor can read and change nothing.

Then close phase 2: create one invented shelter and run a simulated week through the real services. Check that the reports match what happened.

Done when: the new screens pass their design check and the simulated week passes as an automatic test.
```

## Step 12. Outreach app that works offline

```
Build step 12: requirement O1, from design/screens/outreach-tonight.html and outreach-contact.html.

Follow "Outreach without a connection" in docs/ARCHITECTURE.md. Write the sync tests first:
- test_proof_2_offline_sync: repeating, reordering and splitting the queue loses nothing and duplicates nothing.
- Two phones change the same record: a person sees the conflict and nothing is lost.
- A bed request can only become confirmed through an answer from the server.

- The app opens and works after the phone has been offline and restarted.
- On taller and wider phones the layout stretches. The button stays at the bottom.
- Not drawn: sign in, the shift PIN, the online state, conflicts, and leaving with unsent records. Show me static versions first.
- Start docs/THREAT-MODEL.md, including what happens when a phone is lost.

Done when: both outreach screens pass their design check, the tests pass, and you have given me short steps to try it on my own phone in airplane mode.
```

## Step 13. Languages and right to left

```
Build step 13: English, Arabic and French in all three apps.

- The outreach contact screen in Arabic must match design/screens/outreach-contact-ar.html.
- Every other screen mirrors correctly in Arabic: menu, forms, icons that show a direction, tables and the temperature chart. Numbers, dates and plurals are right.
- Longer words do not break the layout.
- A test fails when a translation is missing.

Mark your Arabic and French texts as drafts, and make a list of the sentences where a mistake could harm a guest, such as "no bed is confirmed yet". I will ask a native speaker to check those.

Done when: "npm run check -- outreach-contact-ar" passes, and you have shown me every main screen in Arabic.
```

## Step 14. Better suggestions, duplicates and waiting list

```
Build step 14: the full versions of requirements G3, B3 and B4. The screens do not change.

- test_proof_3_duplicates: create a labelled, invented set of names in different spellings and alphabets. Keep part of it unseen while you adjust the rules. Report how many duplicates are found and how many warnings are wrong.
- test_proof_4_fair_matching: a test for each fixed rule, and a report comparing results across groups of guests. Tell me plainly if one group does worse.
- The waiting list offers a bed when one becomes free, with a clear reason for the order.

Then close phase 3: run every check, and complete test_proof_5_permissions, which tries every role against every type of record.

Done when: all proofs pass and docs/results.md explains the numbers, including what does not work well.
```

## Step 15. Cold night plan

```
Build step 15: requirements O2 and O3, and V2 for the night team, from design/screens/cold-night.html.

- test_proof_6_cold_plan first: replaying a forecast that moves around the limit opens the plan once and alerts each person once.
- The temperature chart matches the design, including the reading that follows the pointer. Make the same information available to keyboard and screen reader users.
- Weather, email and SMS stay in test mode, behind small adapters.
- Closing early needs a reason and tells the teams.
- Trips bring people to a bed. "Turned away" counts honestly: if it is ever above zero, the screen says so clearly. Show me that state first.

Done when: "npm run check -- cold-night" passes, and a simulated cold night runs across the three shelters as an automatic test.
```

## Step 16. Homes and donations

```
Build step 16: requirements C3, D1 and D2.

- Homes, applications, tenancies, rent help and follow-up visits. A tenancy starts only from an accepted application. Connect "The way home" on the case plan.
- Donations of money and goods, receipts, and "Follow your gift". Payments use the provider's test mode only. Store money in the smallest unit of the currency.
- A gift never reveals who received it.
- Not drawn: homes, tenancy, giving money and the gift result. Show me static versions first.

Then close phase 4: run every check and review the code since step 12.

Done when: the new screens pass their design check and all tests pass.
```

## Step 17. Forecast, quality and publishing

```
Build step 17 in this order. Stop after each part and show me the result.

1. Requirement R2 and test_proof_7_forecast: predict bed demand for 7 nights and compare it with "same night last week". Show a range. Use the model only if it is better, and say so if it is not. The forecast has no drawn screen, so show me a static version first.
2. Speed: create 20 sites, 1,000 beds and 50,000 invented guests, then measure the quality targets in docs/REQUIREMENTS-TECHNICAL.md. Publish the real numbers, including any target that is missed.
3. Security: finish docs/THREAT-MODEL.md, check the project against OWASP ASVS 5.0.0, and list what is open. Test a restore from backup and time it.
4. Tracing from the app to the database, with no guest details.
5. A public demo with DEMO_CLOCK=running and automatic reset. Compare hosting options with their current prices. Do not create accounts, buy anything or publish until I say yes.
6. A README.md for visitors: the problem, screenshots, a short video script, the seven proofs with links to their tests, the main decisions, and what did not work.
```

---

# Prompts to keep nearby

**A screen does not look like the design**

```
[SCREEN] does not match the design. Run "npm run check -- [SCREEN]" in design/check and open the design, app and difference pictures. List every difference you can see, with the exact value in the design and in our CSS. Fix the cause in the shared part if other screens use it. Repeat until it passes, then run the check for every screen that uses the parts you changed. Do not change anything in the design folder or the limit.
```

**I want to change the design**

```
I want to change the approved design: [WHAT TO CHANGE]. Change the reference in design/screens first, update design/shots for that screen, and show me before and after. Wait for my yes, then update the app and run its check.
```

**Continue after a break**

```
Read CLAUDE.md, git log and the open branch. Tell me which step of docs/PROMPTS.md we are on, what is finished, what is not, and which checks fail right now. Then wait.
```

**Something is broken**

```
This is wrong: [WHAT YOU DID, WHAT HAPPENED, WHAT YOU EXPECTED]. First reproduce it with a failing test. Explain the cause in two sentences before you change anything. Then fix the cause and show me the test passing.
```

**Before merging**

```
Review this branch as a strict senior engineer who did not write it. Check it against the step's "Done when", the guest protection rules in CLAUDE.md and docs/ARCHITECTURE.md. Look for missing permission checks, guest details in logs or responses, race conditions and untested rules. List the findings by importance, fix the serious ones, and show me the output of all checks.
```

**Explain it to me**

```
Explain [FILE OR FEATURE] to me as if I must defend it in a job interview: what problem it solves, how it works, which alternatives exist, why we chose this one, and its weak point. Then ask me three questions an interviewer would ask.
```
