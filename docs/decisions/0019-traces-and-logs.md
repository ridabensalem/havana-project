# 19. Traces and logs without guests

## Context

Each request must be traceable from the app to the database, with no guest details. The ready-made OpenTelemetry packages for Django and PostgreSQL write down addresses, queries and error texts. All three can hold names.

## Choice

- **We write each span by hand,** with a fixed list: method, address pattern (`sites/<slug>/board`, never the real address), status, kind of query and table. About 200 lines in `modules/core/tracing.py`.
- **The number of a trace starts in the browser.** Angular adds a random one to each request. The API continues it, and adds it as a comment to each query, so a slow query in PostgreSQL leads back to its request.
- **The browser may name a trace, but not decide that it is kept.** `TRACE_SHARE` decides.
- **Off by default.** Without `OTEL_EXPORTER_OTLP_ENDPOINT` nothing is made or sent.
- **An error leaves its kind and place, not its words.** One formatter does this for the API and the jobs. A log line ends with the number of its trace.
- **PostgreSQL logs only the kind of an error.** Before this step it wrote whole queries with their values.

## Consequences

- An error text would sometimes help a developer. They must repeat the problem with invented data.
- The browser sends no spans of its own, so a trace begins at the API and only the number comes from the app.
- Live streams and the health check have no useful trace.
- Whoever sees traces can see how busy a kind of page is, but not for which shelter.
