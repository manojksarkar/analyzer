# 4.2 Override service

**Release:** R4 · **Depends on:** 4.1, 0.6 · **Covers:** R-02 · **Estimate:** 3 days

## Goal
Save, undo and list the history of a reviewer's correction to a text, safely when several people save at once.

## Context — read first
- `analyzer/slots/store.py`, `analyzer/review/catalog.py`
- `OLD_REPO/engine/review/override_service.py`, `OLD_REPO/docs/design/REVIEW_UPDATE_HANDOVER.md` section 4 (invariants)
- `OLD_REPO/project-context/history/10-2026-09-26.md` entry 2026-09-29d (one row per save, saves take turns)

## Files
- create `analyzer/review/overrides.py`; migration `0007_pending_updates.py` (table `pending_updates`: version_id,
  slot_key, created_at); create `tests/unit/test_overrides.py`

## Steps
1. `save(conn, version_id, slot_key, text, user_id, expected_updated_at) -> SlotView`: trims, refuses empty (use `undo`
   to go back), refuses a slot not in the catalogue (`NOT_EDITABLE`), refuses when `expected_updated_at` differs from the
   stored value (`CONFLICT`, so a stale editor cannot overwrite). Writes `human_text` and one history row in one transaction.
2. Saves on one version are serialised with a row lock on the version (PostgreSQL) or `BEGIN IMMEDIATE` (SQLite).
3. `undo(conn, version_id, slot_key, user_id) -> SlotView`: restores the previous value from history (to `llm_text` when
   the history is exhausted).
4. `history(conn, version_id, slot_key) -> list[HistoryEntry]`, newest first.
5. `SlotView` is the one shape every route returns: `slot_key, kind, text, llm_text, human_text, is_overridden,
   is_orphaned, can_undo, updated_by, updated_at, anchor`.
6. After a save, mark affected outputs (task 4.6 reads this): insert the slot key into `pending_updates`.

## Do not
- update `llm_text` from a save.

## Passing criteria
1. `pytest tests/unit/test_overrides.py -q` passes: save, undo, undo to LLM text, history order, `CONFLICT` on a stale timestamp, `NOT_EDITABLE`,
   and 20 concurrent saves (threads) to one slot producing 20 history rows and a final text equal to the last committed save.
2. The concurrency test also passes on PostgreSQL when `TEST_DATABASE_URL` is set (report whether run).
3. `mypy analyzer` passes.
