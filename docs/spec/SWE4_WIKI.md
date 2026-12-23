# SWE.4 Software Unit Test Specification — rules (V1)

Each part of the document follows a rule below. A review comment names the rule it is about, by its
id: `SWE4-<section>-NN`, for example `SWE4-TS-04`. SWE.4 is built from the same model as SWE.3; where a
rule depends on SWE.3, it names the [SWE3_WIKI](SWE3_WIKI.md) rule.

| Code | Section | In the document | Rules |
|---|---|---|---|
| DOC | General | the whole document | 2 |
| SP | Who gets a spec | which functions get a spec; its heading | 3 |
| PRE | Precondition | Table A: Precondition | 3 |
| IN | Input | Table A: Input | 3 |
| TS | Test Steps | Table A: Test Steps | 4 |
| ER | Expected Results | Table A: Expected Results | 2 |
| FX | Fixed fields, Table B | Table A: Eval. Equipment Name, Test Platform; Table B | 2 |
| DB | Dynamic behaviour | each component's Dynamic Behaviour specs | 3 |

---

## DOC — General

The document as a whole: its outline, its two tables, and what it is built from.

```
1  Introduction
2  Software Unit Test Specification
   2.N  <Component>
        2.N.X  <Unit>
               <Unit>-<Function>             ← one spec per function: Table A + Table B
        2.N.<U+1>  Dynamic Behaviour         ← only when the component has dynamic behaviour
               2.N.<U+1>.1  <Unit> - <Function> (<CallerUnit> - <CallerFunction>)
3  Code Metric, Coding Rule, Test Coverage
Appendix A  Reference
```

Table A, the test content: Eval. Equipment Name | Precondition | Input | Test Steps | Expected Results |
Test Platform. Table B, the metadata: Test Case ID, Alias Test ID, Priority, Risk, Test Method, Test
Environment, Test Case Generation Method, Linked Work Items.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="4" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-DOC-01</b></td><td rowspan="4" valign="middle" style="vertical-align:middle"><b>One document per group, its outline</b></td><td>1. One <code>Software Unit Test Specification</code> document per group: <code>software_unit_test_specification_&lt;group&gt;.docx</code></td></tr>
<tr><td>2. The document follows the outline above</td></tr>
<tr><td>3. Each spec: Table A, one header row and one data row, six columns; then Table B, in a vertical form</td></tr>
<tr><td>4. Precondition, Input, Test Steps and Expected Results are numbered lists, <code>1)</code>, <code>2)</code>, <code>3)</code>. Only Test Steps nests (SWE4-TS-01); in the other three, the values of one entry are separated by commas on one line</td></tr>
<tr><td rowspan="2" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-DOC-02</b></td><td rowspan="2" valign="middle" style="vertical-align:middle"><b>What comes from the code</b></td><td>1. Generated from the parsed source code and the SWE.3 detailed design: specifications only, no runnable test code, nothing is executed</td></tr>
<tr><td>2. No LLM: every cell is derived from the code, so two runs on unchanged code read identically</td></tr>
</table>

---

## SP — Who gets a spec

Which functions get a spec, and how its heading names the function.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="2" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-SP-01</b></td><td rowspan="2" valign="middle" style="vertical-align:middle"><b>Which functions</b></td><td>1. Every function that has an entry in the SWE.3 document: every function something in another unit uses, whatever it is marked (SWE3-UI-01, SWE3-FD-01)</td></tr>
<tr><td>2. Except a function defined in a header (SWE4-SP-03)</td></tr>
<tr><td rowspan="2" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-SP-02</b></td><td rowspan="2" valign="middle" style="vertical-align:middle"><b>Name and heading</b></td><td>1. A function is named by its qualified name</td></tr>
<tr><td>2. Overloads share one, so each carries its parameter types in its heading, as in SWE.3: <code>Unit-FtlRead(Lba_t)</code>, <code>Unit-FtlRead(Lba_t, uint32_t)</code></td></tr>
<tr><td rowspan="5" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-SP-03</b></td><td rowspan="5" valign="middle" style="vertical-align:middle"><b>A function defined in a header</b></td><td>1. A public function defined in a header gets no spec of its own. What counts is where the definition sits; the <code>inline</code> keyword is never read</td></tr>
<tr><td>2. A function marked <code>inline</code> but defined in a <code>.cpp</code> is an ordinary unit function and gets a spec</td></tr>
<tr><td>3. A header-defined function is covered through the functions of its own unit that call it; a caller in another unit mocks it (SWE4-PRE-01)</td></tr>
<tr><td>4. One with no caller in its own unit is covered nowhere: a known gap; closing it means giving it a spec, which this rule rules out</td></tr>
<tr><td>5. ⚠ To confirm: whether the rule reads as written here (defined in a header) or as the <code>inline</code> keyword. The two differ only for a function marked <code>inline</code> inside a <code>.cpp</code>, which gets a spec today</td></tr>
</table>

