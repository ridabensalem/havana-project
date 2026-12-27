FROM node:24-alpine AS build
ENV NG_CLI_ANALYTICS=false
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist/content-policy.caddy /etc/caddy/content-policy.caddy
COPY --from=build /app/dist/public/browser /srv/public
COPY --from=build /app/dist/staff/browser /srv/staff
COPY --from=build /app/dist/outreach/browser /srv/outreach
