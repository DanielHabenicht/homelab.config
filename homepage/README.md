# Homepage

Dashboard at `https://home.aquiver.de` on the home site. Services show up from
their `homepage.*` Docker labels, read through the read-only `dockerproxy-read`
socket proxy (`config/docker.yaml`).

## Per site

On the rabi site, `cp .env.example .env` and set:

```
HOMEPAGE_HOST=dashboard.rabi.aquiver.de
```

`home.rabi.aquiver.de` is taken by Home Assistant (`traefik/dynamic.yml`).

`HOMEPAGE_HOST` sets both the Traefik route and `HOMEPAGE_ALLOWED_HOSTS`. If the
two differ from the hostname in the browser, the page loads but every `/api`
call is rejected, so the dashboard is empty and the log shows
`Host validation failed for: <host>`.

## Troubleshooting

```
docker logs homepage 2>&1 | grep -iE "host validation|docker|labels" | tail -20
docker exec homepage wget -qO- http://dockerproxy-read:2375/containers/json | head -c 300
docker ps --filter label=homepage.group --format '{{.Names}}'
```
