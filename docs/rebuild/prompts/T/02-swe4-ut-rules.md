# T.2 Freeze the SWE.4 and UT export rules

**Release:** rule-book track · **Depends on:** T.1 · **Covers:** C-02 · **Estimate:** 3 days

## Goal
Write `docs/rules/SWE4_RULES.md` (SWE.4 document content) and `docs/rules/UT_FORMAT.md` (the UT
test-case file format), in the same shape as T.1, with JSON Schemas for the UT files.

## Context — read first
- `docs/rules/SWE3_RULES.md` and `tools/rules/check_rules.py` (from T.1)
- `OLD_REPO/docs/spec/SWE4_WIKI.md`, `OLD_REPO/docs/spec/UT_EXPORT_SPEC.md`, `OLD_REPO/docs/spec/ut_templates/`
- `OLD_REPO/project-context/UT_EXPORT.md`

## Files
- create `docs/rules/SWE4_RULES.md`, `docs/rules/UT_FORMAT.md`
- create `docs/rules/ut_schema/test_case_file.schema.json`, `docs/rules/ut_schema/hierarchy.schema.json`
- extend `tests/unit/test_rule_books.py`

## Steps
1. SWE4_RULES.md sections: WHO (who gets a spec), TA (Table A), TB (Table B), DYN (dynamic behaviour specs).
   Ids `SWE4-<SECTION>-NN`; columns `ID | Rule | Details | Example`.
2. State the header-defined rule as SWE4_WIKI does (by where the definition sits). Put the
   `inline`-keyword alternative under `## Open questions`.
3. UT_FORMAT.md: one file per unit named `<LAYER>_<COMPONENT>_<UNIT>_TS.json`, plus `hierarchy.json`; every
   field with type, meaning and an example.
4. JSON Schemas (draft 2020-12) for both files, derived from the OLD_REPO templates.
5. A test validates every template in `OLD_REPO/docs/spec/ut_templates/` against the schemas; it skips with a
   clear message when the `OLD_REPO` environment variable is not set.

## Do not
- change any SWE3 rule.
- loosen a schema (for example `additionalProperties: true`) to make a template pass; report the mismatch.

## Passing criteria
1. `python tools/rules/check_rules.py docs/rules/SWE4_RULES.md` exits 0.
2. With `OLD_REPO` set, `pytest tests/unit/test_rule_books.py -q` passes and the schema test is not skipped.
3. Both schema files load as JSON and validate with `jsonschema` (`Draft202012Validator.check_schema`) in a test.
4. The report lists the open questions, including header-defined vs `inline`.