---

## PRE — Precondition

Table A, Precondition: what is mocked, what runs, and the three entries.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="4" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-PRE-01</b></td><td rowspan="4" valign="middle" style="vertical-align:middle"><b>What is mocked</b></td><td>1. A callee is mocked when it has a spec of its own, or belongs to another unit than the function under test</td></tr>
<tr><td>2. This is a unit test spec, not an integration test spec: nothing outside the unit under test may execute, whether or not a spec covers it elsewhere</td></tr>
<tr><td>3. A stub does not execute, so nothing it calls is mocked either: only callees reached through the code that really runs are listed</td></tr>
<tr><td>4. Library calls that cannot be named are left out</td></tr>
<tr><td rowspan="3" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-PRE-02</b></td><td rowspan="3" valign="middle" style="vertical-align:middle"><b>What runs for real</b></td><td>1. Only a callee that is this unit's own and has no spec runs inline: a same-unit private helper, or a same-unit inline public function. It must run, or its branches are exercised nowhere and coverage could never reach 100%</td></tr>
<tr><td>2. A unit is a path, not a file: <code>Foo.h</code> and <code>Foo.cpp</code> are one unit, and a header with no <code>.cpp</code> beside it is a unit of its own</td></tr>
<tr><td>3. So an inline public function counts as this unit's code only when it sits in this unit's own header; from any other header it is mocked, however many units include it</td></tr>
<tr><td rowspan="5" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-PRE-03</b></td><td rowspan="5" valign="middle" style="vertical-align:middle"><b>The three entries</b></td><td>1. <code>1)</code> mock functions, <code>2)</code> parameters, <code>3)</code> globals, each a comma-separated list</td></tr>
<tr><td>2. Every parameter, with its type</td></tr>
<tr><td>3. Every global the function reads or writes, including through inlined helpers, as <code>type variable</code> only: no direction, no range, no value</td></tr>
<tr><td>4. Local variables never appear</td></tr>
<tr><td>5. Nothing to list → <code>None</code></td></tr>
</table>

---

## IN — Input

Table A, Input: the values the tester sets, each with its range.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="2" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-IN-01</b></td><td rowspan="2" valign="middle" style="vertical-align:middle"><b>What is listed</b></td><td>1. Every Precondition item the function reads, with its range: parameters, globals that are read, and mocks that return a value. Precondition names them; Input gives them their ranges</td></tr>
<tr><td>2. Plus anything else a decision depends on that Precondition does not name, one entry each: a value a mock writes back through a pointer, a struct field</td></tr>
<tr><td rowspan="4" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-IN-02</b></td><td rowspan="4" valign="middle" style="vertical-align:middle"><b>What is left out</b></td><td>1. Out-parameters, write-only globals and <code>void</code> mocks: they have no value to set. They are outputs, in Expected Results</td></tr>
<tr><td>2. A pointer named through a typedef is a pointer: <code>P_Node p</code>, with <code>typedef Node* P_Node;</code>, counts as <code>Node* p</code>, an out-parameter, so it is in Expected Results, not Input</td></tr>
<tr><td>3. A typedef of a pointer to <code>const</code> (<code>typedef const Node* PC_Node;</code>) stays an Input</td></tr>
<tr><td>4. Only a typedef in the project's own code is followed: one from an outside header (SDK, compiler) is read as written, so it stays an Input</td></tr>
<tr><td rowspan="4" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-IN-03</b></td><td rowspan="4" valign="middle" style="vertical-align:middle"><b>How an entry is written</b></td><td>1. <code>type variable[start value-end value]</code>; a mock as <code>type name()[start value-end value]</code></td></tr>
<tr><td>2. A type with no meaningful range, such as a pointer or a struct, without brackets</td></tr>
<tr><td>3. No descriptions: the typed input and its range, nothing else</td></tr>
<tr><td>4. Nothing read → <code>VOID</code></td></tr>
</table>

