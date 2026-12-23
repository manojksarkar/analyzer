# SWE.3 Software Detailed Design — Review status after V6

Status date: 2026-12-09 · 203 review points (SWE3_V4, SWE3_V5) · checked on V6 · V7 in progress, not released ·
every issue in detail: [STATUS_DETAILS.md](STATUS_DETAILS.md)

## Where we are

| Section | Review score | Right in V6 | With workarounds today |
|---|---|---|---|
| SD | 66 % | 79.1 % | 79.1 % |
| UH | 10 % | 58.9 % | 61.4 % |
| UI | 60 % | 68.4 % | 78.6 % |
| FD | not scored | 60.4 % | 70.8 % |
| DB | 90 % | 97.6 % | 97.6 % |
| **All** | **56.5 %** | **72.9 %** | **77.5 %** |

**V7 target: 100 % = 84 % automated + 16 % with workarounds in the app.** FD will be reviewed on V6; its points will be fixed and
shared in V7. Each decision below that is agreed moves points from the app to automated.
How: share = (100 % − review score) ÷ points · right = review score + share × points right ·
with workarounds = right + share × points with a workaround · All = the average of the five.

## The summary reviews and our answer

| Section | Summary review | Answer |
|---|---|---|
| SD | All var files/units to be considered, currently only one/some is considered | Decisions 4 and 7 |
| SD, UI | Static diagram needs to be updated as per updated interfaces | Already so: the arrows follow the interface rows and their direction |
| UH | Object variables are defined instead of global variables, need to check and update | An object at file scope is a global and is listed; a static member is declared in its class's row (as per rule); being checked: a class declared outside the component map |
| UI | Multiple interfaces are missed in interface tables | Decision 1 |
| UI | Interface direction to be verified: most are Out, but in code both In/Out | Decision 3; writes the tool missed: to be fixed in V7 |

## Decisions

| # | Decision | Rule | Issues | Points | Gain if agreed |
|---|---|---|---|---|---|
| 1 | A function gets an interface row and a flow diagram entry when another unit uses it. 34 of the 60 functions named are called by no other unit (entry points, interrupts, tasks, own-unit helpers). Else: Show per function | SWE3-UI-01 | 021, 019 | 34 | SD +2.6, UI +11.2, FD +18.8 |
| 2 | A global: always in the unit header; in the interface table when another unit uses it. Else: Hide per row | SWE3-UH-01, SWE3-UI-01 | 020 | 13 | UH +25.7, UI +1.4 |
| 3 | One direction per function: Out when it returns a value, else In when it writes; In/Out only for globals | SWE3-UI-05 | 001, 025 | 20 | — (to be closed by the V7 fix and Edit direction) |
| 4 | The unit diagram shows the units linked to this unit; every unit is in the component diagram. The 5 units the comments miss have no link to the unit. Else: V7 will show all | SWE3-SD-04 | 003 | 7 | SD +18.3 |
| 5 | Data Range from each layer's data dictionary: we draft it from the code; who fills in the real ranges, by when? | SWE3-UI-04 | 018 | 21 | UI +9.8 (counted as a workaround) |
| 6 | Close the 5 comments on the source code (not on the document) | — | 033 | 5 | FD +10.4 |
| 7 | Files with only types or macros (135; 130 in no unit header today): a unit of their own, or listed in a unit that uses them | none yet | 016 | — | — |
| 8 | Confirm the 13 points V6 already meets (evidence per point) | — | 032 | 13 | counted in V6 |

## Already planned, no decision needed

- **V7 fixes (in progress):** writes the tool missed (UI, 15 points); a derived class's row (UH).
- **V7 app (in progress):** Show / Hide per function and per global row; Edit direction; corrections carried into the next version.
- **Being checked:** where the classes of 3 static members are declared (UH); the 26 functions another unit reaches (UI); what the 5 DB points ask: they name none of the functions checked so far (DB).
