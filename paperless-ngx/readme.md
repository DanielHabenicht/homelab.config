# Paperless-ngx

## Setup

```
cd keys/host
# Public Key for SSH Login
ssh-keygen -t ed25519 -f ssh_host_ed25519_key < /dev/null
ssh-keygen -t rsa -b 4096 -f ssh_host_rsa_key < /dev/null
```

## Backup

```
mount -t cifs -o credentials=~/.credentials //192.168.178.152/apps-backup /mnt/truenas_backup
docker compose exec -T webserver document_exporter /usr/src/paperless/export --no-thumbnail --use-folder-prefix --zip
mv /mnt/data/homelab/paperless-ngx/export/export-X.zip /mnt/truenas_backup/paperless-ngx/
```

## Environment (`.env`)

```
OIDC_CLIENT_ID=...
OIDC_CLIENT_SECRET=...
# Required since v3. Generate with:
# python3 -c "import secrets; print(secrets.token_urlsafe(64))"
PAPERLESS_SECRET_KEY=...
```

## Upgrading

Restoring an export needs the **same Paperless version** it was made with, so take a fresh
`document_exporter` run right before every major upgrade and keep it. v3 can only be reached from
v2.20.15 ([v3 migration guide](https://docs.paperless-ngx.com/migration-v3/)).
