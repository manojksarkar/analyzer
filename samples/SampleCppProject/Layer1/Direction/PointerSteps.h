#pragma once

// A local pointer moved along an array still points into the same variable (S3-31,
// SWE3_WIKI SWE3-UI-05): `p = g.a + i`, `p = &g.a[0] + i` and `q = p + 1` point where
// `p = &g.a[i]` does, so a write through them is a write to that variable. A read through
// them stays a read, and a distance (`q - p`) points at nothing.
// App/Main.cpp calls every public method here, so each one has an interface row.

struct PsEntry { int f; int g; };
struct PsBlock { PsEntry a[8]; };

class PsStore {
public:
    static PsBlock s_block;            // a static member: a global
};

class PsSteps {
public:
    void psPutPlus(int i);             // In: PsStore::s_block, p = s_block.a + i
    void psPutAddrPlus(int i);         // In: PsStore::s_block, p = &s_block.a[0] + i
    void psPutNext(int i);             // In: PsStore::s_block, q = p + 1
    void psPutFromEnd(int i);          // In: g_psTab, p = g_psTab + 8 - i
    void psPutRow(int i);              // In: m_rows, p = m_rows + i
    void psClearFrom(int i);           // In: g_psTab, memset(g_psTab + i, ...)
    void psMeasure(int i);             // In: g_psGap only; q - p is a distance
    int  psPeekPlus(int i) const;      // reads g_psTab through p = g_psTab + i, writes nothing
private:
    PsEntry m_rows[4];
};
