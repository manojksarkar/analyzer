"""The sample project through the derive step: publication, direction, interface ids, printed names, and
the golden file that holds all of it."""

import json
import re

import pytest

from analyzer.derive import Derived
from analyzer.model import Model
from analyzer.snapshot import snapshot
from tests.sample_run import GOLDEN, SAMPLE_ROOT, derive_sample, parse_sample

# `void f(int *p);   // In: ...`: the sample states the expected direction beside a declaration.
ANNOTATED = re.compile(r"\b(?P<name>~?\w+)\s*\([^;]*\)\s*(?:const\s*)?;\s*//\s*(?P<direction>In|Out)\b")


def _annotated_cases() -> list[tuple[str, str, str]]:
    cases = []
    for header in sorted(SAMPLE_ROOT.rglob("*.h"), key=lambda path: path.as_posix()):
        for line in header.read_text(encoding="utf-8").splitlines():
            match = ANNOTATED.search(line)
            if match:
                cases.append((header.stem, match["name"], match["direction"]))
    return cases


CASES = _annotated_cases()


def test_the_sample_states_its_expected_directions() -> None:
    assert len(CASES) >= 50


@pytest.mark.parametrize(("unit", "name", "expected"), CASES, ids=[f"{u}.{n}" for u, n, _ in CASES])
def test_direction_matches_the_sample(
    sample_model: Model, sample_derived: Derived, unit: str, name: str, expected: str
) -> None:
    found = {
        key: sample_derived.functions[key].direction
        for key, fn in sample_model.functions.items()
        if (fn.unit, fn.name) == (unit, name)
    }
    assert found, f"{unit}.{name} was not found in the model"
    assert set(found.values()) == {expected}, found


def test_published_totals(sample_derived: Derived) -> None:
    """How many entries are published and which way they point: a change here moves every document."""
    functions = sample_derived.functions.values()
    assert sum(info.published for info in functions) == 190
    assert sum(info.direction == "In" for info in functions) == 97
    published_globals = sorted(key for key, info in sample_derived.globals.items() if info.published)
    assert published_globals == [
        "Layer1.Access|NestedTypes|NestedOwner::s_publicCount",
        "Layer1.Diag|ClassStatics|StatCounters::s_publicCount",
        "Layer1.Diag|StaticViaObject|ViaCounters::s_mark",
        "Layer1.Diag|StaticViaObject|ViaCounters::s_seenOnlyViaObject",
        "Layer1.Sample-Core|Core|g_sharedTick",
        "Layer1.Util|Util|g_utilBase",
    ]


def test_interface_ids(sample_derived: Derived) -> None:
    core = "Layer1.Sample-Core|Core|"
    ids = {key: info.interface_id for key, info in sample_derived.functions.items()}
    assert ids[core + "coreAdd(int, int)"] == "IF_LAYER1_MYSAMPLE_CORE_01"
    assert ids[core + "coreReset()"] == "PIF_LAYER1_MYSAMPLE_CORE_11"
    assert sample_derived.globals[core + "g_sharedTick"].interface_id == "IF_LAYER1_MYSAMPLE_CORE_12"
    every = [*ids.values(), *(info.interface_id for info in sample_derived.globals.values())]
    assert len(set(every)) == len(every)


def test_printed_names_tell_a_unit_s_functions_apart(sample_derived: Derived) -> None:
    unit = "Layer1.Cross|Overloads|"
    names = {key: info.printed_name for key, info in sample_derived.functions.items()}
    assert names[unit + "ovlScale(int)"] == "ovlScale(int)"
    assert names[unit + "fastpath::ovlInit(int)"] == "fastpath::ovlInit"
    assert names[unit + "OvlShape::resize(int, int)"] == "OvlShape::resize(int, int)"
    assert names["Layer1.Sample-Core|Core|coreAdd(int, int)"] == "coreAdd"
    by_unit: dict[str, list[str]] = {}
    for key, name in names.items():
        by_unit.setdefault(key.rsplit("|", 1)[0], []).append(name)
    assert {unit: n for unit, n in by_unit.items() if len(set(n)) < len(n)} == {}


def test_the_sample_matches_the_golden_file(sample_model: Model, sample_derived: Derived) -> None:
    """A change here is a change to every document. If it is intended, run `python -m tools.update_golden`
    and commit the golden file's diff with the change, saying why it moved."""
    expected = json.loads((GOLDEN / "sample.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(snapshot(sample_model, sample_derived))) == expected


def test_two_runs_give_the_same_snapshot(sample_model: Model, sample_derived: Derived) -> None:
    again = parse_sample()
    first = json.dumps(snapshot(sample_model, sample_derived), sort_keys=True)
    assert json.dumps(snapshot(again, derive_sample(again)), sort_keys=True) == first
