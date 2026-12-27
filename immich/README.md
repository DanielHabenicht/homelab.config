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


## Upgrading to Immich v4 and Postgres 19

Once per site, first home, then rabi. Both use the same commands, run in this
folder. `<DB_USERNAME>` and `<DB_DATABASE_NAME>` are the values from `.env`.
Immich is offline during steps 2 to 5.

1. Check the site:
   ```
   grep -E 'IMMICH_VERSION|DB_DATA_LOCATION' .env
   docker exec immich_postgres psql -U <DB_USERNAME> -d <DB_DATABASE_NAME> -c '\dx'
   docker exec immich_postgres du -sh /var/lib/postgresql/data
   docker exec immich_postgres df -h /var/lib/postgresql/data
   ```
   - Remove `IMMICH_VERSION` from `.env` if it is set, otherwise it keeps the
     old version.
   - `vchord` must be listed. If `vectors` is listed, do the pgvecto-rs
     section below first.
   - The database is copied, so it needs its own size again as free space.
2. Stop Immich and back up the database. The last lines must say
   `PostgreSQL database cluster dump complete`:
   ```
   docker compose stop immich-server
   docker exec immich_postgres pg_dumpall --clean --if-exists -U <DB_USERNAME> | gzip > ~/immich-pg14.sql.gz
   zcat ~/immich-pg14.sql.gz | tail -3
   ```
   The dump doesn't contain the photos. The upgrade doesn't touch them, but
   have a copy of `UPLOAD_LOCATION` anyway.
3. Get the new files and images, then stop everything:
   ```
   git pull
   docker compose pull
   docker compose -f docker-compose.yml -f postgres-upgrade.yml pull database
   docker compose down
   ```
4. Upgrade the database. Start only the database, with the upgrade image:
   ```
   docker compose -f docker-compose.yml -f postgres-upgrade.yml up -d database
   docker logs -f immich_postgres
   ```
   Wait for `Major upgrade 14 -> 19 complete` and then `database system is
   ready to accept connections`. If it fails, the old database is unchanged,
   see "Rollback".
5. Start everything with the normal image:
   ```
   docker compose up -d
   docker logs -f immich_server
   ```
   Wait for `Reindexed clip_index`, `Reindexed face_index` and `No schema
   drift detected`. Don't restart while it is reindexing, a large library can
   take minutes.
6. Check photos, login, smart search and people. On rabi also the kiosk, and
   the album creator:
   ```
   docker logs immich-kiosk
   docker exec -e UNATTENDED=1 immich_folder_album_creator /script/immich_auto_album.sh
   ```
   Update the mobile apps, v2 apps don't work with a v4 server.
7. After a week or so, delete the old database, which is still in the
   database folder:
   ```
   docker exec immich_postgres rm -r /var/lib/postgresql/data/14.bak
   ```

If step 4 is forgotten, the database refuses to start with `Found PostgreSQL
14 [...] but no cluster`. Nothing is lost, run `docker compose down` and
continue with step 4.

### Rollback

Goes back to v3.4.2 and Postgres 14, as long as `14.bak` exists. Everything
changed in Immich since step 2 is lost. Files of photos uploaded since then
stay in `UPLOAD_LOCATION`, but Immich doesn't know them anymore.

```
docker compose down
docker compose run --rm --no-deps --entrypoint bash database -c 'cd /var/lib/postgresql/data && test -s 14.bak/PG_VERSION && rm -rf 19 && mv 14.bak/* . && rmdir 14.bak'
git checkout ddec79e -- docker-compose.yml
docker compose up -d
```

If step 4 failed, there is no finished `14.bak` and the second command does
nothing; skip it. On rabi, also change the album creator image to
`salvoxia/immich-folder-album-creator:2.1.0`, `latest` doesn't work with v3.
To try the upgrade again, run `git checkout HEAD -- docker-compose.yml`.

Without `14.bak`, restore the dump from step 2 into an empty database folder
or volume, with the old `docker-compose.yml` and only the database running:

```
gunzip -c ~/immich-pg14.sql.gz \
  | sed "s/SELECT pg_catalog.set_config('search_path', '', false);/SELECT pg_catalog.set_config('search_path', 'public, pg_catalog', true);/g" \
  | docker exec -i immich_postgres psql -U <DB_USERNAME> -d postgres
```

The errors `current user cannot be dropped` and `role [...] already exists`
are expected.


## Upgrading the rabi site from pgvecto-rs

Only if this wasn't done yet. It needs the old database image, so use
`git checkout ddec79e -- docker-compose.yml` instead of the current file, and
`git checkout HEAD -- docker-compose.yml` when done.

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
