# Meeting examples

One prompt, in the same chat as the meeting sheet. For each row of the meeting page (the eight
decisions, the unit header review and the static diagram review) it picks 2 or 3 review points to
show in the meeting, and writes them to meeting_examples.csv in the results folder: open it there
during the meeting. Copy it with the button at its top right.

```
MEETING EXAMPLES - 2 OR 3 REVIEW POINTS TO SHOW FOR EACH MEETING ROW
Same chat as the meeting sheet. Read only. Run nothing. Write only meeting_examples.csv in the
results folder. No names from the code in the reply: review IDs only. Unsure: "to check".

Input: meeting_points.csv in the results folder (one row per review point: Section, ReviewID,
Document, Comment, IssueID, Status), and the V6 documents.

For each row below, pick at most the number of review points it says, by these rules:
- the clearest: a short comment about exactly this case, one issue only;
- from different documents when there is a choice;
- still open at V6 (Status not Fixed), except D7 and D8.

D1  SWE3-021, SWE3-019 (which functions get a row), 3 points: one function called only in its
    own unit, one called nowhere (an entry point, an interrupt, a task), one SWE3-019
D2  SWE3-020 (a global in both tables), 2 points: one in UH, one in UI
D3  SWE3-001, SWE3-025 (direction), 2 points: one write the tool missed (through a local
    pointer, or an address passed to a function), one function that returns a value and also
    writes (Out by the rule)
D4  SWE3-003 (units missing from the unit diagram), 2 points
D5  SWE3-018 (Data Range), 2 points: one NA for a type of the project, one the whole range of
    the C type where the comment wants the real limits
D6  SWE3-033 (comments on the code, not the document), 3 points: the clearest suggestions on
    how the code is written
D7  SWE3-016 (files with only types or macros), up to 2 points of any status; none: "none"
D8  SWE3-032 (already met in V6), 3 points: where V6 shows it most clearly
U1  SWE3-006 and SWE3-004 (the unit header review), 2 points: one of each
S1  SWE3-021 in SD (the static diagram review), 1 point

meeting_examples.csv columns: Row,ReviewID,Section,IssueID,Document,Why,InV6
  Why: one line, why this point shows the row best
  InV6: where to show it in the V6 document (section number and table or figure); for D8 the
  place that already meets the comment

Reply with only these lines, each _ a ReviewID:
D1: _ _ _
D2: _ _
D3: _ _
D4: _ _
D5: _ _
D6: _ _ _
D7: _ _
D8: _ _ _
U1: _ _
S1: _
```
