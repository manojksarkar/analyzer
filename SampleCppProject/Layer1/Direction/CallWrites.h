#pragma once

// A call that writes is a write (S3-22, SWE3_WIKI SWE3-UI-05): a variable handed to a call
// that writes it, by address or by reference, and the object a method is called on when the
// method writes a member of it. The callee's body decides when the project has one; a
// function the project only declares, or a library one (`memset`), is taken at its
// declaration: a non-const pointer or reference parameter is written, and so is the object of
// a non-const method. App/Main.cpp calls every function here, so each one has an interface
// row and its Direction can be read.

struct CwRec { int a; int b; };

class CwList {
public:
    void cwClear();                 // writes m_n: the object it is called on is written
    int  cwCount() const;           // const: the object is only read
    void cwTouch();                 // non-const, but its body writes nothing of the object
    void cwLibReset();              // declared, never defined: non-const, may write
private:
    int m_n;
};

void cwFill(int *p, int v);         // writes through p
void cwPeek(const int *p);          // reads through p only
void cwLookOnly(int *p);            // non-const, but its body only reads through p
void cwSetRef(int &r);              // writes through a reference
void cwLibWrite(int *p);            // declared, never defined: may write through p
void cwLibRead(const int *p);       // declared, never defined: const, a read

void cwMemset();                    // In: g_cwRec, through memset -- the shape `f(&x, N)`
void cwMemcpy();                    // In: g_cwCopy; memcpy's source, g_cwRec, stays a read
void cwFillGlobal();                // In: g_cwA, through cwFill
void cwPeekGlobal();                // Out: cwPeek only reads g_cwA
void cwLookGlobal();                // Out: the body decides, and cwLookOnly only reads
void cwRefGlobal();                 // In: g_cwB, through a reference
void cwLibGlobal();                 // In: g_cwB, through a function only declared
void cwLibReadGlobal();             // Out: a const parameter
void cwFillTable();                 // In: g_cwTab, an array passed
void cwPassOn(int *pOut);           // In: its parameter, which cwFill writes
void cwPassOnGlobal();              // In: g_cwC, through cwPassOn and on to cwFill
void cwClearGlobalList();           // In: g_cwList, through cwClear, which writes it
void cwCountGlobalList();           // Out: a const method only reads g_cwList
void cwTouchGlobalList();           // Out: the body decides, and cwTouch writes nothing
void cwLibResetGlobalList();        // In: g_cwList, a method only declared, not const
void cwClearVia(CwList *pList);     // In: what its parameter points at, through cwClear

class CwOwner {
public:
    void cwReset();                 // In: m_list, through cwClear, which writes it
    void cwLook();                  // Out: a const method on a member object
    void cwFillMember();            // In: m_x, through cwFill
private:
    CwList m_list;
    int    m_x;
};
