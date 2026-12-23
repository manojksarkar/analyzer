# Rule decisions — reviews SWE3_V4, SWE3_V5, and the SWE.4 review

The items for the final meetings with the review team. Rules: [SWE3_WIKI](../spec/SWE3_WIKI.md),
[SWE4_WIKI](../spec/SWE4_WIKI.md). Issues: [issue list](issue_list.csv). Status 2026-12-02.

## Agreed — SWE3_WIKI V2 (2026-12-01)

Not on the agenda again.

| Issue | Rule |
|---|---|
| SWE3-025 (rows 3–4) | A function is `In` when it writes its own member, or through a pointer or reference parameter (SWE3-UI-05.3, .4) |
| SWE3-027 | A call through a function pointer is a call (SWE3-UI-01.2, .5, .6) |
| — | A flowchart box leaves out comments and `#if` lines; a label keeps its box's code (SWE3-FD-02.2, .9) |
| — | A function gets a flow diagram entry when it is in the interface table (SWE3-FD-01.1); which functions are in the table is SWE3-UI-01 |

## For the final SWE.3 meeting

| Issue | Problem (review comment) | Proposal | Evidence to bring | Decision |
|---|---|---|---|---|
| SWE3-016 | A unit is made only for a file with at least one function or global; a file with only types or macros gets none | (a) such a file is its own unit: its types then show there, not in another unit (settles SWE3-022, -023 for such files); or (b) as today, its types are listed in a unit that uses them | 2026-12-09: 135 such files; 130 show in no unit header, 2 have types in one; 3 hold a function or global under an `#if` that is off | |
| SWE3-017 | Code under an `#if` whose macro is off in our run is missing | Confirm: each layer's macros start from its build's `-D` flags (`compile_commands.json` of that exact commit); a macros file wins on a name (already in SWE3_WIKI's inputs) | 2026-12-09: all 16 `-D` flags of the build are in our run (6888 names), same values; none missing | |
| S3-22 (SWE3-025's rest) | A call that writes: `memset` / `memcpy` into a variable, a method on a member object (`m_list.clear()`), a variable passed to a function that writes it (`fill(m_x)`) | (a) it makes the function `In`, as a write does; or (b) no, and the direction is corrected in the app | how often each kind occurs | **(a), decided 2026-12-07**: a call that writes is a write, so the function is `In`; built for SWE.3 direction and SWE.4 inputs alike |
| SWE3-029 | The interface table lists only functions called from another unit of the same component | Wording only: "another unit, of this component or another" (SWE3-UI-01.2 already says any) | — | |
| SWE3-031 | A protected global, recorded private, gets no row in the unit header | A class's static member is in its class's row (expected); a plain global missing is a Defect | 2026-12-09: no review point names one (0 points): off the agenda | |
| SWE3-019, -021 | An inline public function is shown; a function no other unit calls is not | The rule stays (SWE3-UI-01); a reviewer sets Show or Hide per function in the app (BACKLOG WA-1). A function whose address another unit stores is already public (SWE3-UI-01.2) | 2026-12-09: SWE3-019 1 function, inline, called from another unit of its component (public by the rule). SWE3-021 60 functions: own unit only 24, called nowhere 10 (entry, interrupt, task), another unit of the same component 24, address stored by another unit 2; whether the 26 have a row in V6: evidence 2 | |
| SWE3-019, -020, -021 (S3-29) | The reviewers want other functions in the interface table and flow diagrams, and globals used by other units in one table only | One project setting per disputed rule, so the tool follows the reviewers' choice for every function and every version: an interface row and a flow diagram entry for functions used from another unit / from another component / every non-static one; a global used by other units in both tables / the interface only. Default = today's rule; Show / Hide in the app stays for one-off exceptions | UI 26, FD 9, UH 10 points at V6; how each function is reached (evidence E4) | |
| SWE3-018 (S3-30) | Data Range needs a proper data dictionary | A draft data dictionary from the code: each interface-table type with the range the tool derives, and the types it cannot range; the project checks it once and loads it as its data dictionary | 21 UI points at V6 | |

## For the final SWE.4 meeting

| Issue | Problem | Rule today | Proposal | Decision |
|---|---|---|---|---|
| SWE3-025 (SWE.4 half) | Precondition, Input and Expected Results leave out a method's member variables | SWE4_WIKI: globals only | A method's member variables listed like globals (BACKLOG S4-7) | |
| SWE.4 review | 30+ comments, to sort by cause into `SWE4-NNN` issues | — | after the sort | |

## No change — the rule answers it

| Issue | Problem (review comment) | Rule |
|---|---|---|
| SWE3-018 | Need a proper data dictionary | SWE3-UI-04: Data Range comes from the project's data dictionary |
| SWE3-020 | Global variables are in both the unit header and the interface table | SWE3-UH-01 lists every symbol; SWE3-UI-01 lists the ones another unit uses |
| SWE3-022 | An orphan header's enum appears in the wrong single unit | SWE3-UH-04: listed once, in the first unit that uses it. Depends on SWE3-016 when the header has a source file |
| SWE3-023 | An enum appears in one component only | SWE3-UH-04. Depends on SWE3-016 when the header has a source file |
| SWE3-024 | An input name is missing or incomplete | SWE3-FD-03: first parameter; else a global; else `<Function> input`. A reviewer corrects the name in the app |
| SWE3-032 | Observation already met in the document | — |
