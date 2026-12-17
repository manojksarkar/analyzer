# T.1 Freeze the SWE.3 rule book

**Release:** rule-book track · **Depends on:** — · **Covers:** C-01 · **Estimate:** 3 days

## Goal
Write `docs/rules/SWE3_RULES.md`: the numbered rules a correct SWE.3 document follows, ready for the
client's reviewers to sign. You draft; humans sign.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`
- `OLD_REPO/docs/spec/SWE3_WIKI.md` (the current 28 rules) and `OLD_REPO/project-context/SWE3_RULE_DETAILS.md`
- `OLD_REPO/docs/spec/REVIEW_TRIAGE_SPEC.md` (how review comments cite rule ids)

## Files
- create `docs/rules/SWE3_RULES.md`
- create `tools/rules/check_rules.py`, `tests/unit/test_rule_books.py`

## Steps
1. One section per document part: DOC, SD, UH, UI, FD, DB, FX. One Markdown table per section with
   columns `ID | Rule | Details | Example`.
2. Ids are `SWE3-<SECTION>-NN` (two digits), numbered from 01 within each section, in document order.
3. Carry over each rule from SWE3_WIKI with the same meaning. Where GROUND_RULES.md states a rule
   (publication, direction, names, interface ids), the rule text must agree with it in meaning.
4. Every rule gets a general example, not taken from the sample project (reviewers do not know it).
5. End with `## Open questions`: every point where SWE3_WIKI and GROUND_RULES.md disagree, or a rule is
   unclear. Do not resolve them yourself.
6. `check_rules.py <file>` parses the tables and fails when an id is malformed, duplicated or out of order,
   or a row has an empty Rule or Example cell. It prints the id count per section.

## Do not
- invent a rule that is in neither source; put a missing rule under Open questions.
- use names from the sample project in examples.

## Passing criteria
1. `python tools/rules/check_rules.py docs/rules/SWE3_RULES.md` exits 0 and prints a count per section.
2. `pytest tests/unit/test_rule_books.py -q` passes, including tests that a malformed id and a duplicate id
   each make the checker fail.
3. Every rule id in OLD_REPO's SWE3_WIKI maps to exactly one new id: the report lists the mapping (old -> new).
4. `grep -c Sample docs/rules/SWE3_RULES.md` prints 0.
5. The report lists every open question.
