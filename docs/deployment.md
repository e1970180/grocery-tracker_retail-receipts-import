# Deployment

The service runs on the home server as one compose service with one named volume. PostgreSQL is
the existing LAN instance (18.6 or later) and is not part of compose. There is one environment,
with its own database and three login roles; "dev" in their names is historical:

| Role | Used by | May do |
| --- | --- | --- |
| schema owner (`rri_dev_owner`) | `migrate` only | connect to its database; owns `retail_receipts_import` and `resolver_v1`; calls the shared routines through `common_reader` |
| writer (`rri_dev_writer`) | the service | connect to its database; read `public.chains_v1` through `common_reader`; read and insert `receipts`; insert lines, settlements and feed rows |
| Resolver reader (`resolver_dev_reader`) | the Resolver | connect to its database; read the views in `resolver_v1` |

None of them may connect to any other database, update or delete a receipt, or touch the
migrations ledger.

Only the home server holds the writer's password. The workstation works as a fourth role,
`rri_dev_developer`: a member of the schema owner and of `common_reader`, with CONNECT, CREATE
and TEMPORARY on the database. Every write through it changes live data.

Schema `public` holds the objects of `grocery-tracker/common`: the chain view
`public.chains_v1` and the routines `public.sanitize_text(text)` and
`public.unaccent_grocery_tracker(text)`. Its interface is described in
[contracts/external/grocery-tracker_common_agent-reference_en.md](contracts/external/grocery-tracker_common_agent-reference_en.md).
This project reaches them through a membership in `common_reader` and never creates or changes
them. The one other thing it uses there is the `uuid-ossp` extension, which the admin creates at
provisioning; its functions are executable through `PUBLIC`, and the group supplies the use of
schema `public`. Direct grants on `public` that older provisioning gave the owner and the writer
stay in place until the move to the new roles removes them.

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
psql -h <host> -p <port> -U postgres -d postgres -v ON_ERROR_STOP=1 -v db=grocery-tracker-dev -v owner=rri_dev_owner -v writer=rri_dev_writer -v reader=resolver_dev_reader -f docs/deploy/provision.sql
```

It creates the roles (psql asks for their passwords), the database, the `uuid-ossp` extension
in schema `public`, and both schemas with their default privileges. It creates nothing of
`common`'s.

The owner of `common` then sets up its objects and its group in the database; until that is
done, migration `0007` fails and the service reports the chain reference as unreadable. Once it
is, the admin gives the schema owner, the writer and the workstation login its group. The item
key migration (`0007`) calls the shared routines through it, and the service reads the chain
view through it:

```sql
GRANT common_reader TO <schema_owner>, <writer>, <workstation> WITH INHERIT TRUE, SET FALSE;
```

Before `migrate` runs, check as the admin that the routines exist and that both roles reach what
they need; the query fails if a routine or the view is missing, and any `f` is a missing right:

```sql
\connect "<db>"
SELECT has_function_privilege('<schema_owner>', 'public.sanitize_text(text)', 'EXECUTE'),
       has_function_privilege('<schema_owner>', 'public.unaccent_grocery_tracker(text)', 'EXECUTE'),
       has_schema_privilege('<schema_owner>', 'public', 'USAGE'),
       has_table_privilege('<writer>', 'public.chains_v1', 'SELECT');
```

## 3. Check out and build (home server)

A sparse checkout holds only what the image needs:

```bash
git clone --no-checkout --filter=blob:none https://github.com/e1970180/grocery-tracker_retail-receipts-import ~/grocery-tracker/retail-receipts-import
```

```bash
cd ~/grocery-tracker/retail-receipts-import && git sparse-checkout set --no-cone /Dockerfile /compose.yaml /.dockerignore /.env.example /pyproject.toml /uv.lock /README.md /src/ /migrations/ /texts/ /docs/deploy/ /docs/contracts/ && git checkout main
```

Copy `.env.example` to `.env` and fill it in with the writer's credentials; keep the schema
owner's out of it. Then build:

```bash
docker compose build
```

## 4. Migrate (every deploy)

Export the schema owner's credentials in the shell for this run only, typing the password at a
silent prompt so it stays out of the shell history, and `unset` both afterwards:

```bash
export RRI_MIGRATE_DB_USER=rri_dev_owner; read -rs RRI_MIGRATE_DB_PASSWORD; export RRI_MIGRATE_DB_PASSWORD
```

```bash
docker compose run --rm -e RRI_MIGRATE_DB_USER -e RRI_MIGRATE_DB_PASSWORD receipts migrate
```

Then always trim the writer (idempotent, as the schema owner). The default privileges give it
SELECT, INSERT on every table a migration creates, the migrations ledger included, until this
runs:

```bash
psql -h <host> -p <port> -U rri_dev_owner -d grocery-tracker-dev -v ON_ERROR_STOP=1 -v writer=rri_dev_writer -f docs/deploy/after-migrate.sql
```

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
