# Fix checks

One block, for a new chat. Copy it with the button at its top right.

The current check. Its answers go to the fix chat. After its reply, the next one replaces it.

## Boxes missing (SWE3-012)

```
FIX CHECK 6 - BOXES MISSING (SWE3-012)
New chat: everything is in this message. Read only. Run nothing. Unsure: "to check".
No names in the reply: counts only.
The analyzer draws each function's flowchart from libclang. A recent change carries on from the
next line after a clang error, so the branch now shows; some of its boxes are still missing.
Inputs: the V6 run log <path>; the code under review <path>; the V6 SWE.3 documents <folder>;
the SWE3-012 review points <path>; the analyzer repository <path>.

1. LOG: the number in "N branch(es) missing from the charts", and how many lines start
   "branch missing:".
2. BOXES: for each SWE3-012 point, and each "branch missing:" line (at most 20), the
   statements in the code that have no box in the chart. Their cause:
   if   under an #if / #ifdef that is off in the run
   err  a clang error on that line
   hdr  it uses a name from a header that was not found
   other
3. MACRO: for the "if" ones, the macro the #if tests:
   win  _WIN32, __WIN32__, WIN32, _WIN64 or _MSC_VER  |  other  |  mixed
4. WIN: in the code under review, how many lines test each of _WIN32, __WIN32__, WIN32,
   _WIN64, _MSC_VER in #if / #ifdef / #ifndef / defined().
5. CHANGE: in the analyzer repository, the file and function that carry on from the next
   line after an error (our code: names are fine here), or "not found".

Reply with only these lines, filling each _ :
LOG: branches _ | lines _
BOXES: points _ | missing _ | if _ err _ hdr _ other _
MACRO: win _ other _ mixed _
WIN: _WIN32 _ | __WIN32__ _ | WIN32 _ | _WIN64 _ | _MSC_VER _
CHANGE: _
```
