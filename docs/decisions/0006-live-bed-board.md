# 6. Live bed board

## Context

Several people watch the same beds. A change must reach every screen within 2 seconds, without guest data in the message, and a screen must be honest when it is out of date.

## Choice

- `core/live.py` writes a number to the outbox in the transaction of the change. After the commit it goes to Redis and to every open stream. A job sends what was missed, every 5 seconds.
- The end of a hold is written to the outbox when the hold starts, with its own time. The same job announces it. The bed is free without the job.
- Next to `beds_changed`, the stream sends `ready` and `heartbeat`, both empty. `ready` tells the screen to fetch once, because nothing can be missed after it. Without `heartbeat` a browser cannot notice a silent, dead connection.
- The stream uses the same checks as every other staff endpoint, then gives its database connection back. It is not in the API description, because a generated client cannot follow a stream.
- A stream and the refreshes of a page are not activity, so an unused shared computer still signs out.
- The board also refreshes every minute. That keeps its clock right and brings changes at other shelters.
- If only the stream stops, the board checks every 15 seconds and says so. If the API does not answer, it shows the yellow bar and refuses to send anything.
- A hold without an answer shows "Not confirmed". The app repeats it with the same key when the connection is back, so it cannot hold twice.
- The explanation "Someone else took this bed" also appears when the bed goes while someone is choosing. The other beds it offers come from the newest board, by the same rule as the `suggestions` of the API.
- The cold night line needs a plan before step 15. `outreach` has a small `cold_plan` table with the demo values. Step 15 fills it from the forecast (decision 16).

## Consequences

- In the frozen demo a hold never ends, so its end is never announced.
- Without HTTPS a browser opens at most six connections to one address. More than five open boards in one browser would block each other. HTTPS in step 12 removes this limit.
- Someone with several shelters sees the first one. The design has no way to choose.
