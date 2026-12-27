# 14. Three languages, with Arabic from right to left

## Context

Guests, volunteers and staff do not all read English. A wrong word about a bed can leave someone outside. In Arabic the browser reorders numbers: "1-07" after an Arabic word reads as "07-1", and that is another bed.

## Choice

- **The language is chosen before work starts:** on the sign-in pages, in the public header, and behind the own name in the staff menu. The first visit follows the browser. The choice stays on the device and not in the account, because many computers are shared.
- **Every value inside an Arabic sentence is isolated** with invisible Unicode marks. Our own small `fill()` does this and chooses the plural form with the browser's `Intl.PluralRules`. A plural library would not isolate the values. Names and notes on their own stand in `<bdi>`.
- **Digits stay 0 to 9 in Arabic,** because they are on the doors, the lockers and the clocks.
- **What people typed is never translated:** names, notes, rooms, items and shifts. The demo data stays English, so it stays English on an Arabic page.
- **The public site has its own addresses, `/ar/` and `/fr/`,** written at build time. So the number for a bed shows in the right language without JavaScript.
- **All texts are drafts.** `docs/TRANSLATIONS-TO-CHECK.md` lists the sentences where a mistake could harm someone. It is made from the text files, and lint fails when it is out of date.
- **Tests guard the texts.** They fail for a missing text, value or plural form, for a counted word without plurals, and for a text that calls an unsent bed confirmed. A browser test opens every drawn screen in Arabic and French and looks for text that does not fit.

## Consequences

- An outreach worker cannot change the language during a shift, only when signing in.
- Nineteen approved screens got the language links, with the user's permission. The page `language` is new.
- Only the van, the plan and the chart icon are mirrored. The others have no direction.
- The temperature chart belongs to the cold night plan in step 15. There it runs from right to left in Arabic, and a browser test checks it.
- The first language of a volunteer's email is the one of the page where they filled in the form.
