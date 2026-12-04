# Dozzle

[Dozzle](https://dozzle.dev) is a small, fast web UI to follow the logs of
every container on this host in real time. It stores no logs itself, it
streams them from the Docker API.

Runs at `https://logs.home.aquiver.de`, login via Pocket ID (OIDC).

Dozzle never talks to the Docker socket directly. A dedicated
`docker-socket-proxy` only allows reading (containers, logs, events, info),
so start/stop/shell from the Dozzle UI are disabled.

## Setup

1. In Pocket ID (`https://auth.home.aquiver.de`) create an OIDC client
   - Name: `Dozzle`
   - Callback URL: `https://logs.home.aquiver.de/api/auth/callback`
   - Logout callback URL: `https://logs.home.aquiver.de/login`
   - Restrict it to your user or an admin group under "Allowed user groups",
     otherwise every Pocket ID user can read all container logs.
2. `cp .env.example .env` and fill in the client ID and secret.
3. `docker compose up -d`

Dozzle reaches Pocket ID through Traefik on the `traefik_backbone` network
(Traefik answers as `auth.home.aquiver.de` there), so it needs no internet.
