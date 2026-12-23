# Fix plan — reviews SWE3_V4 and SWE3_V5

Issues: [issue_list.csv](issue_list.csv). Verdicts: [REVIEW_TRIAGE_SPEC](../spec/REVIEW_TRIAGE_SPEC.md).
Rules to agree: [RULE_DECISIONS](RULE_DECISIONS.md). Status sent with V6:
[SWE3_V4_V5_issue_status_V6.xlsx](SWE3_V4_V5_issue_status_V6.xlsx).

## Status (2026-12-02, V6)

V6 went to the review team, who said V6 is their final review.

| Status | Count | Issues (SWE3-…) |
|---|---|---|
| Fixed, verified at the review site | 13 | 001–007, 009–011, 013, 014, 030 |
| Fixed, to verify on V6 | 5 | 008, 017, 026, 027, 028 |
| Partly fixed | 6 | 012, 015, 019, 021, 024, 025 |
| No rule yet | 1 | 016 |
| As per rule | 7 | 018, 020, 022, 023, 029, 031, 032 |
| **Total** | **32** | |

The status sheet counts the first two rows as Fixed (18).

## V6 check (2026-12-07)

Every V4 and V5 review point looked at again on the V6 documents. Score per section, V4 and V5
points together (203). **Automated**: right in V6 with no person (Fixed, or Incorrect observation).
**Workaround**: a person makes it right today with no tool change (edit in the app, the project
setup, the data dictionary). **Accuracy** = both; the target is 100 %. FD has no review score: our
count over its points.

| Section | Review % | Points | Automated % | Workaround % | Accuracy % | Planned app feature | Tool fix |
|---|---|---|---|---|---|---|---|
| SD | 66 | 13 | 79.1 | 0 | 79.1 | 1 | 7 |
| UH | 10 | 35 | 58.9 | 2.6 | 61.4 | 10 | 5 |
| UI | 60 | 86 | 68.4 | 10.2 | 78.6 | 46 | 0 |
| FD | — | 48 | 60.4 | 10.4 | 70.8 | 9 | 5 |
| DB | 90 | 21 | 97.6 | 0 | 97.6 | 0 | 5 |
| **All** (average) | 56.5 | 203 | **72.9** | **4.6** | **77.5** | 66 | 22 |

This count takes 14 points not checked on V6 as Fixed, and the setup and data dictionary
workarounds as done; neither is proven yet, so the sure figure is lower. SWE3-030's open point
is a rule point (no dynamic behaviour entry), not a text edit: no workaround (pattern check
2026-12-07). Six SWE3-001 points
the first count had as open are In in the V6 document (checked 2026-12-07) and count as Fixed
here. Five issues counted as verified above still have open points
on V6:

| Issue | Open at V6 | Why | Next |
|---|---|---|---|
| SWE3-001 | 20 | Status round 2: the 6 `return X()->X(...)` points are Fixed (already counted so in the score; only their Status lagged); 16 fixed, 20 open. The pattern check explains 15 of the 20 (below); 5 others: edit direction. Fix check 3 found 65 functions of that shape Out: 57 return a value and 4 hold `get` (SWE3-UI-05 rows 1–2, as per rule; edit direction), 4 without a value return (a write in a callee: to check); whether the comments name them: fix check 4. Pattern check 2026-12-07: a write through a local pointer into a static member, `p = &C::s.a[N]; p->f = v;` or `p = obj.Get(); p->f = v;` (10); a variable's address passed to a function that writes it, `f(&x, N);` (5, 2 of them with the pointer write too). The first count's causes (class outside the map 6+2, callee in another file 4, macro 1, pointer 1) are replaced by these | BACKLOG S3-31, S3-22; S3-25 if the class is outside the map |
| SWE3-003 | 7 | fix check 2: the UNIT diagram shows 1 of the 6 units the comment expects; the missing ones are none of: no arrow, header only, not used by other units. Fix check 3: the 5 missing units are in the same component; none calls this unit or is called by it, directly or through a pointer, as the tool sees it; the function between them has no interface row. With fix check 2 (not "no arrow") this points to a call the tool does not see; its kind: fix check 4 | BACKLOG S3-32 |
| SWE3-026, SWE3-030 | 4 + 1 | fix check 2: 3 call nothing (a getter, `T C::Get() { return m; }`): no entry by SWE3-DB-01 row 1, as per rule; 2 make calls and have no entry. The status round then said all 5 make calls. Fix check 3 counted 34 functions: 32 have no caller in another component (no entry by SWE3-DB-01 row 1), 2 have one (possible defect); which ones the comments name: fix check 4 | to check 5 |
| SWE3-006 | 3 | a static member defined out of line, `T C::s;`; fix check 5: all 3 classes are declared outside the component map, so no class row declares the member | BACKLOG S3-27: fix built 2026-12-10 |
| SWE3-004 | 2 | not a header: a derived class's unit header row prints its base class's members (fix check 2); the comment wants its own only. Fix check 5: both have an `#if` in the declaration, the extra lines in the declaration cell | BACKLOG S3-33: fix built 2026-12-10 |
| SWE3-012 | 1 | an `#if` branch left out: its macro is off in our run and the comment wants it drawn (fix check 2) | setup: the build's -D flags (SWE3-017, build check) |
| SWE3-015 | 1 | section UH, not FD: a global's description prints N/A (fix check 2) | edit in the app (a global's `description` slot) |

The pattern check gave SWE3-001 21 points: these 15 and 6 with `return X()->X(X, X, X);`, typed
back as Out, but the V6 document has the 6 functions In (2026-12-07): fix check 2 confirms.

## To verify on V6

One check covers all seven, at the review site, on V6 made from develop with `--full`: an
incremental run keeps the old charts of functions whose code did not change (BACKLOG IN-7).

