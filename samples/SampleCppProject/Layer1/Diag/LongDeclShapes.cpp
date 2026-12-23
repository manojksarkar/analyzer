#include "LongDeclShapes.h"
#include "../../ExternalLib/ExtLimits.h"

// Uses every type above, so they are genuinely this unit's own and the unit has a function.
int longShapesChecksum(void) {
    LongRegisterBank bank;
    LongFrame frame;
    LongWord word;
    LongPacket_t packet;
    BraceInComment inComment;
    OpenBraceInComment openComment;
    BraceInString inString;
    Exactly60 e60;
    Exactly61 e61;
    CondHead cond;
    CondHeadAfter after;
    (void)bank; (void)frame; (void)word; (void)packet; (void)inComment;
    (void)openComment; (void)inString; (void)e60; (void)e61;
    (void)cond; (void)after;
    return (int)OP_LAST;
}

// Case 12 (S3-27): a static member of a class declared outside the component map. No unit
// lists ExtLimits, so this definition is listed, with its value.
int ExtLimits::s_max = 100;
