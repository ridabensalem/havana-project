# Threat model

What could go wrong for a guest, what stops it, and what does not. Started in step 12 with the outreach app. Step 17 adds the rest of the system.

## What we protect

| | Why it matters |
| --- | --- |
| Whom an outreach team met, and where | Someone may be looking for this person |
| Who asked for a bed, and where they sleep | The same |
| That a bed is really confirmed | Someone who trusts a false answer may stay outside in the cold |
| The address of a protected shelter | It never leaves the server, not even in an answer to an outreach worker |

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
| A harmful script in the page | No third-party scripts, and no text is ever used as code | A content security policy comes in step 17 |

### The demo

The demo worker opens the app without a PIN, because all guests are invented. The data is still encrypted, but with a PIN that everyone can read in the code. Real accounts always need their own PIN. `DEMO_MODE` must be off in a real installation.

### Trying it on your own phone

`infra/phone.sh` opens the outreach app and the API to the local network, without a password, because it is the demo. Use it at home, not in a café. The phone has to trust a certificate. That certificate may only speak for the address of this computer, ends after 14 days, and the key that could make others is deleted at once. Remove it from the phone afterwards.