---

## TS — Test Steps

Table A, Test Steps: the function's flowchart as numbered sentences, in flow order.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="7" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-TS-01</b></td><td rowspan="7" valign="middle" style="vertical-align:middle"><b>Shape and numbering</b></td><td>1. A numbered transcription of the function's flowchart, in flow order: sentences describing the run, not copied source</td></tr>
<tr><td>2. Derived from the statements and the callees' signatures, with no LLM: two runs on unchanged code read identically</td></tr>
<tr><td>3. One step per flowchart box, not per source line: consecutive plain statements group into one box (up to 5 statements or 10 lines); anything that changes the control flow always gets its own</td></tr>
<tr><td>4. Legs sub-number <code>2.a) True: …</code> / <code>2.b) False: …</code>; levels alternate numeric and alphabetic, <code>2</code>, <code>2.a</code>, <code>2.a.3</code>, <code>2.a.3.b</code>, which stays readable at depth where <code>2.1.3.4)</code> does not; an alphabetic level carries past <code>z</code> the spreadsheet way (<code>z</code>, <code>aa</code>, <code>ab</code>)</td></tr>
<tr><td>5. A leg of one step is written inline after its label; a longer leg puts the label on its own line and numbers its steps beneath it</td></tr>
<tr><td>6. Every <code>return</code> is its own step, so Expected Results can point at it. The steps end where the function exits: no closing "verify the result" step</td></tr>
<tr><td>7. A <code>case X:</code> whose <code>X</code> comes from a header that could not be found keeps its steps, under <code>case X</code> like any other case: the label is read from the source text (SWE3-FD-02)</td></tr>
<tr><td rowspan="6" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-TS-02</b></td><td rowspan="6" valign="middle" style="vertical-align:middle"><b>Jumps</b></td><td>1. Both ends name the label: <code>goto done;</code> → Go to <code>done</code> label in step 3.</td></tr>
<tr><td>2. <code>Continue to</code> when the target is the next step, as nothing is skipped: <code>goto done;</code> → Continue to <code>done</code> label in step 3.</td></tr>
<tr><td>3. A label takes no step of its own; it prefixes the statement it labels: <code>done: return status;</code> → <code>done:</code> Return status.</td></tr>
<tr><td>4. The label leads: it is what the tester matches in the code. The step number is where the flow goes</td></tr>
<tr><td>5. An empty leg says where the block resumes: "False: continue to step 3.", not a bare "continue."</td></tr>
<tr><td>6. Jumps resolve only after the whole function is numbered, so a <code>goto</code> can point forward</td></tr>
<tr><td rowspan="7" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-TS-03</b></td><td rowspan="7" valign="middle" style="vertical-align:middle"><b>Wording: a callee that runs</b></td><td>1. <code>int status = 0;</code> → Set <code>status</code> to 0.</td></tr>
<tr><td>2. <code>gErrCount++;</code> → Increment <code>gErrCount</code> by one.</td></tr>
<tr><td>3. <code>*ppnOut = e.ppn;</code> → Set <code>ppnOut</code> to <code>e.ppn</code>.</td></tr>
<tr><td>4. <code>int clipped = utilClip(v, -max, max);</code> → Call function <code>utilClip()</code> with <code>v</code>, <code>-max</code>, <code>max</code>, storing the result in <code>clipped</code>.</td></tr>
<tr><td>5. <code>break;</code> → Exit the loop. Or Exit the switch., when it leaves a <code>switch</code></td></tr>
<tr><td>6. A callee that runs for real (SWE4-PRE-02) is named and described; there is no stub to set</td></tr>
<tr><td>7. Every function name appears: the function under test, every mock, every inlined helper</td></tr>
<tr><td rowspan="11" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-TS-04</b></td><td rowspan="11" valign="middle" style="vertical-align:middle"><b>Wording: a mocked callee</b></td><td>1. The tester never makes that call: the step says what they do control, chosen by what the returned value is used for</td></tr>
<tr><td>2. <code>int sum = libAdd(a, b);</code> → Update <code>sum</code> by mocking function <code>libAdd()</code>.</td></tr>
<tr><td>3. <code>int sum = libAdd(a, b);</code> then <code>int product = libMultiply(sum, c);</code> → Update <code>sum</code>, <code>product</code> by mocking function <code>libAdd()</code>, <code>libMultiply()</code>.</td></tr>
<tr><td>4. <code>int r = Foo(a, &amp;b);</code> → Update <code>r</code>, <code>b</code> by mocking function <code>Foo()</code>.</td></tr>
<tr><td>5. <code>return libAdd(x, y);</code> → Expect return value from the return of mock function <code>libAdd()</code> with <code>x</code>, <code>y</code> inputs.</td></tr>
<tr><td>6. <code>if (FilReadPage(i, &amp;e) != 0)</code> → Derive value to return of mock function <code>FilReadPage()</code> with <code>i</code>, setting <code>e</code> and check it is not equal to 0.</td></tr>
<tr><td>7. <code>FilReadPage(i, &amp;e);</code> → Mock function <code>FilReadPage()</code> with <code>i</code>, setting <code>e</code>. <code>HilNotify(ERR_RANGE);</code> → Mock function <code>HilNotify()</code> with <code>ERR_RANGE</code>.</td></tr>
<tr><td>8. <code>with</code> is inputs, <code>setting</code> is outputs, read off the callee's signature, never the call text: <code>&amp;e</code> is a slot the stub fills, not a value the tester supplies. <code>const T*</code> and function-pointer parameters are inputs; a typedef of a pointer counts as the pointer it names</td></tr>
<tr><td>9. A <code>T*</code> the callee only reads is still read as an output: the same weakness as the out-parameter rule (SWE4-IN-02)</td></tr>
<tr><td>10. Several mocks in one step pair by position: the two lists stay in source order and are the same length. If one of them names no variable, each mock takes its own clause: Update <code>sum</code> by mocking function <code>libAdd()</code>; mock function <code>HilNotify()</code> with <code>ERR</code>.</td></tr>
<tr><td>11. A check mirrors the source condition exactly, never a friendlier inversion: <code>!= 0</code> reads "is not equal to 0", so its <code>True</code> leg is the one the code takes when the call fails</td></tr>
</table>

