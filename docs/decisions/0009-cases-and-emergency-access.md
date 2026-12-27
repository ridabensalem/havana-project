# 9. Cases, private notes and emergency access

## Context

A case holds the most private things we keep. The design shows the plan, but not how someone gets into a team, what happens in an emergency, or who learns about it.

## Choice

- **The team is a list of people, not a role.** Whoever starts a plan is in it. Members add and remove colleagues. The last one cannot leave.
- **Row-level security repeats every rule.** Two database functions list the cases of my teams and the cases I may read. They run as the owner of the tables and answer only about the person asking. `rls.py` hands them the time, so the hour ends by the same clock as in the code.
- **Emergency access is `POST /emergency-access`**, not under `/cases/{id}` as in ARCHITECTURE.md, because someone outside the team does not know the id. Only an exact nickname or bed number finds a case, and a wrong name is recorded too.
- **It is read-only, for one hour, for case workers of that shelter.** It opens the plan and the notes, not referrals or papers. The page also closes itself without a connection.
- **The manager and the team see who, when and why**, never the case. Pages ask every 15 seconds.
- **A note is a list of versions.** The app's database user has no right to update one. Only deleting a whole case, which step 11 adds, will remove them.
- **Papers have their own key**, `PAPERS_KEY`. The first bytes of a file decide its type. Deleting one is final, so the page asks once more.
- **"Who opened this record" reads the audit log.** One record covers 15 minutes of reading. My own visit right now is left out.
- **Saving a plan or a note names the version it began with**, so nobody overwrites a colleague.
- **`/staff/cases/rosa` works only in demo mode**, for the design check. Other addresses hold a random id.
- **"2 visits planned"** counts open housing steps with a date whose text begins with "Visit". Since step 16 it counts real visits to a home (decision 17).

## Consequences

- Losing `PAPERS_KEY` loses the papers. Changing it needs a script that does not exist yet.
- Guests who sleep here as part of a household have one bed record together, so they do not appear under "No plan yet".
- A case stays open after a guest leaves. Closing one is not designed.
- The demo has one case, and Amira is in its team. To see emergency access, a second case worker is needed.
