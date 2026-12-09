# Logic for SWE.4 Unit Test Specification (V1)

**Contents:** [What is produced](#what-is-produced) · [Who gets a spec](#who-gets-a-spec) ·
[Table A](#table-a--the-test-content) · [Table B](#table-b--the-metadata) ·
[Worked example](#worked-example) · [Dynamic Behaviour test specs](#dynamic-behaviour-test-specs)

---

## What is produced

One `Software Unit Test Specification` document per group, generated from the parsed source code and the
SWE.3 detailed design. Specifications only — no runnable test code, nothing is executed.

```
1  Introduction
2  Software Unit Test Specification
   2.N  <Component>
        2.N.X  <Unit>
               <one spec per function: Table A + Table B>
        Dynamic Behaviour test specs  (only when the component has dynamic behaviour)
3  Code Metric, Coding Rule, Test Coverage
Appendix A  Reference
```

---

## Who gets a spec

- Every function that appears in the SWE.3 detailed design gets a spec. That is every function
  something in another unit uses, whatever it is marked — see SWE3_WIKI, SWE3-UI-01.
- A function is named by its qualified name. Overloads share one, so each carries its parameter
  types in its heading — `Unit-FtlRead(Lba_t)`, `Unit-FtlRead(Lba_t, uint32_t)` — as in SWE.3.
- **Except public functions defined in a header.** The criterion is where the definition sits, not the
  `inline` keyword — which is never read. A function marked `inline` but defined in a `.cpp` is an ordinary
  unit function and does get a spec. Header-defined functions get no spec of their own; they are covered
  through the functions **of their own unit** that call them. A caller in another unit mocks them instead
  (see Precondition), so one with no caller in its own unit is covered nowhere. Known gap — closing it
  means giving them a spec, which this section rules out.
- **To confirm with the client:** whether the rule is meant to read as written above (header-defined) or as
  the `inline` keyword. The two differ only for a function marked `inline` inside a `.cpp`, which is
  specced today.

---

## Table A — the test content

One header row and **one data row per function**, six columns.

**Numbering.** Precondition, Input, Test Steps and Expected Results are all numbered lists — `1)`, `2)`,
`3)`. Only **Test Steps** nests, because it follows the control flow, and its levels **alternate numeric and
alphabetic** — `2.a)`, `2.a.3)`, `2.a.3.d)` — which stays readable at depth where `2.1.3.4)` does not. An
alphabetic level carries past `z` the spreadsheet way (`z`, `aa`, `ab`). The other three lists stay flat —
where an entry has several values, they are separated by commas on the same line.

### Eval. Equipment Name

- Can be taken as input from the user; default `Emulator`.

### Precondition

- A callee is **mocked** when either holds: it **has a spec of its own**, or it belongs to a **different unit**
  than the function under test. This is a *unit* test spec, not an integration test spec — nothing outside the
  unit under test may execute, whether or not a spec covers it elsewhere.
- Only a callee that is **this unit's own and has no spec** runs inline — a same-unit private helper, or a
  same-unit inline public function. It must execute, or its branches are exercised nowhere and coverage could
  never reach 100%.
- A unit is a **path, not a file**: `Foo.h` and `Foo.cpp` are one unit, and a header with no `.cpp` beside it is
  a unit of its own. So an inline public function counts as this unit's code only when it sits in this unit's
  own header; from any other header it is mocked, however many units include it.
- A stub does not execute, so nothing it calls is mocked either — a callee reached **only** through a mock is
  not this spec's concern. Only callees reached through the code that really runs are listed.
- Library calls that cannot be named are left out.
- Every parameter is listed, with its type.
- Every global the function reads or writes is listed — including through inlined private helpers — as
  `type variable` only. No direction, no range, no value.
- Local variables never appear.
- Three entries: `1)` mock functions, `2)` parameters, `3)` globals — each a comma-separated list.
- Nothing to list → `None`.

### Input

- **Input is the Precondition, plus more.** Every Precondition item the function reads appears here with its
  range — parameters, globals that are read, and mocks that return a value. Precondition names them; Input
  gives them their ranges.
- **Plus anything else a decision depends on** that Precondition does not name — a value a mock writes back
  through a pointer, a struct field. Written the same way, one entry each.
- **Excluded:** out-parameters, write-only globals, and `void` mocks. They have no value to set — they are
  outputs, and belong in Expected Results.
- **A pointer named through a typedef is a pointer.** `P_Node p`, with `typedef Node* P_Node;`, counts as
  `Node* p`: an out-parameter, so it belongs in Expected Results, not Input. A typedef of a pointer to
  `const` (`typedef const Node* PC_Node;`) stays an Input. Only a typedef in the project's own code is
  followed: one from an outside header (SDK, compiler) is read as written, so it stays an Input.
- Each entry is written `type variable[start value-end value]`, a mock as `type name()[start value-end value]`.
- A type with no meaningful range, such as a pointer or a struct, is written without brackets.
- **No descriptions.** The entry is the typed input and its range, nothing else.
- Nothing read → `VOID`.

### Test Steps

A numbered transcription of the function's flowchart, in flow order — sentences describing the run, not
copied source. Derived deterministically from the statement and the callee signatures: no LLM, so two runs on
unchanged input read identically.

**Shape and numbering**

- **One step per flowchart node**, not per source line. Consecutive plain statements group into one node (up
  to 5 statements or 10 lines); anything that alters control flow always gets its own.
- Legs sub-number `2.a) True: …` / `2.b) False: …`, levels alternating numeric and alphabetic —
  `2`, `2.a`, `2.a.3`, `2.a.3.b`.
- A leg holding one step is written inline after its label; a longer leg puts the label on its own line and
  numbers its steps beneath it.
- Every `return` is its own step, so Expected Results can point at it. The transcription ends where the
  function exits — no closing "verify the result" step.
- A `case X:` whose `X` comes from a header that could not be found keeps its steps, under `case X`
  like any other case: the label is read from the source text (SWE3_WIKI, SWE3-FD-02).

**Jumps**

A bare `goto done.` says the flow moves, but not where. Both ends name the label.

| Source | Step |
|---|---|
| `goto done;` | Go to `done` label in step 3. |
| `goto done;`, target is the next step | Continue to `done` label in step 3. |
| `done: return status;` | `done:` Return status. |

- The label leads — it is what the tester matches in the code. The step number is where the flow goes.
- `Continue to` when the target is the next step: nothing is skipped.
- A label takes no step of its own; it prefixes the statement it labels.
- An empty leg says where the block resumes — *"False: continue to step 3."*, not a bare *"continue."*
- Jumps resolve only after the whole function is numbered: a `goto` points forward.

**Wording — a callee that runs for real**

| Source | Step |
|---|---|
| `int status = 0;` | Set `status` to 0. |
| `gErrCount++;` | Increment `gErrCount` by one. |
| `*ppnOut = e.ppn;` | Set `ppnOut` to `e.ppn`. |
| `int clipped = utilClip(v, -max, max);` | Call function `utilClip()` with `v`, `-max`, `max`, storing the result in `clipped`. |
| `break;` | Exit the loop. — or *Exit the switch.* when it leaves a `switch` |

`utilClip` is a same-unit helper, so it genuinely executes (see [Precondition](#precondition)): it is named
and described, but there is no stub to set.

**Wording — a callee that is mocked**

The tester never makes that call. The step says what they *do* control, chosen by what the returned value is
used for.

| Source | Step |
|---|---|
| `int sum = libAdd(a, b);` | Update `sum` by mocking function `libAdd()`. |
| `int sum = libAdd(a, b);`<br>`int product = libMultiply(sum, c);` | Update `sum`, `product` by mocking function `libAdd()`, `libMultiply()`. |
| `int r = Foo(a, &b);` | Update `r`, `b` by mocking function `Foo()`. |
| `return libAdd(x, y);` | Expect return value from the return of mock function `libAdd()` with `x`, `y` inputs. |
| `if (FilReadPage(i, &e) != 0)` | Derive value to return of mock function `FilReadPage()` with `i`, setting `e` and check it is not equal to 0. |
| `FilReadPage(i, &e);` | Mock function `FilReadPage()` with `i`, setting `e`. |
| `HilNotify(ERR_RANGE);` | Mock function `HilNotify()` with `ERR_RANGE`. |

- **`with` is inputs, `setting` is outputs**, and the side is read off the **callee's signature**, never the
  call text: `&e` is a slot the stub fills, not a value the tester supplies. `const T*` and function-pointer
  parameters are inputs. A typedef of a pointer counts as the pointer it names. A `T*` the callee only reads is still misread as an output — the same weakness the
  spec's own out-parameter rule has.
- **Several mocks in one step pair by position**, so the two lists stay in source order and must be the same
  length. If one of them names no variable, each mock takes its own clause instead:
  *Update `sum` by mocking function `libAdd()`; mock function `HilNotify()` with `ERR`.*
- **A check mirrors the source condition exactly**, never a friendlier inversion — `!= 0` reads *"is not equal
  to 0"*, so its `True` leg is the one the code takes when the call fails.
- **Every function name appears**: the function under test, every mock, every inlined helper.

### Expected Results

- Each entry is an assertion, written `Successfully …`, and **names the step it comes from** —
  `Successfully returned <value> in step 2`.
- `1)` is always the mocks: `Successfully called mock functions <names>`.
- **Every return in the function gets its own entry** — one per exit, not one range covering them all.
- Then one entry per out-parameter written and per global written, with its range in brackets,
  `[lower-upper]`, the same way Input writes them.
- A variable handed to a call that writes it counts as written (`memset(&g_x, 0, n)`, a pointer
  parameter passed to a helper that writes it, `g_list.clear()` when `clear` writes the list), when that
  call runs in the test: a library function or a helper of the same unit. A mocked function does not
  run, so what it would write is not listed.
- Nothing changes → say so explicitly.

### Test Platform

- Can be taken as input from the user; default `VectorCAST` for now.

---

## Table B — the metadata

One Table B per function, in a vertical form layout.

- **Test Case ID** — derived from the function's interface ID (`TC_<interfaceId>`), falling back to the
  qualified function name when it has no interface entry. One ID per function.
- **Priority** — from configuration; default `Medium`.
- **Test Environment** — from configuration; default `Emulator`.
- **Test Case Generation Method** — fixed at `Analysis of Requirements`: cases are derived from the unit's
  specified behaviour (signature, SWE.3 design, return and out-parameters). Not configurable.
- **Alias Test ID · Risk · Test Method · Linked Work Items** — left as `-`. These link to requirements, and
  there is no requirements source available yet (Polarion / SWE.1).

Eval. Equipment Name, Test Platform and Test Environment are three independent fields, each set separately.

---

## Worked example

One function chosen to exercise almost every rule at once — an inlined private helper, two mocked cross-unit
callees, globals of all three directions, a loop, a switch with a default, an out-parameter, and five return
paths.

```c
// ---- unit FtlMap.cpp ----
static uint16_t gEntryCount = 64;             // read
static uint32_t gLastLba    = 0;              // written
static uint8_t  gErrCount   = 0;              // read/write

static bool isValidLba(uint32_t lba);         // same-unit private -> inlined, never mocked
int  FilReadPage(uint16_t idx, MapEntry* e);  // cross-unit -> mocked
void HilNotify(uint8_t code);                 // cross-unit -> mocked

int FtlLookup(uint32_t lba, uint8_t mode, uint32_t* ppnOut)
{
    if (!isValidLba(lba)) {
        gErrCount++;
        HilNotify(ERR_RANGE);
        return -1;
    }
    MapEntry e;
    for (uint16_t i = 0; i < gEntryCount; i++) {
        if (FilReadPage(i, &e) != 0) {
            gErrCount++;
            return -2;
        }
        if (e.lba == lba) {
            switch (mode) {
                case MODE_READ: *ppnOut = e.ppn;       break;
                case MODE_TRIM: *ppnOut = PPN_INVALID; break;
                default:        return -3;
            }
            gLastLba = lba;
            return 0;
        }
    }
    return -4;
}
```

### Table A

| Eval. Equipment Name | Precondition | Input | Test Steps | Expected Results | Test Platform |
|---|---|---|---|---|---|
| Emulator | 1) Mock functions: `FilReadPage()`, `HilNotify()`<br>2) Parameters: `uint32_t lba`, `uint8_t mode`, `uint32_t* ppnOut`<br>3) Globals: `uint16_t gEntryCount`, `uint32_t gLastLba`, `uint8_t gErrCount` | 1) `uint32_t lba[0-4294967295]`<br>2) `uint8_t mode[0-255]`<br>3) `uint16_t gEntryCount[0-65535]`<br>4) `uint8_t gErrCount[0-255]`<br>5) `int FilReadPage()[-2147483648-2147483647]`<br>6) `uint32_t e.lba[0-4294967295]`<br>7) `uint32_t e.ppn[0-4294967295]` | 1) Issue function `FtlLookup` with inputs `lba`, `mode` and output buffer `ppnOut`.<br>2) Call `isValidLba` with `lba` and check whether it returns true.<br>&nbsp;&nbsp;2.a) True: continue to step 3.<br>&nbsp;&nbsp;2.b) False: increment `gErrCount` by one; mock function `HilNotify()` with `ERR_RANGE`; return -1.<br>3) Repeat for each index `i` from 0 while `i` is less than `gEntryCount`.<br>&nbsp;&nbsp;3.a) Derive value to return of mock function `FilReadPage()` with `i`, setting `e` and check it is not equal to 0.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.a.1) True: increment `gErrCount` by one; return -2.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.a.2) False: continue to step 3.b.<br>&nbsp;&nbsp;3.b) Check whether the entry's `lba` is equal to `lba`.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.b.1) True: select on `mode`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.a) `MODE_READ`: set `ppnOut` to `e.ppn`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.b) `MODE_TRIM`: set `ppnOut` to `PPN_INVALID`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.c) Any other mode: return -3.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.d) Set `gLastLba` to `lba`; return 0.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.b.2) False: continue with the next index.<br>4) Return -4.<br>5) Exit. | 1) Successfully called mock functions `FilReadPage()`, `HilNotify()`<br>2) Successfully returned `-1` in step 2.b<br>3) Successfully returned `-2` in step 3.a.1<br>4) Successfully returned `-3` in step 3.b.1.c<br>5) Successfully returned `0` in step 3.b.1.d<br>6) Successfully returned `-4` in step 4<br>7) Successfully updated `uint32_t* ppnOut` in range `[0-4294967295]` in steps 3.b.1.a, 3.b.1.b<br>8) Successfully updated `uint32_t gLastLba` in range `[0-4294967295]` in step 3.b.1.d<br>9) Successfully updated `uint8_t gErrCount` in range `[0-255]` in steps 2.b, 3.a.1 | VectorCAST |

