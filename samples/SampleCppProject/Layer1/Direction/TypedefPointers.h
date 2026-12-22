#pragma once

// SWE.4 (S4-5): a parameter whose pointer comes from a typedef has no `*` in its type's
// spelling, and is still a pointer: written through, it is an Expected Result, not an Input.
// A typedef of a pointer to const stays an Input. App/Main.cpp calls every function here,
// so each one has a test specification, and each call is a mock in its caller's.

typedef struct TpEntry { int lba; int ppn; } TpEntry_t, *P_TpEntry;   // the C idiom
typedef P_TpEntry TpHandle;                                           // a typedef of a typedef
typedef const TpEntry* PC_TpEntry;                                    // a pointer to const

void tpSetLba(P_TpEntry pEntry, int lba);   // writes pEntry->lba: Expected, not Input
void tpClear(TpHandle hEntry);              // writes through two typedefs: Expected, not Input
int  tpGetLba(PC_TpEntry pEntry);           // reads only, through const: stays an Input
int  tpLoad(int lba);                       // mocks tpSetLba: its Test Steps set `e`, not pass it in
