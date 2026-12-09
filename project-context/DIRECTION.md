# Direction (SWE3-UI-05) — the parser's facts and Phase 2's rule

> **Project context — one part of it.** Start at [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md),
> the index. Until 2026-12-08 this was §10's "Direction assignment" in
> [PARSE_AND_DERIVE.md](PARSE_AND_DERIVE.md); it moved here unchanged when that file reached its
> size limit. What decides a function's In/Out: the parser's write and read facts
> (`engine/parser.py`) and `model_deriver.derive_directions`.

### Direction assignment (`build_metadata`)

Based on direct global access recorded by `visit_global_access`. A static data member counts in both
spellings clang gives it — DECL_REF_EXPR (`Foo::s_x`, bare `s_x`) and MEMBER_REF_EXPR (`this->s_x`,
`obj.s_x`, `p->s_x`) — through one gate, `_record_global_use`; the object in the member form is neither
read nor written (2026-09-25b):
- writes any global (including via nested lambda) → `direction = "In"`
- reads globals, writes none → `direction = "Out"`
- no global access → `direction = "Out"` (pure function)

Phase 2 forces every function's direction to `"In"` or `"Out"` (never empty)
and every global to `"In/Out"`.

**Phase 2 direction precedence (roadmap 3.17).** The finalize loop in `model_deriver`
(after `_propagate_global_access`) decides each function's direction by the first rule
that applies — the parser's `build_metadata` value above is only the rule-3 fallback:
1. **Name match.** Tokenize the function's short name into words (camelCase + snake_case
   aware, via `_name_words`/`_WORD_RE`). If a whole word equals `set` → **In** (tested
   first: write intent dominates, mirroring the both-read-and-write → In fallback); else
   if a whole word equals `get` → **Out**. Whole-word matching catches `SetX`/`setX`/
   `Module_SetX`/`coreSetResult` (infix camelCase) while excluding `Setup`/`Settings`/
   `Setter`/`Reset`/`offset`/`target`. Known edge: predicate names like `isSet` match.
2. **Non-void return** (`returnType` present and ≠ `"void"`; `void *` counts as a value)
   → **Out** (data flows out through the return value).
3. **Global-access fallback (the 3.4 rule).** Writes a global directly or transitively
   → **In**; else writes a member variable of its own object (below) → **In**; else writes
   through a pointer or reference parameter (below) → **In**; else reads
   a global → **Out**; else **Out** (pure). Reuses
   `writesGlobalIdsTransitive`/`readsGlobalIdsTransitive`.

**Member variables (review SWE3-025, 2026-11-24).** The rule lives in `derive_directions`
(moved out of `main()` so `tests/unit/test_class_static_field_writes.py` can call it). The
parser records two facts per method, both in `model_store._FN_PAYLOAD_FIELDS`:
- `writesMembers` — `"Class::field"` of each member of its OWN object the body writes:
  `m_x = …`, `this->m_x++`, `m_tab[i] = 0`, `m_obj.f = 1`, `Base::m_x.a++`, `m_ptr->f = 1`
  (the same "root of the left side" a global write already used). `other.m_x` and a
  parameter's `p->m_x` are another object's. Found by `parser._lvalue_root` through `.`,
  `->`, `[]`, `*` and casts, called at `=`, compound `op=`, `++`/`--`.
- `selfCallIds` — the methods it calls on its own object (`f()`, `this->f()`, `Base::f()`;
  a dispatching virtual one adds the overrides below it). `helper.f()` is not one.
Phase 2 closes `writesMembers` over `selfCallIds` (a fixpoint) and the reason names the
member and the method it came through.

**Local pointers and references.** `parser._local_aliases` remembers what a local pointer
or reference points at when it is set from `&x`, an array (`int* q = m_tab;`), a reference
binding (`T& r = m_rows[i];`) or another such local (`q = p`). A write through it (`p->a`,
`*p`, `p[i]`, `r.a`, `r = …`) writes that global or member; moving the pointer (`p = q`,
`p++`) does not. A pointer a function returns (`p = find(id)`) and a copy of a pointer
member (`p = m_ptr`) are not followed. A global written this way goes into
`writesGlobalIds`, so it also reaches Input/Output Name and the LLM's prompts; publication
does not move, because taking the address already counted as a read.

