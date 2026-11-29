---
title: 'The switch runbook and the docs match the server check'
type: chore
ticket: '5'
created: '2026-11-29'
status: built
baseline_revision: 'f8e425c0abc41a6112bb29fea44451cad9f784f4'
route: full
route_source: auto
risk: medium
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/epic-nologin-roles-access.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 2's review left the switch runbook out of step with the server check `python -m tests.privileges`: steps 7 and 9 do not say which of its lines are expected while `rri_dev_developer` keeps its name, so a correct switch ends in an unexplained DIFFERS; two reverses are not runnable as written; nothing hands the new reference to the Resolver. `docs/deployment.md` and README say no login holds a right and no role touches the ledger, wrong for the owner, and README repeats the normative role table.

**Approach:** Steps 7 and 9 state, as rules tied to step 0's saved output, which check lines are expected, with a rehearsed example; step 0 also prints the reverse `GRANT` statements of step 8 from the live catalog; the step 2 reverse keeps the clone on `main`; the Resolver gets the new reference; the owner's wording is corrected; README keeps a summary and the link.

## Boundaries & Constraints

**Always:** The expected-lines rules are confirmed by a rehearsal on a throwaway postgres:18.6 that models srv22 (old direct and default grants, `rri_dev_developer` with its plain owner membership, `common_reader`, CONNECT, CREATE, TEMPORARY, USAGE on `public`, no workstation login, PUBLIC left on the database). PUBLIC rows on the database and default grants set by roles outside this project are named as expected and listed to the owner; the runbook revokes neither. No process references (story numbers) in docs. Code is written here, in this session, by Claude Opus 5.5; review lenses run as Opus 5.5 subagents (owner, 2026-11-29). English in `docs/`, Russian in README.

**Decision (owner, 2026-11-29):** `taxonomy` no longer uses `rri_dev_developer`, so the runbook drops every statement that the login keeps `taxonomy`'s schema, CREATE, TEMPORARY or unit and dimension grants; step 8 revokes CREATE and TEMPORARY on the database from `rri_dev_developer` (grantor `postgres`, reverse included, step 0 records them), and the direct grants `common_developer` issued to it go to `common` as a request. The rehearsal models the login without the `taxonomy` schema.

**Never:** Change `src/`, `migrations/`, `tests/` or the role table in `docs/deployment.md`. Write to or query srv22. Edit ticket files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Step 7 | after migrate, before step 8 | no `missing:` row; every `extra:` row matches a grant step 0 saved, or a PUBLIC row on the database; `default grant:` rows (repeats expected) for the renamed owner; membership lines include `rri_dev_developer` in the owner, reader and editor "(not in the table)"; DIFFERS | any other line: stop, reverse |
| Step 9 | after step 8 | no `missing:` and no `default grant:` of a project role; `extra:` only PUBLIC on the database or a `common`-granted row from step 0; membership lines: the table's own with `inherit=True set=False`, plus `rri_dev_developer` in reader and editor "(not in the table)"; DIFFERS until that login is renamed | any other line: stop, reverse |
| Step 8 reverse | step 9 state | the statements step 0 printed restore step 0's grant, membership and default-grant query output | — |

</frozen-after-approval>

## Code Map

- `docs/deploy/switch-to-group-roles.md` -- step 0: one query printing `GRANT ... TO ... ;` per saved object grant (under `SET ROLE` its grantor), per membership with its options and `GRANTED BY`, and per `defaclacl` entry as `ALTER DEFAULT PRIVILEGES ... GRANT`; a query of PUBLIC rows on the database. Step 2 reverse: `git reset --keep <commit>`, `git rev-parse HEAD` equals it, `docker compose build`, run together with the reverse of step 6. Steps 7 and 9: the rules of the matrix plus the rehearsed output as an example. Step 8 reverse: run the statements step 0 printed, with the renamed roles' new names. Requests: the Resolver gets the path of `docs/contracts/grocery-tracker_retail-receipts-import_agent-reference_en.md`, replacing `receipt_feed_v1.md`; default grants by other roles in `resolver_v1` go to their owner.
- `docs/deployment.md:9-31` -- the owner holds the rights of ownership and writes the ledger through `migrate`; every other login holds no right of its own, no other role touches the ledger.
- `README.md:104-119` -- same correction in the paragraph; the table becomes a short summary and the link to `docs/deployment.md#roles`.
- `tests/privileges.py` `report()` prints every membership it finds, not only unexpected ones; `default_acl_rows` prints (role, schema) unordered, one per object type. Quote it, do not change it.
- Base the rehearsal on `scratch/manual_provision_check.sh`, `scratch/rehearse_runbook.sql`, `scratch/admin_dev_role.sql`.

## Tasks & Acceptance

**Execution:**
- [x] `scratch/rehearse_switch_states.sh` + `.sql` -- build the step 7 state, save step 0's outputs, run the check, apply step 8, run it, run the printed reverse, rerun step 0's queries; separately clone the repo sparsely into a temp dir, `git reset --keep HEAD~1`, then `git pull --ff-only` from the original.
- [x] `docs/deploy/switch-to-group-roles.md` -- steps 0, 2, 7, 8, 9 and the requests.
- [x] `docs/deployment.md`, `README.md` -- owner wording, summary and link.

