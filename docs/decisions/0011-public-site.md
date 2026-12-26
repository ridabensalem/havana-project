# 11. The public site: links instead of accounts, and pages prepared in advance

## Context

Visitors promise things and take shifts. They have no rights in the database, the shelters with secret addresses must stay unknown, and a page should show the phone number for a bed even when little else works.

## Choice

- **Volunteers have no account.** They give a name and an email. The shift is theirs only after they press the emailed link, so nobody can sign up someone else. The same link opens their shifts. A clash shows only there, so the form never tells a stranger that someone volunteers.
- **The key in a link is after the `#`.** Browsers never send that part to a server, so it is in no log. The app sends it in the body. The database keeps only a fingerprint of it. A link works for one hour until it is pressed, then until 30 days after the last shift.
- **The database prevents overlapping shifts,** with an exclusion constraint. Two requests at the same moment cannot both succeed.
- **The system reads and writes for visitors.** Every public serializer names its fields. A test searches all public answers for guests, internal ids and protected shelters.
- **A protected shelter can never publish a shift.** The API and the database both refuse it. Its low stock counts in the public total, without a name. No shelter's address is stored at all. The site shows names only.
- **A stock item is public only if someone chose that.** A new item never appears by itself.
- **Promises need no name and end after 7 days.** The last promise can never go over what is needed.
- **Limits per visitor:** 10 forms an hour and 30 lookups a minute. One address gets at most 3 emails an hour.
- **Names and emails are deleted 30 days after the last shift,** by an hourly job.
- **The build writes the first page as HTML.** Its two lists load afterwards. There is no server that renders pages. Caddy fills in the phone number and the public address when it sends the page.
- **The demo sends no email.** It shows the link on the page and says so. Without demo mode and without a mail server, taking a shift is refused with a clear message.

## Consequences

- Without JavaScript the lists and forms do not work, and the preview of one shift is the general one.
- Everyone behind one internet connection shares the limit of 10 forms.
- Someone who reads a volunteer's email can open their shifts.
- Promises keep counting until the 7 days end, also after the delivery. Staff see no list of promises until step 16.
- There is no page yet to make a stock item public.
- Some addresses are new compared with `ARCHITECTURE.md`: `public/my-shifts` and the staff addresses for shifts. The role "volunteer" is not used.