---

## ER — Expected Results

Table A, Expected Results: one assertion per mock call, return and write.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="5" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-ER-01</b></td><td rowspan="5" valign="middle" style="vertical-align:middle"><b>The entries</b></td><td>1. Each entry is an assertion, written <code>Successfully …</code>, and names the step it comes from: <code>Successfully returned &lt;value&gt; in step 2</code></td></tr>
<tr><td>2. <code>1)</code> is always the mocks: <code>Successfully called mock functions &lt;names&gt;</code></td></tr>
<tr><td>3. Every return gets its own entry: one per exit, not one range covering them all</td></tr>
<tr><td>4. Then one entry per out-parameter written and per global written, with its range in brackets, <code>[lower-upper]</code>, as Input writes them</td></tr>
<tr><td>5. Nothing changes → said explicitly</td></tr>
<tr><td rowspan="2" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-ER-02</b></td><td rowspan="2" valign="middle" style="vertical-align:middle"><b>What counts as written</b></td><td>1. A variable handed to a call that writes it counts as written when that call runs in the test, a library function or a helper of the same unit: <code>memset(&amp;g_x, 0, n)</code>, a pointer parameter passed to a helper that writes it, <code>g_list.clear()</code> when <code>clear</code> writes the list</td></tr>
<tr><td>2. A mocked function does not run, so what it would write is not listed</td></tr>
</table>

