---
title: 'Own objects are reached only through project groups, described in a reference'
type: chore
ticket: '2'
created: '2026-11-29'
status: built
baseline_revision: '4ce7fbef1b7d294f6094de106a938db0658cdccc'
route: full
route_source: auto
risk: high
review: 'thorough'
review_source: 'pinned'
lenses_ran: ['blind-hunter', 'edge-case-hunter', 'verification-gap', 'intent-alignment']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/epic-nologin-roles-access.md'
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/role-matrix.md'
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/agent-roles-template.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** This project's own rights come from default privileges, after-migrate trimming and direct grants to logins; routines are executable by PUBLIC; procedures run with the caller's rights; the feed is described by a semver contract `receipt_feed_v1.md` that cites retired routine contracts.

**Approach:** A new migration grants every right of `role-matrix.md` explicitly to the four `receipts-import_*` groups, revokes PUBLIC on project routines and makes the four procedures and `item_key` run as the owner; provisioning creates the roles of the matrix and no default privileges; tests run migrations as a non-superuser owner, compare every ACL with the matrix and exercise each group through temporary logins; a reference for agents replaces the feed contract; a runbook prepares entry 3.

## Boundaries & Constraints

**Always:** Groups are created by the admin before migration 0009; 0009 fails where they are missing, which keeps it off srv22 until entry 3. Logins hold no direct privilege, CONNECT included: the owner connects through `common_reader`, every other login through its project group. Memberships `INHERIT TRUE, SET FALSE`. Role names double-quoted. Tests create a role only when missing, never alter or drop one they did not create, and drop only their own temporary logins. Docs describe the target names and say once that srv22 keeps the old ones until the switch. Code is written here, in this session, by Claude Opus 5.5 (owner, 2026-11-29); review lenses run as Opus 5.5 subagents (owner, 2026-11-29).

**Decisions (owner, 2026-11-29):** AGENTS.md's semver sentence becomes: "Describe this project's published database interface in a reference for agents in `docs/contracts/`, with a dated entry for every change; a change that breaks a consumer ships under a new name (`resolver_v2`, `item_key_v2`) alongside the old one." The reference versions the same way. Provisioning no longer creates the Resolver's login; the deployment guide and the reference give the one onboarding `GRANT`. Plan kept whole at ~2900 tokens.

