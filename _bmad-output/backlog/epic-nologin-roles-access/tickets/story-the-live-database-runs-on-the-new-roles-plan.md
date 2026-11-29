---
title: 'The live database runs on the new roles'
type: chore
ticket: '3'
created: '2026-11-29'
status: review
baseline_revision: 'cf9ec4d8eaaf4f3447226101be5ab8703945428a'
route: oneshot
route_source: auto
risk: high
review: thorough
review_source: plan
lenses_ran: [adversarial, edge-case-hunter, structure, prose]
review_loop_iteration: 1
context:
  - '{project-root}/docs/deploy/switch-to-group-roles.md'
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/role-matrix.md'
  - '{project-root}/docs/deployment.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** srv22's live `grocery-tracker-dev` still runs on `rri_dev_owner`, `rri_dev_writer` and their direct and default grants, so `main` (with migration `0009`) cannot be deployed, and the project's rights do not match `role-matrix.md`.

**Approach:** Run `docs/deploy/switch-to-group-roles.md` steps 0–9 in order, each write or srv22 action only after the owner's explicit approval of that step. Step 0's output and the step 8 reverse file are saved locally before step 1. Afterwards the Resolver gets the new reference and `common` gets the list of grants it issued directly to this project.

**Executor:** this session, Claude Opus 5.5 (owner, 2026-11-29).

**Decision (owner, 2026-11-29, recorded with entry 5):** `taxonomy` no longer uses `rri_dev_developer`; step 8 revokes its CREATE and TEMPORARY on the database as the runbook says. Its direct grants from `common_developer` go to `common` as a request; this switch does not revoke them.

</frozen-after-approval>

## Implementation Notes

Oneshot: a live operation with no code change; the runbook is already rehearsed (entry 5). Work products are local, gitignored records in `doc-inbox/switch-2026-11-29/` (step 0 output, `step8-reverse.sql`, each step's output) and the two outgoing requests drafted beside the epic.

Known facts before step 0:
- srv22 hosts both the database and the compose service (`scratch/deploy_srv22.py`: `ssh srv22`, `~/grocery-tracker/retail-receipts-import`).
- Step 6 edits the server's `.env` in place; `deploy_srv22.py env` would overwrite it with the workstation login.
- Step 5 runs through `deploy_srv22.py migrate`, which reads `RRI_MIGRATE_DB_USER` from the local `.env`; that becomes `receipts-import_developer` after step 3.

Method:
- Admin SQL runs through the `postgres-pg18-grocery` MCP server (owner, 2026-11-29). Its first query confirms the database is `grocery-tracker-dev` and the role is a superuser; if not, stop. psql meta-commands are replaced by literal values: the hba query runs once per login with the name inlined.
- The step 8 reverse file is written locally from the rows the reverse query returns, one statement per line; before step 1 its line count is checked against the step 0 grant, membership and default-grant rows.
- `pg_hba.conf` lines, if any are needed, are edited by the owner from lines prepared here (owner, 2026-11-29).
- The database host is `192.168.100.218` (local `.env`); srv22 runs the service and the MCP servers.
- Extra pre-checks with step 0: `max(version)` in `schema_migrations` is below 9; every client logging in as `rri_dev_owner` or `rri_dev_writer` is listed (local `.env`, srv22 MCP wrappers, `.pgpass` on the workstation and srv22); `rri_dev_writer` shows at least one hba rule.
- Other grantees, extra `rri_dev_owner` default grants and `PUBLIC` rows on the database found in step 0 go to the owner as a decision before step 1.
- Review runs at `thorough` (risk high), with the high-risk lenses.

## Live-run evidence (2026-11-29)

Full outputs: `doc-inbox/switch-2026-11-29/` (`step0-output.md`, `step8-reverse.sql`, `steps-log.md`; local, gitignored). Every write was approved by the owner step by step.

- Step 0: `max(version)` 8; both passwords SCRAM; `pg_hba` has only `all` rules (7 per login, no edit needed); no foreign owner, no foreign grantee, no `PUBLIC` row on the database or `public`, no foreign default grant in project schemas; `common_reader` holds CONNECT, `public` USAGE and `chains_v1` SELECT. srv22 at `4320b25`. Reverse file: 25 lines (1 membership, 19 grants, 5 default-grant entries).
- Before step 1: local `main` pushed (`62992ba..cf9ec4d`) so step 2 pulls `0009`.
- Steps 1–6: service stopped; srv22 pulled to `cf9ec4d` and rebuilt; roles renamed; four groups created with memberships; `0009` applied as `receipts-import_developer` (`max(version)` 9); srv22 `.env` `RRI_DB_USER=receipts-import_service` edited in place.
- Deviation: `uv run python scratch/deploy_srv22.py migrate` failed locally on `.venv\lib64` (the checkout's `.venv` is not Windows'); ran with `uv run --no-project --with python-dotenv==1.1.1` instead, same script.
- Step 7: receipt `01a22930-…` stored, `resolver_v1.feed` seq 58 `stored`; `tests.privileges` printed 17 `extra:` lines equal to step 0 grant rows, 4 old `default grant:` lines and allowed memberships, no `missing:`.
- Step 8: runbook statements run; afterwards CONNECT `t` for developer, service and resolver, `public` USAGE `t` for developer and service through `common_reader`, 0 default grants of the owner, `rri_dev_developer` out of the owner and without database CREATE/TEMPORARY.
- Step 9: receipt `01a22937-…` stored (13 lines), feed seq 59 `stored`; `tests.privileges` printed only six allowed `membership:` lines and `DIFFERS from the matrix`; hba matches unchanged.
- Left for later: the workstation `.env` keeps `RRI_DB_USER=rri_dev_developer`, which now has only reader and editor rights; `deploy_srv22.py env` would copy it to srv22 and the bot would stop storing receipts. Do not run `env` until entry 4 renames that login.
- Outgoing: `common-owner-request.md` (8 `common_developer` grants on `rri_dev_developer`) and `resolver-owner-request.md` beside the epic.

Docs updated to the switched state: `AGENTS.md` (deploy ban on `0009` removed, conventions line), `README.md`, `.env.example`, `docs/deployment.md`, `docs/resolver-integration.md`, and the agent reference (stale srv22 bullet removed, 2026-11-29 entry notes the live switch). Review (owner-approved) confirmed by the diff two lines joined by the deletions (README update block, resolver-integration code fence) and fixed them; `rri_dev_developer` checked live: INSERT on `receipts` `f`, SELECT `t`, EXECUTE `delete_receipt` `t`.

## Verification

**Manual checks:**
- Step 7 and step 9 lines of `uv run python -m tests.privileges` match the runbook's rules against step 0's saved output.
- A receipt sent to the bot is stored and a `stored` event appears in `resolver_v1.feed`; `has_table_privilege('resolver_dev_reader', 'resolver_v1.feed', 'SELECT')` is `t` after step 8.
- `SELECT count(*) FROM pg_default_acl WHERE defaclrole = 'receipts-import_developer'::regrole` is 0.
