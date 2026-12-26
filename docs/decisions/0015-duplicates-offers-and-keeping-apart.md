# 15. Finding duplicates, offering beds and keeping guests apart

## Context

Step 14 replaces the simple rules for duplicates and bed suggestions. The screens do not change. `docs/results.md` has the numbers.

## Choice

- **Names are compared by sound, not only by letters.** Arabic leaves out short vowels, so an Arabic name is a pattern that Latin spellings can fit.
- **Search keys instead of `pg_trgm`.** `docs/ARCHITECTURE.md` planned `pg_trgm`, but it cannot compare two alphabets. Each guest has a list of keys with an index. A test proves that two names with a reason always share a key. A database trigger empties the keys when a name changes, and a guest without keys is always compared.
- **Part of a name needs the birth year too.** Many people are called Omar.
- **The server decides who is offered a bed first.** Someone who cannot use stairs comes first for a step-free bed and last for any other. Otherwise the order is the drawn one: door, outreach, list, then the longest wait. The grey line on the bed board says why.
- **An offer is not a hold.** Staff press the button, and may choose anyone in the list.
- **Two guests can be kept apart** with `manage.py keep_apart`, because no screen is drawn. It takes bed numbers, not names, because a shell keeps its history. Suggestions and offers leave the room out. What counts for one of a family counts for all.
- **Staff read "Room 1 does not suit tonight", never who or why.** Without the room name they might choose it by hand. A room at another shelter is left out silently, because naming it would tell that someone is there.
- **A possible duplicate counts as the known guest** for this rule. Too careful is better here.
- **Two guests who are kept apart cannot be linked** as one person.

## Consequences

- In a small room, staff can sometimes guess who it is about.
- The note stands on the first suggestion. If no other bed suits, there is no suggestion and so no note.
- The rule guides suggestions and offers. It does not stop a hold that staff make in another way.
- It is not in the copy of their data that a guest can ask for, because it is also about someone else. Whoever runs this for real should ask a lawyer.
- After a change to the name rules, raise `KEYS_VERSION`. The next search makes the keys again, 2,000 guests at a time.
- Guests at the door still come before the waiting list. `docs/results.md` shows what that does.
