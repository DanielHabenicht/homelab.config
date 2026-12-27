# Traefik

Create `.env`:

```
CLOUDFLARE_EMAIL=email@example.de
CF_API_EMAIL=email@example.de
CLOUDFLARE_DNS_API_TOKEN=<token>
CF_DNS_API_TOKEN=<token>
CF_ZONE_API_TOKEN=<token>
```

Per site, also in `.env` (they reach `dynamic.yml` through the container's environment):

```
SUBDOMAIN=rabi                                   # default: home
DNS_SERVER_URL=http://192.168.100.147:5380/      # default: the home DNS server
HOME_ASSISTANT_URL=http://192.168.100.124:8123/  # routes home.<SUBDOMAIN>.aquiver.de, off when unset
HOME_ASSISTANT_DOMAIN=hass.aquiver.de            # extra domain for HOME_ASSISTANT_URL, off when unset
```

A new site also needs its `*.<SUBDOMAIN>.aquiver.de` line in `traefik.yml`.
