#include "MacroWrites.h"

static int   g_mxFlag;
static int   g_mxCount;
static MxRec g_mxRec;

void mxRaiseFlag() { MX_SET_FLAG(g_mxFlag); }
void mxBump() { MX_BUMP(g_mxCount); }
void mxClear() { MX_CLEAR(g_mxCount); }
void mxLook() { int seen = MX_PEEK(g_mxCount); (void)seen; }
void mxFillThrough(int *pOut) { MX_DEREF(pOut) = 1; }
void mxTakeRec(const MxRec &rec) { g_mxRec = rec; }
void mxGiveRec(MxRec *pOut) { *pOut = g_mxRec; }
void mxCopyLocal() { MxRec r; r = g_mxRec; (void)r; }

void MxOwner::mxTake(const MxRec &rec) { m_rec = rec; }
void MxOwner::mxMark() { MX_SET_FLAG(m_n); }
