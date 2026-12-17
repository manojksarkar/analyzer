# 5.6 Baseline and impact

**Release:** R5 · **Depends on:** 5.3, 1.6, 1.7 · **Covers:** I-05, I-06 · **Estimate:** 7 days

## Goal
A new version finds its nearest earlier version as baseline, works out which files and entities changed,
and which unchanged entities are affected through calls, globals, types, macros, virtual and pointer edges.

## Context — read first
- `OLD_REPO/project-context/INCREMENTAL.md` section 23.3 (decisions; impact is the number-one correctness trap)
- `OLD_REPO/engine/incremental/impact.py`, `affected.py`, `baseline.py`
- `analyzer/repos/git.py`, `analyzer/parse/merge.py`, `analyzer/derive/model.py`

## Files
- create `analyzer/incremental/__init__.py`, `baseline.py`, `changes.py`, `impact.py`; create `tests/unit/test_impact.py`

## Steps
1. `baseline.py`: among the project's versions, those whose commit is an ancestor of the new commit (`git merge-base --is-ancestor`);
   nearest by `git rev-list --count`; a user override with warnings when it is not an ancestor or not the nearest; none -> full run.
2. `changes.py`: changed, added, deleted files from `git diff --name-status -M`; entity changes by comparing entity hashes
   (function body, signature, global type, type definition, macro value) between baseline and new model.
3. `impact.py`: reverse walk from changed entities over: callers (direct, virtual, pointer), readers and writers of changed globals,
   users of changed types and macros, functions whose callee description changed (for texts). Moves and renames keep identity by USR where possible.
4. The result feeds the planner only as information and a report: correctness does not depend on it, because task keys already
   include their inputs. Use it to show the user what will be regenerated and to check the cache's answer (log a warning when the cache reruns something impact did not predict, or vice versa).

## Do not
- skip a task because impact says it is unaffected; the cache key decides.

## Passing criteria
1. `pytest tests/unit/test_impact.py -q` passes on a scripted git history of the sample: a callee body change marks its callers in unchanged files; a macro value change marks its users; a type field change marks its users; a renamed file keeps identities.
2. The baseline test covers: ancestor chosen, nearest chosen, non-ancestor override warned, no baseline -> full.
3. `mypy analyzer` passes.
