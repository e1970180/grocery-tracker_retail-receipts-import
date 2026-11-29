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

Every direct grant on the database, schema `public`, the objects in it, and the project's schemas
and their objects, with its grantor; an owner's implicit rights are left out. On the project's
schemas and objects every grantee counts; on the database and schema `public` only `PUBLIC` and
the project's logins; on the objects in `public` only the project's logins. The first four
columns are the tuple `tests.privileges` prints after `extra:`, with `rri_dev_owner` and
`rri_dev_writer` already shown under their new names, so steps 7 and 9 compare its lines with
this output row by row; psql shows the check's `True` and `False` as `t` and `f`. Step 8 revokes only grants whose grantor is `receipts-import_developer`
(the old owner), `postgres` or `pg_database_owner`; a grant whose grantor is a `common` role goes
to `common` as a request instead. A grantee other than the project's roles (another project's
login, a leftover test role) is listed to the owner before step 1: it loses that right or keeps
it only by a decision recorded with the switch, and loses `EXECUTE` on the project's routines
through `PUBLIC` at step 5. The rows for `PUBLIC` on the database are listed to the owner too:
this runbook leaves them in place.

```sql
WITH name(old, new) AS (VALUES ('rri_dev_owner', 'receipts-import_developer'),
                               ('rri_dev_writer', 'receipts-import_service')),
acl AS (
  SELECT 'shared' AS scope, 'database' AS object, d.datdba AS owner, a.*
  FROM pg_database d, aclexplode(d.datacl) a WHERE d.datname = current_database()
  UNION ALL
  SELECT CASE n.nspname WHEN 'public' THEN 'shared' ELSE 'project' END,
         'schema ' || n.nspname, n.nspowner, a.*
  FROM pg_namespace n, aclexplode(n.nspacl) a
  WHERE n.nspname IN ('public', 'retail_receipts_import', 'resolver_v1')
  UNION ALL
  SELECT CASE n.nspname WHEN 'public' THEN 'common' ELSE 'project' END,
         CASE c.relkind WHEN 'S' THEN 'sequence' WHEN 'v' THEN 'view'
                        WHEN 'm' THEN 'materialized view' ELSE 'table' END
         || ' ' || n.nspname || '.' || c.relname, c.relowner, a.*
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace, aclexplode(c.relacl) a
  WHERE n.nspname IN ('public', 'retail_receipts_import', 'resolver_v1')
  UNION ALL
  SELECT 'project', 'column ' || n.nspname || '.' || c.relname || '.' || att.attname,
         c.relowner, a.*
  FROM pg_attribute att JOIN pg_class c ON c.oid = att.attrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace, aclexplode(att.attacl) a
  WHERE n.nspname IN ('retail_receipts_import', 'resolver_v1')
    AND att.attnum > 0 AND NOT att.attisdropped
  UNION ALL
  SELECT CASE n.nspname WHEN 'public' THEN 'common' ELSE 'project' END,
         CASE p.prokind WHEN 'p' THEN 'procedure' ELSE 'function' END || ' ' || n.nspname
         || '.' || p.proname || '(' || oidvectortypes(p.proargtypes) || ')', p.proowner, a.*
  FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace, aclexplode(p.proacl) a
  WHERE n.nspname IN ('public', 'retail_receipts_import', 'resolver_v1')
),
named AS (
  SELECT acl.*, CASE acl.grantee WHEN 0 THEN 'PUBLIC' ELSE pg_get_userbyid(acl.grantee) END AS g,
         pg_get_userbyid(acl.grantor) AS r
  FROM acl WHERE acl.grantee <> acl.owner
)
SELECT coalesce(ng.new, g) AS grantee, object, privilege_type, is_grantable,
       coalesce(nr.new, r) AS grantor
FROM named LEFT JOIN name ng ON ng.old = g LEFT JOIN name nr ON nr.old = r
WHERE scope = 'project'
   OR g IN ('rri_dev_owner', 'rri_dev_writer', 'rri_dev_developer', 'resolver_dev_reader')
   OR g LIKE 'receipts-import\_%'
   OR (scope = 'shared' AND g = 'PUBLIC')
ORDER BY 1, 2, 3;
```

The routines' security, settings and grants as they are now, for the reverse of step 5:

```sql
SELECT oid::regprocedure, prosecdef, proconfig, proacl FROM pg_proc
WHERE pronamespace = 'retail_receipts_import'::regnamespace;
```

Memberships of the project's roles with their grantor and options, under the old or the new
names:

