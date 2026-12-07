#include "VoidReturn.h"

static int g_vrCount = 0;
static char g_vrBuf[8];

VOID vrStore(int v) {
    g_vrCount = v;
}

VOID_T vrClear(VOID) {
    g_vrCount = 0;
}

VOID vrPeek(VOID) {
    int seen = g_vrCount;
    (void)seen;
}

VOID *vrBuffer(VOID) {
    return g_vrBuf;
}
