# 6.2 Review workflow

**Release:** R6 · **Depends on:** 6.1, 4.6 · **Covers:** R-08 · **Estimate:** 4 days

## Goal
Each document goes through review on the record: assigned to one reviewer, submitted, approved or sent
back, reopened; a version is approved when all its documents are.

## Context — read first
- `OLD_REPO/docs/design/REVIEW_APPROVE_DESIGN.md`, `OLD_REPO/docs/spec/REVIEW_APPROVE_API_SPEC.md`
- `api/access.py`, `analyzer/review/word_files.py`

## Files
- create `analyzer/review/workflow.py`, migration `0010_review_workflow.py`, `api/routes/workflow.py`; `tests/unit/test_workflow.py`

## Steps
1. Document review states: draft, in_review, changes_requested, approved. Transitions: assign (admin), submit (developer; refused while the document is out of date),
   approve or request changes with a comment (the assigned reviewer only), reopen (admin; approved -> draft). Every transition writes an event row (who, when, comment).
2. Version status: approved when every document is approved; any later save to an approved document's slot reopens it automatically and records why.
3. Transition rules live in one table in `workflow.py`; illegal transitions raise `WorkflowError` with a code.

## Do not
- allow approving an out-of-date document.

## Passing criteria
1. `pytest tests/unit/test_workflow.py -q` passes: every legal transition; every illegal one refused with its code; submit refused when out of date; a save on an approved document reopens it; version approval follows its documents.
2. API tests check that only the assigned reviewer can decide.
3. `mypy analyzer api` passes.
