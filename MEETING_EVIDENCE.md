# Meeting evidence

One prompt, in the same chat as the meeting evidence (done: its reply is in). It checks the
functions that another unit reaches, of the biggest meeting topic, and sorts the Data Range
points (step 1 of the data dictionary).
Copy it with the button at its top right.

```
MEETING EVIDENCE 2 - THE FUNCTIONS ANOTHER UNIT REACHES, AND THE DATA RANGES
Same chat as the meeting evidence. Read only. Run nothing. No names in the reply.
Unsure: "to check".

E4 found, of the 60 functions the SWE3-021 comments name: 24 called from another unit of the
same component, 2 whose address another unit stores or passes (26), and 34 others (24 called
only in their own unit, 10 called nowhere). By our rule (SWE3-UI-01) the 26 get an interface
row, the 34 do not.

E5: for each of the 26, in the V6 SWE.3 document of its component:
  row    it has an interface table row        norow  it has none
  For each norow: how the other unit reaches it (the first that fits):
  direct   a plain call f(...)                member   obj.f(...) or p->f(...)
  virtual  through a base class or interface  pointer  through a function pointer or a table
  macro    the call is made by a macro        inline   the call is in an inline function
  ifoff    the call is under an #if that is off in our run
E5 rest: for each of the 34, the same: row or norow.

E6: for each of the 21 SWE3-018 points (Data Range) in checklist.csv, the V6 cell it names,
the first that fits:
  natype   NA for a type of the project (a typedef, enum or class of its own)
  full     the whole range of the C type (0-0xFFFF) where the comment wants the real limits
  purpose  NA for a pointer, struct, union, float or void (NA on purpose, SWE3-UI-04 row 4)
  count    a range missing, or not one range per type of the Data Type cell
  format   the right range, written another way (decimal, signed, other)
  other    none of these
  types: how many different types the natype and full points name.
E6 dict: did the V6 run use a data dictionary (the run's config or log names one)? yes, no or
  tocheck; if yes, its rows in all layers.

Reply with only these lines, filling each _ (counts):
E5: row _ norow _ | direct _ member _ virtual _ pointer _ macro _ inline _ ifoff _
E5 rest: row _ norow _
E6: natype _ full _ purpose _ count _ format _ other _ | types _ | dict _ rows _
```
