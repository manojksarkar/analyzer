# Review tool start folder

One block: copy it with the button at its top right. It copies only: the originals stay as they are.

```
REVIEW TOOL - ONE START FOLDER
Copy everything the review tool needs into one new folder. Copy only: never move, change or
delete an original. Run nothing except section_score.py, once, in the new folder.

Paths (fill in):
  Results folder of the SWE.3 status work:   <results folder>
  Issue list its last run used:              <path to issue_list.csv>
  Options of its last run:                   <--low, or none>
  Saved prompt files:                        <prompts folder, or none>
  Analyzer repository:                       <analyzer path>
  SWE.4 issue list and its context:          <path(s)>
  V6 SWE.3 documents:                        <V6 folder>
  Code under review:                         <code path>
  New folder (must not exist yet):           <new folder>

Make this layout in the new folder:
  folder/     a copy of the results folder: in/, work/, out/, section_score.py, every CSV.
              Leave out temporary and backup files.
  prompts/    a copy of the saved prompt files
  reference/  from the analyzer repository: docs/spec/REVIEW_TRIAGE_SPEC.md,
              docs/spec/SWE3_WIKI.md, docs/spec/SWE4_WIKI.md
              and a copy of the issue list its last run used, as issue_list.csv
  swe4/       a copy of the SWE.4 issue list and its context
  PATHS.txt   the V6 documents, the code under review and the analyzer repository:
              one per line, the path and what it is. Do not copy them.
  FILES.txt   every copied file, one per line: its path in the new folder, what it holds.

Then the expected results:
  Run section_score.py on the new folder's folder/, with reference/issue_list.csv and the
  options of its last run. Save the lines it prints, exactly, as expected.txt in the new folder.

Check: every original file has the same size and modified time as before.

Reply with only these lines, filling each _ :
COPIED: files _ | folders _
EXPECTED: lines _ | ALL A _ W _ C _
MISSING: _   (anything not found, or none)
ORIGINALS UNCHANGED: yes _ no _
```
