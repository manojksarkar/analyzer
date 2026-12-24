"""What a body calls, reads and writes: one small function per rule of `analyzer/parse/body.py`."""

import pytest

from analyzer.config import load_document_config
from analyzer.model import Model
from analyzer.parse import parse_project
from tests.sample_run import TOOLCHAIN

OTHER_H = "void otherWork();\n"
OTHER_CPP = '#include "Other.h"\nvoid otherWork() {}\n'
BODY_CPP = """\
#include "Other.h"

int g;
int g2;
int g_arr[4];
struct Rec { int a; static int s_count; };
int Rec::s_count = 0;
Rec g_rec;
struct Num { Num &operator=(int v); Num &operator+=(int v); };
Num g_num;
#define SET(x) ((x) = 1)

void fill(int *p);
void look(const int *p);
int *give();

int readG() { return g; }
void writeG() { g = 1; }
void bumpG() { g += 1; }
void macroWrite() { SET(g2); }
void byRef(int &r) { r = 1; }
void byValue(int v) { v = 1; }
void byPtr(int *p) { *p = 1; }
void byArrow(Rec *p) { p->a = 1; }
void byIndex(int *p, int i) { p[i] = 1; }
void localToGlobal() { int *q = &g_arr[1]; *q = 1; }
void localToParam(int *p) { int *q = p + 1; q[0] = 1; }
void localRef() { Rec &r = g_rec; r.a = 1; }
void staticThroughObject(Rec &r) { r.s_count = 1; }
void returnedPointer() { *give() = 1; }
void callsWriter(int *q) { byPtr(q); }
void callsWriterOnGlobal() { callsWriter(&g); }
void callsLibrary(int *q) { fill(q); }
void callsConstLibrary(int *q) { look(q); }
void objectAssign() { g_num = 3; }
void objectUpdate() { g_num += 3; }
void callsOther() { otherWork(); }

class Counter {
public:
    void bump() { m_n++; }
    void reset() { this->m_n = 0; }
    int get() const { return m_n; }
    void viaBump() { bump(); }
private:
    int m_n;
};
void usesCounter(Counter &c) { c.bump(); }
int usesConstCounter(const Counter &c) { return c.get(); }
"""
UNIT = "L.Lib|Body|"

# function: (calls, reads, writes to globals, writes through parameters, writes its own members)
CASES = {
    "readG()": ((), ("g",), (), (), False),
    "writeG()": ((), (), ("g",), (), False),
    "bumpG()": ((), ("g",), ("g",), (), False),
    "macroWrite()": ((), (), ("g2",), (), False),
    "byRef(int &)": ((), (), (), ("r",), False),
    "byValue(int)": ((), (), (), (), False),
    "byPtr(int *)": ((), (), (), ("p",), False),
    "byArrow(Rec *)": ((), (), (), ("p",), False),
    "byIndex(int *, int)": ((), (), (), ("p",), False),
    "localToGlobal()": ((), ("g_arr",), ("g_arr",), (), False),
    "localToParam(int *)": ((), (), (), ("p",), False),
    "localRef()": ((), ("g_rec",), ("g_rec",), (), False),
    "staticThroughObject(Rec &)": ((), (), ("Rec::s_count",), (), False),
    "returnedPointer()": ((), (), (), (), False),
    "callsWriter(int *)": (("byPtr(int *)",), (), (), ("q",), False),
    "callsWriterOnGlobal()": (("callsWriter(int *)",), ("g",), ("g",), (), False),
    "callsLibrary(int *)": ((), (), (), ("q",), False),
    "callsConstLibrary(int *)": ((), (), (), (), False),
    "objectAssign()": ((), (), ("g_num",), (), False),
    "objectUpdate()": ((), ("g_num",), ("g_num",), (), False),
    "callsOther()": (("L.Lib|Other|otherWork()",), (), (), (), False),
    "Counter::bump()": ((), (), (), (), True),
    "Counter::reset()": ((), (), (), (), True),
    "Counter::get()": ((), (), (), (), False),
    "Counter::viaBump()": (("Counter::bump()",), (), (), (), True),
    "usesCounter(Counter &)": (("Counter::bump()",), (), (), ("c",), False),
    "usesConstCounter(const Counter &)": (("Counter::get()",), (), (), (), False),
}


@pytest.fixture(scope="module")
def model(tmp_path_factory: pytest.TempPathFactory) -> Model:
    base = tmp_path_factory.mktemp("body")
    lib = base / "src" / "L" / "Lib"
    lib.mkdir(parents=True)
    for name, text in (("Other.h", OTHER_H), ("Other.cpp", OTHER_CPP), ("Body.cpp", BODY_CPP)):
        (lib / name).write_text(text, encoding="utf-8")
    config = base / "config.json"
    config.write_text('{"layers": {"L": {"path": "L", "groups": {"G": {"Lib": "Lib"}}}}}', encoding="utf-8")
    return parse_project(base / "src", load_document_config(config), TOOLCHAIN)


def _short(keys: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(key.removeprefix(UNIT) for key in keys)


def test_every_function_is_a_case(model: Model) -> None:
    assert model.diagnostics == ()
    assert sorted(_short(tuple(model.functions))) == sorted([*CASES, "L.Lib|Other|otherWork()"])


@pytest.mark.parametrize(("name", "expected"), CASES.items(), ids=list(CASES))
def test_body_facts(model: Model, name: str, expected: tuple[object, ...]) -> None:
    fn = model.functions[UNIT + name]
    found = (
        _short(fn.calls),
        _short(fn.reads_globals),
        _short(fn.writes_globals),
        fn.writes_params,
        fn.writes_members,
    )
    assert found == expected