Note what is **not** in the Precondition: `isValidLba`. It is a private helper of the same unit, so it runs
inline and its branch shows up in the test steps as an ordinary decision rather than as a mock.

### Table B

| | |
|---|---|
| Test Case ID | `TC_FTL_MAP_02` |
| Alias Test ID | `-` |
| Priority | Medium |
| Risk | `-` |
| Test Method | `-` |
| Test Environment | Emulator |
| Test Case Generation Method | Analysis of Requirements |
| Linked Work Items | `-` |

---

## Dynamic Behaviour test specs

A second kind of spec — one per **interaction**, not per function. It sits under its component, after that
component's units, and exists **only when the component has dynamic behaviour**.

The set is not decided here: **a dynamic-behaviour spec exists exactly where SWE.3 draws a behaviour
diagram.** The two pair one-to-one, and the diagram is the spec's scope statement.

### Which functions get one

All five conditions hold. They are **the behaviour-diagram rules, in full** — SWE.3 and SWE.4 must report
the same interactions for a component, so every test that decides whether a diagram reaches the SWE.3
document decides whether a spec reaches this one:

- The function is **public**. Private functions are dropped before selection.
- It has an **external caller** — when one group is generated, a caller **outside that group**; otherwise a
  caller in a different component. A component called only from a sibling component of its own group gets
  no diagram, and so no spec.