**Acceptance Criteria:**
- Given the rehearsal, when the check runs at steps 7 and 9, then every line it prints is covered by that step's rule, and the runbook rules name no line the rehearsal did not need.
- Given the step 9 state, when the printed reverse runs, then step 0's grant, membership and default-grant queries return what they returned before step 8.
- Given a throwaway sparse clone, when the step 2 reverse and a later `git pull --ff-only` run, then HEAD is on `main` at the recorded commit, then at the remote head.
- Given the repo, when reading `docs/deployment.md` and README, then the owner is described as holding ownership rights and writing the ledger; README has no role table rows; `rg receipt_feed_v1.md docs README.md` finds only the runbook's hand-off line.

## Implementation Notes

- Implemented directly in this session (owner's decision in Boundaries), not by a subagent.
- Step 0's grant listing is rewritten: it filtered out `rri_dev_owner` by name everywhere, which hid the owner's direct CONNECT on the database and USAGE on `public` that step 8 revokes. It now drops only rows where the grantee owns the object, prints the tuple `tests.privileges` prints after `extra:` (labels, `is_grantable`, new names via a `VALUES` mapping) plus the grantor, so steps 7 and 9 compare lines directly.
- The reverse query maps old names to new ones, so the saved file runs as printed with no hand substitution.
- Rehearsal: `scratch/rehearse_switch_states.sh` runs the runbook's own SQL blocks (`scratch/runbook_blocks.py`), the old state from `scratch/rehearse_switch_old.sql` plus migrations 0001-0008 and the old `after-migrate.sql` from `163e6ab~1`; `scratch/classify_check.py` fails on an uncovered line and on a rule that no line needed. Stand-ins: `common_developer` (issues the service's USAGE on `public` and the developer's SELECT on `chains_v1`) and `resolver_admin` (a default grant in `resolver_v1`).
- Observed on postgres:18.6: the admin's grants on schema `public` record `pg_database_owner` as grantor, and the admin's plain `REVOKE USAGE ON SCHEMA public` removes them while leaving `common_developer`'s grant; `SET ROLE pg_database_owner` works for the reverse.

## Plan Change Log

- Step 8's prose about USAGE on `public` became an explicit admin `REVOKE`, and "skip a statement whose grant step 0 did not list" was dropped: a `REVOKE` of an absent grant is a no-op, and the admin's `REVOKE` leaves a `common`-granted row in place (shown by the rehearsal).
- The separate query of PUBLIC rows on the database is folded into step 0's grant listing (its `PUBLIC` rows on `database`), which is listed to the owner.

## Review Triage Log

Code review, quick lens (Opus 5.5 subagent), 9 findings:

| # | Finding | Verdict | Route | Evidence |
|---|---------|---------|-------|----------|
| 1 | Steps 7 and 9 say when DIFFERS ends, inconsistently | medium | patch | `report()` fails on any extra; PUBLIC and common rows stay after step 9 (rehearsal step 9 output). Step 7 now says "here", step 9 names all three conditions. |
| 2 | A grant to an outside grantee the owner decides to keep has no step 9 rule | maybe-false | defer | Needs such a grant on srv22; step 0 lists outside grantees to the owner before step 1, where the decision is made. |
| 3 | Step 0 listing omits column grants the check prints | medium | patch | `tests/privileges.py` has a `column` branch; added the same branch to step 0; rehearsal rerun passed. |
| 4 | "compare directly" ignores t/f vs True/False | low | patch | psql prints `t`/`f`; wording now says so. |
| 5 | Step 0 says step 8 removes every `rri_dev_owner` default grant | low | patch | Step 8 revokes four fixed rows; step 0 now names them and sends any other row to the owner. |
| 6 | Step 2 reverse builds before checking HEAD and branch | low | patch | Command now prints HEAD and branch, build follows the check. |
| 7 | "Every right belongs to a group" contradicts owner wording | low | patch | Reworded to "every right granted ... goes to" in `docs/deployment.md` and README. |
| 8 | Classifier looser than the documented step 7 rule | low | patch | Now compares the developer-in-owner options with step 0 and counts owner default-grant lines per schema; rerun passed; negative run exits 1. |
| 9 | Plan file edited despite "never edit ticket files" | false | reject | The plan is this build's own file, which the workflow updates; the story ticket file is untouched. |

Plan review (Opus 5.5 subagent), before approval: 12 findings, all taken into this draft — check prints every membership (confirmed in `tests/privileges.py:227-234`); fresh rehearsal hides srv22 rows, so rules tie to step 0 output; default-grant lines repeat and are unordered (`tests/privileges.py:181-189`); reverse built from per-object catalog rows, verified by step 0 queries; README paragraph claim; missing and circular criteria; `git reset --keep` confirmed with checks; fuller `rri_dev_developer` model; other roles' default grants as a request; no process references.

## Verification

**Commands:**
- `wsl -- bash -lc 'bash scratch/rehearse_switch_states.sh'` -- expected: step 7 and 9 outputs covered by the rules, step 0 queries equal before step 8 and after the reverse, clone on `main` after reset and pull.

**Manual checks:**
- Read steps 7 and 9 against the saved rehearsal output.
