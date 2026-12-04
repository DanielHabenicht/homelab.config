https://immich.app/docs/install/docker-compose

## Per-site settings (`.env`)

The home site needs none of these. The rabi site sets:

```
SUBDOMAIN=rabi
DB_DATA_LOCATION=pgdata                 # named volume immich_pgdata
EXTERNAL_LIBRARY=external-images        # NFS share 192.168.100.13:/volume1/photo
EXTERNAL_LIBRARY_PATH=/mnt/external-images
COMPOSE_PROFILES=folder-albums,kiosk
HOMEPAGE_GROUP=Medien
HOMEPAGE_NAME=Bilder
HOMEPAGE_DESCRIPTION=Bildverwaltung
KIOSK_IMMICH_API_KEY=<API key>
```

Plus `immich_api_key.secret` (an Immich API key, ignored by git) for the
folder album creator.

### Kiosk API key permissions

The key in `KIOSK_IMMICH_API_KEY` needs these permissions (kiosk 0.48.1,
Immich v3.4):

- `asset.read`, `asset.view`, `asset.statistics`
- `album.read`, `memory.read`, `person.read`, `person.statistics`,
  `face.read`, `tag.read`, `user.read`, `server.about`
- For the like and hide buttons in "more info": `asset.update` (like =
  favorite), `tag.create` and `tag.asset` (hide = tag)
- Only with `use_original_image`: `asset.download`


## Upgrading the rabi site from pgvecto-rs

The rabi site ran `tensorchord/pgvecto-rs:pg14-v0.2.0`. Immich v3 no longer
supports pgvecto-rs, so the database has to be moved to VectorChord once, on
a v2 release. Immich does the migration itself on startup.

1. Back up the database while the old container is still running:
   ```
   docker exec immich_postgres pg_dumpall --clean --if-exists -U <DB_USERNAME> | gzip > immich-db-backup.sql.gz
   ```
2. Pull this repository and set the `.env` values above. If the old `.env`
   sets `DB_VECTOR_EXTENSION`, remove it.
3. Add `IMMICH_VERSION=v2` to `.env` and start:
   ```
   docker compose pull && docker compose up -d
   docker logs -f immich_server
   ```
   The database container now uses the image from `docker-compose.yml`, which
   contains both pgvecto-rs and VectorChord. Wait until Immich is up; with a
   large library, "Reindexing clip_index" can take minutes. The log should
   show that the pgvecto.rs extension was dropped.
4. Check that only VectorChord is left:
   ```
   docker exec immich_postgres psql -U <DB_USERNAME> -d <DB_DATABASE_NAME> -c '\dx'
   ```
   `vector` and `vchord` should be listed, `vectors` should not.
5. Remove `IMMICH_VERSION` from `.env` and run
   `docker compose pull && docker compose up -d` again to get the version in
   `docker-compose.yml` (v3). Update the mobile apps too.

Don't go back below v1.133.0 after the switch. If step 3 fails, restore the
backup into a fresh, empty database folder or volume, with the old image.
