---
id: 6
type: story
title: "Self-contained Russian user and agent guide in external docs hub"
context:
  - README.md
  - AGENTS.md
  - docs/deployment.md
  - docs/api-versions.md
after: []
refined: true
hitl: false
risk: medium
---

# Self-contained Russian user and agent guide in external docs hub

## Description

Rework user-facing and agent-facing documentation into one self-contained Russian guide (`grocery-tracker_retail-receipts-import_reference_ru.md`) stored in `../_docs/retail-receipts-import/` (`D:\MyGitProjects\grocery-tracker\_docs\retail-receipts-import`). Remove superseded user and agent guides from active repository files while preserving git history and build-required files.

## Requirements

- **REQ-01 — Single external Russian guide:** WHEN documentation rework completes, the implementer shall publish `grocery-tracker_retail-receipts-import_reference_ru.md` with user and agent sections in `../_docs/retail-receipts-import/`.
- **REQ-02 — Self-contained guide content:** WHEN a reader opens the external guide, the document shall explain bot usage and agent integration without referencing internal project documents.
- **REQ-03 — Internal doc independence:** WHEN active repository documentation (`README.md`, `AGENTS.md`, `docs/`) is read, it shall contain zero links or dependencies on the external guide.
- **REQ-04 — Superseded guide archiving:** WHEN documentation rework completes, the repository shall remove `resolver-integration.md`, `adding-a-chain.md`, and `grocery-tracker_retail-receipts-import_agent-reference_en.md` from active files.
- **REQ-05 — External hub cleanup:** WHEN documentation rework completes, `../_docs/retail-receipts-import/` shall contain only `grocery-tracker_retail-receipts-import_reference_ru.md` instead of prior superseded guides.
- **REQ-06 — Minimal technical README:** IF package build or Docker build requires `README.md`, THEN the repository shall keep a minimal technical `README.md` without user/agent guides or `_docs` links.
- **REQ-07 — Policy and index alignment:** WHEN the English reference is archived, the implementer shall update `AGENTS.md` and `docs/api-versions.md` without linking to `_docs`.

## Invariants & Boundaries

- Must not change: vendored external contract `docs/contracts/external/grocery-tracker_common_agent-reference_en.md` (read-only, owned by `common`), historical logs in `_bmad-output/` and `docs/deploy/switch-to-group-roles.md`, database schema/views, and Python source code.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-01 | Inspect `D:\MyGitProjects\grocery-tracker\_docs\retail-receipts-import\grocery-tracker_retail-receipts-import_reference_ru.md` | One Russian guide exists with bot-user and agent sections | File inspection |
| REQ-02 | Search external guide for internal repo paths (`docs/`, `README.md`, `AGENTS.md`) | Zero links or dependencies on internal project docs | `rg` / `git grep` |
| REQ-03 | Search `README.md`, `docs/`, `AGENTS.md` for `_docs/retail-receipts-import` | Zero links or dependencies on the external guide | `git grep` |
| REQ-04, REQ-05 | Inspect `docs/` and `_docs\retail-receipts-import` | Superseded guides removed from active files; only `grocery-tracker_retail-receipts-import_reference_ru.md` in `_docs` | Directory listing & `git status` |
| REQ-06 | Inspect `README.md` and run `ruff`, `mypy`, `pytest`, `docker build` | Minimal technical `README.md` with no `_docs` links; all checks and Docker build pass | File inspection & WSL CLI |
| REQ-07 | Inspect `AGENTS.md` and `docs/api-versions.md` | `AGENTS.md` removes `docs/contracts/` publishing rule; `docs/api-versions.md` marks English reference archived without `_docs` links | File inspection |

Verify: Inspect `D:\MyGitProjects\grocery-tracker\_docs\retail-receipts-import\grocery-tracker_retail-receipts-import_reference_ru.md`, run `git grep` across `README.md`, `AGENTS.md`, and `docs/` to confirm zero `_docs` cross-references, and verify `README.md` plus `docker build`.

## References

- docs — README.md, full file
- build — pyproject.toml, `[project]` (`readme`)
- build — Dockerfile, `COPY README.md`
- rules — AGENTS.md, Policy and External documentation hub
- deployment — docs/deployment.md, Roles
- contracts — docs/api-versions.md, Contract versions

## Notes

- Decision (2026-12-06, owner): Write one combined Russian-language document in `D:\MyGitProjects\grocery-tracker\_docs\retail-receipts-import` containing dedicated sections for Telegram bot users and for agents.
- Decision (2026-12-06, owner): Archive `grocery-tracker_retail-receipts-import_agent-reference_en.md` by deleting it from active files (keeping history in git) after folding required details into the new Russian guide.
- Decision (2026-12-06, owner): Keep `README.md` in the repository root strictly as a minimal technical/build README without user/agent guide prose or `_docs` links, and accept `risk: medium`.
- Decision (2026-12-07, owner): Update `AGENTS.md` (removing the `docs/contracts/` publishing rule) and mark the English agent reference row in `docs/api-versions.md` as archived/removed without linking to `_docs`.
- Decision (2026-12-07, owner): Name the external Russian document `grocery-tracker_retail-receipts-import_reference_ru.md`, and leave `docs/deploy/switch-to-group-roles.md` untouched as a historical record.
- Assumption: An earlier uncommitted move placed `resolver-integration.md`, `adding-a-chain.md`, and `grocery-tracker_retail-receipts-import_agent-reference_en.md` into `../_docs/retail-receipts-import/` and added cross-links in `README.md`, `AGENTS.md`, `docs/deployment.md`, and `docs/api-versions.md`; executing this story replaces those files and removes those cross-links.
