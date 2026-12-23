# Update, 10 Dec 2026

Short status for the director and manager.

## Summary

- **SWE.3:** 73 % at V6. Fixes built; expected about 76 % after the run on the review project.
  Rule decisions agreed informally; formal meeting around 15 Dec.
- **SWE.4:** 500+ comments grouped into 21 issues, all mapped. SWE.3 side fixed for 3 of 4.
  4 fixes to start.
- **Review tool:** in progress: finds the issues and computes the scores; next, automatic checks
  on every version (CI/CD).
- **AIThon:** to start.
- **V7:** 8 Jan, if the flow diagram review comes back by mid-December. Target 100 % = 84 %
  automated + 16 % with workarounds in the app.
- **Deployment:** from 27 Jan, about two weeks after V7, leaving time for the review team's check.

## Activities

1. Shared the SWE.3 fixes with the UFS team for review: done
2. Overall status document: SWE.3 part done (scores, decisions, every issue); SWE.4 issues mapped; one document for both: in progress
3. Rule-decisions meeting with the review team: informal done (9 Dec), formal around 15 Dec
4. SWE.4 V2 review: 500+ comments, grouped into 21 issues, all mapped; SWE.3 side fixed for 3 of 4; 4 SWE.4 fixes to start

## SWE.3

- V4 and V5 comments rechecked on V6 (203 points): 73 % right with no manual step, 77 % with
  workarounds in the app.
- Fixes built and tested: direction (writes the tool missed), unit header (2). Expected after the
  run on the review project (after 15 Dec): about 76 % (80 % with workarounds); then merge.
- If the review team agrees the 8 rule decisions: about 94 % automated, 99 % with workarounds.
- Flow diagrams: being reviewed on V6; their points are fixed in V7.

## SWE.4 V2 review: 500+ comments, grouped into 21 issues

| | Issues |
|---|---|
| With a SWE.3 side | 4: member writes 2, `#if` code 1, which functions get a spec 1 |
| SWE.3 side fixed | 3 of the 4, to verify on the run |
| New SWE.4 fixes (4 fixes) | 11 (one needs a rule first) |
| Decision with the review team | 2 (member variables in Preconditions and Expected Results) |
| To check | 3 |
| No change: as per rule, or no text | 3 |
| Setup question (build variant) | 1 |
| Test method not built yet | 1 |

"Didn't you fix SWE.4 already?" The earlier SWE.4 issues were fixed and shared. The review team
reviewed that version (V2): 500+ comments, grouped into 21 new issues; none comes from the shared fixes.
