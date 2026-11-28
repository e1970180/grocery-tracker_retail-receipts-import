# Owner and no-login roles: a template for agents

Use this when you set up database roles for a project on a shared PostgreSQL cluster. It is project-neutral; the last section shows one real set.

## The model

Three kinds of role at run time (a test role is an optional fourth, see the decisions below):

1. **Owner.** One role per project. It owns the schema and every object in it, and runs the migrations. Applications never connect as the owner.
2. **Groups.** Roles created with `NOLOGIN`. They hold every privilege on the project's objects, own nothing, and cannot connect.
3. **Logins.** One role per application or person. A login holds no object privilege of its own. It gets rights only by being a member of groups.

The owner is per project, not per database. If one role owned the objects of every project, any project's migration could alter, drop or grant access to another project's objects.

## Why a login is never shared

Audit columns record `session_user`, the role that opened the connection. Two applications on one login become indistinguishable in the history. One login per application keeps the actor visible.

Membership is granted with `INHERIT TRUE, SET FALSE`. The login uses the group rights directly and cannot `SET ROLE` into a group, so `session_user` and `current_user` stay the login's own name.

## Onboarding a new consumer

One administrator command, no migration:

```sql
GRANT <group> TO <login> WITH INHERIT TRUE, SET FALSE;
```

List several groups in one command, separated by commas. A write group does not imply read rights, so add the read group as well. If the login does not exist yet, create it first with `CREATE ROLE <login> LOGIN PASSWORD '...'`, typed by the administrator and never committed.

## Checklist

- The owner exists, owns the schema, and is the role that applies migrations.
- Every group is `NOLOGIN` and is created before the migration that grants to it.
- Migrations grant privileges to groups explicitly, one statement per privilege; no default grants.
- `PUBLIC` holds nothing on the project's tables and functions.
- Functions that reach objects outside the schema run as the owner (`SECURITY DEFINER` with a pinned `search_path`), so groups need no grant on neighbours' objects.
- Each application has its own login; no login is shared.
- Memberships use `INHERIT TRUE, SET FALSE`.
- The owner is reserved for migrations and administration, not for run time or daily curation.
- A test checks the privileges of each group against the documented table.

## Decisions to make per project

- **Owner name.** One per project, for example `<project>_developer`.
- **Group names.** A shared prefix per project keeps names unique on the cluster, which role names need because they are cluster-wide.
- **Privilege per group.** For each group, which tables it may read or write and which functions it may execute. Prefer groups by job (read, link, merge, edit) over one group per table.
- **Tester.** Whether a login for tests may switch into every group (`SET TRUE`, `INHERIT FALSE`) to prove the matrix. It is the one login that does not follow the `SET FALSE` rule.

## Example

The catalog in this repository uses seven roles. The source of truth is the roles table of the catalog architecture document.

- `canonical_developer` (login, owner): owns every object and runs migrations; not used by applications.
- `canonical_test` (login, tester): owns its throwaway test schemas and can switch into every group to test it.
- `canonical_reader` (group): reads every published object and runs candidate search.
- `canonical_linker` (group): writes receipt links through the automated matching function.
- `canonical_link_verifier` (group): records or changes a person's confirmation of a link.
- `canonical_merger` (group): merges duplicate products.
- `canonical_editor` (group): curates products, private labels, abbreviations and search tuning with direct writes.

Naming pattern: a shared project prefix (`canonical_`), then the function of the role; a group's name says what it may do.
