# Where to put the public demo

**Nothing is published. No account exists and nothing was bought.** This compares the options as of 27 December 2026.

## What the demo needs

Six small programs that run all the time: Caddy, the API, a worker, a scheduler, PostgreSQL and Redis. Together they used about 1 GB of memory in our test. So 2 GB is tight and 4 GB is comfortable. It also needs a public name such as `demo.example.org`, which costs extra everywhere.

| | Each month | Good | Not good |
| --- | --- | --- | --- |
| **Hetzner CX23**, 2 processors, 4 GB | **€5.99** with an IPv4 address, without VAT ¹ | The same Docker files as here. In Germany or Finland. 20 TB of traffic | You keep the server up to date yourself |
| DigitalOcean, 2 processors, 4 GB | $24 ² | The same, with more guides for beginners | Four times the price |
| Fly.io, parts one by one | About $19 with their smallest database ($4, 256 MB), $53 with the next one ($38) ³ | No server to look after | Each part must be set up again in their way |
| Render, parts one by one | About $47 ³ | No server to look after | The same, and 512 MB is tight for the API |
| Oracle Always Free, 2 processors, 12 GB | $0 ³ | Free | Halved in 2026. Oracle may take back a server that does little, and a demo does little |

¹ From [CostGoat](https://costgoat.com/pricing/hetzner) (2 December 2026) and [Bitdoze](https://www.bitdoze.com/hetzner-cloud-cost-optimized-plans/). Hetzner's own page did not show prices to our program. It raised them twice in 2026, so **look at the order page before you buy.**
² From [Better Stack](https://betterstack.com/community/guides/web-servers/digitalocean-review/) and [Fluence](https://www.fluence.network/blog/digitalocean-droplets-vs-fluence/). Not checked on DigitalOcean's own page.
³ Added up from the prices on [fly.io/pricing](https://fly.io/pricing/) and [render.com/pricing](https://render.com/pricing), and from [Oracle's list](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm). On Fly.io and Render we did not check whether their database lets us make our two users, which row-level security needs.

**Our advice: Hetzner CX23.** It is the cheapest paid one, and it runs exactly what was tested here.

## How to publish it, when you decide to

1. Rent the server with Ubuntu, install Docker, and let the firewall open only ports 22, 80 and 443.
2. Point the public name at its address.
3. Copy the project there and make the settings with new secrets:

   ```
   ./infra/demo-env.sh demo.example.org > .env
   docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
   APP_URL=https://demo.example.org ./infra/smoke-test.sh
   ```

Caddy gets the certificate by itself. Every hour the evening begins again at 18:40 with fresh data. No backup is needed, because all data is invented.

## Before it is public

- Update the server each month (`apt upgrade`), and the project after each change.
- Many countries ask for the name and address of whoever runs a website, and for a privacy page. The demo has neither yet.
- Everyone shares one demo. What a visitor types can be read by others until the hour ends.
- There is no button that restores the data, although the requirements ask for one. It was never drawn. Until then the reset each hour does the job.