**Never:** Write to srv22, deploy or migrate there. `ALTER DEFAULT PRIVILEGES` in provisioning, migrations or tests (the runbook's step that removes the live ones is the only use). A membership granted without `WITH INHERIT TRUE, SET FALSE` (PostgreSQL 16+ defaults to `SET TRUE`). A runbook step that revokes a grant issued by a `common` role or one `taxonomy` relies on: those become a request to their owner. `CREATE OR REPLACE` of an existing routine in 0009 (it drops `SECURITY DEFINER`). Grants on anything in schema `public`. Edit `role-matrix.md` or widen a grant beyond it: a missing right stops the build and goes to the owner. Change `src/`. Touch AGENTS.md line 57 (entries 3–4). Edit ticket files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Service login | member of writer + `common_reader` | `write_receipt` stores a receipt, item keys set by the trigger | No error expected |
| Service overreach | same login: UPDATE/DELETE receipts, read ledger or `resolver_v1`, CALL procedure | refused | `InsufficientPrivilege` |
| Feed reader | member of feed_reader | reads the four views | tables and ledger refused |
| Reader | member of reader | reads tables except ledger, and views | INSERT and CALL refused |
| Editor | member of reader + editor | corrects a line and deletes a receipt via procedures; feed gets `corrected`/`deleted` | direct UPDATE/DELETE refused |
| SET ROLE to group | any test login | refused | `InsufficientPrivilege` |
| Groups missing | copy of 0009 in `tmp_path` naming a group that is never created | migration fails, no ledger row 9, ACLs unchanged | `MigrationError` |
| Extra right | one extra grant inside a rolled-back transaction | the matrix comparison reports it | assertion fails |

</frozen-after-approval>

## Code Map

- `migrations/0009_group_grants.sql` -- new. Per-object `GRANT`s from the matrix plus `USAGE` on the schemas each group uses (writer, reader, editor: `retail_receipts_import`; feed_reader, reader: `resolver_v1`); `REVOKE ALL ON ALL ROUTINES IN SCHEMA retail_receipts_import FROM PUBLIC`; `ALTER FUNCTION item_key(text,text)` and `ALTER PROCEDURE` on all four signatures `SECURITY DEFINER SET search_path = pg_catalog, pg_temp`. Bodies of 0006/0007/0008 are fully qualified, so the pinned path is safe; the trigger function `set_receipt_line_item_key` stays invoker. Comment: a later `CREATE OR REPLACE` must restate the attributes and each new routine revokes PUBLIC itself.
- `docs/deploy/provision.sql` -- rewrite: logins `receipts-import_developer` (owner), `receipts-import_service`, `receipts-import_workstation`; four NOLOGIN groups; memberships; `GRANT CONNECT` on the db to the four groups only; schemas `AUTHORIZATION` owner; `uuid-ossp`; no default privileges. Only variable `-v db`; the Resolver's login is not created here.
- `docs/deploy/after-migrate.sql` -- delete.
- `tests/conftest.py` -- `_prepare_test_database` also: `REVOKE ALL ON DATABASE <db> FROM PUBLIC`, `REVOKE ALL ON SCHEMA public FROM PUBLIC`, create owner (NOLOGIN in tests) and four groups when missing, `GRANT common_reader TO owner WITH INHERIT TRUE, SET FALSE`, `GRANT CONNECT` on the db to the groups. `migrate_conn` creates schemas `AUTHORIZATION` owner. New `apply_as_owner(conn, directory)`: `SET ROLE` owner, `apply_migrations`, `RESET ROLE` in `finally`; `receipts_conn` and every test call site use it. Data assertions stay superuser.
- `tests/test_conftest_guard.py` -- recording fake: expect the new statements, no ALTER/DROP ROLE.
- `tests/test_resolver_v1.py:37-70,377-449` -- drop the default-privilege setup; temporary login with password, member of `"receipts-import_feed_reader"`.
- `tests/test_item_key.py:202-226`, `tests/test_migrate.py`, `tests/test_dedup.py` -- switch to `apply_as_owner`.
- `tests/test_chains_reader.py:302-304` -- the per-test PUBLIC revoke becomes redundant; keep the test.
- `tests/privileges.py` -- new helper, tracked (`scratch/` is ignored): literal `EXPECTED` set of `(grantee, object, privilege, is_grantable)` mirroring `role-matrix.md`, and `actual_privileges(conn)` from `aclexplode(coalesce(acl, acldefault(kind, owner)))` over the database, schema `public`, both project schemas, their relations (columns too) and routines, excluding extension members; grantee OID 0 mapped to `'PUBLIC'` (LEFT JOIN, never dropped); the owner's implicit rights excluded. Also `memberships(conn)` from `pg_auth_members` with `inherit_option`/`set_option`. Database and `public` rows count only project roles and PUBLIC, since `common` grants there are not ours.
- `tests/test_privileges.py` -- new, integration, uses the helper. Asserts equality, no project login (owner included) as a direct grantee anywhere, every project membership `INHERIT TRUE, SET FALSE`, no `pg_default_acl` row for the owner, `prosecdef`/`proconfig` on the five routines, `prosecdef = false` on the trigger function, groups `NOLOGIN` and owning nothing, CONNECT through groups. Behavior tests per I/O matrix with temporary logins over real connections.
- `scratch/check_provisioned_privileges.py` -- thin runner: imports `tests.privileges` and compares against a DSN given by env, for the manual provisioning check.
- `docs/contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md` -- new, structured like the `common` reference: how access works (one `GRANT "receipts-import_feed_reader" TO <login> WITH INHERIT TRUE, SET FALSE`), the four views with types and guarantees (not-null from base tables), reading rules, item key construction, vectors and stability rule, dependency on `public.sanitize_text` and `public.unaccent_grocery_tracker` with no guaranteed version lifetime, dated changes. Consumer: Resolver only.
- `docs/contracts/receipt_feed_v1.md` -- delete.
- `docs/deploy/switch-to-group-roles.md` -- new runbook for entry 3, each step with its reverse. In `docs/deploy/` because it is SQL run by the admin like `provision.sql`. Order: read-only pre-checks (passwords stored as `SCRAM-SHA-256$` in `pg_authid`, else a new password in the rename step and in `.env`; grantors of every direct grant and membership to be revoked); stop service; pull main and `compose build` (reverse: previous commit); rename `rri_dev_owner`/`rri_dev_writer` (grants and default ACLs follow by OID); create groups, CONNECT, memberships `WITH INHERIT TRUE, SET FALSE`, the Resolver's among them; migrate as the new owner; `.env`; start; verify; revoke old direct grants and default ACLs under the new names, each with `GRANTED BY` its recorded grantor, only those this project issued; `rri_dev_developer` leaves the owner (`GRANTED BY` the recorded grantor), joins reader and editor, keeps `taxonomy` rights; then verify again after the revokes (processed receipt, Resolver read, catalog comparison with `tests/privileges.py`), keeping the reverse statements ready until it passes. Grants issued by `common` roles are listed as a request to `common`.
- `docs/deployment.md` -- role table = matrix (normative), step 2 provisioning and `common_reader` grant, step 4 without after-migrate.
- `README.md:46,105-115,142,180-182,215-246`, `.env.example:69-99`, `docs/resolver-integration.md:24,34,50,104,290,374`, `docs/api-versions.md` -- new names, links to the new reference; `receipt_feed_v1` row retired.
- `AGENTS.md:20` -- own-reference sentence as decided.

## Tasks & Acceptance

**Execution:**
- [ ] `migrations/0009_group_grants.sql` -- write -- R5.
- [ ] `tests/conftest.py`, `tests/test_conftest_guard.py`, the call sites -- owner, groups, PUBLIC revokes, `apply_as_owner` -- R6.
- [ ] `tests/privileges.py`, `tests/test_privileges.py` -- catalog helper, matrix, negative, missing-groups and behavior tests -- R4, R5, R6.
- [ ] `tests/test_resolver_v1.py` -- group-based login -- R6.
- [ ] `docs/deploy/provision.sql`, delete `after-migrate.sql` -- R4, R5.
- [ ] `scratch/check_provisioned_privileges.py` -- manual check helper.
- [ ] reference file, delete `receipt_feed_v1.md` -- R7.
- [ ] `docs/deploy/switch-to-group-roles.md` -- runbook -- prepares R8.
- [ ] docs, README, `.env.example`, `api-versions.md`, AGENTS.md -- names and links -- R4, R7.

**Acceptance Criteria:**
- Given Docker PostgreSQL 18.6, when the standard suite and `pytest -m integration` run in WSL, then all pass, including the privilege test.
- Given a fresh container, when `provision.sql` runs through psql, the common stand-in is installed, `common_reader` is granted and `migrate` runs as `receipts-import_developer`, then the scratch check reports the matrix exactly and no default privilege.
- Given the repo, when searching for `receipt_feed_v1.md`, `after-migrate` and `DEFAULT PRIVILEGES` outside `_bmad*` and the runbook, then nothing is found.
- Given the migrated Docker database, when each reference statement about the database is queried, then each holds (recorded in Implementation Notes).

## Implementation Notes

- Implemented directly in the main session (Claude Opus 5.5), not by a subagent, per the owner's 2026-11-29 decision; this overrides step-03's dispatch.
- Pinned `search_path` checked safe: `item_key` and both `common` routines have SQL-standard bodies, bound at creation; procedure bodies name every table with its schema and call only `pg_catalog` functions.
- Role names live once in `tests/privileges.py`; `conftest.py` and the tests import them. `temporary_login` (conftest) creates a password login with the given memberships and drops it afterwards.
- Docker PostgreSQL 18.6 in WSL: `ruff check`, `ruff format --check`, `mypy` clean; `pytest` 650 passed; `pytest -m integration` 86 passed, of which `tests/test_privileges.py` 17.
- Manual provisioning check (`scratch/manual_provision_check.sh`): fresh container, `provision.sql` through psql, common stand-in, `common_reader` grants, the real `migrate` command as `receipts-import_developer`, then `scratch/check_provisioned_privileges.py`: "matches the matrix", six memberships all `inherit=True set=False`, no default grant. Deviation: the container run has no terminal, so the three `\password` lines were stripped from a copy and the throwaway server trusts logins; every other statement ran as committed.
- Reference statements: `scratch/reference_checks.py` against the migrated container, 72 checks, all PASS (group rights and refusals, view types, NOT NULL sources, constraints, decimal scales, trigger, timestamp invariance under `TimeZone`, vectors, reproduction SQL, refused connect without membership, event order). One statement corrected by it: `regular_amount` and `effective_amount` are generated columns, not declared `NOT NULL`; the reference now says so.
- Search check: matches remain only in the runbook and in one "srv22 keeps the old names" note each in `README.md`, `.env.example` and `docs/deployment.md`. The vendored `common` reference has none.
- After review: the check runner moved from `scratch/` into `tests/privileges.py` (`python -m tests.privileges`), since the runbook needs it from a clone. Runbook steps 0 and 8 rehearsed on the provisioned container with the old direct grants and default grant recreated (`scratch/rehearse_runbook.sql`): step 0 queries run, step 8 revokes succeed, and the check then prints "matches the matrix" with the Resolver's membership. Steps 1–7 against the live service are entry 3's, with the owner.
- Final suite after review patches: `pytest` 654 passed, `pytest -m integration` 86 passed, ruff and mypy clean.

## Plan Change Log

## Review Triage Log

Lenses: blind-hunter, edge-case-hunter, verification-gap, intent-alignment (Opus 5.5 subagents).

| # | Finding | Verdict | Evidence | Route |
| --- | --- | --- | --- | --- |
| 1 | Runbook step 8 `REVOKE ... GRANTED BY` on object privileges aborts as superuser | high | `scratch/triage_checks.py`: "grantor must be current user" (FeatureNotSupported); membership REVOKE GRANTED BY works | patch: revoke under `SET ROLE` to the recorded grantor; rehearsed, catalog then matches |
| 2 | Runbook step 0 grant query | high | found by rehearsal: `"char" \|\| unknown` operator not unique | patch: `relkind::text`; rehearsed |
| 3 | Runbook check script lives in ignored `scratch/` | medium | `.gitignore:58 scratch/` | patch: `main()` in `tests/privileges.py`, run as `python -m tests.privileges`; scratch copy deleted |
| 4 | Step 9 cannot pass while `common`-granted rows remain | medium | privilege query counts `public`/database rows of project roles | patch: step 9 names those rows as the only allowed extras |
| 5 | Renamed roles stop matching `pg_hba.conf`/`.pgpass` | medium | role names are matched literally by pg_hba | patch: step 0 lists rules from `pg_hba_file_rules`, step 3 adds lines and reloads, reverse included |
| 6 | Step 0 lists only old roles as grantees | medium | other grantees would lose PUBLIC EXECUTE silently | patch: every grantee on project objects listed and decided before step 1 |
| 7 | Step 5 reverse cannot be checked against the prior routine state | low | step 0 recorded no `prosecdef`/`proconfig`/`proacl` | patch: step 0 records them |
| 8 | Intro says the service stops at step 2 | low | step 1 stops it | patch |
| 9 | Reference dropped guarantees (single-writer commit order, UUIDv7, gapless numbering, card/cash sign, historical keys) | medium | old contract text vs new; service enforces each (`domain/receipt.py:135`, `receipts.py:209-231`) | patch: restored |
| 10 | `provision.sql` memberships and NOLOGIN not tested | medium | pre-verified gap | patch: `tests/test_provision_script.py`; mutation of SET FALSE and NOLOGIN makes it fail |
| 11 | Docstrings cite process file `role-matrix.md` | low | AGENTS.md process-reference rule | patch: cite the roles table of `docs/deployment.md` |
| 12 | `deployment.md` says `0007` fails before common is set up | low | `has_database_privilege` of a login without membership is false: migrate fails at connect | patch |
| 13 | README says migrations grant every right | low | CONNECT comes from the admin | patch |
| 14 | README update step lacks the "no 0009 on srv22" rule | medium | operator following README alone would migrate | patch |
| 15 | README "см. справочник ниже" points nowhere below | low | link is earlier | patch: direct link |
| 16 | `.env.example` writer summary incomplete | low | sequence USAGE, item_key EXECUTE missing | patch |
| 17 | Resolver guide section 8 lacks srv22 transition note | low | curation still via `rri_dev_developer` until the switch | patch |
| 18 | Test module docstring still says "feed contract" | low | `tests/test_resolver_v1.py:1` | patch |
| 19 | `item_key` pinned path may break `common` routines | false | vendored reference: SQL-standard bodies, same result under any `search_path`; reference checks gave all vectors | reject |
| 20 | AGENTS.md rule change lacks recorded approval | false | owner decision 2026-11-29 in this plan's frozen Decisions | reject |
| 21 | Test DSN may be a non-superuser | low | CI and Docker use `postgres`; condition unreachable here | reject |
| 22 | Schema comment still reads "Resolver feed contract resolver_v1" | low | changing it needs a migration on a published object | reject |
| 23 | Live catalog unchanged; tests use SET ROLE, a hand copy of the matrix, editor only with reader, future routines rely on a comment | false | by design: entry 3 switches srv22; plan Design Notes choose SET ROLE; real-login migrate shown by the manual check; the copy is the normative table's literal | reject |
| 24 | Comparison skips types and objects in `public` | false | migrations create no types; objects in `public` are `common`'s | reject |

## Design Notes

Migrations in tests run under `SET ROLE` to the non-superuser owner rather than a login of it: no password for a role the tests may not have created, and the privilege checks are identical; the owner's CONNECT path is shown by `has_database_privilege`. Behavior tests use real logins because they also prove CONNECT through the group.

## Verification

**Commands:**
- `wsl -- bash -lc 'docker run -d --rm --name rri-pg -p 55432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:18.6'` -- throwaway server.
- WSL prefix + `uv sync --locked`, `ruff check`, `ruff format --check`, `mypy`, `pytest`, `RRI_TEST_DATABASE_URL=postgresql://postgres@localhost:55432/postgres pytest -m integration` -- all pass.
- `rg -n "receipt_feed_v1\.md|after-migrate|DEFAULT PRIVILEGES|rri_dev_owner|rri_dev_writer" docs README.md .env.example tests migrations` -- only the runbook and the one "srv22 keeps the old names" note.

**Manual checks:**
- Second fresh container: `docker cp` the repo files in and run `psql -f docs/deploy/provision.sql` (passwords at the prompts, not through piped stdin); install the stand-in (both routine fixtures, `uuid-ossp`, `CREATE ROLE common_reader NOLOGIN`, its CONNECT on the db, USAGE on `public`, EXECUTE on both routines); `GRANT common_reader TO "receipts-import_developer", "receipts-import_service", "receipts-import_workstation" WITH INHERIT TRUE, SET FALSE`; `migrate` as the owner login; then `scratch/check_provisioned_privileges.py`: exact match, memberships `INHERIT TRUE, SET FALSE`.
- Reference statements: one query per statement against the migrated Docker database.

## Code Review

### 2026-11-29

**Code review complete.** 3 `decision-needed` (resolved: 2 to patch, 1 deferred), 16 `patch`, 1 `defer`, 14 rejected. Target: `4ce7fbe..163e6ab` (no `_bmad-output`); lenses blind-hunter, edge-case-hunter, verification-gap, intent-alignment (Opus 5.5 subagents).

- [x] [Review][Patch] Membership set is never compared with the matrix (owner chose (a), 2026-11-29) — `memberships()` and `main()` check only `inherit/set`; a service without its writer membership, or with an extra group, still reports "matches the matrix". Options: (a) compare the memberships of roles that exist against an expected set, skipping absent logins (test DB, the workstation before entry 4); (b) keep the options-only check and say so in the runbook. Recommended: (a) — catches a wrong membership at step 9 for little code.
- [x] [Review][Patch] Tests never migrate as an owner login (owner chose (a), 2026-11-29) — the fixture owner is `NOLOGIN` and migrations run through `SET ROLE` from a superuser. Options: (a) the fixture creates the owner as `LOGIN` and migrates over a real owner connection; (b) also add a CI step that runs `provision.sql` through psql in a container; (c) keep the manual check from this plan's Verification as the only evidence. Recommended: (a) — proves the owner connects through `common_reader` in CI without psql in CI.
- [x] [Review][Defer] README duplicates the normative role table [README.md:104] — deferred: the owner will rework the documentation (2026-11-29). the two copies drift on the next role change. Options: (a) replace the README table with a short summary and the link; (b) keep both copies. Recommended: (a) — one source of truth.
- [x] [Review][Patch] Live check is not read-only: psycopg ignores `read_only` on autocommit (confirmed by execution) [tests/privileges.py:191]
- [x] [Review][Patch] Live check judges memberships this project does not own (every membership of `resolver_dev_reader` and of project logins, whatever the group) [tests/privileges.py:138]
- [ ] [Review][Patch] Runbook step 7 "expected now" omits the default-grant rows, the owner membership with `SET TRUE` and the DIFFERS verdict [docs/deploy/switch-to-group-roles.md:233] — not applied: documentation left for the owner's rework (owner, 2026-11-29).
- [x] [Review][Patch] Runbook `pg_hba` pre-check misses `+role` and `@file` entries [docs/deploy/switch-to-group-roles.md:29] — applied at the owner's request (2026-11-29). Confirmed on a throwaway postgres:18.6: `pg_hba_file_rules` expands `@file` but keeps `+group` and `/regex` as written, so the old list missed `+rri_dev_owner` and `/^rri_dev_` lines that stop matching after the rename. Step 0 now saves, per login, the rules that match it in check order; step 3 compares them after adding the new lines (differs after the rename alone, matches once the lines are added); step 9 repeats it after the membership changes.
- [x] [Review][Patch] No test of a login without membership being refused at connect [tests/test_privileges.py]
- [x] [Review][Patch] `default_acl_rows` has no positive control [tests/test_privileges.py] — applied after the owner allowed (2026-11-29) one `ALTER DEFAULT PRIVILEGES` in a rolled-back test transaction, as an exception to the Never list: `test_a_default_grant_by_the_owner_is_reported` covers the owner branch; the project-schema branch stays without a control.
- [ ] [Review][Patch] `memberships()` and the unsafe check never see a `SET TRUE` or `INHERIT FALSE` membership [tests/test_privileges.py] — partly applied: the verdict is a pure `report()` with unit tests for SET TRUE, INHERIT FALSE, lost and extra memberships; a SET TRUE grant against a real server is forbidden by this plan, so `memberships()` reading the wrong column stays uncovered.
- [ ] [Review][Patch] Docs say no role touches the ledger and logins hold no rights, wrong for the owner [docs/deployment.md:30] — not applied: documentation left for the owner's rework (owner, 2026-11-29).
- [ ] [Review][Patch] Reverse of step 2 leaves the server clone on a detached HEAD [docs/deploy/switch-to-group-roles.md:130] — not applied: documentation left for the owner's rework (owner, 2026-11-29).
- [ ] [Review][Patch] Step 8 reverse is prose with examples, not statements [docs/deploy/switch-to-group-roles.md:283] — not applied: documentation left for the owner's rework (owner, 2026-11-29).
- [ ] [Review][Patch] Runbook does not send the new reference to the Resolver [docs/deploy/switch-to-group-roles.md:300] — not applied: documentation left for the owner's rework (owner, 2026-11-29).
- [x] [Review][Patch] Provision text tests use narrow patterns (unquoted membership, non-CONNECT database grants) [tests/test_provision_script.py:33]
- [x] [Review][Patch] `test_no_login_holds_a_right_of_its_own` cannot fail: those logins do not exist in the test database [tests/test_privileges.py]
- [x] [Review][Patch] `_create_project_roles` re-grants an existing membership, contrary to its docstring [tests/conftest.py:143]

Rejected:
- false: owner's CONNECT through `common_reader` is in common's contract (vendored reference, lines 10, 118, 129).
- false: `_ACTUAL` skipping types; no migration creates a type, and table row types get no ACL from default privileges (executed check).
- false: claim "compare every ACL"; types as above, global default ACLs of project roles are caught by `default_acl_rows`.
- false: `canonical-products` login; step 0 lists every other grantee to the owner before step 1.
- false: "To taxonomy: nothing"; the rename is entry 4.
- false: AGENTS.md rule change unrecorded; recorded in this plan's owner decisions.
- false: `RESET ROLE` in `finally` hides the error; Python chains the original exception.
- false: editor test login without `common_reader`; a stricter login proves the procedures need no common membership.
- false: PUBLIC revoke covers only existing routines; the catalog test flags any future PUBLIC EXECUTE.
- false: `receipt_feed_v1.md` links in `_bmad-output`; this plan scopes the check outside `_bmad*`.
- false: AGENTS agreement and the srv22 hold only in prose; owner decisions recorded, and 0009 fails without the groups.
- low: per-right refusal tests; the catalog comparison already fails on any such grant.
- low: reference statements not mapped to committed queries; checked once as the verify clause asks.
- low: `EXPECTED` as a hand copy; parsing the doc table would add more than it saves.

Follow-up for the runbook (not edited, owner 2026-11-29): the server check now compares memberships, so on srv22 it reports `rri_dev_developer`'s memberships in the reader and editor groups (and in the owner until step 8) as "not in the table" and ends with DIFFERS until the workstation login is renamed; steps 7 and 9 must name these rows as expected. Checks after the patches: ruff, format, mypy, `pytest` (663 passed) and `pytest -m integration` (88 passed) in WSL against a fresh postgres:18.6; the check's connection refuses a write (`ReadOnlySqlTransaction`).
