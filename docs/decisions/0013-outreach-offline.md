# 13. The outreach app works without a connection

## Context

Outreach workers meet people where phones have no connection. Nothing they write may get lost, and nobody may believe in a bed that is not confirmed.

## Choice

- **Every record is saved on the phone first,** also with a connection. There is one path, so it is always tested.
- **An action carries the whole record,** the version it started from and the unsent actions before it. So a batch can arrive twice, split or in another order. If the server's version is not one that the phone knew, the action is a conflict: it is stored, and the record stays as it was until a person chooses.
- **Conflicts are not merged field by field.** Two places for one person mean that they moved or that someone is wrong. Only a person can tell.
- **Every shelter that is not protected sees a request.** The first bed that is held answers it. The phone says "No bed" only when all of them said no. A protected shelter is never named, not even to say that it gave a bed. The phone then says "The shelters are no longer looking. Call the desk."
- **A hold for an outreach guest lasts 1 hour,** and 15 minutes for everyone else, because they still have to travel.
- **The phone compares the hold with the server's clock.** After the end it no longer says "confirmed", even offline.
- **A PIN of 6 numbers for each shift.** Longer is safer, but cold fingers have to type it. `docs/THREAT-MODEL.md` says what this does not stop.
- **All pages of this app load at once,** unlike the other two apps. A page that loads later could be missing outside.
- **The app says when it is ready to go out.** Angular's service worker stores the files only after 5 to 30 quiet seconds. So the app asks for all of them at once and looks whether they are there. Until then the bar says "Wait a moment before you go out."
- **A person belongs to one team.** `manage.py put_in_team` sets it. There is no page for it, because none is drawn.

## Consequences

- The name on a card is also the way to change the record. The design shows no other way.
- Signing out needs a connection. Otherwise the phone would look signed out while the server still knows it.
- Background sync does not exist in every browser, so records are sent only while the app is open.
- The cold night line and the rides came from the demo data until step 15 (decision 16).
