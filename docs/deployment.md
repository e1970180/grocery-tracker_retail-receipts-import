# Deployment

The service runs on the home server as one compose service with one named volume. PostgreSQL is
the existing LAN instance (18.6 or later) and is not part of compose. There is one environment,
with its own database.

## Roles

Every right granted on the project's objects goes to one of four no-login groups, granted by
the migrations. The owner's own rights are those of owning the two schemas and their objects,
and CONNECT on the database from the admin; every other login holds no right of its own and gets
rights only by membership. Every
membership is granted `WITH INHERIT TRUE, SET FALSE`: the login uses the group's rights and
cannot `SET ROLE` into the group, so the history shows the login's own name. Role names contain
a hyphen, so SQL names them in double quotes. This table is normative:

| Role | Kind | Member of | May do |
| --- | --- | --- | --- |
| `receipts-import_developer` | login, owner | `common_reader` | owns `retail_receipts_import` and `resolver_v1` and runs `migrate`; no application connects as it |
| `receipts-import_writer` | group | | read and insert `receipts`; insert lines, settlements and feed rows; use the feed sequence; execute `item_key` |
| `receipts-import_feed_reader` | group | | read the four views in `resolver_v1` |
| `receipts-import_reader` | group | | read the tables of `retail_receipts_import` except the migrations ledger, and the views in `resolver_v1` |
| `receipts-import_editor` | group | | execute `delete_receipt` and `update_line_printed_text`; no direct table write |
| `receipts-import_service` | login, the service | `receipts-import_writer`, `common_reader` | |
| `receipts-import_workstation` | login, the development workstation | `receipts-import_reader`, `receipts-import_editor`, `common_reader` | |
| `resolver_dev_reader` | login of the Resolver | `receipts-import_feed_reader` | |

Each group has CONNECT on the database, granted by the admin because `postgres` owns it, and
USAGE on the schemas it uses. The owner holds its own CONNECT, also granted by the admin, so
migrations do not depend on `common`'s group; it reaches schema `public` and `common`'s routines
through `common_reader`. `PUBLIC` holds nothing
on the project's tables and routines. The curation procedures and `item_key` run with the
owner's rights and a pinned `search_path`, so the editor and the writer need no right on the
tables they change or on `common`'s routines. No role may connect to any other database. Apart
from the owner, which writes the migrations ledger through `migrate`, no role may update or
delete a receipt directly or touch the ledger.

srv22 was switched to these roles on 2026-11-29 with
[deploy/switch-to-group-roles.md](deploy/switch-to-group-roles.md); its workstation login
`rri_dev_developer` was renamed to `receipts-import_workstation` the same day. The workstation
login cannot insert receipts, so the service's `RRI_DB_USER` on the home server must stay
`receipts-import_service`, also when the server's `.env` is rewritten.

Only the home server holds the service's password. Every write through the workstation login
changes live data.

Schema `public` holds the objects of `grocery-tracker/common`: the chain view
`public.chains_v1` and the routines `public.sanitize_text(text)` and
`public.unaccent_grocery_tracker(text)`. Its interface is described in
[contracts/external/grocery-tracker_common_agent-reference_en.md](contracts/external/grocery-tracker_common_agent-reference_en.md).
This project reaches them through a membership in `common_reader` and never creates or changes
them. The one other thing it uses there is the `uuid-ossp` extension, which the admin creates at
provisioning; its functions are executable through `PUBLIC`, and the group supplies the use of
schema `public`.

This project's own published interface, the feed the Resolver reads, is described in
[contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md](contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md).

The SQL steps need `psql`. Where it is not installed, run it from the PostgreSQL image with the
repository mounted, for example on the home server:

```bash
docker run --rm -it -v "$PWD":/repo -w /repo postgres:18.6 psql -h <host> -p <port> -U postgres -d postgres
```

## 1. Close the other databases (admin, once per cluster)

PostgreSQL grants CONNECT and TEMPORARY on every new database to PUBLIC. Revoke that on every
database other than the environment's own, after granting the same rights explicitly to the
other login roles that use them:

