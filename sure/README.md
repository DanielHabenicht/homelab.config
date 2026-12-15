# Sure (test)

[Sure](https://github.com/we-promise/sure) is the community fork of Maybe
Finance: accounts, net worth, transactions, budgets, rules. This stack runs it
**next to Actual Budget** to try it with real data. Actual stays untouched and
keeps running at `finance.<SUBDOMAIN>.aquiver.de`.

Runs at `https://sure.<SUBDOMAIN>.aquiver.de`, login with a password or with
the site's Pocket ID. Pinned to release `2026.12.9` with PostgreSQL 16, as in
that release's `compose.example.yml`.

Containers: `web` (Rails), `worker` (Sidekiq jobs: imports, syncs), `db`
(PostgreSQL), `redis`. None of them can reach the internet. Sure works without
it, but exchange rates, stock prices and merchant logos are not fetched. To
get those, add the `internet` network to `web` and `worker`.

## Setup

1. In the site's Pocket ID (`https://auth.<SUBDOMAIN>.aquiver.de`) create an OIDC client
   - Name: `Sure`
   - Callback URL: `https://sure.<SUBDOMAIN>.aquiver.de/auth/openid_connect/callback`
   - Restrict it to your user under "Allowed user groups".
   - Sure only accepts the login if Pocket ID marks the email as verified:
     check "Email verified" on your Pocket ID user.
2. `cp .env.example .env`, fill in `SECRET_KEY_BASE` (`openssl rand -hex 64`),
   `POSTGRES_PASSWORD` (`openssl rand -hex 24`) and the client ID and secret.
   On the rabi site set `SUBDOMAIN=rabi`.
3. `docker compose up -d`. The first start runs the database migrations and
   takes a minute.
4. Open `https://sure.<SUBDOMAIN>.aquiver.de`, **create an account** with the
   same email as in Pocket ID and a password. The first account is the admin.
   Pick EUR as currency and your locale in the onboarding.
5. Sign out and use **Sign in with Pocket ID**. The first time Sure asks for the
   password once to link Pocket ID to the account. Pocket ID can only be linked
   to existing accounts (`AUTH_JIT_MODE: link_only`), it never creates new ones.
6. Optional, once Pocket ID works: set `AUTH_LOCAL_LOGIN_ENABLED: "false"` in
   `docker-compose.yml`. The admin can still use the password as a fallback.

## Import the data from Actual

Sure has a built-in **Actual Budget** importer (Import → Financial tools →
Actual Budget). It reads the transaction CSV that Actual exports and creates
the accounts and categories on the way. `actual-to-sure.py` cleans that CSV up
first (see below why).

### 1. Export from Actual

1. Open Actual, click **All accounts** in the sidebar. This includes off-budget
   and closed accounts.
2. Clear the search box and all filters, and make sure reconciled transactions
   are shown (menu `⋯` → *Show reconciled transactions*). The export only
   contains what the list shows.
3. Menu `⋯` → **Export**. Actual saves a `.csv` file.

### 2. Prepare the file

```sh
python3 actual-to-sure.py ~/Downloads/actual-*.csv -o sure-import
```

It needs only Python 3, no packages. It writes `sure-import-1.csv`,
`sure-import-2.csv`, … and prints the row count and the sum per account.
The sum per account is the balance Sure will show: compare it with the
balances in Actual before you import.

What it changes:

- Removes the byte order mark that Actual writes in front of the header. Sure
  does not remove it, so it would not find the `Account` column.
- Split transactions: drops the parent row (always `0.00` in the export) and
  keeps the splits, without the `(SPLIT 1 OF 3)` prefix in the notes.
- Transfers have no payee in Actual. They get `Transfer to Tagesgeld` /
  `Transfer from Giro`. Sure matches both sides as a transfer after the import
  (same amount, opposite sign, a few days apart), so they do not count as
  income or spending.
- Removes the `'` that Actual puts in front of text starting with `= + - @`.
- Splits the file into parts of 9,000 rows, Sure takes at most 10,000 rows
  (and 10 MB) per import.

Options: `--since 2025-01-01` to import only recent history,
`--no-category-group` to name categories `Groceries` instead of
`Food: Groceries`.

### 3. Import into Sure

For each `sure-import-N.csv`, in order:

1. **Settings → Imports** → **New import** →
   *Financial tools* → **Actual Budget**, upload the file.
2. **Configure**: the columns are already mapped (`Account`, `Date` as
   `YYYY-MM-DD`, `Payee`, `Category`, `Notes`, `Amount`, inflows positive).
   Just continue.
3. **Clean**: fix rows Sure marks as invalid, usually none.
4. **Map categories**: every Actual category becomes a new Sure category
   unless you pick an existing one. From the second file on, choose the
   categories created by the first one.
5. **Map accounts**: create one Sure account per Actual account and pick the
   right type (checking, savings, credit card, …). From the second file on,
   choose the accounts that already exist.
6. **Confirm** and publish. The worker imports in the background, Sure then
   recalculates the balances and matches transfers.

Afterwards check the balances against Actual. A failed or wrong import can be
reverted from the import list, and you can start again.

### What does not transfer

The importer only brings over **transactions, accounts and categories**
(with the payee as transaction name, and the notes). Not transferred, set up
again in Sure if you want them:

- **Budgets** and envelope balances: Sure's budgets work differently, set
  them up per month in Sure.
- **Rules**: Sure has its own rules (Settings → Rules) with a different format.
- **Schedules**: Sure detects recurring transactions by itself from the history.
- **Cleared/reconciled** state and bank sync links. Actual's `#tags` stay
  as text in the notes, they do not become Sure tags.
- **Payees** as separate entities: Sure uses the payee as the transaction name.
  Merchants can be assigned later with rules.
- Category groups become part of the category name (`Food: Groceries`).
  Sure supports parent/sub categories, but you have to arrange them by hand.
- *Starting Balance* transactions are imported as income in their month.
  Recategorize them or exclude them from reports if that bothers you.
- Rows without payee that are not transfers, like Actual's reconciliation
  adjustments, are named after their note.

Actual's full budget export (Settings → Export data, a `.zip` with the SQLite
database) is not readable by Sure, only the CSV above.

## Backup

This is a test stack with named volumes, it is **not** in `../backup` yet.
If you keep Sure, switch `db` to a bind mount plus a `pg_dumpall` label as in
`../tandoor-recipes` and add a job in `../backup/conf.d`.
Keep `SECRET_KEY_BASE` safe: without it, encrypted data in the database can
not be read.

## Remove it again

```sh
docker compose down -v   # deletes the containers and all Sure data
```

Then delete the Pocket ID client.