| Issue | What to check on the run |
|---|---|
| SWE3-008 | A `case` or `if` on a name from a header that is not found keeps both arrows |
| SWE3-012 | The log lists each branch drawn without its arrow (`branch missing: file:line function`): each one's cause — a macro that is off, a header not found, or a new pattern |
| SWE3-017 | Code under an `#if` that the build's `-D` flags turn on is there. Needs that commit's `compile_commands.json` |
| SWE3-025 | `DeleteSomething`, and methods that write their own members or through a pointer or reference parameter, are In (SWE3-UI-05 rows 3–4). Writes inside a macro, a whole-struct `=` (S3-21), calls that write (S3-22) and a `VOID` return (S3-23) are not covered yet |
| SWE3-028 | A virtual call reaches the overrides below it; the function is in the right unit's interface table |
| SWE3-026 | Calls through `->` appear in dynamic behaviour; the log lists every call not linked |
| SWE3-027 | A call through a function pointer reaches the functions stored in it |

## All issues

| Issue | Verdict | Problem | Fix or rule | Status |
|---|---|---|---|---|
| SWE3-001 | Defect | Class: writes to static members | `x++`, `this->s_x`, `obj.s_x` count as writes | verified |
| SWE3-002 | Defect | Class: access specifier | Access no longer decides public (SWE3-UI-01.3) | verified |
| SWE3-003 | Defect | Static diagram not sliced | Fitted to the page | verified |
| SWE3-004 | Defect | Orphan header's enum in every unit | Listed once, in one unit | verified |
| SWE3-005 | Defect | Orphan header's function counted as another unit's | The header belongs to its own unit | verified |
| SWE3-006 | Defect | Globals not in the unit headers | Listed | verified |
| SWE3-007 | Defect | Class: structs and classes missing | Struct, class and union listed | verified |
| SWE3-008 | Defect | Flowchart: a header not reached drops a branch | A `case` keeps its branch; an `if` on a name from that header keeps both arrows | to verify |
| SWE3-009 | Defect | Flowchart: steps in the JSON, not in the DOCX | Big charts drawn whole | verified |
| SWE3-010 | Defect | Flowchart: text cluttered | One label in the middle of the arrow, the constant only | verified |
| SWE3-011 | Defect | Flowchart: Return not joined to End | A `return` inside `{ }` ends its branch | verified |
| SWE3-012 | Defect | Flowchart: one side of a branch missing | 008 and an empty side fixed; the log lists any branch still drawn without its arrow. Workaround for a macro or header cause: the setup (macros file, include folder) | partly fixed; to verify |
| SWE3-013 | Defect | Flowchart: wrong value on a branch | Labels keep the code's numbers and constants | verified |
| SWE3-014 | Defect | Flowchart: both branches look the same | Different code, different labels | verified |
| SWE3-015 | Defect | Flowchart: wording should change | Reviewers correct it in the app; a corrections import is planned (BACKLOG RU-11) | partly fixed: edit in the app |
| SWE3-016 | Gap | A file with only types or macros gets no unit | Agree the rule, then build | no rule yet |
| SWE3-017 | Gap | Code under an `#if` that is off is missing | Each layer's macros start from the build's `-D` flags; a macros file wins on a name | to verify |
| SWE3-018 | Expected | Need a proper data dictionary | Data Range comes from the project's data dictionary (SWE3-UI-04) | as per rule |
| SWE3-019 | Expected | Public inline functions shown | Public = another unit calls it (SWE3-UI-01). Planned: Hide per function (BACKLOG WA-1) | partly fixed: Hide planned |
| SWE3-020 | Expected | Globals in both unit header and interface | Unit header lists all; interface the used ones | as per rule |
| SWE3-021 | Expected | A function no other unit calls is not shown | Not public (SWE3-UI-01); one whose address another unit stores is (SWE3-UI-01.2). Planned: Show per function (BACKLOG WA-1) | partly fixed: Show planned |
| SWE3-022 | Expected | Orphan header's enum in the wrong unit | Listed once, in the first unit that uses it (SWE3-UH-04) | as per rule |
| SWE3-023 | Expected | Enum in one component only | Same rule (SWE3-UH-04) | as per rule |
| SWE3-024 | Expected | Input name missing or incomplete | First parameter, else a global, else `<Function> input` (SWE3-FD-03); reviewers correct it in the app (BACKLOG RU-11) | partly fixed: edit in the app |
| SWE3-025 | Expected | Direction Out without a global write | SWE3-UI-05 rows 3–4 (SWE3_WIKI V2): writing its own member, or through a pointer or reference parameter, makes it In. Left: S3-21, S3-22, S3-23; planned: edit direction in the app (S3-20). SWE.4's half: S4-7 | partly fixed; to verify |
| SWE3-026 | Defect | Dynamic behaviour missing: calls through `->` | Pointer-field calls linked; every call not linked is logged | to verify |
| SWE3-027 | Defect | Indirect dispatch call not found | A call through a function pointer reaches what is stored in it (SWE3-UI-01.6, SWE3_WIKI V2) | to verify |
| SWE3-028 | To check | A function in the interface table of the unit that calls it; overrides | A virtual call reaches the method it names and the overrides below it | to verify |
| SWE3-029 | Expected | Interface lists only callers from the same component | Any other unit, of any component, gives a row (SWE3-UI-01) | as per rule |
| SWE3-030 | Defect | Dynamic behaviour: descriptions not by the LLM | Tried again, a second round, logged | verified |
| SWE3-031 | Expected | Protected global has no unit header row | Listed whatever its access (SWE3-UH-01.2); the example to check | as per rule |
| SWE3-032 | Incorrect observation | Observation already met in the document | — | as per rule |
