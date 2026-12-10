# Fix checks

One block, in the same chat as fix check 4. Copy it with the button at its top right.

The current check. Its answers go to the fix chat. After its reply, the next one replaces it.

## Three shapes

```
FIX CHECK 5 - THREE SHAPES
Same chat. Read only. Run nothing. Unsure: "to check".
No names in the reply: where a shape is asked, replace every name by a letter, and give
equal names the same letter.

LP (SWE3-001): the 10 points that write through a local pointer (fix check 1's pattern).
  For each: how the pointer p gets its value, and where the static member X it points into
  is defined (the line "C::X;" or "T C::X;" outside the class).
  p set:     addr  p = &X.a[N] or p = &X   |  arith  p = X.a + N, or p = q + 1  |  other
  X defined: inside  a file in the component map  |  outside  a project file not in the map
             nowhere  in no project file
UH (SWE3-006): the 3 points on a static member defined in the .cpp ("T C::x = ...;").
  For each: where is class C declared?
  own    this unit's own .h or .cpp  |  other  a header of another unit
  outmap  a file outside the component map
D4 (SWE3-004): the 2 points where a derived class D's unit header row shows its base's members.
  For each point:
  SHAPE  at most 3 lines of the class in its header: its first line(s) up to "{", the line
         that names a nested type (if any), and its last line ("};" or "} X;"). Letters:
         D the class, B the base, K a nested type, x a member; a name equal to another
         keeps the same letter.
  in     where the base's members show in D's row: decl (the declaration cell) | info (the
         description) | both
  base   where B is declared: same (the same header) | other (another unit's header) |
         outmap (outside the component map)
  if     an #if / #else or a macro between "class D" and its "{", or inside the class: yes | no
LOG (SWE3-004): in the V6 run log, the lines that say "never closed" (a declaration whose
  braces did not close): how many, and how many of them point at a file holding one of the
  2 classes above.

Reply with only these lines, filling each _ (counts, or the shape):
LP: p set addr _ arith _ other _ | X defined inside _ outside _ nowhere _
UH: class own _ other _ outmap _
P1 SHAPE: _
P1: in _ | base _ | if _
P2 SHAPE: _
P2: in _ | base _ | if _
LOG: never closed _ | in the 2 classes' files _
```
