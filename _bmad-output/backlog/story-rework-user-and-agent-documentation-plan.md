---
title: 'Self-contained Russian user and agent guide in external docs hub'
type: chore
ticket: '6'
created: '2026-12-07'
status: built
baseline_revision: '9959a83eee4f18385b203c3828f783c6e6e7cbe5'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - README.md
  - AGENTS.md
  - docs/deployment.md
  - docs/api-versions.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** REQ-01, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, REQ-07

**Problem:** User and agent documentation is split across three guides (one English) that an uncommitted move placed in `../_docs/retail-receipts-import/`, while `README.md`, `AGENTS.md`, `docs/deployment.md` and `docs/api-versions.md` now link out to them.

**Approach:** Write one self-contained Russian guide `grocery-tracker_retail-receipts-import_reference_ru.md` in the hub with a bot-user section and an agent section, delete the three superseded guides from the hub and the repository, and strip every `_docs` link from active repository docs, leaving `README.md` as a minimal technical README.

## Boundaries & Constraints

**Always:** The guide states facts as the database and code have them now; where the old Russian integration guide and the English reference disagree, the English reference wins (e.g. `total` and returns, negative settlement kinds). No LaTeX. Repository docs name neither `_docs` nor the guide.

**Decisions (owner, 2026-12-07):** Code is written in this session by Opus 5.5, on `main` over the uncommitted move. The guide gets a compact Russian section on adding a retail chain (steps, schema rules, checklist, no code samples) and a short owner section on `delete_receipt` and `update_line_printed_text`. `README.md` keeps its content; only its three `_docs` links are removed.

**Never:** Change `docs/contracts/external/`, `_bmad-output/` history, `docs/deploy/switch-to-group-roles.md`, migrations, or `src/`. Never link the guide to `docs/`, `README.md`, `AGENTS.md` or to `file:///` source paths. No change to the published database interface.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| REQ-02 | Guide self-containment | `rg -n "docs/\|README\|AGENTS\|file:///" <guide>` | No match | Rewrite the hit as content |
| REQ-03 | Repo independence | `git grep -n "_docs\|reference_ru" -- README.md AGENTS.md docs` | No match | Remove the link |
| REQ-05 | Hub content | listing of `../_docs/retail-receipts-import/` | Exactly the guide | Delete leftovers |
| REQ-06 | Build needs README | `docker build`, `uv build`-backed `uv sync` | Pass | Keep `README.md` |

</frozen-after-approval>

## Code Map

- `../_docs/retail-receipts-import/grocery-tracker_retail-receipts-import_agent-reference_en.md` -- authoritative source for the agent section: access via `receipts-import_feed_reader`, four `resolver_v1` views, reading rules, `item_key` construction and test vectors, versions and changes (2026-11-29).
- `../_docs/retail-receipts-import/resolver-integration.md` -- Russian source: consumption loop, SQL examples, JSON-for-LLM query, Python worker, curation procedures (`delete_receipt`, `update_line_printed_text`). Its `total` gotcha and "negative only for change" claim contradict the English reference: do not copy.
- `../_docs/retail-receipts-import/adding-a-chain.md` -- source for the compact chain section; its `file:///` links and `scratch/wsl-run.sh` commands are not copied.
- `../_docs/taxonomy/grocery-tracker_taxonomy_reference_ru.md` -- sibling style model: self-containment preamble, audience list, numbered sections, change history.
- `src/retail_receipts_import/domain/intake.py` -- bot facts: private chat only, allowed user ids, photo or document JPEG/PNG/WebP/PDF, ≤ 20 MB, animations refused, buyer name = first + last name.
- `texts/messages.toml` + `src/retail_receipts_import/app/notify.py` -- reactions: 👍 stored, 🤝 duplicate + reply, 👎 failed + reply, 👀 Gemini temporarily unavailable (will retry), 🙈 not a receipt; unsupported chain clears reaction and replies. README's 🤷 is wrong.
- `README.md` -- lines 46, 82, 108 link to `_docs`. Required by `pyproject.toml` (`readme`) and `Dockerfile` (`COPY README.md`).
- `AGENTS.md` -- policy line 19 holds the `docs/contracts/` publishing rule; lines 79-85 the uncommitted "External documentation hub" section.
- `docs/deployment.md:56-57` -- sentence linking the agent reference via `_docs`.
- `docs/api-versions.md:6` -- reference row linking via `_docs`.

