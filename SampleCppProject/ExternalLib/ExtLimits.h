/* A class declared outside every layer root (S3-27), like a library's own header.
 * Its file is in no component, so no unit header table lists the class. Its static member
 * is defined in Layer1/Diag/LongDeclShapes.cpp, and that definition is the member's only
 * row: SWE3-UH-01 row 5 leaves a definition out only because the class's row declares it.
 */
#ifndef EXT_LIMITS_H
#define EXT_LIMITS_H

class ExtLimits {
public:
    static int s_max;
};

#endif /* EXT_LIMITS_H */
