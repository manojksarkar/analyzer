# T.5 Golden expectations

**Release:** rule-book track · **Depends on:** T.1, T.2, T.3, T.4 · **Covers:** C-03 · **Estimate:** 4 days

## Goal
Write down, by reading the sample code and the rule books, what correct documents must contain for the
sample, as YAML. Later tests compare generated output against it. Reviewers check and accept these files.

## Context — read first
- `docs/rules/SWE3_RULES.md`, `docs/rules/SWE4_RULES.md`, `docs/rebuild/GROUND_RULES.md`
- `samples/SampleCppProject/**`, its `CASES.md`, `samples/sample.config.json`
- `analyzer/derive/ids.py` (compute ids with it; do not hand-type them)

## Files
- create `samples/golden/<component id>.yaml` for every component of groups `Layer1.My Sample` and `Layer2.My Sample`
- create `samples/golden/README.md` (the format), `tests/unit/test_golden_format.py`

## Steps
1. Per component: its units. Per unit: header items (name, kind); interface rows (interface id, printed name,
   kind `function|global`, direction, source/destination units); flowcharts (function key, node count by kind,
   edge count); the functions that get a SWE.4 spec.
2. Derive each value by reading the code and applying the rules. Where you are unsure, write
   `uncertain: <reason>` on that item instead of guessing.
3. `README.md` describes every field.
4. The test loads every YAML file and checks: required keys present, id formats match the GROUND_RULES regexes,
   no duplicate interface ids.

## Do not
- run analyzer code to produce values; these files are an independent expectation.
- leave an item with neither a value nor `uncertain`.

## Passing criteria
1. `pytest tests/unit/test_golden_format.py -q` passes.
2. No interface id appears twice across all files (checked by the test).
3. Files for both `Layer1.Sample-Core` and `Layer2.Sample-Core` exist and differ.
4. The report lists every `uncertain` item with its reason, and the item count per component.
