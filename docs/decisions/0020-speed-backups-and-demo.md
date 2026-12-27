# 20. Speed, backups and the public demo

## Context

The targets need 200 people at once, a restore in under an hour with at most 15 minutes lost, and a demo that repairs itself.

## Choice

- **PostgreSQL's JIT is off.** Row-level security makes a short query look expensive, so PostgreSQL spent about 250 ms compiling a query that then ran in 30.
- **Several API processes.** One was enough for one person at a time, not for 200. `WEB_PROCESSES` sets the number. The load test uses 4.
- **A full copy each day, and the database's log every 10 minutes.** That can bring back any moment, and loses less than a copy each night. The scripts are short and use only PostgreSQL, zstd and age.
- **age encrypts for a public key.** The server can write backups but cannot read them. The private key must be somewhere else.
- **Backups are a second compose file,** so a developer's computer does not fill up.
- **The clock of the public demo begins at 18:40 again each hour,** together with the data. The invented data only fits that evening. With real time every demo page would be empty by January.

## Consequences

- With the JIT off, a very large report could be slower. None is large enough here.
- If the private key is lost, so are the backups.
- The backup volume is on the same computer. Someone must copy it elsewhere.
- Visitors lose what they were doing when the hour ends. The page does not warn them.
- Frozen time stays for the design check.
