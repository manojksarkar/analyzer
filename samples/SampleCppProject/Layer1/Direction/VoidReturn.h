#pragma once

// SWE3-UI-05 rule 2 and SWE3-FD-03 (S3-23): a return written as a typedef of void returns no
// value. libclang spells such a return as written (`VOID`), so only its canonical type says
// void. App/Main.cpp calls every function here, so each one has an interface row.
//
// `VOID` is the name the code under review uses, as a typedef. Only this unit and App/Main.cpp
// include this header; the sample's other `VOID` users (Signal, Diag) do not see it.

typedef void VOID;     // the typedef
typedef VOID VOID_T;   // a typedef of that typedef

VOID   vrStore(int v);   // writes a global: In (rule 3), not "returns a value (VOID)"
VOID_T vrClear(VOID);    // writes a global, through two typedefs: In
VOID   vrPeek(VOID);     // only reads a global: Out by rule 3, no longer by rule 2
VOID  *vrBuffer(VOID);   // a pointer to VOID is a value: Out by rule 2, as before