- Its forward call chain, followed **within its own component**, touches **more than one unit**. A function
  that only calls into its own unit has no interaction to specify.
- That chain carries **at least one cross-unit arrow**. An "external → target → Return" picture with
  nothing in between is not an interaction.
- **One spec per function**, entered from the **first** of those external callers — the same one the SWE.3
  diagram names, not whichever the selector happened to pick. A function called from several places gets
  one spec, not one per caller.

Nothing selected → the component has no Dynamic Behaviour sub-section at all.

### Scope — the diagram is the boundary

- The **entry point** is the external caller, named `<CallerUnit> - <callerFunction>`. The spec starts there,
  not at the function under test.
- **Every unit the diagram shows executes.** This is the one place the unit boundary widens: an in-component
  callee that a function spec would mock runs for real here, because the interaction between those units is
  exactly what is being verified.
- **Everything the diagram does not show is mocked** — every call leaving the component, including calls back
  into the caller's own component. Those edges are dropped from the trace, so they never execute.
- **A same-unit hop is not an arrow, but it is still a step.** The diagram skips it and bridges to the next
  cross-unit call; the code runs all the same, so it is transcribed like any other executing branch.

### The tables

Table A and Table B keep their columns. What changes:

- **Precondition** — mocks are the **cross-component** callees, not the cross-unit ones. Parameters and globals
  are those of the entry-point call.
