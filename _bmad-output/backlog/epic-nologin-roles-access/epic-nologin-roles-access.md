---
type: epic
title: "Database access through no-login roles"
parent: none
covers: []
sources:
  - _bmad-output/backlog/epic-nologin-roles-access/agent-roles-template.md
  - docs/contracts/external/grocery-tracker_common_agent-reference_en.md
companions:
  - _bmad-output/backlog/epic-nologin-roles-access/role-matrix.md
  - _bmad-output/backlog/epic-nologin-roles-access/taxonomy-owner-request.md
after: []
assignee: ""
refined: true
status: in-progress
risk: high
---

# Database access through no-login roles

## Description

Neighbouring projects are replacing data contracts with access through no-login roles. This project adopts the owner, group and login model for its own objects, reaches `common` only through its groups, and describes its own published interface in a reference for agents.

## Outcome

Every database right this project uses or gives comes from a group membership, and each neighbour can be connected with one `GRANT` and one reference document.

## Requirements

R1 (agent-reference "How access works"): Every project role that uses `common` objects gets that access through an inherited membership in a `common` group, with no direct grant of its own; shown by the live catalog and by the service reading the chain reference.
R2 (agent-reference "Tables and views"): The `common` reference for agents is vendored in `docs/contracts/` and replaces the five vendored `common` contracts and this project's `chains_v1` consumer contract; shown by no remaining link to the removed files.
R3 (agent-reference "How access works"): No provisioning or deployment step creates or changes an object owned by `common`; tests build their own stand-in for `common` in a throwaway database.
R4 (roles-template "The model"): The owner, groups and logins of `role-matrix.md` exist; groups are `NOLOGIN` and own nothing, logins hold no object privilege of their own, memberships are `INHERIT TRUE, SET FALSE`, and the owner runs only migrations and administration.
R5 (roles-template "Checklist"): Migrations grant each privilege to a group explicitly, no default privileges remain, `PUBLIC` holds nothing on project tables and routines (functions and procedures), and the curation procedures and `item_key` run as the owner with `search_path` pinned to `pg_catalog, pg_temp`; the line trigger keeps the caller's rights.
R6 (roles-template "Checklist"): A test compares the privileges of each group with `role-matrix.md` and fails on any extra or missing right; migrations in tests run as a non-superuser owner, and behavior is checked through temporary logins with the same memberships as the real ones.
R7 (owner 2026-11-28): A reference for agents describes the published feed interface (objects, group, results, guarantees, dated changes) and replaces `receipt_feed_v1.md`; it carries over the item key construction, its test vectors and its stability rule, states that the key depends on two `common` routines whose versions have no guaranteed lifetime, and each statement about the database is checked against the migrated database.
R8 (owner 2026-11-28): The live database moves to the new roles; the service may be stopped briefly, the Resolver keeps its access throughout; shown by a processed receipt, a Resolver-side read and a catalog query after the switch.

## Constraints

- Role names start with `receipts-import_` and follow the template's prefix-plus-function pattern (owner, 2026-11-28). The hyphen makes every SQL use need double quotes.
- Role names are cluster-wide. Automated tests refuse to run on a server that has the database `grocery-tracker-dev`, create a role only when it is missing, and never change or drop a role they did not create.
- Every write to srv22 needs explicit owner approval.
- No group of `common` is renamed, created or changed by this project.

## Done when

1. In the live database the project's rights match `role-matrix.md`, no project login holds a direct object privilege, and no default privilege of this project remains.
2. After the switch the service processes a receipt and the Resolver reads the feed.
3. `docs/`, `README.md` and `.env.example` describe access by group membership with the new names; no link to a replaced contract remains in them or in tests.
4. The standard check suite, including the privilege test, passes.

## Boundaries

- Out: new use of `units`, `dimensions`, `ref_country` or foreign keys to them.
- Out: a test login on srv22.
- Out: changing the `taxonomy` schema, its owner or its grants; its owner does that.
- Out: feed access for `canonical-products`.
- Out: removing the leftover `test_resolver_*` login roles on srv22 (separate approval).
- Touch point: `grocery-tracker/common` — its groups and reference; owner of any grant it issued directly to this project's logins.
- Touch point: `taxonomy` — previously owned its schema under the login `rri_dev_developer`; schema and objects moved to `taxonomy_developer` and `rri_dev_developer` is no longer used by `taxonomy` (`taxonomy-owner-request.md`). Remaining database `CREATE`/`TEMPORARY` rights and direct `common_developer` grants on `rri_dev_developer` are cleaned up in entries 3–4.
- Touch point: Resolver — reads the feed; must move to the new reference and group.

## References

- companion — _bmad-output/backlog/epic-nologin-roles-access/role-matrix.md
- companion — _bmad-output/backlog/epic-nologin-roles-access/taxonomy-owner-request.md
- source — _bmad-output/backlog/epic-nologin-roles-access/agent-roles-template.md
- source — docs/contracts/external/grocery-tracker_common_agent-reference_en.md

## Notes

