# Security check

We compared the project with [OWASP ASVS 5.0.0](https://github.com/OWASP/ASVS/releases/tag/v5.0.0_release), levels 1 and 2: 253 requirements. **The builder checked their own work.** Nobody from outside has tested it, and there was no attack test. That should happen before real guests are in the system.

| Level | Met | Partly | Open | Does not apply |
| --- | --- | --- | --- | --- |
| 1 | 53 | 0 | 4 | 13 |
| 2 | 89 | 14 | 14 | 66 |
| **Both** | **142** | **14** | **18** | **79** |

"Does not apply" is mostly OAuth, single sign-on, GraphQL, WebSocket, video calls and signed tokens, which the project does not have. Level 3 was not checked.

## What is open

Sorted by what we would do first.

| Requirement | What is missing | What it means |
| --- | --- | --- |
| 6.2.2, 6.2.3 | Staff cannot change their own password. Only an admin can give a new first password | Someone who thinks their password is known must call an admin |
| 6.2.12 | New passwords are compared with 20,000 common ones, not with a list of stolen ones | A stolen password can be chosen. The second step still protects the account |
| 7.5.2 | Nobody can see where they are signed in | Only an admin can end the other sign-ins |
| 13.3.1 | Secrets are in the file `.env` on the server | Whoever reads that file can open identity papers |
| 12.3.1, 12.3.3, 13.2.1 | The parts of the system talk without encryption, and Redis without a password | Safe only while all parts run on one computer, as they do now. Redis holds no guest data |
| 16.4.2, 16.4.3 | Logs stay on the same server | An attacker on the server can delete them. The audit trail is in the database, where the running system can only add |
| 5.4.3 | Papers are not scanned for viruses | Only a case team can upload and open them. A picture opens without scripts, a PDF opens in the browser |
| 15.1.1, 15.1.2, 15.2.1 | No fixed time for updates, no list of all parts, no automatic check for known holes | A hole in a library stays until someone looks. On 27 December 2026 `npm audit` and `pip-audit` found none |
| 3.5.4 | The three apps share one address | A script in the public site could use the sign-in of a staff member on the same computer. The content policy is what stops such a script |
| 11.1.1, 11.1.2, 11.2.2 | No plan for changing a key | If a key leaks, a developer must write the change first |

**Partly met:** 2.4.1, 4.1.2, 5.4.1, 6.1.2, 6.2.11, 7.1.2, 7.5.1, 13.2.4, 13.2.5, 13.3.2, 14.1.2, 14.2.4, 16.1.1, 16.3.3. The reasons are in the table at the end.

## Found and fixed in this step

- **The database log held guest details.** When a query failed, PostgreSQL wrote the whole query with its values. Now it writes only the kind of error.
- **Unexpected errors were not logged at all.** Now each one leaves its kind and place, never its words, because those can hold a name.
- **A browser could keep answers with guests** on a shared computer. Now each answer says that it must not be kept.
- **No content security policy.** Now only our own scripts run. A browser test puts a foreign script into each app and checks that it does nothing.
- **Cookies could be planted by another site under the same domain.** Their names now begin with `__Host-`, which browsers refuse from anywhere else.

## Where each requirement stands

M: met. P: partly. O: open. N: does not apply.

| Chapter | | Requirements | Why |
| --- | --- | --- | --- |
| 1. Encoding and sanitization | M | 1.1, 1.2.1, 1.2.2, 1.2.3, 1.2.4, 1.2.5, 1.2.9, 1.3.2, 1.3.3, 1.3.10, 1.3.11, 1.4.2, 1.5.2 | Angular and Django escape everything. All queries have parameters. No `eval`, no shell. Headers of an email are built by Django |
|  | N | 1.2.6, 1.2.7, 1.2.8, 1.3.1, 1.3.4, 1.3.5, 1.3.6, 1.3.7, 1.3.8, 1.3.9, 1.4.1, 1.4.3, 1.5.1 | No LDAP, XML, LaTeX, rich text, SVG uploads, addresses typed by users or templates from users. Python and TypeScript manage memory |
| 2. Validation and business logic | M | 2.1.1, 2.1.2, 2.1.3, 2.2, 2.3 | Serializers name every field. The rules are in the requirements and decisions, and the database holds the important ones: one bed, one guest |
|  | P | 2.4.1 | Sign-in, forms and lookups are limited. A signed-in person can still ask for guest after guest. The audit trail shows it afterwards |
| 3. Browser | M | 3.2, 3.3, 3.4, 3.5.1, 3.5.3, 3.7 | Headers in `frontend/Caddyfile`. Cookies are `Secure`, `SameSite`, `__Host-`, and the sign-in also `HttpOnly`. The browser must read the CSRF cookie |
|  | O | 3.5.4 | See above |
|  | N | 3.5.2, 3.5.5 | No CORS and no `postMessage` |
| 4. API | M | 4.1.1, 4.1.3, 4.2 | JSON with its type. Caddy replaces the address headers that a visitor sends |
|  | P | 4.1.2 | With a public address, Caddy also sends API calls from HTTP to HTTPS, in place of refusing them |
|  | N | 4.3, 4.4 | No GraphQL or WebSocket. Live updates are a normal request |
| 5. Files | M | 5.1, 5.2.1, 5.2.2, 5.3 | Only identity papers: JPEG, PNG or PDF, at most 10 MB, checked by their first bytes, encrypted in the database, never in a folder |
|  | P | 5.4.1 | The answer has a type, but no file name |
|  | O | 5.4.3 | See above |
|  | N | 5.2.3, 5.4.2 | No archives, and names of files are thrown away |
| 6. Authentication | M | 6.1.1, 6.1.3, 6.2.1, 6.2.4, 6.2.5, 6.2.6, 6.2.7, 6.2.8, 6.2.9, 6.2.10, 6.3, 6.4, 6.5 | Password and code for everyone. 5 wrong tries in 5 minutes for one account, 10 a minute from one address. Decision 4 |
|  | P | 6.1.2, 6.2.11 | A password may not look like the person's own name or email. There is no list with words such as "havana" |
|  | O | 6.2.2, 6.2.3, 6.2.12 | See above |
|  | N | 6.6, 6.8 | No codes by SMS or email, and no other sign-in service |
| 7. Sessions | M | 7.1.1, 7.2, 7.3, 7.4 | A random number, checked on the server. 10 minutes on a shared computer, 12 hours at most. Ending an account ends every sign-in |
|  | P | 7.1.2, 7.5.1 | One person may be signed in on several devices without a limit. Changing the phone asks for a sign-in in the last 30 minutes, not a new one |
|  | O | 7.5.2 | See above |
|  | N | 7.1.3, 7.6 | No single sign-on |
| 8. Authorization | M | 8 | Proof 5: every role against every endpoint, and again in the database. Kitchen answers have no names, not even unused |
| 9. Signed tokens | N | 9 | There are none. Links for volunteers hold a random key |
| 10. OAuth | N | 10 | Not used |
| 11. Cryptography | M | 11.2.1, 11.2.3, 11.3, 11.4, 11.5 | Known libraries only: Fernet, AES-GCM, PBKDF2-SHA256, age. Random numbers from the system |
|  | O | 11.1, 11.2.2 | See above |
|  | N | 11.6 | No signatures of our own |
| 12. Encryption in transit | M | 12.1.1, 12.1.2, 12.2, 12.3.2 | Caddy: TLS 1.2 and 1.3 with a public certificate. Tried here with a local one, because nothing is public yet |
|  | O | 12.3.1, 12.3.3 | See above |
|  | N | 12.1.3, 12.3.4 | No certificates for people or between the parts |
| 13. Configuration | M | 13.1, 13.2.2, 13.2.3, 13.4 | The database user of the running system owns nothing. `infra/demo-env.sh` makes new secrets. No debug pages, no list of files. The API description is public on purpose |
|  | P | 13.2.4, 13.2.5, 13.3.2 | The system calls only the mail and trace servers in `.env`, but no firewall enforces that. Every backend part gets every key |
|  | O | 13.2.1, 13.3.1 | See above |
| 14. Data protection | M | 14.1.1, 14.2.1, 14.2.2, 14.2.3, 14.3 | No guest details in addresses. Answers are not kept. The page clears itself. The outreach phone keeps encrypted records only |
|  | P | 14.1.2, 14.2.4 | Each kind of record has an end date and rules for who reads it. Encryption of the server's disk is left to the person who runs it |
| 15. Code and parts | M | 15.1.3, 15.2.2, 15.2.3, 15.3 | Load test in `docs/results.md`. The public image has no test tools. Every answer names its fields |
|  | O | 15.1.1, 15.1.2, 15.2.1 | See above |
| 16. Logs and errors | M | 16.2, 16.3.1, 16.3.2, 16.3.4, 16.4.1, 16.5 | Sign-ins, wrong tries and refusals are kept. One event is one line, in UTC, with the number of its trace |
|  | P | 16.1.1, 16.3.3 | What the audit trail holds is written down. Some refusals are only in the server log, without who it was |
|  | O | 16.4.2, 16.4.3 | See above |
| 17. Calls | N | 17 | No audio or video |
