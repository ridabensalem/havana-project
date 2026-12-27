# 16. Cold night plan

## Context

The forecast opens and closes the plan for all three shelters. `cold-night` is drawn only for an open plan on a good night. The user approved five more pictures: someone turned away, closed early, no plan, a ride, and extra beds.

## Choice

- **The rule.** One hour at −5° or colder in the next 12 opens the plan. It stays open for at least 6 hours, and closes when the next 3 hours are all above −2°. A forecast that moves around the limit therefore changes nothing.
- **A person wins for that night.** After closing early, the forecast does not open it again until the next noon. After opening by hand, it does not close it before then.
- **Each person is told once per opening,** and once when it closes. The database refuses a second alert.
- **"Turned away" is strict, and nobody can edit it.** It counts everyone whom all shelters refused, and everyone who still has no bed or ride when the plan closes. People who wait count as "asked", and the page says how many. A ride that is an hour late counts as waiting again.
- **Teams, then everyone.** In the evening the numbers are about people who asked a team outside. At 09:00 everyone who waited in vain at a door or on a list is added.
- **Extra beds stay off the bed board until a manager puts them there.** The approved board does not show them. The page for tonight reminds the manager when someone waits and no regular bed suits them. Families are not offered the hall.
- **Rowan House** shows its name and its free beds. Nobody can plan a ride there, and the page says to call.
- **The night team:** when someone gives a night shift back, others with the right papers get an email. The first who presses the link gets it.
- **Weather, email to staff and SMS are invented.** `WEATHER_SERVICE` and `MESSAGE_SERVICE` only know `test`. A real service is one new class.
- **The chart is one slider for the keyboard,** and a list of hours for a screen reader. It follows a pointer that moves, not one that rests while the page scrolls.

## Consequences

- No page is drawn for the place of extra beds, or for what a team hands out. `manage.py extra_space` and `team_tonight` set them.
- Extra beds do not count as beds of the shelter, so a report can show more than 100% on a cold night.
- Closing the plan does not send anybody away: whoever sleeps in an extra bed stays until morning.
- A ride does not hold a bed. Staff still do that, so someone else can take it first. The ride page says so.
- The reminder about extra beds is the only part of the page without a picture. It uses the shared message box.