---

## FX — Fixed fields, Table B

Values the code does not decide, and the Test Case ID.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="6" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-FX-01</b></td><td rowspan="6" valign="middle" style="vertical-align:middle"><b>Fixed fields</b></td><td>1. Eval. Equipment Name: can be set by the user; default <code>Emulator</code></td></tr>
<tr><td>2. Test Platform: can be set by the user; default <code>VectorCAST</code> for now</td></tr>
<tr><td>3. Priority: from the settings; default <code>Medium</code>. Test Environment: from the settings; default <code>Emulator</code></td></tr>
<tr><td>4. Eval. Equipment Name, Test Platform and Test Environment are three separate fields, each set on its own</td></tr>
<tr><td>5. Test Case Generation Method: always <code>Analysis of Requirements</code>: cases come from the unit's specified behaviour (signature, SWE.3 design, return and out-parameters); not configurable</td></tr>
<tr><td>6. Alias Test ID, Risk, Test Method, Linked Work Items: <code>-</code>. They link to requirements, and there is no requirements source yet (Polarion / SWE.1)</td></tr>
<tr><td rowspan="3" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-FX-02</b></td><td rowspan="3" valign="middle" style="vertical-align:middle"><b>Test Case ID</b></td><td>1. <code>TC_&lt;interfaceId&gt;</code>, from the function's interface ID in SWE.3 (SWE3-UI-02)</td></tr>
<tr><td>2. A function with no interface row: its qualified name</td></tr>
<tr><td>3. One ID per function</td></tr>
</table>

---

## DB — Dynamic behaviour

A second kind of spec, one per interaction, not per function: under its component, after that component's units.

