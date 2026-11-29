---
epic: epic-nologin-roles-access
date: 2026-11-29
verdict: accepted-with-open-items
criteria: declared
headless: false
---

# Retrospective: Database access through no-login roles

## Epic summary

Epic file: [epic-nologin-roles-access.md](epic-nologin-roles-access.md) (`status: in-progress` in its frontmatter; closing is the product owner's step). Selected by the owner in chat on 2026-11-29. The owner gave no going-in concerns.

Tickets, in build order (`tickets.py status`):

| Ref | Ticket | Status / state | Plan range |
| --- | --- | --- | --- |
| 1 | Common is used through its group and its reference | done / done | `baeca91..4ce7fbe` (recorded baseline to next baseline) |
| 2 | Own objects are reached only through project groups, described in a reference | done / done | `4ce7fbe..f8e425c` |
| 5 | The switch runbook and the docs match the server check | done / done | `f8e425c..cf9ec4d` |
| 3 | The live database runs on the new roles | done / done | `cf9ec4d..7a8c221` (cut at the acceptance commit; ticket 4's work follows) |
| 4 | The workstation login carries the project name | done / done | `7a8c221..0f61d14` (inferred: the plan records no baseline) |

No ticket is unfinished and none is left at `built`.

### Evidence inventory

- Epic file, `tickets.toml` entries (no story files: no entry was pulled), `.memlog.md`.
- Plans: tickets 1, 2, 5, 3 are full plans with baseline, frozen intent, review triage and verification. Ticket 4's plan is a frontmatter-only stub (no baseline, intent or verification); its record is the epic's Notes (event and decision of 2026-11-29) and commits `ffd588e`, `5c26423`, `0f61d14`.
- Companions read: [role-matrix.md](role-matrix.md), [common-owner-request.md](common-owner-request.md), [resolver-owner-request.md](resolver-owner-request.md). `taxonomy-owner-request.md` not opened: no section was cited beyond the epic's Notes.
- Live-switch records (local, gitignored): `doc-inbox/switch-2026-11-29/steps-log.md` (read in full), `step0-output.md`, `step8-reverse.sql`, `common-grants-reverse.sql` (present, not re-read).
- `git_evidence.py` over each range: no merges in any range. Range `4ce7fbe..f8e425c` also carries unrelated commits (`f6bd991` BMad 7.0.0 update, `f8e425c` AGENTS.md refresh, `9b818b5` untracking `skills-lock.json` and `doc-inbox/`), excluded from the views below.
- Run folders: none. Session logs: not available to this run, so process lessons rest on plans, memlog and commits only.
- Previous retrospective: none. The backlog container holds this one epic; the retrospective of `epic-shared-chains-contract` lives in another initiative and is not this epic's predecessor.

## Findings

Scope: the aggregate views were computed inline over `baeca91..HEAD`, limited to project paths (`docs/`, `tests/`, `migrations/`, `README.md`, `.env.example`, `AGENTS.md`, `.gitattributes`, `.dockerignore`). `bmad-review` ran three lenses (adversarial, edge-case-hunter, verification-gap) as Opus 5.5 subagents, following the owner's per-ticket choice, on the same diff staged as one file, with the ticket seams weighted. The editorial lenses were not run. Every lens finding kept below was re-checked against the file or commit it cites. Findings the plans' triage logs had already rejected with evidence were not raised again.

Dispositions: **fix now** (an action item), **defer** (kept with context), **accept** (recorded so later retros stop flagging it). "Lesson" names what would prevent the next one.

### Aggregate views

- **Architecture delta: clean.** No file in `src/` changed across the epic. The code change is one migration ([0009_group_grants.sql](../../../migrations/0009_group_grants.sql)), the test-side catalog check and fixtures, and docs.
- **Size growth: clean.** The largest files the epic produced or grew are [switch-to-group-roles.md](../../../docs/deploy/switch-to-group-roles.md) (439 lines, a one-off runbook), `tests/test_privileges.py` (255), `tests/conftest.py` (226) and `tests/privileges.py` (223). None of them is a god-class candidate.
- **Duplication: accepted.** Role names and rights are written out in four places: `provision.sql`, `0009`, `tests/privileges.py` `EXPECTED`, and the role table in `docs/deployment.md`. Step 0 of the runbook repeats the `aclexplode` listing of `tests/privileges.py` on purpose, so that its lines compare one to one (plan 5, Implementation Notes). The privilege test catches any drift between the migration and the matrix. Ticket 2's triage rejected parsing the doc table. Disposition: accept.
- **S1. Spec reconciliation: the project changed a grant that `common` issued.** R3, the Constraints, the Touch point for `common` and ticket 3's description all say that grants issued by `common` go to `common` as a request. After ticket 3 was accepted, the owner instead had this session revoke `common_developer`'s direct SELECT and REFERENCES on `units`, `dimensions`, `unit_text` and `dimension_text` from `rri_dev_developer`, acting as `common_developer` ([epic Notes](epic-nologin-roles-access.md), decision of 2026-11-29; `doc-inbox/switch-2026-11-29/steps-log.md:59-63`; [common-owner-request.md](common-owner-request.md) line 3). Disposition: **accept**, as the owner decided it. Lesson: when the owner settles a cross-project request inline, record it as a dated amendment of the Constraint, so the epic text and the as-built agree.
- **S2. Spec reconciliation: the Resolver-side read rests on a privilege check.** R8 and Done-when 2 ask for "a Resolver-side read". The switch log shows `has_table_privilege('resolver_dev_reader', 'resolver_v1.feed', 'SELECT') = t` (steps 7 and 8) and two `stored` events at seq 58 and 59, read by the admin. No session of `resolver_dev_reader` reading after the switch is recorded. At 22:13 UTC `pg_stat_activity` had no `resolver_dev_reader` session. [resolver-owner-request.md](resolver-owner-request.md) tells the Resolver's owner that "it still connects and still reads", which claims more than the record shows. Disposition: **defer to the owner** (open question 1). Lesson: an acceptance criterion about another project's behavior names the evidence that counts, for example a consumer session or the consumer's own log, not a privilege check.
- **S3. Ticket 4 left no plan record.** Ticket 4 is `risk: high` with `hitl: true`. Its plan is a frontmatter-only stub ([plan](tickets/story-the-workstation-login-carries-the-project-name-plan.md)), with no intent, no review and no verification section. The live evidence and the reverse statements are only in the epic Notes event of 2026-11-29. The runbook covers only the owner and writer renames, so there is no committed reverse for the workstation rename. AGENTS.md asks for `review: thorough` and live-run evidence on high-risk work. The live evidence exists; no review is recorded. Disposition: **fix now** (A1). Lesson: a live operation split out as its own ticket still gets a plan with live-run evidence and a review record, even with no code.

### Seams between tickets (lens findings, re-checked)

- **R1. The server check could not see the old workstation login's database rights during the switch.** The check in `tests/privileges.py:131-139` limits the database and `public` rows to names matching `receipts-import_%`, `PUBLIC` and the Resolver login. Before the rename, `rri_dev_developer` matched none of them, so steps 7 and 9 could not see its direct CONNECT on the database or USAGE on `public`. Ticket 3 left those grants on purpose (its description keeps the login's database rights), and ticket 4 found and revoked them (epic Notes event; commit `5c26423`). The live catalog at 22:13 UTC shows no direct right of a project login on the database (`datacl` lists only the four groups among project roles). Disposition: **accept**: the gap is closed now that every project login carries the prefix. Lesson: a check that scopes by name pattern says so in its output, so a runbook step does not read "only the listed lines remain" as complete.
- **R2. Three branches of the server check have no positive control.** All three are confirmed by reading the tests:
  - `memberships()` reading `set_option` from the wrong column goes unseen, because every test membership is `SET FALSE` (`tests/test_privileges.py:98-101`; open item at plan 2 line 166).
  - The project-schema branch of `default_acl_rows` (`tests/privileges.py:186`) is never exercised (open item at plan 2 line 165).
  - The `common_reader` member filter (`tests/privileges.py:166`) and the `PUBLIC` branch on the database and `public` (`tests/privileges.py:137`) are always empty in tests, because `conftest` revokes `PUBLIC` first.

  The live switch is done, so these guard the next role change, not this one. Disposition: **defer** (A3). Lesson: a check whose output a runbook relies on gets one positive control per branch.
- **R3. The runbook still reads as an instruction.** [switch-to-group-roles.md](../../../docs/deploy/switch-to-group-roles.md) opens with "Moves srv22's ..." and has no note that it was executed on 2026-11-29. Its steps name roles that no longer exist. `docs/deployment.md:35` links it as the record of the switch. Disposition: **fix now** (A2), together with S3.

### Documentation drift (lens findings, re-checked)

- **D1. The README provisioning steps skip the `common_reader` grant.** `README.md:170-215` goes from `provision.sql` straight to `migrate` and says nothing more needs to run. The owner's CONNECT comes only from `common_reader` (`docs/deployment.md:28`, `:96`), so a fresh environment built from the README fails at migrate. `docs/deployment.md` is the normative guide and is linked at `README.md:168`. Disposition: **fix now** (A2).
- **D2. A stale `0007` sentence in the update step.** `docs/deployment.md:173` says to grant `common_reader` "before migration `0007` runs the first time". The only environment is past `0009`. Disposition: **fix now** (A2).
- **D3. The README test-database rule is older than the cluster-wide role rule.** `README.md:116` says only that the test database name must not contain `grocery-tracker`. AGENTS.md and `tests/conftest.py` `_refuse_live_server` require a separate server without `grocery-tracker-dev`, because roles are cluster-wide. The line dates from before the epic (`baeca91`), but the epic changed the rule. Disposition: **fix now** (A2).
- **D4. The reference does not say who may run its item-key reproduction query.** In the reference ([Item key](../../../docs/contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md#item-key), line 80), the query "where the two routines and `uuid-ossp` are installed" needs USAGE on `public`. `receipts-import_feed_reader` does not have that, and `resolver_dev_reader` had none before or after the switch (`steps-log.md:47`). Disposition: **fix now** (A2). Lesson: a reference statement about who can run a query is checked as that login.
- **Pre-existing, outside this epic.** `docs/resolver-integration.md:108` says equal `item_key` means "the same product", which contradicts the reference (line 67). `docs/resolver-integration.md:88` defines `total` as including coupons and discounts. Both lines come from commits before this epic (`bdb8f4a`, `e39d6ce`). Disposition: **defer** (A4).

### Rejected or accepted lens findings

- Role attributes and predefined-role memberships (`pg_write_all_data`, `CREATEROLE`) not checked; `ADMIN OPTION` on memberships: only the superuser grants roles on this one-server deployment. Accept (AGENTS.md: reject conditions this deployment cannot reach).
- A killed test run leaves an `rri_test_login_*` role behind: tests run on a `--rm` Docker server. Accept.
- A future `SECURITY DEFINER` routine without a pinned `search_path` would pass the checks: the `0009` header comment covers it, and no such routine exists. Defer, folded into A3.
- The check is run with the superuser DSN, although its catalogs are world-readable: plausible, not executed here. Defer, folded into A3.
- The check reports "matches the matrix" when `common_reader` is missing: plausible from `existing_roles()`, not confirmed by execution. Defer, folded into A3.

## Behavior verification

Live writes were not repeated: each one needs the owner's approval, and the switch was already exercised. Read-only checks on `grocery-tracker-dev` on 2026-11-29 at 22:13 UTC, through the `postgres-pg18-grocery` MCP server (SELECT only; the first query confirmed the database name):

- The memberships of every `receipts-import_*` login and of `resolver_dev_reader` equal the role table, all `inherit=true set=false`. No `rri_dev_*` role exists. No `pg_default_acl` row of a project role remains.
- Database ACL: among project roles, only the four groups hold CONNECT.
- No direct grant to `receipts-import_service`, `receipts-import_workstation` or `resolver_dev_reader` on any relation. In `retail_receipts_import`, routine EXECUTE is held only by `receipts-import_editor` (the four procedures) and `receipts-import_writer` (`item_key`), with no `PUBLIC` row. All five routines are `SECURITY DEFINER` with `search_path=pg_catalog, pg_temp`.
- `pg_stat_activity`: no `resolver_dev_reader` session, and Metabase connects as `taxonomy_developer` (open question 1).
- Narrowed: `python -m tests.privileges` was not re-run. The full matrix comparison after the rename rests on the epic Notes event ("the server check prints `matches the matrix`").

Recorded runs carried forward: two receipts stored after the switch (`01a22930-…` seq 58 and `01a22937-…` seq 59, `steps-log.md`). The local suite after ticket 2's review had 663 unit and 88 integration tests passing (plan 2, Code Review). CI is green on `ffd588e`, the last pushed commit of the epic. The later commits `5c26423` and `0f61d14` touch only docs and tickets.

## Previous-retro follow-through

No previous retrospective file: this epic is the only epic in the backlog container, so there was nothing to follow through on.

## Action items

All are proposed; nothing here has been applied.

- **A1** (product owner via `bmad-agent-po`, then dev): fill ticket 4's plan with its intent, the statements run, the reverse, the live evidence and a review note, all taken from the epic Notes event of 2026-11-29. Addresses S3.
- **A2** (dev, one docs-only change):
  - Mark [switch-to-group-roles.md](../../../docs/deploy/switch-to-group-roles.md) as executed on 2026-11-29, kept as a record, and add a short section on the workstation rename with its reverse (R3, S3).
  - Add the `common_reader` grant step or an explicit link to `docs/deployment.md#2` in the README provisioning steps (D1).
  - Drop the `0007` sentence in `docs/deployment.md:173` (D2).
  - Align `README.md:116` with the separate-server rule (D3).
  - State in the reference which login can run the item-key query (D4).

  Changing the reference needs a dated entry in its change list.
- **A3** (dev, test-only, deferred until the next role change): add positive controls for the three uncovered branches of the server check (R2). Weigh the plausible items folded in above: an unpinned `SECURITY DEFINER` routine, a missing `common_reader`, the DSN the check needs.
- **A4** (dev, deferred): correct the pre-existing `item_key` and `total` wording in `docs/resolver-integration.md`.
- **A5** (product owner via `bmad-agent-po`): this epic's four entries in [deferred-work.md](../../initiative-multi-country-import/deferred-work.md) (lines 17-28) sit in the multi-country initiative's file and have no `resolution:` line, although each one is settled:
  - Line 17, migrating as a non-superuser owner: done, the owner login migrates in tests (`tests/conftest.py:145-185`).
  - Line 20, `receipt_feed_v1.md`: the file was deleted in ticket 2.
  - Line 23, the README role table: removed in ticket 5.
  - Line 26, an outside grantee kept at step 0: moot, because step 0 on srv22 found none (plan 3, Live-run evidence).

  Record the resolutions.
- **A6** (product owner): settle open question 1. The epic stays `in-progress` until the product owner closes it.
- **Lessons** (product owner, for the next epic's tickets):
  - Record an inline owner decision that overrides a Constraint as a dated amendment of that Constraint (S1).
  - Name the evidence that counts for a criterion about another project's behavior (S2).
  - Give a live-only ticket a full plan (S3).
  - Give each branch of a check that a runbook relies on its own positive control (R2).

## Decision records

Both approved by the owner on 2026-11-29 and written:

- P1: [migrations/adr-owner-run-routines-with-pinned-search-path.md](../../../migrations/adr-owner-run-routines-with-pinned-search-path.md)
- P2: written first as "the owner connects only through `common_reader`". The owner then reversed that decision on 2026-11-29: the roles template keeps the owner apart from logins, and the neighbouring owners hold their own CONNECT. The record is now [docs/decisions/adr-owner-holds-its-own-connect.md](../../../docs/decisions/adr-owner-holds-its-own-connect.md).
  - Code changed in this session (Claude Opus 5.5, by the owner's choice): `docs/deploy/provision.sql`, `tests/privileges.py`, `tests/conftest.py`, `tests/test_privileges.py`, `tests/test_provision_script.py`, `tests/test_conftest_guard.py`, `docs/deployment.md` and `README.md`.
  - The check suite passed in WSL against postgres:18.6: ruff, format and mypy clean, 663 unit and 89 integration tests.
  - Live change, owner-approved: `GRANT CONNECT ON DATABASE "grocery-tracker-dev" TO "receipts-import_developer"`, run as `postgres` on 2026-11-29. Reverse: `REVOKE CONNECT ON DATABASE "grocery-tracker-dev" FROM "receipts-import_developer"`.
  - After the grant, the database and schema ACLs of the project roles equal the expected set: CONNECT for the owner and the four groups, USAGE as in the roles table.
  - `python -m tests.privileges` against srv22 needs the admin password, so the owner runs it with `scratch/check_privileges.sh`.

None of these is committed yet. Recording the reversal in the epic's Notes is the product owner's step.

- **P1. The curation procedures and `item_key` run as the owner with a pinned `search_path`.** Plan 2, commit `163e6ab`, [0009_group_grants.sql](../../../migrations/0009_group_grants.sql). The decision is hard to reverse: every later `CREATE OR REPLACE` must restate it. It is a real trade-off: SECURITY DEFINER widens what a caller can do, in exchange for not granting table writes and `common` access to the groups. The reason is in the plan and the migration comment. Proposed file: `migrations/adr-owner-run-routines-with-pinned-search-path.md`.
- **P2. The owner login connects to the database only through `common_reader`.** Role matrix and plan 2 (`provision.sql` grants CONNECT only to the groups), commit `163e6ab`. It is surprising without context: if `common` withdraws CONNECT from its group, migrations stop ([common-owner-request.md](common-owner-request.md) line 5). The plans record no reason for choosing this over a project group for the owner, so the record would say so. Proposed file: `docs/decisions/adr-owner-connects-through-common-reader.md`.

## Acceptance verdict

Criteria: declared (the epic's Requirements and Done-when).

| Done-when | Evidence | Met |
| --- | --- | --- |
| 1. Live rights match the role table, no login holds a direct privilege, no project default privilege | Live catalog at 22:13 UTC (see Behavior verification); epic Notes event: server check `matches the matrix` after the rename | yes |
| 2. After the switch the service processes a receipt and the Resolver reads the feed | Two receipts stored, feed seq 58 and 59; the Resolver's read shown only by `has_table_privilege` (S2) | service yes; Resolver not shown |
| 3. Docs describe group access with the new names; no link to a replaced contract | Search finds old names only in the runbook record and two dated history notes; no link to a removed contract | yes, with drift D1-D4 |
| 4. Standard check suite, privilege test included, passes | Plan 2: 663 unit and 88 integration tests; CI green on `ffd588e`; later commits docs-only | yes |

Machine verdict: **accepted-with-open-items**. Every ticket is done, and criteria 1, 3 and 4 are demonstrated. Criterion 2 is met for the service. For the Resolver it rests on a privilege check, kept open as S2 and open question 1 rather than counted as a failure: `resolver_dev_reader`'s rights are confirmed live. The open items are S2, S3, R2, R3, D1-D4 and the Metabase connection. Human decision (owner, 2026-11-29): the Resolver's read is not yet checked, so the verdict stays accepted-with-open-items with that read as an open item.

## Open questions

1. Does the Resolver actually read the feed after the switch? Owner, 2026-11-29: not yet checked. Open until the Resolver's own log shows events 58 and 59 read after 21:30 UTC.
2. Metabase connects to `grocery-tracker-dev` as `taxonomy_developer`, another project's login (`pg_stat_activity`, 22:13 UTC). Owner, 2026-11-29: the owner moves it to `receipts-import_workstation` personally. Open item, owner.
3. Decision records P1 and P2: settled, both written (owner, 2026-11-29).