- **Test Steps** — transcribe the interaction the way a function spec transcribes a flowchart: in flow order,
  nesting on decisions, every mock and every return its own step. The difference is **attribution** — a
  cross-unit call is written `<Unit> calls <Unit>.<function>`, so every step says which unit is acting.
  Arrows alone are not enough: a mock, or an assignment between two arrows, would have no step to sit in and
  Expected Results could not name its step. The diagram's LLM-written call description is presentation only
  and **never enters the spec** — these tables stay deterministic.
- **Expected Results** — `1)` the mocks, then one entry per **cross-unit call** that must be observed — the
  interaction is what this spec exists to verify — then the returns and the writes, ordered exactly as a
  function spec orders them.
- **Test Case ID** — **open.** It has to stay distinct from the `TC_<interfaceId>` of the same function's own
  spec, and no scheme is agreed yet.

### Worked example — an interaction

One component, `FTL`, whose unit `FtlMap` is entered from `HIL` and fans out to a second `FTL` unit,
`FtlCache`, while its `FIL` callee is mocked — the smallest shape that qualifies.

```c
// ---- component HIL, unit HilCore.cpp ----
int HilRead(uint32_t lba, uint8_t* buf);        // external caller -> the entry point

// ---- component FTL, unit FtlCache.cpp ----
static uint32_t gCacheHits = 0;                 // written here, still in scope
bool FtlCacheGet(uint32_t lba, uint32_t* ppnOut);
void FtlCacheStore(uint32_t lba, uint32_t ppn); // increments gCacheHits

// ---- component FIL, unit FilNand.cpp ----
int  FilReadPage(uint16_t idx, MapEntry* e);    // different component -> mocked

// ---- component FTL, unit FtlMap.cpp — the unit under test ----
static uint16_t gEntryCount = 64;               // read
static bool isValidLba(uint32_t lba);           // same unit -> no arrow, still a step

int FtlResolve(uint32_t lba, uint32_t* ppnOut)
{
    if (!isValidLba(lba))         return -1;
    if (FtlCacheGet(lba, ppnOut)) return 0;

    MapEntry e;
    for (uint16_t i = 0; i < gEntryCount; i++) {
        if (FilReadPage(i, &e) != 0) return -2;
        if (e.lba == lba) {
            *ppnOut = e.ppn;
            FtlCacheStore(lba, e.ppn);
            return 0;
        }
    }
    return -3;
}
```

