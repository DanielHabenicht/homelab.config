# Dozzle

[Dozzle](https://dozzle.dev) is a small, fast web UI to follow the logs of
every container on this host in real time. It stores no logs itself, it
streams them from the Docker API.

Runs at `https://logs.<SUBDOMAIN>.aquiver.de` (`logs.home…` by default,
`logs.rabi…` with `SUBDOMAIN=rabi` in `.env`), login via that site's own
Pocket ID at `auth.<SUBDOMAIN>.aquiver.de` (OIDC).

Dozzle never talks to the Docker socket directly. A dedicated
`docker-socket-proxy` only allows reading (containers, logs, events, info),
so start/stop/shell from the Dozzle UI are disabled.

## Setup

1. In the site's Pocket ID (`https://auth.<SUBDOMAIN>.aquiver.de`) create an OIDC client
   - Name: `Dozzle`
   - Callback URL: `https://logs.<SUBDOMAIN>.aquiver.de/api/auth/callback`
   - Logout callback URL: `https://logs.<SUBDOMAIN>.aquiver.de/login`
   - Restrict it to your user or an admin group under "Allowed user groups",
     otherwise every Pocket ID user can read all container logs.
2. `cp .env.example .env`, fill in the client ID and secret, and on the
   rabi site set `SUBDOMAIN=rabi`.
3. `docker compose up -d`

Dozzle reaches Pocket ID through Traefik on the `traefik_backbone` network
(Traefik answers as `auth.<SUBDOMAIN>.aquiver.de` there), so it needs no internet.
