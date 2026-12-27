# 17. Homes and donations

## Context

C3, D1 and D2 needed 13 pictures that did not exist. The user approved them, a "Donations" item in the manager's menu, and the sentence "You can also give money" on the first public page.

## Choice

**Homes**

- **Nobody moves in without a yes.** The API refuses it, and a trigger in the database refuses it for everyone, the system too. Once someone lives there, the yes cannot be taken back.
- **A visit to a home is a step of the plan.** The day is stored once, so plan, reminders and home page cannot disagree. "2 visits planned" now counts real visits.
- **The way home follows what happens:** sent, accepted, moved in, still home after 6 months. Staff can still correct it by hand, but not to a point before a home that someone lives in. Only a visit says that a guest moved out.
- **Another case team is a number.** Staff see that someone applies and since when, not who.
- **Rent help adds a row for each change.** "Paid so far" is counted from the monthly plan. The system does not know the bank account.
- **A case with rent help that still runs is not deleted.** When a case is deleted, the home of that guest is marked as gone, so we do not offer it again.

**Donations**

- **Money is whole cents.** At the end of each transaction the database checks that the shares of a purchase are its price, and that no gift is used twice.
- **The oldest gift pays first.** Each giver sees their part. "Part of" means that others paid the rest.
- **No name of a giver is asked or stored.** The receipt number is enough. Numbers count up, so someone could guess one. The answer names no guest, no giver and no shelter, and guessing is slowed down.
- **Only a finished payment makes a receipt.** `PAYMENT_SERVICE` knows only `test`: no money moves and no card is asked for. A real company is one new class and one address for its reports.
- **Goods with a promise number** end that promise. If the shelter counts this thing and it has no use-by date, it goes into stock at once, so we stop asking for it. Food waits for the kitchen, because it needs a date.

## Consequences

- Samuel in the pictures, and the guest of another team, exist only in the example for the design check. As real demo rows they would change the approved "My cases" and "Reminders".
- What staff type as "What did you buy?" is public for the givers. The page says so, but nothing checks the words.
- A gift goes to one organisation, `GIFTS_GO_TO`.
- The test receipt says that it is no proof for the tax office.
- Changing the rent help, changing a home and the receipt for goods use existing parts and have no picture of their own.
- **Housing results in the reports** count each guest once, for the shelter of the case plan, over 12 months. "Still home" means that nobody wrote down that they moved out, not that someone visited. Under 5 guests nothing is shown. "Still home" is also hidden when it, or the rest, is under 5. If nobody moved in, there is no card. Two reports on two days can still show that one more guest moved in.