Headings, where the component has `U` units: `2.N.<U+1> Dynamic Behaviour`, then
`2.N.<U+1>.1 FtlMap - FtlResolve (HilCore - HilRead)`.

| Eval. Equipment Name | Precondition | Input | Test Steps | Expected Results | Test Platform |
|---|---|---|---|---|---|
| Emulator | 1) Mock functions: `FilReadPage()`<br>2) Parameters: `uint32_t lba`, `uint32_t* ppnOut`<br>3) Globals: `uint16_t gEntryCount`, `uint32_t gCacheHits` | 1) `uint32_t lba[0-4294967295]`<br>2) `uint16_t gEntryCount[0-65535]`<br>3) `int FilReadPage()[-2147483648-2147483647]`<br>4) `uint32_t e.lba[0-4294967295]`<br>5) `uint32_t e.ppn[0-4294967295]` | 1) `HilCore` calls `FtlMap.FtlResolve` with `lba` and output buffer `ppnOut`.<br>2) Call `isValidLba` with `lba` and check whether it returns true.<br>&nbsp;&nbsp;2.a) True: continue to step 3.<br>&nbsp;&nbsp;2.b) False: `FtlMap` returns -1 to `HilCore`.<br>3) `FtlMap` calls `FtlCache.FtlCacheGet` with `lba` and `ppnOut`, and checks whether it returns true.<br>&nbsp;&nbsp;3.a) True: `FtlCache` has written the cached `ppn` into `ppnOut`; `FtlMap` returns 0 to `HilCore`.<br>&nbsp;&nbsp;3.b) False: continue to step 4.<br>4) Repeat for each index `i` from 0 while `i` is less than `gEntryCount`.<br>&nbsp;&nbsp;4.a) Derive value to return of mock function `FilReadPage()` with `i`, setting `e` and check it is not equal to 0.<br>&nbsp;&nbsp;&nbsp;&nbsp;4.a.1) True: `FtlMap` returns -2 to `HilCore`.<br>&nbsp;&nbsp;&nbsp;&nbsp;4.a.2) False: continue to step 4.b.<br>&nbsp;&nbsp;4.b) Check whether the entry's `lba` is equal to `lba`.<br>&nbsp;&nbsp;&nbsp;&nbsp;4.b.1) True: set `ppnOut` to `e.ppn`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;4.b.1.a) `FtlMap` calls `FtlCache.FtlCacheStore` with `lba` and the entry's `ppn`; `gCacheHits` is incremented by one.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;4.b.1.b) `FtlMap` returns 0 to `HilCore`.<br>&nbsp;&nbsp;&nbsp;&nbsp;4.b.2) False: continue with the next index.<br>5) `FtlMap` returns -3 to `HilCore`.<br>6) Exit. | 1) Successfully called mock functions `FilReadPage()`<br>2) Successfully called `FtlCache.FtlCacheGet` in step 3<br>3) Successfully called `FtlCache.FtlCacheStore` in step 4.b.1.a<br>4) Successfully returned `-1` in step 2.b<br>5) Successfully returned `0` in step 3.a<br>6) Successfully returned `-2` in step 4.a.1<br>7) Successfully returned `0` in step 4.b.1.b<br>8) Successfully returned `-3` in step 5<br>9) Successfully updated `uint32_t* ppnOut` in range `[0-4294967295]` in steps 3.a, 4.b.1<br>10) Successfully updated `uint32_t gCacheHits` in range `[0-4294967295]` in step 4.b.1.a | VectorCAST |

Two things a function spec could not have produced. `FtlCacheGet` and `FtlCacheStore` are **not** in the
Precondition — they are `FTL`'s own, in another unit, and here they run. And `gCacheHits` belongs to
`FtlCache`, a unit that is not itself under test; it is in scope only because that unit executes.

Table B is the function spec's, with the Test Case ID left open.

### Status

**Implemented.** Selection is delegated to the behaviour-diagram selector, so a spec exists exactly where
SWE.3 draws a diagram. Two limits:

- **A branch head is attributed but not descended into.** `if (FtlCacheGet(...))` names the call and the
  units, but the callee's own flow is not spliced beneath it. Only plain steps splice today.
- **Callees are matched by short name.** Two executing callees sharing one short name are both left
  un-spliced rather than risk splicing the wrong body.

Two things still open: the **Test Case ID** scheme (`_DYN` is provisional), and reconciling the longer
version of this section on the client's own wiki page.

Config: `views.dynamicBehaviourSpecs` emits this section, `views.functionTestSpecs` the per-function specs.
They are independent, and neither depends on `views.flowcharts`, which only draws the flowchart images.
