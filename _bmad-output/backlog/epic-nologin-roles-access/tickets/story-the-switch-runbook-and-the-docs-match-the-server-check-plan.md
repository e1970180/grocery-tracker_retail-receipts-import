---
title: 'The switch runbook and the docs match the server check'
type: chore
ticket: '5'
created: '2026-11-29'
status: ready-for-dev
baseline_revision: ''
route: full
route_source: auto
risk: medium
review: ''
review_source: ''
lenses_ran: []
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
- [ ] `scratch/rehearse_switch_states.sh` + `.sql` -- build the step 7 state, save step 0's outputs, run the check, apply step 8, run it, run the printed reverse, rerun step 0's queries; separately clone the repo sparsely into a temp dir, `git reset --keep HEAD~1`, then `git pull --ff-only` from the original.
- [ ] `docs/deploy/switch-to-group-roles.md` -- steps 0, 2, 7, 8, 9 and the requests.
- [ ] `docs/deployment.md`, `README.md` -- owner wording, summary and link.

**Acceptance Criteria:**
- Given the rehearsal, when the check runs at steps 7 and 9, then every line it prints is covered by that step's rule, and the runbook rules name no line the rehearsal did not need.
- Given the step 9 state, when the printed reverse runs, then step 0's grant, membership and default-grant queries return what they returned before step 8.
- Given a throwaway sparse clone, when the step 2 reverse and a later `git pull --ff-only` run, then HEAD is on `main` at the recorded commit, then at the remote head.
- Given the repo, when reading `docs/deployment.md` and README, then the owner is described as holding ownership rights and writing the ledger; README has no role table rows; `rg receipt_feed_v1.md docs README.md` finds only the runbook's hand-off line.

## Implementation Notes

## Plan Change Log

## Review Triage Log

Plan review (Opus 5.5 subagent), before approval: 12 findings, all taken into this draft — check prints every membership (confirmed in `tests/privileges.py:227-234`); fresh rehearsal hides srv22 rows, so rules tie to step 0 output; default-grant lines repeat and are unordered (`tests/privileges.py:181-189`); reverse built from per-object catalog rows, verified by step 0 queries; README paragraph claim; missing and circular criteria; `git reset --keep` confirmed with checks; fuller `rri_dev_developer` model; other roles' default grants as a request; no process references.

## Verification

**Commands:**
- `wsl -- bash -lc 'bash scratch/rehearse_switch_states.sh'` -- expected: step 7 and 9 outputs covered by the rules, step 0 queries equal before step 8 and after the reverse, clone on `main` after reset and pull.

**Manual checks:**
- Read steps 7 and 9 against the saved rehearsal output.
