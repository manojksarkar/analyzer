"""The sample project through the parse: units, functions, globals and the code's own errors."""

import json
from collections import Counter

from analyzer.model import Model, model_data
from tests.sample_run import parse_sample

FUNCTIONS_PER_COMPONENT = {
    "Layer1.Access": 35,
    "Layer1.App": 19,
    "Layer1.Cross": 40,
    "Layer1.Diag": 62,
    "Layer1.Iface": 134,
    "Layer1.Lib": 15,
    "Layer1.Math": 7,
    "Layer1.Outer": 2,
    "Layer1.Sample-Core": 28,
    "Layer1.Signal": 4,
    "Layer1.Util": 13,
}
DELIBERATE_ERRORS = {
    "Layer1/Diag/ArmCompilerHeaders.cpp",  # Arm-only headers and intrinsics
    "Layer1/Diag/MissingHeaderSwitch.cpp",  # a header that is not there
    "Layer1/Direction/VoidReturn.h",  # its own `typedef void VOID` meets -DVOID=void
}


def test_units_pair_a_source_file_with_its_header(sample_model: Model) -> None:
    assert len(sample_model.units) == 72
    assert sum(unit.has_source for unit in sample_model.units.values()) == 64
    assert sample_model.units["Layer1.Sample-Core|Core"].files == (
        "Layer1/Sample/Core/Core.cpp",
        "Layer1/Sample/Core/Core.h",
    )
    assert sample_model.units["Layer1.Sample-Core|SharedDefs"].files == ("Layer1/Sample/Core/SharedDefs.h",)


def test_functions_per_component(sample_model: Model) -> None:
    assert len(sample_model.functions) == 359
    assert Counter(fn.component for fn in sample_model.functions.values()) == FUNCTIONS_PER_COMPONENT


def test_overloads_are_kept_apart(sample_model: Model) -> None:
    unit = "Layer1.Cross|Overloads|"
    for name in (
        "ovlScale(int)",
        "ovlScale(int, int)",
        "ovlScale(float)",
        "OvlShape::resize(int)",
        "OvlShape::resize(int, int)",
    ):
        assert unit + name in sample_model.functions


def test_one_name_in_two_namespaces(sample_model: Model) -> None:
    fast = sample_model.functions["Layer1.Cross|Overloads|fastpath::ovlInit(int)"]
    slow = sample_model.functions["Layer1.Cross|Overloads|slowpath::ovlInit(int)"]
    assert (fast.name, slow.name) == ("ovlInit", "ovlInit")


def test_a_method_knows_its_class(sample_model: Model) -> None:
    resize = sample_model.functions["Layer1.Cross|Overloads|OvlShape::resize(int, int)"]
    assert resize.class_name == "OvlShape"
    assert sample_model.functions["Layer1.Cross|Overloads|ovlScale(int)"].class_name is None


def test_globals(sample_model: Model) -> None:
    assert len(sample_model.globals) == 70
    core = sorted(g.name for g in sample_model.globals.values() if g.component == "Layer1.Sample-Core")
    assert core == ["g_count", "g_result", "g_sharedTick"]
    assert {g.unit for g in sample_model.globals.values() if g.component == "Layer1.Sample-Core"} == {"Core"}


def test_a_static_class_member_is_a_global(sample_model: Model) -> None:
    assert "Layer1.Access|NestedTypes|NestedOwner::s_publicCount" in sample_model.globals


def test_an_emulator_file_is_not_read(sample_model: Model) -> None:
    keys = [*sample_model.units, *sample_model.functions, *sample_model.globals]
    assert not [key for key in keys if "Emul" in key]


def test_a_nested_folder_is_its_own_component(sample_model: Model) -> None:
    outer = [fn for fn in sample_model.functions.values() if fn.component == "Layer1.Outer"]
    assert len(outer) == 2
    assert {fn.file.rsplit("/", 1)[0] for fn in outer} == {"Layer1/Outer/Inner"}


def test_only_the_deliberate_errors_are_reported(sample_model: Model) -> None:
    assert len(sample_model.diagnostics) == 10
    assert {d.file for d in sample_model.diagnostics} == DELIBERATE_ERRORS


def test_two_runs_give_the_same_json(sample_model: Model) -> None:
    first = json.dumps(model_data(sample_model), sort_keys=True)
    assert json.dumps(model_data(parse_sample()), sort_keys=True) == first
