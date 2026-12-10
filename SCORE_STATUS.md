# Score and status

One block, in the same chat as status round 3 (done: its reply matched the results page).
Copy it with the button at its top right.

The current prompts, for the SWE.3 status chat. After their replies, the next ones replace them. Results so far: [STATUS.md](STATUS.md).

## The meeting sheet

For the SWE.3 meeting: per section, each issue with its review
points and our answer, to keep open in the meeting and fill in as it goes.

```
MEETING SHEET - PER SECTION, EACH ISSUE WITH ITS POINTS AND OUR ANSWER
Same results folder and chat as status round 3. Run nothing except the script below.
1. Save every line below the separator (the next line that starts with ===) as
   meeting_sheet.py in the results folder. It is our own script (Python 3, standard library). It runs no project code.
2. Run:  python meeting_sheet.py <results folder> <the issue_list.csv of status round 3>
   It reads checklist.csv and the issue list, and writes meeting_sheet.csv (one row per
   section and issue) and meeting_points.csv (one row per review point). Both have an empty
   InMeeting column, to fill in during the meeting.
3. Reply with exactly the 6 printed lines. If it fails, reply with the last line of the error.
=== meeting_sheet.py ===
"""The SWE.3 meeting sheet: per section, each issue with its review points and our answer.

Usage: python meeting_sheet.py <results folder> <issue_list.csv>
Reads <results folder>/checklist.csv and the issue list. Writes, in the results folder:
  meeting_sheet.csv   one row per section and issue: points, fixed, rest, status, V7, answer,
                      the Review IDs, and an empty InMeeting column to fill during the meeting
  meeting_points.csv  one row per review point, by section and Review ID, with its answer
Prints the reply lines. Python 3, standard library only.
"""
import csv
import os
import sys

SECTIONS = ["SD", "UH", "UI", "FD", "DB"]

# Issue: (status at V6, V7, the answer in one line)
ANSWERS = {
    "SWE3-001": ("Partly fixed", "fix + Edit direction",
                 "Static member writes are counted (x++, this->s, obj.s); writes through a local "
                 "pointer and through an address passed to a function: V7; the rest: Edit direction"),
    "SWE3-002": ("Fixed", "-", "Access no longer decides: used from another unit decides (UI-01)"),
    "SWE3-003": ("Partly fixed", "fix, being checked",
                 "Diagram fitted to the page; a unit missing from the unit diagram: a link the "
                 "tool does not see, being checked"),
    "SWE3-004": ("Partly fixed", "fix, being checked",
                 "Orphan header's enum listed once; a derived class showing its base's members: "
                 "being checked"),
    "SWE3-005": ("Fixed", "-", "The header belongs to its own unit"),
    "SWE3-006": ("Partly fixed", "fix, being checked",
                 "Globals listed; a static member defined in the .cpp: being checked"),
    "SWE3-007": ("Fixed", "-", "Struct, class and union listed"),
    "SWE3-008": ("To verify", "-",
                 "A case keeps its branch; an if on a name from that header keeps both arrows"),
    "SWE3-009": ("Fixed", "-", "Big flowcharts drawn whole"),
    "SWE3-010": ("Fixed", "-", "One label per arrow, the constant only"),
    "SWE3-011": ("Fixed", "-", "A return inside { } ends its branch"),
    "SWE3-012": ("Partly fixed", "setup",
                 "Empty branch fixed; a branch under an #if that is off: the build's macros"),
    "SWE3-013": ("Fixed", "-", "Labels keep the code's numbers and constants"),
    "SWE3-014": ("Fixed", "-", "Different code, different labels"),
    "SWE3-015": ("Partly fixed", "app edit",
                 "Wording is corrected in the app; corrections carried into the next version"),
    "SWE3-016": ("No rule yet", "decision",
                 "135 files hold only types or macros; 130 of them show in no unit header: "
                 "agree the rule"),
    "SWE3-017": ("To verify", "setup",
                 "All 16 -D flags of the build are in our run, with the same values: no build "
                 "macro is missing"),
    "SWE3-018": ("As per rule", "data dictionary",
                 "Data Range comes from the project's data dictionary (UI-04); proposal: "
                 "we draft it from the code, the project checks it once"),
    "SWE3-019": ("As per rule", "app Hide",
                 "The function is inline and called from another unit of its component: "
                 "public by UI-01; Hide in the app; proposal: one project setting"),
    "SWE3-020": ("As per rule", "-",
                 "The unit header lists every global; the interface the ones used (UH-01, UI-01); "
                 "proposal: one project setting"),
    "SWE3-021": ("As per rule", "app Show",
                 "Of 60 functions named, 34 no other unit calls (24 own unit, 10 nowhere: entry, "
                 "interrupt, task): UI-01, Show or one project setting; 26 another unit "
                 "reaches: being checked"),
    "SWE3-022": ("As per rule", "-", "Listed once, in the first unit that uses it (UH-04)"),
    "SWE3-023": ("As per rule", "-", "Same rule (UH-04)"),
    "SWE3-024": ("As per rule", "app edit",
                 "First parameter, else a global, else '<Function> input' (FD-03); corrected "
                 "in the app"),
    "SWE3-025": ("Partly fixed", "fix + Edit direction",
                 "Own member or pointer/reference parameter writes give In (UI-05 rows 3-4); "
                 "left: V7; the rest: Edit direction"),
    "SWE3-026": ("To verify", "being checked",
                 "Calls through -> appear; the 4 open: a function no other component calls has "
                 "no entry (DB-01), being checked"),
    "SWE3-027": ("To verify", "-",
                 "A call through a function pointer reaches what is stored in it (UI-01.6)"),
    "SWE3-028": ("To verify", "-", "A virtual call reaches the method and its overrides"),
    "SWE3-029": ("As per rule", "-", "Any other unit, of any component, gives a row (UI-01)"),
    "SWE3-030": ("Partly fixed", "being checked",
                 "Descriptions retried; the 1 open: a function no other component calls has no "
                 "entry (DB-01), being checked"),
    "SWE3-031": ("As per rule", "-", "Listed whatever its access (UH-01.2)"),
    "SWE3-032": ("Incorrect observation", "-", "Already in the document: show where"),
    "SWE3-033": ("Expected", "-",
                 "All 5 are comments on the source code, not on the document: to close"),
}


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cell(row, *names):
    for n in names:
        v = row.get(n)
        if v is not None:
            return " ".join(v.split())
    return ""


def main():
    folder, issue_list = sys.argv[1:3]
    issues = {cell(r, "Issue ID"): r for r in read(issue_list)}
    points = read(os.path.join(folder, "checklist.csv"))

    groups, per_point, other, no_answer = {}, [], 0, set()
    for p in points:
        sec = cell(p, "Section").upper()
        if sec not in SECTIONS:
            other += 1
            continue
        iid = cell(p, "IssueID")
        rid = cell(p, "ReviewID")
        fixed = cell(p, "Status").lower() == "fixed"
        g = groups.setdefault((sec, iid), {"fixed": [], "rest": []})
        g["fixed" if fixed else "rest"].append(rid)
        status, v7, answer = ANSWERS.get(iid, ("to check", "to check", "to check"))
        if iid not in ANSWERS:
            no_answer.add(iid or "(empty)")
        per_point.append([sec, rid, cell(p, "Document"), cell(p, "Comment"), iid,
                          "Fixed" if fixed else status, v7, answer, ""])

    order = {s: i for i, s in enumerate(SECTIONS)}
    sheet = []
    for (sec, iid), g in groups.items():
        status, v7, answer = ANSWERS.get(iid, ("to check", "to check", "to check"))
        info = issues.get(iid, {})
        n_f, n_r = len(g["fixed"]), len(g["rest"])
        sheet.append([sec, iid, cell(info, "Issue"), cell(info, "Verdict"), cell(info, "Rule ID"),
                      n_f + n_r, n_f, n_r, status, v7, answer,
                      " ".join(sorted(g["rest"])), " ".join(sorted(g["fixed"])), ""])
    sheet.sort(key=lambda r: (order[r[0]], -r[7], -r[5], r[1]))
    per_point.sort(key=lambda r: (order[r[0]], r[1]))

    with open(os.path.join(folder, "meeting_sheet.csv"), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Section", "IssueID", "Issue", "Verdict", "Rule", "Points", "Fixed", "Rest",
                    "Status", "V7", "Answer", "RestIDs", "FixedIDs", "InMeeting"])
        w.writerows(sheet)
    with open(os.path.join(folder, "meeting_points.csv"), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Section", "ReviewID", "Document", "Comment", "IssueID", "Status", "V7",
                    "Answer", "InMeeting"])
        w.writerows(per_point)

    for sec in SECTIONS:
        rows = [r for r in sheet if r[0] == sec]
        top = " ".join([f"{r[1][-3:]} {r[7]}" for r in rows if r[7]][:5])
        print(f"{sec}: issues {len(rows)} points {sum(r[5] for r in rows)} "
              f"fixed {sum(r[6] for r in rows)} rest {sum(r[7] for r in rows)} | {top or '-'}")
    print(f"NOANSWER: {' '.join(sorted(no_answer)) or 'none'}"
          + (f" | points in no section {other}" if other else ""))


if __name__ == "__main__":
    main()
```
