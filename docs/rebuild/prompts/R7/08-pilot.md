# 7.8 Pilot

**Release:** R7 · **Depends on:** all · **Covers:** new · **Estimate:** 5 days

## Goal
Run the application on one real customer project end to end, and record every problem found as a task.
This task is led by a human; the agent prepares, runs and reports.

## Context — read first
- `docs/guides/*.md`, `tools/perf/`, `tools/doccheck/`, `analyzer/reports.py`
- The pilot project's details from the human: repository, layers, cores, inputs, LLM endpoints.

## Files
- create `docs/pilot/PILOT_REPORT.md`

## Steps
1. Install from the offline bundle on the pilot host; run `doctor`; onboard through the wizard.
2. Generate one group; record run report numbers (time per phase, LLM calls per function, cache share).
3. Run `check-inputs` and record findings; compare one component's SWE.3 and SWE.4 with the customer reviewers' expectations.
4. Reviewers correct texts with text and code side by side and approve one component.
5. Make a small code change on a branch, generate the new commit incrementally, check equivalence with a fresh run of one component.

## Do not
- change code during the pilot; record problems instead.

## Passing criteria
1. `docs/pilot/PILOT_REPORT.md` exists with: setup time, run times, calls per function, the reviewers' verdicts, and a numbered problem list each with severity and a proposed task.
2. Calls per function is at most 2 and the full run time is reported against the 1-hour target (with the endpoint's concurrency stated).
3. The customer's reviewers signed off at least one component (name it).
