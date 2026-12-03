#include "TypedefPointers.h"

void tpSetLba(P_TpEntry pEntry, int lba) {
    pEntry->lba = lba;
}

void tpClear(TpHandle hEntry) {
    hEntry->lba = 0;
    hEntry->ppn = 0;
}

int tpGetLba(PC_TpEntry pEntry) {
    return pEntry->lba;
}

int tpLoad(int lba) {
    TpEntry_t e = {0, 0};
    tpSetLba(&e, lba);
    return lba;
}