## Tasks & Acceptance

**Execution:**
- [x] `../_docs/retail-receipts-import/grocery-tracker_retail-receipts-import_reference_ru.md` -- write the Russian guide: preamble and audiences; 1 what the service does; 2 for bot users (sending, formats, limits, reactions and replies, duplicates, supported chains, what to do on failure); 3 for agents (access, views with columns, reading rules, `item_key` with vectors, SQL examples, Python consumer, pitfalls); 4 owner procedures; 5 adding a retail chain; versions and change list with the 2026-11-29 entry plus a 2026-12-07 entry -- REQ-01, REQ-02
- [x] `../_docs/retail-receipts-import/` -- delete the three superseded files -- REQ-05
- [x] `README.md` -- remove the three `_docs` links and the sentences that only carry them; keep the rest -- REQ-03, REQ-06
- [x] `AGENTS.md` -- drop the "External documentation hub" section and the `docs/contracts/` publishing sentence; keep the breaking-change-under-new-name rule -- REQ-07
- [x] `docs/deployment.md` -- name the published interface (`resolver_v1`, group `receipts-import_feed_reader`) without a link -- REQ-03
- [x] `docs/api-versions.md` -- reference row: status "Archived 2026-12-07, removed from the repository", definition "removed" -- REQ-07
- [x] git -- stage the three deletions under `docs/` already in the tree -- REQ-04

**Acceptance Criteria:**
- REQ-01: WHEN the hub is listed, the system shall show one Russian guide with a bot-user section and an agent section.
- REQ-04: WHEN `git ls-files docs` runs, the output shall contain none of the three superseded guides.
- REQ-07: WHEN `AGENTS.md` is read, it shall contain no rule to publish a reference in `docs/contracts/`.

## Implementation Notes

## Plan Change Log

- 2026-12-07: owner replaced the model decision above: the code is written in this session by Sonnet 5.5, not Opus 5.5.

## Review Triage Log

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Guide: pass 1 limited to chains with a plug-in | medium | patch | `_detect_chain` offers every active reference chain; plug-in presence is checked afterwards. |
| Guide: `chain_reference` alert for any mismatch | medium | patch | `check_reference` loops over plug-ins and rejected rows only. |
| Guide: no word on receipts that get no reaction | medium | patch | `run` postpones silently; `_wait` sets the reaction only for unavailability. |
| Guide: Python consumer never calls `main` | medium | patch | The block ended without a `__main__` guard. |
| Guide: storno and return values "negative" | low | patch | `_signs_follow_kind` allows zero amounts. |

## Design Notes

The hub is not under git; the deleted hub files differ from `HEAD:docs/...` only in relative links, so history keeps their content. Russian prose in plain words with standard industry terms; identifiers, SQL and test vectors stay verbatim.

## Verification

**Commands:**
- `rg -n "docs/|README|AGENTS|file:///" ../_docs/retail-receipts-import/grocery-tracker_retail-receipts-import_reference_ru.md` -- expected: no match
- `git grep -n -E "_docs|reference_ru" -- README.md AGENTS.md docs` -- expected: no match
- `wsl -- bash -lc 'UV_PROJECT_ENVIRONMENT=$HOME/.venvs/$(basename "$PWD") PYTHONPYCACHEPREFIX=$HOME/.cache/pyc uv sync --locked && ... uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest'` -- expected: all pass
- `wsl -- docker build -t retail-receipts-import:ci .` -- expected: success

**Manual checks (if no CLI):**
- Guide facts match `texts/messages.toml`, `intake.py` and the English reference.