```sql
GRANT CONNECT, TEMPORARY ON DATABASE "<other_db>" TO <other_login_roles>;
REVOKE ALL ON DATABASE "<other_db>" FROM PUBLIC;
```

A role created on the cluster later then needs an explicit CONNECT to reach those databases.

## 2. Provision the environment (admin, once)

From the repository root, here or on the home server after step 3:

```bash
psql -h <host> -p <port> -U postgres -d postgres -v ON_ERROR_STOP=1 -v db=grocery-tracker-dev -f docs/deploy/provision.sql
```

It creates the owner and the two logins (psql asks for their passwords), the four groups and
their memberships, the database with CONNECT for the owner and the groups only, the `uuid-ossp` extension in
schema `public`, and both schemas owned by the owner. It sets no default privileges and creates
nothing of `common`'s.

The owner of `common` then sets up its objects and its group in the database. Until that is
done and the admin has granted the group below, `migrate` fails at the item key migration,
which needs `common`'s routines, and the service reports the chain reference as unreadable. Once
it is, the admin gives the owner and both logins its group. The owner calls the shared routines
through it, and the service reads the chain view through it:

```sql
GRANT common_reader TO "receipts-import_developer", "receipts-import_service", "receipts-import_workstation" WITH INHERIT TRUE, SET FALSE;
```

Before `migrate` runs, check as the admin that the routines exist and that the roles reach what
they need; the query fails if a routine or the view is missing, and any `f` is a missing right:

```sql
\connect "<db>"
SELECT has_function_privilege('receipts-import_developer', 'public.sanitize_text(text)', 'EXECUTE'),
       has_function_privilege('receipts-import_developer', 'public.unaccent_grocery_tracker(text)', 'EXECUTE'),
       has_schema_privilege('receipts-import_developer', 'public', 'USAGE'),
       has_database_privilege('receipts-import_developer', current_database(), 'CONNECT'),
       has_table_privilege('receipts-import_service', 'public.chains_v1', 'SELECT');
```

The Resolver's login is the Resolver's own. Its admin creates it, then connects it to the feed
with one command, after migration `0009` has run:

```sql
GRANT "receipts-import_feed_reader" TO resolver_dev_reader WITH INHERIT TRUE, SET FALSE;
```

## 3. Check out and build (home server)

A sparse checkout holds only what the image needs:

```bash
git clone --no-checkout --filter=blob:none https://github.com/e1970180/grocery-tracker_retail-receipts-import ~/grocery-tracker/retail-receipts-import
```

```bash
cd ~/grocery-tracker/retail-receipts-import && git sparse-checkout set --no-cone /Dockerfile /compose.yaml /.dockerignore /.env.example /pyproject.toml /uv.lock /README.md /src/ /migrations/ /texts/ /docs/deploy/ /docs/contracts/ && git checkout main
```

Copy `.env.example` to `.env` and fill it in with the service login's credentials; keep the
owner's out of it. Then build:

```bash
docker compose build
```

## 4. Migrate (every deploy)

Export the owner's credentials in the shell for this run only, typing the password at a silent
prompt so it stays out of the shell history, and `unset` both afterwards:

```bash
export RRI_MIGRATE_DB_USER=receipts-import_developer; read -rs RRI_MIGRATE_DB_PASSWORD; export RRI_MIGRATE_DB_PASSWORD
```

```bash
docker compose run --rm -e RRI_MIGRATE_DB_USER -e RRI_MIGRATE_DB_PASSWORD receipts migrate
```

Every right a migration needs to give is granted in the migration itself, so nothing runs after
it.

## 5. Start

Telegram gives updates to one poller at a time. Before starting, stop every other instance of
the service, wherever it runs.

```bash
docker compose up -d
```

```bash
docker compose logs -f receipts
```

## Update

```bash
git pull --ff-only && docker compose build
```

When the update brings a new migration, run step 4 now, before the new code starts; before
migration `0007` runs the first time, grant `common_reader` and check the routines as in step 2.
Then:

```bash
docker compose up -d
```
