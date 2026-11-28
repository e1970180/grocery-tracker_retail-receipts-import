---
title: 'Common is used through its group and its reference'
type: chore
ticket: '1'
created: '2026-11-28'
status: ready-for-dev
baseline_revision: 'baeca914bdc392c177132056be14ae1b7abfb431'
route: full
route_source: auto
risk: high
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/epic-nologin-roles-access.md'
  - '{project-root}/_bmad-output/backlog/epic-nologin-roles-access/role-matrix.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The project vendors five `common` contracts and keeps its own `chains_v1` consumer contract, provisioning creates `common` objects (chain table, view, grants on `public`), and tests fall back to whatever routines a server already has. `common` now publishes one agent reference and grants access only through `common_reader`.

**Approach:** Vendor the `common` reference, delete the replaced contracts, make provisioning create nothing of `common`'s and document `common_reader` membership as the admin step, and give tests their own stand-in for `common` (group, both routines with their live SQL-standard bodies, `uuid-ossp`; the chain view only inside the chain tests' rolled-back transaction) on a server that is refused when it holds `grocery-tracker-dev`. Entry 1 shows R1 by the live memberships and by tests; "no direct grant" is shown only after the switch in entry 3.

## Boundaries & Constraints

**Always:** Tests create `common_reader` only when missing and never ALTER or DROP a role they did not create. The server refusal runs before any test write, stand-in setup included, and fails rather than skips. Every srv22 query is a pure SELECT. Memberships documented as `INHERIT TRUE, SET FALSE`.

**Decisions (owner, 2026-11-28):** `AGENTS.md` rule becomes: "When exchanging data with another project, depend only on its contract or agent reference vendored in `docs/contracts/external/`. Never read, import, or rely on another project's code or behavior. Vendored documents are read-only and are updated only by copying the provider's new version unchanged." The semver sentence for own contracts stays as is until entry 2. Plan kept whole despite ~2000 tokens. Code is written here, in this session, by Claude Opus 5.5.

**Never:** Change `src/` or `migrations/`. Touch `receipt_feed_v1.md`, after-migrate, default privileges or role names (entry 2). Write to srv22. Grant on any `common` object in provisioning. Edit ticket files (the epic `sources:` repoint goes through `bmad-agent-po` after the build).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Throwaway server | Docker PostgreSQL 18.6, no `grocery-tracker-dev` | stand-in installed, suite green | No error expected |
| Live cluster | `RRI_TEST_DATABASE_URL` → any DB on a server that has `grocery-tracker-dev` | test fails before any write | `pytest.fail` naming the reason |
| `common_reader` pre-exists | role already on test server | reused, not altered | No error expected |
| Member reads chains | temp role with `common_reader` membership, INHERIT TRUE SET FALSE | `read_chain_reference` returns the seeded chains | No error expected |
| Non-member reads chains | temp role without membership | `ChainReferenceError` caused by `InsufficientPrivilege` | existing behavior |

</frozen-after-approval>

## Code Map

