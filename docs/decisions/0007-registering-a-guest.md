# 7. Registering a guest

## Context

One form saves a guest, consent, family, a link to an earlier record and a bed. A tired worker may lose the bed or the connection halfway. The duplicate check must be useful without telling one shelter what another one knows.

## Choice

- `POST /guests` saves everything in one transaction or nothing, with an idempotency key. The answer holds no names, because it is kept for repeats. The merge is part of it, so there is no `POST /guests/{id}/merges` yet, although `docs/ARCHITECTURE.md` lists one. Undo is `DELETE /merges/{id}`.
- `GET /consent-options` gives what, with whom and until when, so that the dates come from one place. The newest answer to a question counts. An unticked box is saved as a no.
- The duplicate check shows a guest of this shelter always, and a guest of another shelter only while they agree to share their stays. Someone who is at a protected shelter now is never shown, not even with "already has a bed". It shows a nickname, never a legal name.
- A merge moves every row that points at the merged guest, found from the models, so later steps are covered. It stores the ids and the old answers. Undo puts back exactly those. What was added or changed after the merge stays with the kept record. Several merges are undone newest first.
- Merging, linking a family and holding a bed at another shelter run as the system, after the code has checked what this person may see. Staff cannot see those rows, and wider database policies would show them more elsewhere.
- Everyone registered also gets a place on the waiting list. It is hidden while they have a bed, and it lets staff of this shelter see the guest.
- Locks are taken as in decision 5: beds, then guests.

## Consequences

- The simple duplicate check compares with every guest of the organisation in Python. Step 14 needs an index.
- Only three demo beds have recorded facts. The others say "Bunk not recorded". There is no screen to record them yet.
- A family's size counts registered members. An unregistered household from the demo cannot be linked.
- If the page is closed while an answer is missing, staff must look at the bed board to see if it was saved.