```sql
SELECT pg_get_userbyid(roleid) AS role, pg_get_userbyid(member) AS member,
       pg_get_userbyid(grantor) AS grantor, inherit_option, set_option, admin_option
FROM pg_auth_members
WHERE pg_get_userbyid(member) IN ('rri_dev_owner', 'rri_dev_writer', 'resolver_dev_reader',
                                   'rri_dev_developer')
   OR pg_get_userbyid(roleid) IN ('rri_dev_owner', 'rri_dev_writer')
   OR pg_get_userbyid(member) LIKE 'receipts-import\_%'
   OR pg_get_userbyid(roleid) LIKE 'receipts-import\_%'
ORDER BY 1, 2;
```

Every default grant. Those set by `rri_dev_owner` are the project's; step 8 removes the ones the
old provisioning set (for `rri_dev_writer` on tables, sequences and types in
`retail_receipts_import`, for `resolver_dev_reader` on tables in `resolver_v1`), and any other row
of `rri_dev_owner` goes to the owner before step 1. A row set by any other role in `retail_receipts_import` or `resolver_v1` is that role's, stays, and
goes to its owner as a request:

```sql
SELECT pg_get_userbyid(defaclrole), defaclnamespace::regnamespace, defaclobjtype, defaclacl
FROM pg_default_acl ORDER BY 1, 2, 3;
```

The statements that undo step 8, built from the catalog as it is now and already written with
the new names. Save the output as a file (in psql: `\t on`, `\a`, `\o step8-reverse.sql`, the
query, then `\o`); the reverse of step 8 runs it as it is:

