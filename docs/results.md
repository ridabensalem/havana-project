# Results

What the seven proofs measure, how fast and how safe the system is, and what does not work well. All names, guests and evenings are invented. Nothing here says how the system does with real people.

Print the numbers yourself:

```
docker compose exec api pytest -s -k proof_3
docker compose exec api pytest -s -k proof_4
docker compose exec api pytest -s -k proof_7
./infra/load-test.sh
./infra/backup-test.sh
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
- **The database:** as if every check in the API were missing, each of the 8 roles reads all 59 types of record. A new type that is missing in the table fails the build. Every type has at least one row in the test, because an empty table proves nothing.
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

## 7. Forecast for the next 7 nights

We invented winters for 260 shelters: weekdays, slow changes, cold spells and chance. We adjusted the model with 60 of them. The other 200 stayed unseen.

| On average, wrong by | Seen shelters | Unseen shelters |
| --- | --- | --- |
| The same night last week | 5.6 people | 6.0 people |
| **What the page shows** | 4.3 people | **4.7 people** |
| Nights inside the range | 81% | 80% |

The page tries both ways on the last 28 evenings of each shelter and takes the better one. That was the model for 95% of the unseen shelters.

**In our own demo the model is not always better.** At Harbour Street "the same night last week" was wrong by 0.8 people and the model by 1.2, so the page uses last week and says so.

What does not work well:

- **It does not know the weather.** A sudden cold night is a surprise, and that is the night that matters most.
- **The range is wide,** 15 people on average. A narrow one would be a false promise.
- **A small shelter gets no forecast,** because the numbers would tell too much about few guests. A new one waits 7 weeks.
- **The winters are invented by the same author as the model.** Real demand will be harder.

## Quality targets

Measured on 27 December 2026 on one laptop (14 processor cores, 8 GB of memory for Docker), with 20 shelters, 1,000 beds and 50,000 invented guests. Server and visitors ran on the same laptop.

| Target | Result | |
| --- | --- | --- |
| 95% of common reads under 300 ms, 200 people | **85 ms** | Met |
| 95% of bed assignments under 500 ms, 200 people | **42 ms** | Met |
| A bed change on other screens within 2 seconds | **68 ms** (95%), 105 ms at most | Met |
| 12 hours outreach without a connection | A browser test moves the phone's clock through 12 hours, saves someone each hour, closes the app in between, then sends everything | Met in a browser. **Not yet tried on a real phone in airplane mode.** After exactly 12 hours the sign-in ends too, so the worker may have to sign in before the records go out |
| Restore in under 1 hour | **11 seconds** for 50,000 guests | Met |
| At most 15 minutes of data lost | At most 10 minutes by the settings. In the test, with 5 seconds, 1 second was lost | Met |
| WCAG 2.2 AA | The automatic check finds nothing on any screen, in three languages and three widths. Every flow works by keyboard | **Partly.** An automatic check finds only some problems. Nobody has tried it with a screen reader |
| Three languages, one from right to left | English, Arabic, French | **Partly.** The Arabic and French texts are drafts that no native speaker has read |
| Every proof runs automatically before a release | All seven are in the checks that GitHub runs on every push to `main` | Set up. The Actions page on GitHub shows the last result |
| Each request traceable, no guest details | From the app to each query. Tests look for names, ids and numbers in traces and logs | Met |

### Speed

`./infra/load-test.sh`: 200 people who each look, think for 2 to 8 seconds and look again, and 140 open screens that wait for live updates. 53 requests a second, none failed.

| What | How often | Half under | 95% under | Slowest |
| --- | --- | --- | --- | --- |
| **All common reads** | 1359 | 39 ms | 85 ms | 142 ms |
| assign a bed | 100 | 29 ms | 42 ms | 66 ms |
| give a bed back | 100 | 26 ms | 34 ms | 58 ms |
| read: arrivals | 152 | 29 ms | 43 ms | 82 ms |
| read: bed board | 508 | 38 ms | 57 ms | 120 ms |
| read: case plan | 141 | 41 ms | 88 ms | 117 ms |
| read: check for duplicates | 94 | 82 ms | 95 ms | 110 ms |
| read: kitchen | 114 | 29 ms | 38 ms | 94 ms |
| read: my cases | 233 | 52 ms | 103 ms | 142 ms |
| read: reminders | 78 | 28 ms | 40 ms | 96 ms |
| read: tonight | 39 | 33 ms | 49 ms | 57 ms |
| report: 7 nights | 15 | 28 ms | 35 ms | 44 ms |
| report: 90 nights | 10 | 85 ms | 91 ms | 99 ms |
| report: next nights | 9 | 82 ms | 102 ms | 126 ms |
| A bed change on another screen | 1400 | 44 ms | 68 ms | 105 ms |

**The first try missed the target by far:** 95% of reads took 1,132 ms, not 300. Two causes:

- PostgreSQL compiled small queries because the row rules made them look big. That cost about 250 ms each time. It is now off, and the search for duplicates went from 593 to 71 ms.
- One API process could not serve 200 people. The test uses 4. The number is a setting, and 1 is still the default on a developer's computer.

What the numbers do not say: real people are far away from the server, so their network comes on top. The test ran for less than a minute, not for a whole night.

### Backup

`infra/backup-test.sh` fills a database, copies it, writes one line each second, destroys everything and restores it. A copy took 1 second and 15 MB. A real shelter also has papers and years of records, so it will take longer.

### Security

[The security check](SECURITY-CHECK.md) lists each requirement of OWASP ASVS 5.0.0, levels 1 and 2. Of 253, 142 are met, 14 partly, 18 are open and 79 do not apply.
