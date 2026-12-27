# Results

What the six proofs measure, and what does not work well. All names, guests and evenings are invented. Nothing here says how the system does with real people.

Print the numbers yourself:

```
docker compose exec api pytest -s -k proof_3
docker compose exec api pytest -s -k proof_4
```

## 1. The last bed

200 requests at the same time for one bed give exactly one allocation. The other 199 get "someone else took this bed" with other free beds.

## 2. Offline outreach

Repeating, reordering and splitting the unsent records loses nothing and doubles nothing.

## 3. Duplicate guests

242 invented people have 412 records in different spellings and alphabets. We adjusted the rules with 140 of the people. The other 102 stayed unseen, and we measured them once, after the last change to the rules.

| | Names we adjusted with | | Unseen names | |
| --- | --- | --- | --- | --- |
| | Old rules | New rules | Old rules | New rules |
| Duplicates found (recall) | 74 of 134, 55% | 121 of 134, 90% | 53 of 96, 55% | **81 of 96, 84%** |
| Warnings that are right (precision) | 74 of 87, 85% | 121 of 140, 86% | 53 of 77, 69% | **81 of 101, 80%** |
| Records with a wrong warning | 19 of 239 | 24 of 239 | 29 of 173 | 23 of 173 |

**The unseen numbers are the honest ones.** About 1 in 6 duplicates is still missed, and 1 in 5 warnings is about somebody else.

New rules, unseen names, by kind:

| Kind | Found | | Alphabets | Found |
| --- | --- | --- | --- | --- |
| Same spelling | 11 of 11 | | Arabic and Latin | 10 of 12 |
| Another alphabet | 28 of 30 | | Cyrillic and Latin | 7 of 7 |
| Another spelling | **23 of 34** | | Greek and Latin | 4 of 4 |
| Typing mistake | 7 of 8 | | Latin only | 60 of 73 |
| Short name | 3 of 4 | | | |
| Other order, or a part missing | 9 of 9 | | | |

What does not work well:

- **Other spellings are the weakest kind.** Missed: Yusuf and Youssef, Said and Saeed, Sergei and Serhii, Stephen and Steven. Eleven of the fifteen misses are Arabic or Slavic names, so those guests are more often registered twice.
- **Common names cause most wrong warnings.** Two people called Khaled, both born in 1988, look like one. No name rule can solve that. Staff decide.
- **Short names come from a short list.** A nickname that is not on it is missed.
- **The groups are small.** "3 of 4" is not 75% in real life.
- **One author wrote the names and the rules.** Names from people who speak these languages would be a harder test.

With 20,000 guests a search takes about 25 ms. Comparing with everyone took about 900 ms.

## 4. Fair suggestions

Each fixed rule has its own test: the bed is there, room type, no stairs, family together, and guests who are kept apart. No number of points makes up for a broken rule.

For the comparison we invented 3,000 evenings with 35,973 people at a shelter like Harbour Street. There are never enough beds. The rules are the real ones, the numbers of people and beds are guesses.

| Group | People | Got a bed |
| --- | --- | --- |
| **Can use stairs** | 33,168 | 56% |
| **Cannot use stairs** | 2,805 | **21%** (14% with the old order) |
| Room for men | 21,589 | 53% |
| Room for women | 9,978 | 61% |
| **Family room** | 4,406 | **41%** |
| Came to the door | 17,943 | 52% |
| **Outreach request** | 9,020 | **40%** |
| Waiting list | 9,010 | 71% |
| Under 25 | 7,149 | 55% |
| 25 to 59 | 21,567 | 55% |
| 60 or older | 7,257 | 48% |
| Six languages | 35,973 | 53% to 55% |

**Yes, some groups do worse:**

- **Guests who cannot use stairs do much worse.** They get a bed less than half as often. The cause is the building: 2 of 30 beds are step-free. They now come first for those beds, which helps, but only more step-free beds would close the gap.
- **Older guests do a little worse,** only because more of them cannot use stairs. Among those who can, age makes no difference (56%, 56% and 57%).
- **Families do worse.** They need enough free beds in one room at the same time.
- **Outreach requests do worse than people at the door,** although both arrive at the same times. This comes from the order in the approved design: the door first. It is a choice, and it can be changed.
- **Guests who need a lower bunk get a bed as often as others, but only 47% get a lower one.** Someone who does not need it may already have it.

Language and age do not change who is offered a bed. The rule for the order never sees them.

What the numbers do not say:

- The waiting list looks best only because those guests were there before the evening began. The order puts them last, so **someone on the list can wait all evening while new people at the door go first**.
- No room is step-free and for families. A family member who cannot use stairs is not in these numbers.
- Real staff may choose differently. These evenings always follow the first offer.

## 5. Permissions

- **The API:** every role, and a visitor without a role, tries every endpoint. An endpoint that is missing in the table fails the build.
- **The database:** as if every check in the API were missing, each of the 8 roles reads all 52 types of record. A new type that is missing in the table fails the build. Every type has at least one row in the test, because an empty table proves nothing.
- Nobody reads anything of another organisation. A case is open only for its team.

What does not work well:

- **Staff accounts have no second lock.** Signing in needs that table before anyone has a role. Only the API protects names and emails of staff.
- **The system's own work passes the second lock.** Code that runs as the system sees everything, so a mistake there is not caught by the database.

## 6. Cold night plan

- **One opening, one alert.** A forecast that moves around −5° for a whole night opens the plan once and tells each person on duty once. The database refuses a second alert, whatever the code asks.
- **A whole night in one test.** People ask in the street, at doors and on the list, across the three shelters. With enough beds nobody is turned away. With too few, the number turned away is exactly the number of people without a bed or a ride in the morning.

What does not work well:

- **The weather is invented.** No real forecast has opened a plan yet, and no real SMS was sent.
- **The numbers know only who asked.** Someone who gave up before asking is not counted.
- **A planned ride counts as "on the way"** until it is an hour late. Nobody confirms that people got into the van.
