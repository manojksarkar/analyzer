# SWE.4 issues

One block: copy it with the button at its top right.

The current prompt, for a new chat. After its reply, the next one replaces it.

## Map the SWE.4 issue list

```
SWE4 MAPPING - THE EXISTING SWE.4 ISSUE LIST, WITH SAFE EXAMPLES
New chat: everything you need is in this message.

What this is: the analyzer writes SWE.4 unit test specifications from C++ code, from the same
model as the SWE.3 design documents (flowcharts, In/Out, globals read and written, calls). The
SWE.4 review comments are already sorted and categorized. Goal: map each issue - to SWE.3,
to a fix, to a verdict - so we know which SWE.4 issues need a SWE.3 fix too; and give each
issue an example that holds no code under review, so the list can be shared.

Rules: read only. Do not build, compile or run anything. Never copy project code: no name and
no line of the code under review in any file you write or in the reply. Keep the documents'
own IDs and categories; do not sort again. Unsure: "to check" in Note.

Inputs:
  SWE.4 issues: the root-cause documents in <folder> (there is no list file yet)
  SWE.3 issue list: <status folder>\issue_list.csv
  Rules: docs/spec/SWE4_WIKI.md, docs/spec/SWE3_WIKI.md
  The newest SWE.4 documents: <folder>
  The sample project: <analyzer folder>\SampleCppProject (public: its names may be used)

Fixes already known (use the code in Fix):
  F1 a typedef pointer parameter is a pointer: an Input, its update in Expected Results (built)
  F2 a method's member variables listed like globals in Precondition, Input, Expected Results
     (to decide in the SWE.4 meeting)
  F3 direction and writes: a write through a local pointer, a call that writes (memset, memcpy,
     a method on a member, an address passed to a function that writes it), a whole-struct =,
     a VOID return - one fix for SWE.3 direction and SWE.4 inputs
  F4 UT export: a typedef pointer is a pointer
  F5 a mock's write-back when the local's typedef name differs from the parameter's
  F6 a pointer typedef from an outside header (SDK, compiler)
  F7 a SWE.3 flowchart fix: the Test Steps follow the flowchart
  F8 planned app functions: Show / Hide a function, Edit direction

First write swe4_issue_list.csv in <results folder>: the issues as the root-cause documents
give them, one row per issue:
  IssueID,Points,Issue,Category,Source
  IssueID and Category: the documents' own; an issue with no ID gets SWE4-NNN, in the order the
  documents give them. Issue: at most 12 words, in general terms. Source: the document and its
  section. Similar issues stay apart, as the documents have them.

Then write swe4_examples.md in <results folder>: for each issue, one example of the same case,
replacing the documents' own examples:
  1. Look in the sample project for a function with the same shape. Found: write
     "Sample: <file> <function>".
  2. Not found: a generic C/C++ example, at most 5 lines, made-up names only (f, g, T, P_T,
     s_x, m_x, N), the shape only. Write "Generic:" and the example in a code block.
  Then two lines, in general terms: "Shows now: ..." and "Should show: ...".
  One block per issue, headed "### <IssueID> <Issue>".

Then write swe4_mapping.csv in <results folder>, one row per issue of swe4_issue_list.csv:
  IssueID,Points,Area,Cause,SWE3Issue,SWE3Change,Fix,Verdict,Newest,Example,Note
  Area: Precondition | Input | Test Steps | Expected Results | Table B | other
  Cause: flowchart | direction | member variable | typedef pointer | global | mock | rule |
    LLM text | other
  SWE3Issue: the SWE3-NNN ID with the same root cause, else none
  SWE3Change: yes when the fix changes the SWE.3 document too; no when only SWE.4 changes
  Fix: F1..F8 | new | rule | none
  Verdict: Defect | Gap | Expected | Incorrect observation
  Newest: still | fixed | no newer document (the issue in the newest SWE.4 document)
  Example: sample <file> <function> | generic

Reply with only these lines, filling each _ (counts of issues; points in brackets):
ALL: issues _ (_) | own ID _ SWE4-NNN _ | defect _ gap _ expected _ io _ check _
SWE3: change yes _ (_) no _ (_) | with a SWE3 issue _ none _
FIX: F1 _ F2 _ F3 _ F4 _ F5 _ F6 _ F7 _ F8 _ new _ rule _ none _
NEWEST: still _ fixed _ nodoc _ | EX: sample _ generic _
TOP: one line per issue with Fix new or SWE3Change yes, most points first, at most 5 lines:
    <ID> points fix SWE3-NNN or none | sample <file> <function> or generic
```