- Decision: 2026-11-28: Roles follow the template and every name starts with `receipts-import_` (owner).
- Decision: 2026-11-28: Replace the vendored `common` contracts with its reference, and replace this project's feed contract with a reference of its own (owner).
- Decision: 2026-11-28: `common_reader` granted live to `rri_dev_writer`, `rri_dev_developer`, `rri_dev_owner` with `INHERIT TRUE, SET FALSE` (owner approved; checked in the catalog: all six relations readable, no write on `chains_v1`).
- Decision: 2026-11-28: Tracer bullet is entry 1, access to `common` through its group.
- Decision: 2026-11-28: No closing refactor sweep; entry 4, split out of entry 3, is a live operation with no code to sweep.
- Decision: 2026-11-28: Names in `role-matrix.md` confirmed, including renaming the three logins; the Resolver's login `resolver_dev_reader` keeps its name (owner).
- Decision: 2026-11-28: The workstation login leaves the owner role and gets the reader and editor groups (owner).
- Decision: 2026-11-28: No tester login; tests in Docker create their own temporary logins (owner).
- Decision: 2026-11-28: Integration tests run against PostgreSQL in Docker on the development workstation (owner).
- Decision: 2026-11-28: `uuid-ossp` stays an admin-provisioned extension in `public`: provisioning and test setup create it before migrations, the owner reaches it through `common_reader` schema usage and `PUBLIC` execute, and the privilege test does not count extension objects (technical choice; matches the live state).
- Decision: 2026-11-28: `AGENTS.md` rule on vendored documents reworded in entry 1 to cover agent references (owner).
- Decision: 2026-11-29: `AGENTS.md` rule on the own reference worded as agreed in entry 2: a reference for agents with dated changes, a breaking change ships under a new name (owner).
- Decision: 2026-11-29: Entry 2 accepted as done; its documentation review findings left open go to entry 5, built before entry 3 so the live switch follows a complete runbook (owner).
- Decision: 2026-11-28: The pending changes to the five files in `docs/contracts/external/` were committed on their own before entry 1 removes the files (owner).
- Decision: 2026-11-28: `taxonomy` moves to another owner first, then `rri_dev_developer` is renamed (owner). Found in review: that login owns the `taxonomy` schema. The wait is isolated in entry 4 so the service switch does not depend on another project.
- Decision: 2026-11-28: The service may be stopped briefly during the switch (owner).
- Decision: 2026-11-28: `canonical-products` needs no access to the feed; the new reference does not list it as a consumer of this interface (owner).
- Decision: 2026-11-29: `taxonomy` has moved off `rri_dev_developer` (live database `grocery-tracker-dev` shows `taxonomy` schema, 5 tables, and 6 functions owned by `taxonomy_developer`; owner confirmed `rri_dev_developer` is no longer used by `taxonomy`), so entry 4 is no longer blocked by `taxonomy` and waits only on entry 3 (owner).
- Decision: 2026-11-29: Entry 5 accepted as done after a rehearsal on postgres:18.6 passed (owner).
- Decision: 2026-11-29: Entry 3 is carried out in a separate session on Claude Opus 5.5, with owner approval for each write to `grocery-tracker-dev` (owner).
- Decision: 2026-11-29: Entry 3 accepted as done: srv22 switched by the runbook, steps 7 and 9 passed, two receipts stored after the switch (owner). The requests to `common` and the Resolver are sent by the owner.
- Decision: 2026-11-29: The `common` request is settled here, not sent (owner): as `common_developer`, the direct SELECT and REFERENCES on `units`, `dimensions`, `unit_text` and `dimension_text` were revoked from `rri_dev_developer`; it still reads them through `common_reader`, owns nothing, and had no foreign key to them.
- Decision: 2026-11-29: Entry 4 is carried out in this session on Claude Opus 5.5; the owner approved the rename and the revoke of the login's direct `CONNECT` on the database and `USAGE` on schema `public` (both also reached through its groups), and changes the Metabase connection user on srv22 personally (owner).
- Event: 2026-11-29: Entry 4 run on `grocery-tracker-dev` as `postgres`. Pre-checks: SCRAM password, the new name free, no owned object, memberships only in `common_reader`, `receipts-import_reader`, `receipts-import_editor`, every hba rule names `all`; clients by the old name were the workstation `.env` and Metabase on srv22. Then `ALTER ROLE rri_dev_developer RENAME TO "receipts-import_workstation"`, `REVOKE CONNECT ON DATABASE "grocery-tracker-dev"` and `REVOKE USAGE ON SCHEMA public` from it; reverse: rename back and `GRANT` both. Afterwards the workstation `.env` connects as the new login, reads receipts, the feed and `chains_v1`, may run both editor procedures, is refused the ledger, direct writes, `CREATE` and temp tables, and the server check prints `matches the matrix`. Awaiting owner acceptance.
- Decision: 2026-11-29: Entry 4 accepted as done (owner). The Metabase connection user on srv22 is changed by the owner.
- Decision: 2026-11-29: The schema owner `receipts-import_developer` holds its own `CONNECT` on the database, granted by the admin like the groups' `CONNECT` (owner). This reverses the rule in the plan of entry 2 that logins hold no direct privilege, `CONNECT` included, and the owner connects through `common_reader`. Reason: access to the project's own schemas must not depend on another project's group; the roles template keeps the owner apart from logins; neighbouring owners on srv22 already hold their own `CONNECT`. The owner keeps `common_reader` for schema `public` and common's routines.
- Event: 2026-11-29: Found by the epic's retrospective (`epic-nologin-roles-access-retrospective.md`). Applied live on `grocery-tracker-dev` as `postgres` with owner approval: `GRANT CONNECT ON DATABASE "grocery-tracker-dev" TO "receipts-import_developer"`; reverse `REVOKE CONNECT ON DATABASE "grocery-tracker-dev" FROM "receipts-import_developer"`. Afterwards the project roles' database and schema ACLs equal the expected set. Code and docs changed in commit `ac6dfff`; decision record `docs/decisions/adr-owner-holds-its-own-connect.md`.
