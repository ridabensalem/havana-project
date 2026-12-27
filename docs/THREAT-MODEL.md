# Threat model

What could go wrong for a guest, what stops it, and what does not. The whole system comes first, then the outreach phone. [The security check](SECURITY-CHECK.md) compares the project with a public standard and lists what is open.

## What we protect

| | Why it matters |
| --- | --- |
| Whom an outreach team met, and where | Someone may be looking for this person |
| Who asked for a bed, and where they sleep | The same |
| That a bed is really confirmed | Someone who trusts a false answer may stay outside in the cold |
| The address of a protected shelter | It never leaves the server, not even in an answer to an outreach worker |
| What a guest told a case worker | It was said in confidence |
| Copies of identity papers | They are enough to pretend to be someone |

## Who could do harm

| Who | What they want | What they have |
| --- | --- | --- |
| Someone who looks for a guest, such as a violent partner | Where the person sleeps tonight | The public site, a phone call, perhaps a friend who works at a shelter |
| A curious or angry member of staff | To read about someone who is not their guest | A real sign-in |
| Someone at a shared computer | Whatever is still open | The computer, after the worker left |
| A thief of passwords or data | Many accounts, papers to sell | The internet and time |
| Someone who breaks into the server | Everything | The files and the memory of the server |

The first one is the reason for most rules here.

## The whole system

Four lines where trust changes: from a browser to Caddy, from Caddy to the API, from the API to the database, and from a signed-in person to a guest's record.

| Risk | What stops it | What is left |
| --- | --- | --- |
| Someone asks the public site or a phone worker about a guest | Public pages never read guests. A protected shelter has no address anywhere, only "ask a person" | **A person can be talked into telling.** Staff need training, no program solves that |
| A member of staff reads about a guest without a reason | Rules for each role, checked in the API and again by the database. A case opens only for its team. Everyone else writes a reason, gets one hour, and the manager is told | Intake workers see every guest of their own shelter, because they need to. The audit trail shows it, but someone must read the trail |
| Kitchen staff learn who eats what | They get numbers only, and none for fewer than 5 guests | |
| Someone finds a person in a report | Groups of fewer than 5 are hidden, and every total that would give them away. The forecast is hidden too | Someone who knows the shelter well can still guess |
| A stolen or guessed password | A code from a phone for everyone, few tries, no public sign-up | A false sign-in page can ask for password and code and use both at once. Passkeys would stop that |
| A computer left open | Signed out after 10 minutes. The page clears itself, and answers are not kept by the browser | 10 minutes |
| A foreign script in a page | Only our own scripts run. No text is used as code, and nothing comes from another server | All three apps share one address |
| A foreign page sends a request in someone's name | A CSRF token, and cookies that only this address can set | |
| The database is reached directly | No open port. The running system owns nothing and cannot get around the row rules | **Code that runs as the system sees everything.** A mistake there has no second lock |
| Someone breaks into the server | Little. Papers are encrypted, but the key is on the same server | **Everything can be read.** Updates, few open ports and a disk with encryption are the job of whoever runs it |
| A stolen backup | It is encrypted for a key that is not on the server | Whoever holds that key. If it is lost, the backups are lost too |
| Guests in logs, traces or errors | Fixed lists of what may be written, with tests that look for names | A new library could write its own lines |
| Someone changes the past | Audit events and lines in the stock can only be added | The owner of the database can still change them |
| Data stays for ever | Each kind of record has an end date, and a job deletes it | A deleted guest is still in backups for 15 days |
| Two guests become one by mistake | Only a person merges, and every merge can be undone | |
| The system stands still at night | Backups, and a tested way back. A bed is never shown as confirmed without the server | Staff need paper for such an hour. One server has no second one |

## The outreach phone

### What is on it

| Data | How it is stored |
| --- | --- |
| Records that wait, and tonight's list | Encrypted with AES-GCM. The key is made from the PIN (PBKDF2-SHA256, 600,000 rounds, a random salt), is only in memory and cannot be read out |
| Team name, start of the shift, a random staff id, wrong tries, how many records wait | Readable, because the PIN page needs them. Nothing about a guest |
| The sign-in | A cookie that scripts cannot read. It ends 12 hours after signing in |
| The app itself | Readable. It holds no data |

When the app is opened and the last connection was more than 24 hours ago, it deletes the sent records, even before anyone types the PIN. Signing out deletes everything.

### When a phone is lost

**Do this at once:** an admin opens "Staff", chooses the person and ends the account or gives a new way to sign in. Both end every sign-in of this person. Until then the phone may still be signed in.

| Who has the phone | What they can do |
| --- | --- |
| Someone who finds it, with the app closed | They see the PIN page. Five wrong tries cost one minute |
| Someone who finds it, **with the app open** | They read tonight's records and can write new ones. **The app does not lock itself while it stays open.** The screen lock of the phone is the protection here |
| Someone who can use the browser's tools on it | They can skip the page and use the sign-in cookie directly, until an admin ends it. They see tonight's list and nothing else of the shelter |
| An expert with a copy of its storage | **They can find the PIN.** There are only a million, and trying them all on a strong computer takes minutes or hours, not years. The waiting minute does not help, because they do not use the page |

So the PIN buys time against a curious person. It does not protect against an expert. Rules for phones that we give to a team: a screen lock, the phone's own encryption (on by default on iPhone and current Android), an update each month.

**What is lost with the phone:** records that were never sent. Nobody can bring them back. The team should call the desk and say whom they met.

### Other ways it can go wrong

| Risk | What stops it | What is left |
| --- | --- | --- |
| A request looks confirmed but is not | Only an answer of the server can produce the yellow box. Tests check every other state. A hold that ended is no longer shown as confirmed, even offline | A bed can be given back while the phone has no connection. The phone shows the last answer until the hold ends |
| A record is sent twice, or in the wrong order | A unique id for each action. Tested in every order and split | |
| Two people change one record | Both versions are kept and a person chooses | |
| Someone else signs in on a phone with records | The app refuses, signs them out and keeps the records for the first person. The server also refuses records in another name | |
| Forgotten PIN | Nobody can look it up. The page says what will be lost | Unsent records are lost |
| The browser deletes the storage | The app asks to keep it. Put it on the home screen: an iPhone deletes the data of a website that was not used for 7 days | A phone without free space |
| A harmful script in the page | No third-party scripts, and no text is ever used as code | The content security policy allows only our own scripts |

### The demo

The demo worker opens the app without a PIN, because all guests are invented. The data is still encrypted, but with a PIN that everyone can read in the code. Real accounts always need their own PIN. `DEMO_MODE` must be off in a real installation.

**A public demo is open to everyone,** and everyone shares it. So its data begins again each hour, it takes no files, sends no email and moves no money. Someone could still type a real name into it, and others could read it until the hour ends. Search engines are asked to stay away, because nobody who needs a bed should land on an invented shelter.

### Trying it on your own phone

`infra/phone.sh` opens the outreach app and the API to the local network, without a password, because it is the demo. Use it at home, not in a café. The phone has to trust a certificate. That certificate may only speak for the address of this computer, ends after 14 days, and the key that could make others is deleted at once. Remove it from the phone afterwards.
