# Switch the live database to the group roles

Moves srv22's `grocery-tracker-dev` from the old roles and their direct grants to the owner,
groups and logins of [../deployment.md](../deployment.md#roles). Every step writes to the live
database and runs only with the owner's approval for this switch. Each step lists its reverse;
keep the reverse statements at hand until the final check passes. The service is stopped from
step 1 to step 7; the Resolver keeps reading throughout, first through its direct grants, then
through its group.

Run SQL as the PostgreSQL admin with `psql -h <host> -p <port> -U postgres -d grocery-tracker-dev -v ON_ERROR_STOP=1`.
Role names with a hyphen are written in double quotes.

## 0. Read-only pre-checks

Save the output of every query in this step; later steps use it.

Passwords survive a rename only when stored as SCRAM. Each row must start with `SCRAM-SHA-256$`;
for any other row, step 3 sets a new password for that role and step 6 puts it in `.env`:

```sql
SELECT rolname, left(rolpassword, 14) FROM pg_authid
WHERE rolname IN ('rri_dev_owner', 'rri_dev_writer');
```

Authentication rules match a role by name: a plain name, a `+group` naming a renamed role, or a
`/regex` stop matching after the rename. Save, for each of `rri_dev_owner`, `rri_dev_writer`,
`rri_dev_developer` and `resolver_dev_reader`, every rule that matches it, in the order the
server checks them (`\set r rri_dev_owner`, run the query, then the next name). A rule whose
`pg_hba.conf` line reads `@file` shows that file's names here; the name is changed in that file.
`SELECT * FROM pg_hba_file_rules WHERE error IS NOT NULL;` must return no row, else stop.
List every `.pgpass` entry on the clients that names `rri_dev_owner` or `rri_dev_writer` too.

```sql
SELECT type, database, address, netmask, auth_method, options,
       file_name, line_number, user_name
FROM pg_hba_file_rules h
WHERE error IS NULL AND EXISTS (
  SELECT 1 FROM unnest(h.user_name) u
  WHERE u IN ('all', :'r')
     OR (u LIKE '/%' AND :'r' ~ substr(u, 2))
     OR (u LIKE '+%' AND EXISTS (
           SELECT 1 FROM pg_roles g
           WHERE g.rolname = substr(u, 2) AND pg_has_role(:'r', g.oid, 'MEMBER'))))
ORDER BY rule_number;
```

The owner will connect through `common_reader`, so that group must hold CONNECT; expect `t`:

```sql
SELECT has_database_privilege('common_reader', current_database(), 'CONNECT');
```

Every object in the project schemas belongs to `rri_dev_owner`; expect no row, else stop:

```sql
SELECT 'relation', c.oid::regclass::text, pg_get_userbyid(c.relowner) FROM pg_class c
WHERE c.relnamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace)
  AND pg_get_userbyid(c.relowner) <> 'rri_dev_owner'
UNION ALL
SELECT 'routine', p.oid::regprocedure::text, pg_get_userbyid(p.proowner) FROM pg_proc p
WHERE p.pronamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace)
  AND pg_get_userbyid(p.proowner) <> 'rri_dev_owner';
```

Every direct grant on the project's objects, the database and schema `public` to a role other
than the owner, with its grantor. Step 8 revokes a grant only as the grantor recorded here, and
only when that grantor is `rri_dev_owner` or `postgres`; a grant whose grantor is a `common`
role goes to `common` as a request instead. A grantee other than the four old roles (another
project's login, a leftover test role) is listed to the owner before step 1: it loses that right
or keeps it only by a decision recorded with the switch, and loses `EXECUTE` on the project's
routines through `PUBLIC` at step 5:

```sql
WITH acl AS (
  SELECT 'database ' || datname AS object, a.* FROM pg_database, aclexplode(datacl) a
  WHERE datname = current_database()
  UNION ALL
  SELECT 'schema ' || nspname, a.* FROM pg_namespace, aclexplode(nspacl) a
  WHERE nspname IN ('public', 'retail_receipts_import', 'resolver_v1')
  UNION ALL
  SELECT c.relkind::text || ' ' || c.oid::regclass::text, a.* FROM pg_class c, aclexplode(c.relacl) a
  WHERE c.relnamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace,
                           'public'::regnamespace)
  UNION ALL
  SELECT 'routine ' || p.oid::regprocedure::text, a.* FROM pg_proc p, aclexplode(p.proacl) a
  WHERE p.pronamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace)
)
SELECT object, pg_get_userbyid(grantee) AS grantee, privilege_type,
       pg_get_userbyid(grantor) AS grantor
FROM acl
WHERE grantee <> 0 AND pg_get_userbyid(grantee) <> 'rri_dev_owner'
  AND (object NOT IN ('database ' || current_database(), 'schema public')
       OR pg_get_userbyid(grantee) IN ('rri_dev_writer', 'resolver_dev_reader', 'rri_dev_developer'))
ORDER BY 2, 1, 3;
```

The routines' security, settings and grants as they are now, for the reverse of step 5:

```sql
SELECT oid::regprocedure, prosecdef, proconfig, proacl FROM pg_proc
WHERE pronamespace = 'retail_receipts_import'::regnamespace;
```

Memberships of the old roles with their grantor and options:

```sql
SELECT pg_get_userbyid(roleid) AS role, pg_get_userbyid(member) AS member,
       pg_get_userbyid(grantor) AS grantor, inherit_option, set_option, admin_option
FROM pg_auth_members
WHERE pg_get_userbyid(member) IN ('rri_dev_owner', 'rri_dev_writer', 'resolver_dev_reader',
                                   'rri_dev_developer')
   OR pg_get_userbyid(roleid) IN ('rri_dev_owner', 'rri_dev_writer');
```

The old default grants:

```sql
SELECT pg_get_userbyid(defaclrole), defaclnamespace::regnamespace, defaclobjtype, defaclacl
FROM pg_default_acl;
```

On the home server, record the deployed commit for the reverse of step 2:

```bash
cd ~/grocery-tracker/retail-receipts-import && git rev-parse HEAD
```

## 1. Stop the service (home server)

```bash
docker compose stop receipts
```

Reverse: `docker compose up -d`.

## 2. Pull and build (home server)

```bash
git pull --ff-only && docker compose build
```

Reverse: `git checkout <commit recorded in step 0> && docker compose build`.

## 3. Rename the owner and the writer

Grants, memberships, default grants and ownership follow the role, not its name.

```sql
ALTER ROLE rri_dev_owner RENAME TO "receipts-import_developer";
ALTER ROLE rri_dev_writer RENAME TO "receipts-import_service";
```

For a role whose password step 0 did not show as SCRAM, set a new one now
(`\password "receipts-import_developer"` or `\password "receipts-import_service"`).

For every rule step 0 listed that names an old role, by name, as `+rri_dev_owner`, as
`+rri_dev_writer` or by a `/regex`, add the same line just below it with the new name
(`"receipts-import_developer"` or `+"receipts-import_developer"`, and likewise for
`"receipts-import_service"`); for an `@file` rule add the new name to that file. Then
`SELECT pg_reload_conf();` and run the step 0 query again with `\set r receipts-import_developer`,
`\set r receipts-import_service`, `\set r rri_dev_developer` and `\set r resolver_dev_reader`.
For each login, the first six columns must equal, row for row, what step 0 saved for its old
name; else fix the lines before going on. Update `.pgpass` entries the same way. The old lines
stay until step 9 passes.

Reverse:

```sql
ALTER ROLE "receipts-import_developer" RENAME TO rri_dev_owner;
ALTER ROLE "receipts-import_service" RENAME TO rri_dev_writer;
```

and remove the added `pg_hba.conf` lines, then `SELECT pg_reload_conf();`.

## 4. Create the groups and the memberships

`rri_dev_developer` keeps its name until `taxonomy` has left it; it joins the reader and editor
groups now. The Resolver's login joins its group now and keeps its direct grants until step 8.

```sql
CREATE ROLE "receipts-import_writer" NOLOGIN;
CREATE ROLE "receipts-import_feed_reader" NOLOGIN;
CREATE ROLE "receipts-import_reader" NOLOGIN;
CREATE ROLE "receipts-import_editor" NOLOGIN;
GRANT CONNECT ON DATABASE "grocery-tracker-dev" TO "receipts-import_writer",
    "receipts-import_feed_reader", "receipts-import_reader", "receipts-import_editor";
GRANT "receipts-import_writer" TO "receipts-import_service" WITH INHERIT TRUE, SET FALSE;
GRANT "receipts-import_reader", "receipts-import_editor" TO rri_dev_developer
    WITH INHERIT TRUE, SET FALSE;
GRANT "receipts-import_feed_reader" TO resolver_dev_reader WITH INHERIT TRUE, SET FALSE;
```

Reverse (after the reverse of step 5, which removes the groups' grants on the schemas):

```sql
REVOKE CONNECT ON DATABASE "grocery-tracker-dev" FROM "receipts-import_writer",
    "receipts-import_feed_reader", "receipts-import_reader", "receipts-import_editor";
DROP ROLE "receipts-import_writer", "receipts-import_feed_reader", "receipts-import_reader",
    "receipts-import_editor";
```

## 5. Migrate as the new owner (home server)

Step 4 of [../deployment.md](../deployment.md#4-migrate-every-deploy) with
`RRI_MIGRATE_DB_USER=receipts-import_developer`. It applies `0009_group_grants.sql`.

Reverse, as the admin:

```sql
BEGIN;
REVOKE ALL ON ALL TABLES IN SCHEMA retail_receipts_import FROM "receipts-import_writer",
    "receipts-import_reader";
REVOKE ALL ON ALL SEQUENCES IN SCHEMA retail_receipts_import FROM "receipts-import_writer";
REVOKE ALL ON ALL ROUTINES IN SCHEMA retail_receipts_import FROM "receipts-import_writer",
    "receipts-import_editor";
REVOKE ALL ON ALL TABLES IN SCHEMA resolver_v1 FROM "receipts-import_feed_reader",
    "receipts-import_reader";
REVOKE ALL ON SCHEMA retail_receipts_import FROM "receipts-import_writer",
    "receipts-import_reader", "receipts-import_editor";
REVOKE ALL ON SCHEMA resolver_v1 FROM "receipts-import_feed_reader", "receipts-import_reader";
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA retail_receipts_import TO PUBLIC;
ALTER FUNCTION retail_receipts_import.item_key(text, text) SECURITY INVOKER RESET search_path;
ALTER PROCEDURE retail_receipts_import.delete_receipt(uuid) SECURITY INVOKER RESET search_path;
ALTER PROCEDURE retail_receipts_import.delete_receipt(text, timestamptz)
    SECURITY INVOKER RESET search_path;
ALTER PROCEDURE retail_receipts_import.update_line_printed_text(uuid, text)
    SECURITY INVOKER RESET search_path;
ALTER PROCEDURE retail_receipts_import.update_line_printed_text(uuid, integer, text)
    SECURITY INVOKER RESET search_path;
DELETE FROM retail_receipts_import.schema_migrations WHERE version = 9;
COMMIT;
```

## 6. Point the service at its new login (home server)

In `.env`, set `RRI_DB_USER=receipts-import_service`, and `RRI_DB_PASSWORD` only if step 3 set a
new password.

Reverse: `RRI_DB_USER=rri_dev_writer` and the earlier password.

## 7. Start and verify

```bash
docker compose up -d && docker compose logs -f receipts
```

- Send one receipt to the bot; it is answered as stored, and a `stored` event appears in
  `resolver_v1.feed`.
- The Resolver reads `resolver_v1.feed` as `resolver_dev_reader` (ask its owner, or confirm
  `has_table_privilege('resolver_dev_reader', 'resolver_v1.feed', 'SELECT')` is `t`).
- From a full clone on the workstation, with an admin DSN in `RRI_CHECK_DATABASE_URL`:
  `uv run python -m tests.privileges`. It only reads. Expected now: no missing row; extra rows
  only for the direct grants that step 8 removes.

Reverse: steps 6, 5, 4, 3, 2 and 1 in that order.

## 8. Remove what the groups replaced

Only grants this project issued, each revoked as the grantor recorded in step 0: PostgreSQL
refuses `GRANTED BY` on an object privilege unless the grantor is the current role, so the admin
switches to it with `SET ROLE`. On the project's schemas and their objects the grantor is the
owner, `rri_dev_owner` in step 0 and now `"receipts-import_developer"`; on the database it is
`postgres`. Skip a statement whose grant step 0 did not list.

```sql
SET ROLE "receipts-import_developer";
REVOKE ALL ON ALL TABLES IN SCHEMA retail_receipts_import FROM "receipts-import_service";
REVOKE ALL ON ALL SEQUENCES IN SCHEMA retail_receipts_import FROM "receipts-import_service";
REVOKE ALL ON SCHEMA retail_receipts_import FROM "receipts-import_service";
REVOKE ALL ON ALL TABLES IN SCHEMA resolver_v1 FROM resolver_dev_reader;
REVOKE ALL ON SCHEMA resolver_v1 FROM resolver_dev_reader;
RESET ROLE;
REVOKE CONNECT ON DATABASE "grocery-tracker-dev"
    FROM "receipts-import_developer", "receipts-import_service", resolver_dev_reader;
```

Direct USAGE on schema `public` for the owner and the service: revoke it the same way, as its
recorded grantor, only when that grantor is `rri_dev_owner` or `postgres`.

The old default grants, the one place `ALTER DEFAULT PRIVILEGES` is used:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE "receipts-import_developer" IN SCHEMA retail_receipts_import
    REVOKE ALL ON TABLES FROM "receipts-import_service";
ALTER DEFAULT PRIVILEGES FOR ROLE "receipts-import_developer" IN SCHEMA retail_receipts_import
    REVOKE ALL ON SEQUENCES FROM "receipts-import_service";
ALTER DEFAULT PRIVILEGES FOR ROLE "receipts-import_developer" IN SCHEMA retail_receipts_import
    REVOKE ALL ON TYPES FROM "receipts-import_service";
ALTER DEFAULT PRIVILEGES FOR ROLE "receipts-import_developer" IN SCHEMA resolver_v1
    REVOKE ALL ON TABLES FROM resolver_dev_reader;
```

`rri_dev_developer` leaves the owner, with the grantor recorded for that membership in step 0.
It keeps everything that belongs to `taxonomy`: the schema it owns, CREATE and TEMPORARY on the
database, and its grants on the unit and dimension tables.

```sql
REVOKE "receipts-import_developer" FROM rri_dev_developer GRANTED BY <grantor>;
```

Reverse: each statement above as a `GRANT` of the same rights to the same role, run as the
same role (`SET ROLE` as above for the object grants, `GRANTED BY` for the membership); the membership with the options step 0 recorded, for example
`GRANT "receipts-import_developer" TO rri_dev_developer WITH INHERIT TRUE, SET TRUE GRANTED BY <grantor>;`;
the default grants as
`ALTER DEFAULT PRIVILEGES FOR ROLE "receipts-import_developer" IN SCHEMA retail_receipts_import GRANT SELECT, INSERT ON TABLES TO "receipts-import_service";`
and likewise `GRANT USAGE ON SEQUENCES`, `GRANT USAGE ON TYPES`, and in `resolver_v1`
`GRANT SELECT ON TABLES TO resolver_dev_reader`.

## 9. Verify again

Repeat step 7: a processed receipt, a Resolver-side read, and `uv run python -m tests.privileges`,
which must now report no missing row, no default grant and every membership
`inherit=True set=False`. The only extra rows it may still report are the direct grants on the
database or schema `public` that step 0 recorded with a `common` role as grantor; they pass to
`common` as a request below, and the switch is done when nothing else differs. Until then, keep
the reverse statements ready. Then remove the old `pg_hba.conf` lines and reload, and run the
step 0 query for the four logins once more: steps 4 and 8 changed memberships, so a `+group` rule
may now match a login or stop matching it. Any row that differs from step 3 goes to the owner.

## Requests to other owners

- To `common`: every direct grant step 0 listed with a `common` role as grantor (for example
  USAGE on schema `public`, or rights on the unit and dimension tables) is `common`'s to remove
  or keep; send the list with the request.
- To `taxonomy`: nothing in this switch; renaming `rri_dev_developer` waits until `taxonomy` has
  moved its schema to another role.