<table style="width:100%; table-layout:fixed">
<tr><th width="130" style="width:130px">ID</th><th width="200" style="width:200px">Rule</th><th>Details</th></tr>
<tr><td rowspan="9" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-DB-01</b></td><td rowspan="9" valign="middle" style="vertical-align:middle"><b>Which functions get one</b></td><td>1. A spec exists exactly where SWE.3 draws a behaviour diagram (SWE3-DB-01): the two pair one-to-one, and the diagram is the spec's scope. All of 2 to 6 hold: the behaviour-diagram rules in full</td></tr>
<tr><td>2. The function is public; private functions are dropped first</td></tr>
<tr><td>3. It has an external caller: when one group is generated, a caller outside that group; otherwise a caller in another component. A component called only from a sibling component of its own group gets no diagram, and so no spec</td></tr>
<tr><td>4. Its forward call chain, followed within its own component, reaches more than one unit</td></tr>
<tr><td>5. That chain carries at least one cross-unit arrow: an "external → target → Return" picture with nothing in between is not an interaction</td></tr>
<tr><td>6. One spec per function, entered from the first of those external callers, the one the SWE.3 diagram names. A function called from several places gets one spec</td></tr>
<tr><td>7. Nothing selected → the component has no Dynamic Behaviour sub-section</td></tr>
<tr><td>8. Heading: <code>2.N.&lt;U+1&gt; Dynamic Behaviour</code>, where the component has <code>U</code> units, then <code>2.N.&lt;U+1&gt;.1 &lt;Unit&gt; - &lt;Function&gt; (&lt;CallerUnit&gt; - &lt;CallerFunction&gt;)</code></td></tr>
<tr><td>9. ⚠ To confirm: the review team's wiki page has a longer version of this section; the two are still to be reconciled</td></tr>
<tr><td rowspan="4" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-DB-02</b></td><td rowspan="4" valign="middle" style="vertical-align:middle"><b>Scope: the diagram is the boundary</b></td><td>1. The entry point is the external caller, named <code>&lt;CallerUnit&gt; - &lt;callerFunction&gt;</code>: the spec starts there, not at the function under test</td></tr>
<tr><td>2. Every unit the diagram shows executes: the one place the unit boundary widens. An in-component callee that a function spec would mock runs for real here, because the interaction between those units is what is verified</td></tr>
<tr><td>3. Everything the diagram does not show is mocked: every call leaving the component, calls back into the caller's own component included. Those edges are dropped from the trace, so they never execute</td></tr>
<tr><td>4. A same-unit hop is not an arrow, but it is still a step: the diagram skips it, the code runs all the same, so it is transcribed like any other executing branch</td></tr>
<tr><td rowspan="7" nowrap valign="middle" style="white-space:nowrap; vertical-align:middle"><b>SWE4-DB-03</b></td><td rowspan="7" valign="middle" style="vertical-align:middle"><b>The tables</b></td><td>1. Table A and Table B keep their columns</td></tr>
<tr><td>2. Precondition: the mocks are the cross-component callees, not the cross-unit ones; parameters and globals are those of the entry-point call</td></tr>
<tr><td>3. Test Steps: the interaction, transcribed as a function spec transcribes a flowchart (SWE4-TS-01): in flow order, nesting on decisions, every mock and every return its own step</td></tr>
<tr><td>4. A cross-unit call is written <code>&lt;Unit&gt; calls &lt;Unit&gt;.&lt;function&gt;</code>, so every step says which unit acts. Arrows alone are not enough: a mock, or an assignment between two arrows, would have no step, and Expected Results could not name it</td></tr>
<tr><td>5. The diagram's LLM-written call description never enters the spec: these tables stay deterministic</td></tr>
<tr><td>6. Expected Results: <code>1)</code> the mocks, then one entry per cross-unit call that must be observed, then the returns and the writes, ordered as a function spec orders them</td></tr>
<tr><td>7. ⚠ To confirm: the Test Case ID. It must differ from the <code>TC_&lt;interfaceId&gt;</code> of the same function's own spec; <code>_DYN</code> is provisional, no scheme is agreed yet</td></tr>
</table>

---

## Worked example

### A function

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

#### Table A

| Eval. Equipment Name | Precondition | Input | Test Steps | Expected Results | Test Platform |
|---|---|---|---|---|---|
| Emulator | 1) Mock functions: `FilReadPage()`, `HilNotify()`<br>2) Parameters: `uint32_t lba`, `uint8_t mode`, `uint32_t* ppnOut`<br>3) Globals: `uint16_t gEntryCount`, `uint32_t gLastLba`, `uint8_t gErrCount` | 1) `uint32_t lba[0-4294967295]`<br>2) `uint8_t mode[0-255]`<br>3) `uint16_t gEntryCount[0-65535]`<br>4) `uint8_t gErrCount[0-255]`<br>5) `int FilReadPage()[-2147483648-2147483647]`<br>6) `uint32_t e.lba[0-4294967295]`<br>7) `uint32_t e.ppn[0-4294967295]` | 1) Issue function `FtlLookup` with inputs `lba`, `mode` and output buffer `ppnOut`.<br>2) Call `isValidLba` with `lba` and check whether it returns true.<br>&nbsp;&nbsp;2.a) True: continue to step 3.<br>&nbsp;&nbsp;2.b) False: increment `gErrCount` by one; mock function `HilNotify()` with `ERR_RANGE`; return -1.<br>3) Repeat for each index `i` from 0 while `i` is less than `gEntryCount`.<br>&nbsp;&nbsp;3.a) Derive value to return of mock function `FilReadPage()` with `i`, setting `e` and check it is not equal to 0.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.a.1) True: increment `gErrCount` by one; return -2.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.a.2) False: continue to step 3.b.<br>&nbsp;&nbsp;3.b) Check whether the entry's `lba` is equal to `lba`.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.b.1) True: select on `mode`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.a) `MODE_READ`: set `ppnOut` to `e.ppn`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.b) `MODE_TRIM`: set `ppnOut` to `PPN_INVALID`.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.c) Any other mode: return -3.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;3.b.1.d) Set `gLastLba` to `lba`; return 0.<br>&nbsp;&nbsp;&nbsp;&nbsp;3.b.2) False: continue with the next index.<br>4) Return -4.<br>5) Exit. | 1) Successfully called mock functions `FilReadPage()`, `HilNotify()`<br>2) Successfully returned `-1` in step 2.b<br>3) Successfully returned `-2` in step 3.a.1<br>4) Successfully returned `-3` in step 3.b.1.c<br>5) Successfully returned `0` in step 3.b.1.d<br>6) Successfully returned `-4` in step 4<br>7) Successfully updated `uint32_t* ppnOut` in range `[0-4294967295]` in steps 3.b.1.a, 3.b.1.b<br>8) Successfully updated `uint32_t gLastLba` in range `[0-4294967295]` in step 3.b.1.d<br>9) Successfully updated `uint8_t gErrCount` in range `[0-255]` in steps 2.b, 3.a.1 | VectorCAST |

