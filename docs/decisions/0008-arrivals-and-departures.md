# 8. Arrivals and departures

## Context

Two workers often share one arrival: one shows the bed, the other asks about food. The design shows the steps but not what happens when they are open, when a hold ends, or when someone leaves without a plan.

## Choice

- **Steps are reminders.** Staff can check in or check out with open steps. A door that stays shut because a box is empty helps nobody.
- **Steps belong to the guest at one shelter, not to the held bed.** A hold can end or move, and the ticks stay. "Bed shown" and the locker key steps are cleared with a new bed, because it is another bed and another locker.
- **Checking in or out closes both lists.** A tick that was waiting for a connection then cannot count for the next visit. Ticks of someone who never came count for one day.
- **An ended hold stays on the list for 12 hours**, marked "Hold ended", until the guest has a bed or it is released. The database still decides whether the bed is free.
- **"Where are they going?" has no silent answer.** It is filled in only from a plan. "Prefers not to say" is a real answer and is saved as one.
- **The page address holds the id of a bed or a stay**, never a guest.
- **"Choose another bed"** offers beds at this shelter only, with reasons. Not taking the first one asks why, as when registering.
- **Browser tests** share one demo evening, so the screens take turns.

## Consequences

- A departure can be planned only in the demo data. A screen for it is not designed.
- The audit log says that a step was done or cleared and by whom, but not which one.
- A household has one list of steps, not one for each person.
