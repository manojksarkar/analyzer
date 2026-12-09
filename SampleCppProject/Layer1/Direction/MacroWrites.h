#pragma once

// A write inside a macro, and a whole-object `=`, are writes (S3-21, SWE3_WIKI SWE3-UI-05):
// `MX_SET_FLAG(g_x)`, with `#define MX_SET_FLAG(x) ((x) = 1)`, writes g_x as `g_x = 1;` does,
// and so do `MX_BUMP(x)` and `MX_CLEAR(x)`; `g_rec = rec;` on a struct or class type writes
// g_rec. A macro that only reads (`MX_PEEK(x)`) and a copy into a local write nothing.
// App/Main.cpp calls every function here, so each one has an interface row.

#define MX_SET_FLAG(x)   ((x) = 1)
#define MX_BUMP(x)       ((x)++)
#define MX_CLEAR(x)      x = 0
#define MX_PEEK(x)       ((x) + 1)
#define MX_DEREF(p)      (*(p))

struct MxRec { int a; int b; };

void mxRaiseFlag();                  // In: g_mxFlag, inside MX_SET_FLAG
void mxBump();                       // In: g_mxCount, inside MX_BUMP
void mxClear();                      // In: g_mxCount, inside MX_CLEAR
void mxLook();                       // Out: reads g_mxCount inside MX_PEEK, writes nothing
void mxFillThrough(int *pOut);       // In: pOut, MX_DEREF(pOut) = 1
void mxTakeRec(const MxRec &rec);    // In: g_mxRec = rec
void mxGiveRec(MxRec *pOut);         // In: *pOut = g_mxRec
void mxCopyLocal();                  // Out: r = g_mxRec, r is a local

class MxOwner {
public:
    void mxTake(const MxRec &rec);   // In: m_rec = rec
    void mxMark();                   // In: m_n, inside MX_SET_FLAG
private:
    MxRec m_rec;
    int   m_n;
};