Note what is **not** in the Precondition: `isValidLba`. It is a private helper of the same unit, so it runs
inline and its branch shows up in the test steps as an ordinary decision rather than as a mock
(SWE4-PRE-02).

#### Table B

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

### An interaction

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
`FtlCache`, a unit that is not itself under test; it is in scope only because that unit executes
(SWE4-DB-02).

Table B is the function spec's, with the Test Case ID left open.

---

## Known limits

Built as the rule says, with these limits. Until they are lifted, the document does what this table says.

| Rule | Today |
|---|---|
| SWE4-DB-03 | A branch head is attributed but not descended into: `if (FtlCacheGet(...))` names the call and the units, but the callee's own flow is not spliced beneath it. Only plain steps splice |
| SWE4-DB-03 | Callees are matched by short name: two executing callees sharing one short name are both left un-spliced, rather than risk splicing the wrong body |

---

## Open questions

| Rule | Question |
|---|---|
| SWE4-SP-03 | A function defined in a header, or a function marked `inline`: which one gets no spec |
| SWE4-DB-01 | The longer version of the Dynamic Behaviour section on the review team's wiki page: to reconcile |
| SWE4-DB-03 | The Test Case ID of a Dynamic Behaviour spec |

---

## Reference

**Words used in the rules**

| Word | Means |
|---|---|
| mock | a stub that stands in for a callee: it does not run; the tester sets what it returns or writes (SWE4-PRE-01) |
| runs for real | a callee whose code executes in the test: this unit's own, with no spec (SWE4-PRE-02) |
| out-parameter | a pointer parameter, not to `const`: written by the function, so it is an output (SWE4-IN-02) |
| leg | one branch of a decision: True, False, a `case` (SWE4-TS-01) |
| interaction | a function entered from another component whose calls reach other units of its own component: one behaviour diagram in SWE.3 (SWE4-DB-01) |
| unit, component, group, layer | as in SWE3_WIKI, Reference |

**What changes the document**

| Input | What it changes |
|---|---|
| the C++ source and the SWE.3 model | everything below follows from it |
| layers, groups, components | which documents, sections and units there are; the Test Case IDs, through the interface IDs (SWE4-DOC-01, SWE4-FX-02) |
| Eval. Equipment Name, Test Platform, Priority, Test Environment, in the settings | Table A's first and last columns, Table B (SWE4-FX-01) |
| `views.functionTestSpecs`, `views.dynamicBehaviourSpecs`, in the settings | whether the function specs and the Dynamic Behaviour specs are made. The two are independent, and neither needs `views.flowcharts`, which only draws the flowchart images |

---

## Changes

**V1, 2026-12-23:** the rules in tables, each with an ID, in the form of SWE3_WIKI; no rule changed. A rule
changes only when the teams agree it. Its ID never changes: a new rule takes the next free number of its
section, and a removed rule stays in its table, struck through.