```sql
WITH name(old, new) AS (VALUES ('rri_dev_owner', 'receipts-import_developer'),
                               ('rri_dev_writer', 'receipts-import_service')),
acl AS (
  SELECT 'database' AS kind, format('DATABASE %I', d.datname) AS target, d.datdba AS owner, a.*
  FROM pg_database d, aclexplode(d.datacl) a WHERE d.datname = current_database()
  UNION ALL
  SELECT CASE n.nspname WHEN 'public' THEN 'public' ELSE 'project' END,
         format('SCHEMA %I', n.nspname), n.nspowner, a.*
  FROM pg_namespace n, aclexplode(n.nspacl) a
  WHERE n.nspname IN ('public', 'retail_receipts_import', 'resolver_v1')
  UNION ALL
  SELECT 'project', CASE c.relkind WHEN 'S' THEN 'SEQUENCE ' ELSE 'TABLE ' END || c.oid::regclass,
         c.relowner, a.*
  FROM pg_class c, aclexplode(c.relacl) a
  WHERE c.relnamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace)
  UNION ALL
  SELECT 'project', 'ROUTINE ' || p.oid::regprocedure, p.proowner, a.*
  FROM pg_proc p, aclexplode(p.proacl) a
  WHERE p.pronamespace IN ('retail_receipts_import'::regnamespace, 'resolver_v1'::regnamespace)
),
grants AS (
  SELECT 2 AS step, format('SET ROLE %I; GRANT %s ON %s TO %I%s; RESET ROLE;',
                           coalesce(nr.new, pg_get_userbyid(grantor)), privilege_type, target,
                           coalesce(ng.new, pg_get_userbyid(grantee)),
                           CASE WHEN is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS sql
  FROM acl
  LEFT JOIN name ng ON ng.old = pg_get_userbyid(grantee)
  LEFT JOIN name nr ON nr.old = pg_get_userbyid(grantor)
  WHERE grantee <> owner AND grantee <> 0
    AND pg_get_userbyid(grantor) IN ('rri_dev_owner', 'postgres', 'pg_database_owner')
    AND CASE kind
          WHEN 'project' THEN pg_get_userbyid(grantee) IN ('rri_dev_writer', 'resolver_dev_reader')
          WHEN 'database' THEN
            (pg_get_userbyid(grantee) IN ('rri_dev_owner', 'rri_dev_writer', 'resolver_dev_reader')
             AND privilege_type = 'CONNECT')
            OR (pg_get_userbyid(grantee) = 'rri_dev_developer'
                AND privilege_type IN ('CREATE', 'TEMPORARY'))
          ELSE pg_get_userbyid(grantee) IN ('rri_dev_owner', 'rri_dev_writer')
               AND privilege_type = 'USAGE'
        END
  UNION ALL
  SELECT 1, format('GRANT %I TO %I WITH INHERIT %s, SET %s, ADMIN %s GRANTED BY %I;',
                   'receipts-import_developer', pg_get_userbyid(m.member), m.inherit_option::text,
                   m.set_option::text, m.admin_option::text,
                   coalesce(nr.new, pg_get_userbyid(m.grantor)))
  FROM pg_auth_members m LEFT JOIN name nr ON nr.old = pg_get_userbyid(m.grantor)
  WHERE pg_get_userbyid(m.roleid) = 'rri_dev_owner'
    AND pg_get_userbyid(m.member) = 'rri_dev_developer'
  UNION ALL
  SELECT 3, format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA %I GRANT %s ON %s TO %I%s;',
                   'receipts-import_developer', n.nspname, a.privilege_type,
                   CASE d.defaclobjtype WHEN 'r' THEN 'TABLES' WHEN 'S' THEN 'SEQUENCES'
                        WHEN 'f' THEN 'FUNCTIONS' WHEN 'T' THEN 'TYPES' END,
                   coalesce(ng.new, pg_get_userbyid(a.grantee)),
                   CASE WHEN a.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END)
  FROM pg_default_acl d JOIN pg_namespace n ON n.oid = d.defaclnamespace,
       aclexplode(d.defaclacl) a
  LEFT JOIN name ng ON ng.old = pg_get_userbyid(a.grantee)
  WHERE pg_get_userbyid(d.defaclrole) = 'rri_dev_owner'
)
SELECT sql FROM grants ORDER BY step, sql;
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

Reverse, together with the reverse of step 6, so the old code starts with the old login: move
`main` back to the commit recorded in step 0, which keeps the clone on `main` so a later
`git pull --ff-only` works again, and check that it took:

```bash
git reset --keep <commit recorded in step 0> && git rev-parse HEAD && git branch --show-current
```

The printed commit must equal the recorded one and the branch must be `main`; then
`docker compose build`.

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

`rri_dev_developer` keeps its name in this switch and is renamed later; it joins the reader and
editor groups now. The Resolver's login joins its group now and keeps its direct grants until
step 8.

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
  `uv run python -m tests.privileges`. It only reads, and here it ends with `DIFFERS from the matrix`
  because the old grants are still there. Compare every line it prints with step 0's
  saved output; each must be one of:
  - `extra:` with a tuple equal to the first four columns of a row of step 0's grant listing, or
    `extra: ('PUBLIC', 'database', ...)`;
  - `default grant: ('receipts-import_developer', <schema>)`: one line per old default grant, so
    the same line repeats; or `default grant:` for a role and schema that step 0's default-grant
    query listed for a role outside the project;
  - `membership:` of a pair in the table of [../deployment.md](../deployment.md#roles) with
    `inherit=True set=False`;
  - `membership: rri_dev_developer in receipts-import_reader` and `... in receipts-import_editor`,
    both `inherit=True set=False (not in the table)`, and
    `membership: rri_dev_developer in receipts-import_developer` with the options step 0 recorded
    for its membership in `rri_dev_owner`, `(not in the table)`;
  - the final `DIFFERS from the matrix`.

  Any other line, a `missing:` or a `missing membership:` line among them, means the switch went
  wrong: stop and reverse.

  A rehearsal on a copy of the old setup printed, in this order (some `extra:` rows elided):

  ```text
  extra: ('PUBLIC', 'database', 'CONNECT', False)
  extra: ('PUBLIC', 'database', 'TEMPORARY', False)
  extra: ('receipts-import_developer', 'database', 'CONNECT', False)
  extra: ('receipts-import_developer', 'schema public', 'USAGE', False)
  extra: ('receipts-import_service', 'database', 'CONNECT', False)
  extra: ('receipts-import_service', 'schema public', 'USAGE', False)
  extra: ('receipts-import_service', 'schema retail_receipts_import', 'USAGE', False)
  extra: ('receipts-import_service', 'table retail_receipts_import.receipts', 'SELECT', False)
  extra: ('resolver_dev_reader', 'database', 'CONNECT', False)
  extra: ('resolver_dev_reader', 'view resolver_v1.feed', 'SELECT', False)
  default grant: ('receipts-import_developer', 'retail_receipts_import')
  default grant: ('receipts-import_developer', 'retail_receipts_import')
  default grant: ('receipts-import_developer', 'retail_receipts_import')
  default grant: ('receipts-import_developer', 'resolver_v1')
  default grant: ('resolver_admin', 'resolver_v1')
  membership: receipts-import_developer in common_reader inherit=True set=False
  membership: receipts-import_service in common_reader inherit=True set=False
  membership: rri_dev_developer in receipts-import_developer inherit=True set=True (not in the table)
  membership: rri_dev_developer in receipts-import_editor inherit=True set=False (not in the table)
  membership: resolver_dev_reader in receipts-import_feed_reader inherit=True set=False
  membership: rri_dev_developer in receipts-import_reader inherit=True set=False (not in the table)
  membership: receipts-import_service in receipts-import_writer inherit=True set=False
  DIFFERS from the matrix
  ```

  There `resolver_admin` stood for a role outside the project with a default grant in
  `resolver_v1`. A workstation login does not exist yet, so the check reports no missing
  membership for it.

Reverse: steps 6, 5, 4, 3, 2 and 1 in that order.

## 8. Remove what the groups replaced

Only grants this project issued. A `REVOKE` removes only the grants made by the role that runs
it, and the admin's own `REVOKE` acts as the object's owner, so each statement runs as the
grantor of what it removes: the owner on the project's schemas and their objects, the admin on
the database and on schema `public`, whose owner `pg_database_owner` step 0 shows as the grantor
of the admin's grants there. A grant step 0 showed with a `common` role as grantor is left in
place. A statement whose grant does not exist changes nothing.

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
REVOKE CREATE, TEMPORARY ON DATABASE "grocery-tracker-dev" FROM rri_dev_developer;
REVOKE USAGE ON SCHEMA public FROM "receipts-import_developer", "receipts-import_service";
```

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