**Parameters (2026-11-25).** `writesParams` — the parameters a function writes THROUGH:
`p->a = …`, `*p = …`, `p[i] = …`, `*(p + i) = …`, `*p++ = …`, `r = …` / `r.a = …` for a
reference, and through a local copy (`T* q = p; q->a = 0;`, `T& r = *p;`). Recorded by
`_note_object_write` from `_lvalue_root`'s `("param", var, through)` root, so the type is
read, not its spelling (`P_Node p` is a pointer), and `p = p->next` (moves the copy) or a
write to a by-value parameter is not one. Before, the DECL_REF walk recorded any write
reaching a `*`/`&`-SPELLED parameter: it missed typedef pointers and counted pointer moves.
`build_metadata` keeps the function's own parameters only (a lambda's are walked in its
body). Rule 3 reads it after globals and members: `In: writes through parameter(s) …`.
Not followed: a copy of a pointer read from the object (`T* q = p->next;`). A parameter
passed on to a function that writes it (`clear(p)`) counts since 2026-12-08 (S3-22, below).
SWE.4's Expected Results reads the
same field (`test_specs._out_parameter_entries`); since 2026-12-02 (S4-5) its
`_is_out_parameter(param, dd)` follows a typedef down the data dictionary
(`_typedef_chain`), so a typedef-pointer parameter is an output there too, and Test Steps'
mock side (`test_steps._is_out_param_type`) reads the same rule. Fixture
`Direction/ParamWrites.{h,cpp}`; `MwTable::mwCopyTo(MwTable& other)` is now In.

Limits: a constructor is not walked (as for globals). Until 2026-12-08 a class-typed
`operator=` was a call, not a write, and an assignment inside a macro (`SET(m_x)`) was not
seen, for globals too (measured 2026-11-25); both count since S3-21, below, and
`memset(&m_x, …)` since S3-22. A version made before 2026-11-24 has neither member field,
and one made before 2026-11-25 the old `writesParams`: an incremental run keeps them for
the files it does not re-parse (the parse fingerprint holds no parser version) until a
Fresh run.

**A `VOID` return (2026-12-07, S3-23).** libclang spells a return as written, so
`typedef void VOID;` gives `returnType` `VOID`, which rule 2 read as a value (`Out: returns a
value (VOID).`, before any write) and the static Output Name (`_enrich_behaviour_names`) as a
type name. The parser now records `returnsVoid: true` where the canonical return type is
`void` and the spelling is not (`VOID`, a typedef of it); `model_deriver._returns_void` is
what both read. `#define VOID void` needs no flag (spelled `void`), so the review's VOID
points (SWE3-001, code that uses the `#define`) have another cause, still to check; `VOID *` is a value.
`returnType` keeps the spelling, so Data Type still prints `VOID`. Carried by
`_FN_PAYLOAD_FIELDS`; a version parsed before it reads the spelling as before, for the files
an incremental run does not re-parse, until a Fresh run. SWE.4 (`test_specs`,
`swe4_exporter`) and the DOCX Data Type already compare `.lower()` to `void`;
`ut_target._stub_entry` compares exactly (BACKLOG S4-11). Fixture `Direction/VoidReturn.{h,cpp}`.

**A call that writes (2026-12-08, S3-22).** The parser records what a call MAY write and
Phase 2 decides. `parser._note_call_writes`, from `visit_global_access` at every CALL_EXPR,
keeps (callee key, name, index, target) in `call_arg_writes`: (1) an argument passed where
the callee's declaration takes a non-const pointer or lvalue reference (`_writable_param`;
`void *` yes, `const T *` / function pointers no), at its index -- `_points_at` (the old
`_alias_target` body, now shared) names what it points at: `&x`, an array, a `T&` binding, a
pointer parameter or a local pointer passed on; (2) the object a non-`const`, non-static
method is called on, at index -1 -- `_object_targets` (`_object_root`: `_lvalue_root`, with
`->` reaching what a parameter or local pointer points at) gives a member, a global, a
parameter that reaches the caller, or what a local pointer or reference points at; a local
object is the function's own. A `const` method is not recorded; a call on its own object
(`f()`, `this->f()`) stays with `self_calls`; `operator…` calls are skipped (`operator[]` is
non-const on a read); a virtual method's binding is marked `virtual`, as the parser spreads
the call to the overrides below it (`spread_virtual_calls`). `build_metadata` stores them as
`callArgWrites` ([{callee fid or "", name, index, global|member|param, virtual?}]).
`model_deriver._resolve_call_writes`, before `_propagate_global_access`, decides each: an
argument by the callee's body (`writesParams`, a fixpoint through parameters passed on); the
object by whether the method's body writes a member of its own object (`writesMembers`, its
calls on its own object, its own member-target bindings -- the same fixpoint), for a virtual
one the method named or any override in the caller's `callsIds` of the same name; a callee
with no body in the model (a library, `memset`, one only declared -- the parser keeps
definitions only) by that declaration: written. Why the body and not `const` alone: by
`const` alone, SWE.4 listed a parameter as written in three functions outside the
fixture (`s.sealed()`, `c.markedPublicUnderPrivate(2)`, `op->apply(…)`: non-const methods
that write nothing; measured 2026-12-08, the first whole-sample run). The verdict is a
separate field, `writesByCall`, recomputed every run -- a callee that stops writing takes its
callers' write with it, which a write folded into `writesGlobalIds` would not. It seeds the
propagation (callers inherit the global) and the member fixpoint, and rule 3 names the
callee: `In: writes global(s) through a call: g_s (via memset).`, `... member variable(s)
through a call: ...`, `... parameter(s) by a call: ...`. SWE.4: `test_specs._call_written`
adds `writesByCall` globals and parameters to the written set when the callee is not mocked
(`_global_ids`, `_out_parameter_entries(..., mocked_ids)`, also from `dynamic_specs`).
Publication and the incremental edges do not move: the argument was already walked as a
read. Not counted: an operator on an object (`m_obj += x`), an object a call returns
(`GetCtx()->Update()`), a call through a function pointer or to a constructor, a function
with no prototype. Both fields are in `_FN_PAYLOAD_FIELDS`; a version parsed before has no
`callArgWrites` for the files an incremental run does not re-parse, until a Fresh run.
Fixture `Direction/CallWrites.{h,cpp}` with memset/memcpy from `ExternalLib/ExtMem.h`
(outside every layer root, as `<string.h>` is); `pwPassOn` is now In.

