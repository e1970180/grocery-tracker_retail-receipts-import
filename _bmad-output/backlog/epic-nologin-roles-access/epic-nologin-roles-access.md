---
type: epic
title: "Database access through no-login roles"
parent: none
covers: []
sources:
  - doc-inbox/agent-roles-template.md
  - doc-inbox/grocery-tracker_common_agent-reference_en.md
companions:
  - _bmad-output/backlog/epic-nologin-roles-access/role-matrix.md
after: []
assignee: ""
refined: true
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
R5 (roles-template "Checklist"): Migrations grant each privilege to a group explicitly, no default privileges remain, `PUBLIC` holds nothing on project tables, functions and procedures, and the curation procedures and functions reaching outside the schema run as the owner with a pinned `search_path`.
R6 (roles-template "Checklist"): A test compares the privileges of each group with `role-matrix.md` and fails on any extra or missing right; migrations in tests run as a non-superuser owner, and behavior is checked through temporary logins with the same memberships as the real ones.
R7 (owner 2026-11-28): A reference for agents describes the published feed interface (objects, group, results, guarantees, dated changes) and replaces `receipt_feed_v1.md`; each statement is checked against the migrated database.
R8 (owner 2026-11-28): The live database moves to the new roles with the service and the Resolver keeping their access throughout; shown by a processed receipt, a Resolver-side read and a catalog query after the switch.

## Constraints

- Role names start with `receipts-import_` and follow the template's prefix-plus-function pattern (owner, 2026-11-28). The hyphen makes every SQL use need double quotes.
- Role names are cluster-wide. Automated tests never change or drop a project or `common` role that already exists on their server.
- Every write to srv22 needs explicit owner approval.
- No group of `common` is renamed, created or changed by this project.

## Done when

1. In the live database the project's rights match `role-matrix.md` and no project login holds a direct object privilege.
2. After the switch the service processes a receipt and the Resolver reads the feed.
3. `docs/` describes access by group membership only; the replaced contracts are gone.
4. The standard check suite, including the privilege test, passes.

## Boundaries

- Out: new use of `units`, `dimensions`, `ref_country` or foreign keys to them.
- Out: a test login on srv22.
- Out: removing the leftover `test_resolver_*` login roles on srv22 (separate approval).
- Touch point: `grocery-tracker/common` — its groups and reference; owner of any grant it issued directly to this project's logins.
- Touch point: Resolver — reads the feed; must move to the new reference and group.

## References

- companion — _bmad-output/backlog/epic-nologin-roles-access/role-matrix.md
- source — doc-inbox/agent-roles-template.md
- source — doc-inbox/grocery-tracker_common_agent-reference_en.md

## Notes

- Decision: 2026-11-28: Roles follow the template and every name starts with `receipts-import_` (owner).
- Decision: 2026-11-28: Replace the vendored `common` contracts with its reference, and replace this project's feed contract with a reference of its own (owner).
- Decision: 2026-11-28: `common_reader` granted live to `rri_dev_writer`, `rri_dev_developer`, `rri_dev_owner` with `INHERIT TRUE, SET FALSE` (owner approved; checked in the catalog: all six relations readable, no write on `chains_v1`).
- Decision: 2026-11-28: Tracer bullet is entry 1, access to `common` through its group.
- Decision: 2026-11-28: No closing refactor sweep for a three-entry epic.
- Decision: 2026-11-28: Names in `role-matrix.md` confirmed, including renaming the three logins; the Resolver's login `resolver_dev_reader` keeps its name (owner).
- Decision: 2026-11-28: The workstation login leaves the owner role and gets the reader and editor groups (owner).
- Decision: 2026-11-28: No tester login; tests in Docker create their own temporary logins (owner).
- Decision: 2026-11-28: Integration tests run against PostgreSQL in Docker on the development workstation (owner).
- Open question: `uuid-ossp` (owned by `postgres`, in `public`) is called by the item key and is not in the interface of `common`, while the owner's `USAGE` on `public` will come only from `common_reader`. Entry 2 records who provisions it and how the privilege test treats it.
- Open question: Wording of the `AGENTS.md` rules on vendored contracts and semver, agreed with the owner in entry 1 (contracts of `common`) and entry 2 (own reference).
- Open question: The five files in `docs/contracts/external/` carry uncommitted changes made outside this work; the owner says what to do with them before entry 1 removes the files.