`rri_dev_developer` leaves the owner, with the grantor step 0 recorded for that membership:

```sql
REVOKE "receipts-import_developer" FROM rri_dev_developer GRANTED BY <grantor>;
```

Reverse: run the statements step 0 printed, as the admin, in the order printed:
`psql ... -v ON_ERROR_STOP=1 -f <saved file>`. Then step 0's membership and default-grant queries
and its first grant query return what they returned just before this step.

## 9. Verify again

Repeat step 7: a processed receipt, a Resolver-side read, and `uv run python -m tests.privileges`.
It still ends with `DIFFERS from the matrix`: the lines below stay until `rri_dev_developer`
is renamed to the workstation login, `PUBLIC` loses its rights on the database, and the other
owners have answered the requests below. Each line must now be one of:

- `extra: ('PUBLIC', 'database', ...)`, or `extra:` with a tuple equal to a row of step 0's grant
  listing whose grantor is a `common` role; such a row passes to `common` as a request below;
- `default grant:` for a role and schema that step 0's default-grant query listed for a role
  outside the project; it passes to that role's owner as a request below;
- `membership:` of a pair in the table of [../deployment.md](../deployment.md#roles) with
  `inherit=True set=False`;
- `membership: rri_dev_developer in receipts-import_reader` and `... in receipts-import_editor`,
  both `inherit=True set=False (not in the table)`;
- the final `DIFFERS from the matrix`.

Any other line, a `missing:` line or a `default grant:` of `receipts-import_developer` among
them, means step 8 went wrong: stop and run its reverse. The rehearsal printed:

```text
extra: ('PUBLIC', 'database', 'CONNECT', False)
extra: ('PUBLIC', 'database', 'TEMPORARY', False)
extra: ('receipts-import_service', 'schema public', 'USAGE', False)
default grant: ('resolver_admin', 'resolver_v1')
membership: receipts-import_developer in common_reader inherit=True set=False
membership: receipts-import_service in common_reader inherit=True set=False
membership: rri_dev_developer in receipts-import_editor inherit=True set=False (not in the table)
membership: resolver_dev_reader in receipts-import_feed_reader inherit=True set=False
membership: rri_dev_developer in receipts-import_reader inherit=True set=False (not in the table)
membership: receipts-import_service in receipts-import_writer inherit=True set=False
DIFFERS from the matrix
```

There the service's USAGE on schema `public` had been granted by `common`'s stand-in. The switch
is done when nothing else differs; until then, keep the reverse statements ready. Then remove the
old `pg_hba.conf` lines and reload, and run the step 0 query for the four logins once more: steps
4 and 8 changed memberships, so a `+group` rule may now match a login or stop matching it. Any
row that differs from step 3 goes to the owner.

## Requests to other owners

- To `common`: every direct grant step 0 listed with a `common` role as grantor is `common`'s to
  remove or keep: for example USAGE on schema `public`, `SELECT` on `public.chains_v1`, and the
  grants `common_developer` issued to `rri_dev_developer`. Send the list with the request.
- To the owner of each other role that step 0's default-grant query showed in
  `retail_receipts_import` or `resolver_v1`: that default grant is theirs to remove or keep.
- To the Resolver: the feed is now described in
  `docs/contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md`, which replaces
  `receipt_feed_v1.md`; its login keeps its name and reads through `receipts-import_feed_reader`.