**A pointer moved along an array (2026-12-08, S3-31).** `_points_at` follows `p = g.a + i`,
`p = &g.a[0] + i`, `p = g_tab + 8 - i` and `q = p + 1` down to their pointer or array
operand (`_pointer_operand`: the ONE operand that is a pointer or an array -- `q - p` has
two, a distance; `i + j` none), so the local points into the same object as `p = &g.a[i]`
does; `_lvalue_root`'s `*(p + i) = x` case shares the helper. A read through the moved
pointer stays a read; a pointer a call returns (`p = obj.Get()`) is still not followed
(decided 2026-12-08). The same answer serves a moved pointer handed to a call
(`memset(g_psTab + i, …)`, S3-22). Fixture `Direction/PointerSteps.{h,cpp}`.

**A write inside a macro, and a whole-object `=` (2026-12-08, S3-21).** The cause of the
2026-11-25 limit: `_is_assign_op`, `_is_inc_dec_op` and the `&` / `*` checks read the
operator from the expression's tokens, and inside a macro expansion libclang gives the
macro's own text and what follows it -- the `=` of `#define SET_FLAG(x) ((x) = 1)` and the
`++` of `((x)++)` were never found. They now ask libclang (`_binary_op`:
`cursor.binary_operator`; `_unary_op`: `clang_getCursorUnaryOperatorKind` through ctypes;
libclang 17 on) and keep the tokens as the fallback for an older one, with one warning. A
class-typed `=` is a CALL_EXPR of `operator=` with the left side as its first child
(`_is_assignment_call`; not `a.operator=(b)`): its left side is now written as by a plain
`=` and its right side read. In SWE.4 a global only written (`MX_SET_FLAG(g_x)`) leaves the
Input column, as `++g_x` does outside a macro. Fixture `Direction/MacroWrites.{h,cpp}`.

**`directionReason` (audit trail).** Alongside `direction`, the same loop writes a
human-readable `directionReason` on every function and global so the decision is
verifiable in the interface tables (which surface `f["directionReason"]` as the `reason`
field). Forms:
- `In: function name '<n>' contains 'Set' (writes/updates state).` — rule 1 set.
- `Out: function name '<n>' contains 'Get' (reads/returns state).` — rule 1 get.
- `Out: returns a value (<type>).` — rule 2.
- `In: writes global(s) <names> directly.` — rule 3, direct write.
- `In: writes global(s) transitively: <g> (via <callee(s)>); …` — rule 3, transitive-only
  write; names the direct callee(s) that actually write each global, so the chain
  is auditable.
- `In: writes member variable(s) <names> directly.` — rule 3, own members.
- `In: writes member variable(s) through its own methods: <m> (via <method(s)>); …` — rule 3,
  own members written only by methods it calls on its own object.
- `In: writes through parameter(s) <names>.` — rule 3, through a pointer or reference
  parameter.
- `Out: reads global(s) <names> but writes none.` — rule 3.
- `Out: accesses no globals (reads none, writes none).` — rule 3, pure function.
- Globals: `In/Out: global variables are bidirectional interfaces.`
