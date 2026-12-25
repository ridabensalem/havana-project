# Havana Home Residence

A management system for homeless shelters:

- **Staff console** for beds, guests, meals and case plans
- **Outreach app** for phones, which keeps working without a connection
- **Public site** for volunteers and donors

This is a portfolio project. **All people and data are invented.** Never add real guest records.

It is being built step by step from [docs/PROMPTS.md](docs/PROMPTS.md). **Done so far: steps 1 and 2.** The system runs, and the staff sign-in screen matches the design. Its buttons are not connected yet. The outreach app and the public site are still blank.

## Run it

You need [Docker](https://www.docker.com/products/docker-desktop/).

```
cp .env.example .env
docker compose up --build
```

| Address | What |
| --- | --- |
| http://localhost:8080 | Public site |
| http://localhost:8080/staff/ | Staff console, opens the sign-in screen |
| http://localhost:8080/outreach/ | Outreach app |
| http://localhost:8080/api/v1/health | Says whether the database and Redis answer |
| http://localhost:8080/api/v1/schema/ | API description (OpenAPI) |

`./infra/smoke-test.sh` checks all of these at once. `docker compose down` stops the system, and adding `--volumes` also deletes its data.

## Work on it

The frontend also needs Node.js 24.15 or newer, or 26.

```
cd frontend
npm ci
npm start -- staff      http://localhost:4200/staff/, using the API on port 8080
```

The API restarts by itself when a Python file changes. After changing a job, a dependency or a migration, restart by hand:

```
docker compose restart worker scheduler      changed jobs
docker compose restart api                   new migrations
docker compose up --build                    changed dependencies
```

### Checks

```
docker compose exec api pytest
docker compose exec api ruff check .
docker compose exec api ruff format --check .
docker compose exec api mypy .
docker compose exec api lint-imports
cd frontend && npm test
cd frontend && npm run lint
cd frontend && npm run api       writes the API client again
cd frontend && npm run e2e       browser tests: keyboard and accessibility
cd design/check && npm run check -- sign-in      compares a screen with the design
```

The last three need the running system. The last two also need a browser: run `npx playwright install chromium` once in each folder, or set `CHROME_PATH` to an installed Chrome.

GitHub Actions runs all of these.

## Read more

- [Architecture](docs/ARCHITECTURE.md)
- [What it must do](docs/REQUIREMENTS-TECHNICAL.md) and [why](docs/REQUIREMENTS-BUSINESS.md)
- [Design guide](design/DESIGN.md)
- [Decisions](docs/decisions)
