// #if inside a statement (2026-11-28). The preprocessor keeps one branch; a flowchart box must
// show only that one: no `#if` / `#else` / `#endif` line, and not the branch the build leaves
// out. The macros are set here, so the fixture does not depend on a layer's macro file.
// tests/unit/test_cfg_missing_header.py builds this file's graph.

#define DIAG_ON  1
#define DIAG_OFF 0
#define DIAG_FEATURE_A DIAG_ON
#define DIAG_FEATURE_B DIAG_OFF

static int s_first;
static int s_second;

static int DiagSum(int a, int b, int c)
{
    return a + b + c;
}

PUBLIC void DiagIfInStatement(int x)
{
#if DIAG_FEATURE_A == DIAG_ON
    s_first = 1;
#else
    s_first = 2;
#endif
    s_second = DiagSum(x,
#if DIAG_FEATURE_B == DIAG_ON
                       10,
#else
                       20,
#endif
                       3);
    {
        s_first = 7;
#if DIAG_FEATURE_B == DIAG_ON
        s_second = 8;
#endif
    }
    if ((x == 1)
#if DIAG_FEATURE_A == DIAG_ON
        && (s_first == 7)
#endif
       )
    {
        s_second = 5;
    }
}
