# 12. Reports hide small groups, and records end

## Context

Reports must help a manager without telling who a guest is. Guests may ask what is stored, and old records must go. An admin manages staff and shelters, but has no reason to see guests.

## Choice

- **Fewer than 5 guests is hidden, and so is every total that would give it away.** The server hides the numbers. The page never receives them. For 30 and 90 nights a column is the average of one week.
- **A night is counted at 03:00** in the shelter's own time and stored as one number per shelter (`NightCount`). So reports stay right after the guests behind them are deleted.
- **Dinners are the portions cooked. The usual wait is the median,** because one very long wait should not change the picture.
- **A new module, `records`,** owns how long records stay. It asks each module to delete its own rows. An hourly job acts at 03:00 local time. The first values are 24, 12 and 3 months. They are suggestions and not legal advice.
- **A case counts as closed when its stage is "Still home".** There is no separate button.
- **The audit trail stays for ever, with a code for each guest.** The code is a fingerprint of a random id, so an auditor can compare lines but cannot find a person. After a deletion it leads nowhere.
- **An admin sees that a bed is taken, but not by whom.** The database policies ask for a role that works with guests. From the audit trail an admin reads only account and role changes of their own organisation.
- **A first password is shown once and works for 7 days.** It opens only the page to choose another one. Removing a lost phone also gives a new first password and tells the shelter manager how the admin knew the person.

## Consequences

- A written reason for emergency access is shown to auditors as typed. It could contain a name.
- The copy for a guest leaves out private notes, referrals, papers and stays at a shelter with a secret address elsewhere. It says so.
- A guest with a recent case note or an open request for a bed is not deleted yet.
- The clean-up does not run in the demo, because its clock stands still.
- Housing results, the last part of R1, came with homes in step 16 (decision 17).
