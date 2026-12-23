#include "CallWrites.h"
// memset and memcpy, from outside the project as <string.h> is: no body to look at.
#include "../../ExternalLib/ExtMem.h"

static CwRec  g_cwRec;
static CwRec  g_cwCopy;
static int    g_cwA;
static int    g_cwB;
static int    g_cwC;
static int    g_cwTab[4];
static CwList g_cwList;

void CwList::cwClear() { m_n = 0; }
int  CwList::cwCount() const { return m_n; }
void CwList::cwTouch() { int seen = m_n; (void)seen; }

void cwFill(int *p, int v) { *p = v; }
void cwPeek(const int *p) { int seen = *p; (void)seen; }
void cwLookOnly(int *p) { int seen = *p; (void)seen; }
void cwSetRef(int &r) { r = 1; }

void cwMemset() { memset(&g_cwRec, 0, sizeof(g_cwRec)); }
void cwMemcpy() { memcpy(&g_cwCopy, &g_cwRec, sizeof(g_cwCopy)); }
void cwFillGlobal() { cwFill(&g_cwA, 2); }
void cwPeekGlobal() { cwPeek(&g_cwA); }
void cwLookGlobal() { cwLookOnly(&g_cwA); }
void cwRefGlobal() { cwSetRef(g_cwB); }
void cwLibGlobal() { cwLibWrite(&g_cwB); }
void cwLibReadGlobal() { cwLibRead(&g_cwB); }
void cwFillTable() { cwFill(g_cwTab, 3); }
void cwPassOn(int *pOut) { cwFill(pOut, 4); }
void cwPassOnGlobal() { cwPassOn(&g_cwC); }
void cwClearGlobalList() { g_cwList.cwClear(); }
void cwCountGlobalList() { int n = g_cwList.cwCount(); (void)n; }
void cwTouchGlobalList() { g_cwList.cwTouch(); }
void cwLibResetGlobalList() { g_cwList.cwLibReset(); }
void cwClearVia(CwList *pList) { pList->cwClear(); }

void CwOwner::cwReset() { m_list.cwClear(); }
void CwOwner::cwLook() { int n = m_list.cwCount(); (void)n; }
void CwOwner::cwFillMember() { cwFill(&m_x, 5); }
