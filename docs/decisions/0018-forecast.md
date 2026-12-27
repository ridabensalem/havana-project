# 18. Forecast of the next 7 nights

## Context

R2 asks how many people may need a bed. No screen was drawn, and the user has not approved this one yet.

## Choice

- **Two ways compete for each shelter.** "The same night last week", and a model: the last weeks with newer nights counting more, plus what is usual for the weekday. Both are tried on the last 28 evenings of that shelter. The model is used only if it was closer. The page says which one is used, and both errors.
- **No library.** The model is 30 lines, so anyone can check it.
- **A range from its own mistakes.** 8 of 10 past nights were inside.
- **Demand is more than taken beds.** People on the shelter's list who had no bed that night count too. A request from outreach waits at every shelter, so it is left out.
- **Tonight is never below who has a bed already.**
- **Only managers see it, for their own shelters.** With fewer than 5 people on one of the 90 nights there is no forecast, because "the same night last week" is a real night.

## Consequences

- It does not know the weather, holidays or a new shelter nearby. A cold spell surprises it.
- It needs 49 nights. A new shelter waits 7 weeks.
- A manager at a small shelter, like Rowan House, never gets one.
- Proof 7 uses invented winters. It shows the method, not how close it is in real life.
- `/staff/reports/next-nights` has no link yet, because a link would change the approved Reports page.
