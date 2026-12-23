# SWE.3 Software Detailed Design — Review status after V6: details

The meeting page: [STATUS.md](STATUS.md) · Status date: 2026-12-09 · Reviews covered: SWE3_V4 and SWE3_V5 (203 review points) · Checked on: V6 · V7: in progress, not released

## Summary

| Review score | Right in V6 | With workarounds today | With the rules agreed | V7 target |
|---|---|---|---|---|
| 56.5 % | 72.9 % | **77.5 %** | about 95 % | 84 % automated + 16 % with workarounds in the app |

Per section: **share** = (100 % − review score) ÷ points · **Right in V6** = review score +
share × points right · **Accuracy** = Right in V6 + share × points with a workaround. All
sections = the average of the five ([details](#how-the-figures-are-calculated)).

## Results per section

| Section | Review score | Points | Right in V6 | Workaround today | Accuracy | Planned function | Tool change or rule decision |
|---|---|---|---|---|---|---|---|
| SD Static diagram | 66 % | 13 | 79.1 % | 0 % | 79.1 % | 1 | 7 |
| UH Unit header | 10 % | 35 | 58.9 % | 2.6 % | 61.4 % | 10 | 5 |
| UI Unit interface | 60 % | 86 | 68.4 % | 10.2 % | 78.6 % | 46 | 0 |
| FD Flow diagram | not scored | 48 | 60.4 % | 10.4 % | 70.8 % | 9 | 5 |
| DB Dynamic behaviour | 90 % | 21 | 97.6 % | 0 % | 97.6 % | 0 | 5 |
| **All** | **56.5 %** | **203** | **72.9 %** | **4.6 %** | **77.5 %** | **66** | **22** |

Points by status: 87 right in V6 (fixed, or already as requested), 28 with a workaround today,
66 need a planned function, 22 need a change in the tool or a rule decision.

## The review's summary, per section

One summary review can cover several issues.

| Section | Review score | Summary review | Issues | Rules | Our answer |
|---|---|---|---|---|---|
| SD | 66 % | All var files/units to be considered, currently only one/some is considered | SWE3-003, SWE3-016 | SWE3-SD-01, SWE3-SD-04; SWE3-016: none yet | All units are in the component diagram; the unit diagram shows the linked ones: agree, or V7 will show all. A file with only types or macros is no unit: no rule yet, to agree |
| | | Static diagram needs to be updated as per updated interfaces | SWE3-021, SWE3-001 | SWE3-SD-03 | The arrows follow the interface rows and their direction, so they change with the interfaces |
| UH | 10 % | Object variables are defined instead of global variables, need to check and update | SWE3-006, SWE3-004 | SWE3-UH-01, SWE3-UH-02 | An object at file scope is a global and is listed. A static member is declared in its class's row, as per rule (being checked: a class declared outside the component map). A derived class's row shows its base class's members (to be fixed in V7) |
| UI | 60 % | Multiple interfaces are missed in interface tables | SWE3-021, SWE3-027, SWE3-028, SWE3-029 | SWE3-UI-01 | A function gets a row when another unit uses it, of any component: of 60 named, 34 no other unit calls (agree, or Show); 26 being checked. Calls through a function pointer and virtual calls give rows since V6 (to verify) |
| | | Interface direction needs to be verified: most interfaces are Out, but in code both In/Out | SWE3-001, SWE3-025 | SWE3-UI-05 | One direction per function: Out when it returns a value, else In when it writes; In/Out is for globals. Writes the tool missed: to be fixed in V7; the rest: Edit direction |
| | | Static diagram needs to be updated as per updated interfaces | as in SD | as in SD | As in SD |
| | | All var files/units needs to be considered, currently only one/some is considered | as in SD | as in SD | As in SD |
| FD | not scored | | | | |
| DB | 90 % | | | | |

## From V6 to 100 %, per section

Each section's points still open, by issue, and what closes each. Every row adds its share of the
section; all rows together bring the section to 100 %. When: **now** = a workaround available
today · **V7** = a fix in the tool · **V7 app** = a planned app function (Show / Hide, Edit
direction) · **meeting** = a decision to take together. Under each table: what to agree in
the meeting, what is still being checked, and the section's figure once it is agreed. Figures
rounded.

### SD Static diagram: 79.1 % → 100 %

| Issue | Rule | Point | Points | Our answer | Adds |
|---|---|---|---|---|---|
| SWE3-003 | SWE3-SD-01, SWE3-SD-04 | Show all units, not only some | 7 | All units are in the component diagram; the unit diagram shows the linked ones. The 5 units the comments miss have no link to the unit: no call, no global, no type. Agree, or V7 will show all | 18.3 % |
| SWE3-021 | SWE3-UI-01 | The diagram to follow the updated interfaces | 1 | The arrows follow the interface rows: agree which functions get a row | 2.6 % |

Slicing (SWE3-003, V4): done.

### UH Unit header: 58.9 % → 100 %

| Issue | Rule | Point | Points | Our answer | Adds |
|---|---|---|---|---|---|
| SWE3-020 | SWE3-UH-01, SWE3-UI-01 | Globals in both the unit header and the interface table | 10 | As per rule: the unit header lists every global, the interface table the ones other units use. Agree, or Hide per row | 25.7 % |
| SWE3-006 | SWE3-UH-01 | Object variables listed instead of globals | 3 | An object at file scope is a global and is listed; a static member defined outside its class (`T C::s = v;`) is declared in its class's row, as per rule. Being checked: a class declared outside the component map (then a fix) | 7.7 % |
| SWE3-004 | SWE3-UH-02 | A derived class's row shows its base class's members | 2 | To be fixed in V7 | 5.1 % |
| SWE3-015 | SWE3-UH-03 | A global's description shows N/A | 1 | Edit the text in the app (now) | 2.6 % |

Files with only types or macros (SWE3-016): no rule yet, to agree.

### UI Unit interface: 68.4 % → 100 %

| Issue | Rule | Point | Points | Our answer | Adds |
|---|---|---|---|---|---|
| SWE3-021 | SWE3-UI-01 | Interfaces missing from the tables | 23 | A function gets a row when another unit uses it. Of the 60 functions named, 34 no other unit calls (entry points, interrupts, tasks, own-unit helpers): agree, or Show. 26 another unit reaches: being checked, a fix if a row is missing | 10.7 % |
| SWE3-018 | SWE3-UI-04 | Data Range empty or not as expected | 21 | Ranges come from the layer's data dictionary: the project fills in the real ranges once ([how](#data-ranges-how-the-data-dictionary-is-made)) | 9.8 % |
| SWE3-001 | SWE3-UI-05 | Direction mostly Out; In/Out in the code | 20 | One direction per function: Out when it returns a value, else In when it writes; In/Out is for globals. Writes the tool missed: to be fixed in V7 (15); the rest: Edit direction (5) | 9.3 % |
| SWE3-020 | SWE3-UH-01, SWE3-UI-01 | Globals in both the unit header and the interface table | 3 | As in UH | 1.4 % |
| SWE3-019 | SWE3-UI-01 | An inline function another unit calls is shown | 1 | As per rule: agree, or Hide | 0.5 % |

### FD Flow diagram: 60.4 % → 100 %

| Issue | Rule | Points | Open | Closes by | When | Adds |
|---|---|---|---|---|---|---|
| SWE3-021 | SWE3-FD-01 | 8 | No flow diagram entry for a function with no interface row | Follows the interface table, as in UI | V7 app, meeting | 16.7 % |
| SWE3-033 | - | 5 | Comments on the source code, not on the document | Closed by the review team: no document change can answer them | meeting | 10.4 % |
| SWE3-024 | SWE3-FD-03 | 4 | Input and output names | Edit the text in the app | now | 8.3 % |
| SWE3-012 | SWE3-FD-02 | 1 | A branch under an `#if` that is off in the build | The macro in the project's macros file | now | 2.1 % |
| SWE3-019 | SWE3-UI-01 | 1 | As in UI | Hide | V7 app | 2.1 % |

- **To agree:** SWE3-033, close the 5 comments on the source code. SWE3-FD-03 (SWE3-024),
  input and output names: the first parameter, else a global, else `<Function> input`;
  corrected in the app meanwhile. The entries follow SWE3-UI-01, as SWE3-FD-01 already says.
- **Being checked:** SWE3-012, the macro behind the `#if` is not among the build's -D flags: is
  that branch on in the project's build, and with which value? To ask the project.
- **If agreed:** 100 % (SWE3-024 and SWE3-012 by their workarounds).

### DB Dynamic behaviour: 97.6 % → 100 %

| Issue | Rule | Points | Open | Closes by | When | Adds |
|---|---|---|---|---|---|---|
| SWE3-026, SWE3-030 | SWE3-DB-01 | 5 | A dynamic behaviour entry missing | To check: what the comments ask | to check | 2.4 % |

- **To agree:** nothing new: SWE3-DB-01 gives an entry only to a function that a function in
  another component calls.
- **Being checked:** SWE3-026 and SWE3-030: the 5 comments name none of the functions checked so
  far. What they ask is still to check; until then the 5 points count as open.
- **If agreed:** 97.6 %; 100 % once the check closes the 5 points.

### All sections

- **To agree:** the 13 points where V6 already shows what the comment asks for: the evidence
  is shown per point. Macros (SWE3-017): each layer's macros start from its build's -D flags,
  and a macros file wins on a name; checked: all 16 -D flags of the build are in our run, with
  the same values.
- **If agreed:** SD 100 %, UH 87.1 %, UI 91.2 %, FD 100 %, DB 97.6 %: **about 95 %** overall.
  The rest comes from the fixes (SWE3-004, -006, -001), Edit direction and the check of
  SWE3-026 and SWE3-030.

## Data ranges: how the data dictionary is made

The tool finds a range by itself for a basic type (`uint8_t` → `0-0xFF`), a typedef of one, and
an enum (its lowest to its highest value). Pointers, structs, unions and floats are `NA` on
purpose (SWE3-UI-04). The code cannot tell a type's real limits (a page index declared
`uint16_t` that only goes up to 4095): that is what the data dictionary holds. One file per
layer, one row per type with its range; a range in the file wins over the one the tool finds.

| Step | What | Who | When |
|---|---|---|---|
| 1 | Sort the 21 points: a project type with no range, the whole range of its C type where the real limits are wanted, or `NA` on purpose; and whether the V6 run used a data dictionary | us | before the meeting |
| 2 | Draft: every type in the V6 interface tables, with the range V6 shows and how many rows use it; the ones without a range first | us | after the meeting |
| 3 | Fill in the real range of each type in the draft, once | the project | before the V7 run |
| 4 | Check the file and name it as each layer's data dictionary | us | the V7 run |
| 5 | Later versions reuse it; a new type is one more row | us; a new type: the project | every version |

## Workarounds

| Need | Workaround | Available |
|---|---|---|
| Correct wording: descriptions, flowchart labels, input and output names | Edit text in the web app; kept in the next version | Now |
| Missing or wrong data ranges | The real ranges in the layer's data dictionary, used by the next run ([how](#data-ranges-how-the-data-dictionary-is-made)) | Now |
| Show or hide a function | Hide removes its interface row, flow diagram entry and flowchart, dynamic behaviour entry and unit diagram arrows; Show adds its interface row and flow diagram entry, without arrows or a dynamic behaviour entry | Planned |
| A global listed where it is not wanted | Hide per row | Planned |
| A direction In / Out to change | Edit direction | Planned |
| Corrections kept in the next version | Corrections made in V6 to be brought into V7 | Planned |

No workaround, fixed in the tool only: a missing unit or arrow in the unit diagram, the structure of a flowchart (its boxes and branches; the labels can be edited), a unit header declaration, a missing dynamic behaviour entry.

## V7 target

The target: 84 % automated + 16 % with workarounds in the app; FD will be reviewed on V6; its points will be fixed and shared in V7.
Counted so far, from the fixes already decided for V7 only:

| Section | V6 | V7 expected | V7 expected with Show / Hide and Edit direction |
|---|---|---|---|
| SD | 79 % | 79 % | 79 % |
| UH | 61 % | 61 % | 61 % |
| UI | 78 % | 80 % | 90 % |
| FD | 70 % | 70 % | 89 % |
| DB | 97 % | 97 % | 97 % |
| **All** | **77 %** | **77 %** | **83 %** |

The last column does not count the data ranges: UI is 90 % without a complete data dictionary,
100 % with it.

Fixes decided for V7: a variable passed to a function that writes it counts as written (UI).
Static members (UH) are being checked. Writes through a local pointer and
the other open points are being analysed and are not counted yet. The V7 figures cover the same
203 points; components reviewed for the first time in V7 are not included.

## How the figures are calculated

- Each section's review score is the review team's. The points of SWE3_V4 and SWE3_V5 are pooled
  per section; the overall figure is the plain average of the five sections.
- Each point carries an equal share of its section's missing score:
  share = (100 % − review score) ÷ points in the section.
- **Right in V6** = review score + share × (points fixed in V6, or already as requested).
- **Workaround today** = share × (points a workaround available today resolves).
- **Accuracy** = Right in V6 + Workaround today. Target: 100 %.
- FD has no review score: its figures are the share of its points, out of 100 %.
- Every point of a section weighs the same: an assumption, as the review score does not say how
  it splits per point.

Example, UH: review score 10 %, 35 points, so each point is worth (100 % − 10 %) ÷ 35 = 2.6 %.
19 points are right in V6 (7 fixed, 12 already as requested): 10 % + 19 × 2.6 % = **58.9 %**.
1 point has a workaround today: + 2.6 % = **61.4 %** accuracy.