- `docs/contracts/external/{chains,ref-country,sanitize-text,unaccent-grocery-tracker,units-dimensions}.md` -- delete (replaced by the reference).
- `docs/contracts/chains_v1.md`, `docs/contracts/chains_v1.sql` -- delete; the SQL moves to the test stand-in (the table behind the view is not part of `common`'s interface, so it is ours to fake).
- `doc-inbox/grocery-tracker_common_agent-reference_en.md` -- vendor unchanged to `docs/contracts/external/` (upstream name kept for re-sync).
- `doc-inbox/agent-roles-template.md` -- copy unchanged beside the epic.
- `docs/deploy/provision.sql:21-23,41-44` -- `GRANT USAGE ON SCHEMA public`, `\ir chains_v1.sql`, `GRANT SELECT ON public.chains_v1` all go; add `CREATE EXTENSION IF NOT EXISTS "uuid-ossp" SCHEMA public` (epic decision). Keep `REVOKE ALL ON SCHEMA public FROM PUBLIC` (database-level hardening, already the live state).
- `docs/deployment.md:10,16-18,40-70` -- roles reach `public` through `common_reader`; replace the one-off `GRANT USAGE` block with the admin membership step; drop `chains_v1.sql`/`external/` mentions.
- `docs/api-versions.md` -- `chains_v1` row → Retired 2026-11-28, superseded by the `common` reference; add a consumed-reference row (dated, no semver: `common` versions by dated changes).
- `docs/adding-a-chain.md:71,79,288` -- absolute `file:///` link → relative link to the vendored reference; "admin seeds `public.chains_v1`" → a new chain is requested from the owner of `common`.
- `README.md:107-111` and `.env.example:71` -- role rights read `public.chains_v1` and reach schema `public` via `common_reader` membership (owner row currently says it has no rights in `public`).
- `.dockerignore:1` -- comment drops "contract schemas".
- Out of scope, noted for entry 2: `docs/contracts/receipt_feed_v1.md:89-91` cites the old routine contracts v1.0.0.
- `tests/conftest.py` -- `_bootstrap_public_routines` (84-99) loses its "already on server" fallback; new `_refuse_live_server` + stand-in setup used by `migrate_conn` and `pg_conn`.
- `tests/fixtures/public_routines/*.sql` -- current files use dollar-quoted bodies; replace with `pg_get_functiondef` output from srv22 (live: `prosqlbody` set, owner `common_developer`, EXECUTE to PUBLIC and `common_reader`).
- `tests/test_chains_reader.py:17,138-147` -- `CONTRACT_SQL` → stand-in fixture; seed grants SELECT on the view to `common_reader`.
- Live facts (srv22, read 2026-11-28): schema `public` owned by `pg_database_owner`; `common_reader` has CONNECT on the db and USAGE on `public`; `uuid-ossp` in `public`.

## Tasks & Acceptance

**Execution:**
- [x] (human) Make Docker reachable from WSL Ubuntu -- done 2026-11-28 after a Docker Desktop restart; server 29.9.3 answers from WSL.
- [ ] `scratch/dump_common_routines.py` -- writes the two routine fixtures from base64 of `pg_get_functiondef` (pure SELECT on srv22, credentials from env only, `SET search_path = pg_catalog`) -- exact bytes, no hand copy of combining marks.
- [ ] `tests/fixtures/public_routines/*.sql` -- replaced by the dump -- SQL-standard bodies as live.
- [ ] `tests/fixtures/common/chains_stand_in.sql` -- moved from `docs/contracts/chains_v1.sql`, header rewritten as test stand-in, ends with `GRANT SELECT ON public.chains_v1 TO common_reader` -- tests own their fake.
- [ ] `tests/conftest.py` -- `_refuse_live_server(conn)`: pure check of `pg_database` for `grocery-tracker-dev`, `pytest.fail` on a row, kept alongside the existing dbname guard; runs first in `migrate_conn` and `pg_conn`. Stand-in in autocommit from both fixtures, idempotent: routines (no "already on server" fallback), `uuid-ossp`, `common_reader` NOLOGIN only when `pg_roles` lacks it, `GRANT CONNECT` on `sql.Identifier(conn.info.dbname)`, USAGE on `public`, EXECUTE on both routines; never creates the chain view -- R3.
- [ ] `tests/test_conftest_guard.py` -- unmarked unit test: fake connection returning a row makes `_refuse_live_server` fail, empty result passes -- refusal runs in CI.
- [ ] `tests/test_chains_reader.py` -- seed from the stand-in file inside the `chains_conn` transaction; add member-reads test (temp role, `GRANT common_reader ... WITH INHERIT TRUE, SET FALSE`, `SET ROLE`) -- R1 in tests.
- [ ] `docs/deploy/provision.sql`, `docs/deployment.md`, `README.md`, `.env.example`, `docs/api-versions.md`, `docs/adding-a-chain.md`, `.dockerignore` -- as in Code Map -- R2, R3.
- [ ] `docs/contracts/...` -- vendor reference, delete six files -- R2.
- [ ] `_bmad-output/backlog/epic-nologin-roles-access/agent-roles-template.md` -- copy -- committed source.
- [ ] `AGENTS.md` -- vendored-contracts wording as agreed with the owner.
- [ ] (after the build, `bmad-agent-po`) repoint the epic `sources:` to the committed copies.

**Acceptance Criteria:**
- Given the Docker server, when the standard suite and `pytest -m integration` run in WSL, then all pass.
- Given `RRI_TEST_DATABASE_URL` pointing at a server that has `grocery-tracker-dev`, when any integration test starts, then it fails before writing.
- Given a fresh Docker server, when `provision.sql` runs via psql, then `public` holds no relation or function outside extension members and no `common_*` role exists.
- Given the repo, when searching `docs/`, `README.md`, `.env.example`, `tests/` for the removed file names, then nothing is found.
- Given srv22 and the Docker stand-in, when `md5(pg_get_functiondef(...))` is compared for both routines under `search_path = pg_catalog`, then they match.
- Given srv22, when `pg_auth_members` is read (SELECT only), then the owner, writer and workstation logins are members of `common_reader` with `INHERIT TRUE, SET FALSE`, and `has_table_privilege` on `public.chains_v1` is true for each.

## Implementation Notes

## Plan Change Log

## Review Triage Log

## Design Notes

`common_reader` membership is not in `provision.sql`: the group may not exist when the database is created, and it belongs to `common`. The admin grants it after `common` is set up: `GRANT common_reader TO "<owner>", "<writer>" WITH INHERIT TRUE, SET FALSE;`.

## Verification

**Commands:**
- `wsl -- bash -lc 'docker run -d --rm --name rri-pg -p 55432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:18.6'` -- throwaway server.
- WSL prefix + `uv sync --locked`, `ruff check`, `ruff format --check`, `mypy`, `pytest`, `RRI_TEST_DATABASE_URL=postgresql://postgres@localhost:55432/postgres pytest -m integration` -- all pass.
- `rg -n "contracts/chains_v1\.(md|sql)|external/(chains|ref-country|sanitize-text|unaccent-grocery-tracker|units-dimensions)\.md" docs README.md .env.example tests` -- no match.

**Manual checks:**
- Provisioning on a second fresh container with the repo mounted (`-v "$PWD":/repo -w /repo`) and `-v db=rri_provision_check`: pipe three passwords on stdin to `docker exec -i ... psql -f docs/deploy/provision.sql` (no `-t`), then query `public` relations/functions that are not extension members (`pg_depend deptype='e'`) and `common_%` roles: none; drop the container.
- Refusal: create database `grocery-tracker-dev` on the test container, run one integration test: fails; drop the database.
- Routine md5 on srv22 (SELECT) equals md5 in Docker; live membership query from the last AC.
</content>
</invoke>
