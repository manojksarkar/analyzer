#include "PointerSteps.h"
// memset, from outside the project as <string.h> is.
#include "../../ExternalLib/ExtMem.h"

PsBlock PsStore::s_block;
static PsEntry g_psTab[8];
static int     g_psGap;

void PsSteps::psPutPlus(int i) {
    PsEntry *p = PsStore::s_block.a + i;
    p->f = i;
}

void PsSteps::psPutAddrPlus(int i) {
    PsEntry *p = &PsStore::s_block.a[0] + i;
    p->g = i;
}

void PsSteps::psPutNext(int i) {
    PsEntry *p = &PsStore::s_block.a[i];
    PsEntry *q = p + 1;
    q->f = 0;
}

void PsSteps::psPutFromEnd(int i) {
    PsEntry *p = g_psTab + 8 - i;
    p->f = 1;
}

void PsSteps::psPutRow(int i) {
    PsEntry *p = m_rows + i;
    p->g = 2;
}

void PsSteps::psClearFrom(int i) {
    memset(g_psTab + i, 0, sizeof(PsEntry));
}

void PsSteps::psMeasure(int i) {
    PsEntry *p = &g_psTab[0];
    PsEntry *q = &g_psTab[i];
    g_psGap = (int)(q - p);
}

int PsSteps::psPeekPlus(int i) const {
    const PsEntry *p = g_psTab + i;
    return p->f;
}
