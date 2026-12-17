# 5.7 Carry forward and orphans

**Release:** R5 · **Depends on:** 5.3, 4.2 · **Covers:** R-06 · **Estimate:** 3 days

## Goal
Reviewers' corrections move to the next version when the code they describe is unchanged. When that code
changed, the correction becomes an orphan shown with the old and new code side by side, to keep or discard.

## Context — read first
- `analyzer/slots/*.py`, `analyzer/review/overrides.py`, `analyzer/incremental/baseline.py`
- `OLD_REPO/engine/review/carry_forward.py`; `OLD_REPO/project-context/history/10-2026-09-26.md` entry 2026-09-26e (corrections lost on re-derive)

## Files
- create `analyzer/review/carry_forward.py`; routes `GET /versions/{vid}/orphans`, `POST /versions/{vid}/orphans/{key}/keep|discard`
- create `tests/unit/test_carry_forward.py`

## Steps
1. When a version's slots are written, for each slot with a `human_text` in the baseline version: same slot key and same
   `anchor_hash` -> copy `human_text` and history; same key, different hash -> create the slot with `is_orphaned=true`, keeping
   the baseline correction and both anchors (old code, new code); key gone -> record an orphan with only the old anchor.
2. Keep: the correction becomes the slot's `human_text` (not orphaned). Discard: removed, history kept.
3. An orphan does not print and does not make a document out of date.
4. Carry-forward also runs after a re-derive of the same version.

## Do not
- carry a correction whose anchored code changed without marking it orphaned.

## Passing criteria
1. `pytest tests/unit/test_carry_forward.py -q` passes: unchanged code keeps the correction; changed code yields an orphan with both code blocks; keep and discard work; a re-derive keeps corrections.
2. `mypy analyzer api` passes.
