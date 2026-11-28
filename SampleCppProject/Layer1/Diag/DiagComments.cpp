// Comments inside a function, in Korean (2026-11-28). libclang gives a statement's place in
// BYTES; a Korean character is 3 bytes in UTF-8 (2 in CP949). Each box of the flowchart must
// read the code only: no comment, and no statement cut at the wrong place.
// tests/unit/test_cfg_missing_header.py builds this file's graph, in UTF-8 and in CP949.

static int s_mode;
static int s_count;

static int DiagScale(int value, int factor)
{
    return value * factor;
}

PUBLIC void DiagComments(int x)
{
    /// 값을 초기화한다
    s_mode = 0;
    s_count = 1; /// 두 번째 값
    /* 블록 주석 */ s_mode = 2;
    s_count = DiagScale(x,   /// 첫 번째 인자
                        3);  /// 두 번째 인자
    if ((x == 1) &&  /// 조건 설명
        (s_mode == 2))
    {
        s_count = 5; // 한글 "주석" 입니다
    }
}
