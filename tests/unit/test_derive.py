"""Publication, direction, interface ids and printed names, on small hand-made models."""

from analyzer.derive import derive, direction
from analyzer.model import Function, Global, Model, Param, function_key, global_key

GROUPS = {"L.Comp": ("Layer1", "My Group 2")}


def _fn(unit: str, name: str, line: int, file_suffix: str = ".cpp", **facts: object) -> Function:
    types = tuple(str(t) for t in facts.pop("types", ()))  # type: ignore[union-attr]
    namespace = str(facts.pop("namespace", ""))
    returns_value = bool(facts.pop("returns_value", False))
    class_name = facts.pop("class_name", None)
    qualified = f"{namespace}::{name}" if namespace else name
    return Function(
        key=function_key("L.Comp", unit, qualified, types),
        component="L.Comp",
        unit=unit,
        name=name,
        qualified_name=qualified,
        params=tuple(Param(f"p{i}", t) for i, t in enumerate(types)),
        return_type="void",
        file=f"L/c/{unit}{file_suffix}",
        start_line=line,
        end_line=line + 1,
        class_name=class_name,  # type: ignore[arg-type]
        returns_value=returns_value,
        **facts,  # type: ignore[arg-type]
    )


def _model(*functions: Function, globals_: tuple[Global, ...] = ()) -> Model:
    return Model(functions={f.key: f for f in functions}, globals={g.key: g for g in globals_})


def _global(unit: str, name: str, line: int) -> Global:
    return Global(
        global_key("L.Comp", unit, name), "L.Comp", unit, name, name, "int", f"L/c/{unit}.cpp", line
    )


def test_a_function_called_from_another_unit_is_published() -> None:
    helper = _fn("Lib", "helper", 1)
    local = _fn("Lib", "local", 5)
    caller = _fn("App", "run", 1, calls=(helper.key,))
    same_unit_caller = _fn("Lib", "inner", 9, calls=(local.key,))
    derived = derive(_model(helper, local, caller, same_unit_caller), GROUPS)
    assert derived.functions[helper.key].published
    assert not derived.functions[local.key].published


def test_a_global_used_from_another_unit_is_published() -> None:
    shared, private = _global("Lib", "g_shared", 3), _global("Lib", "g_private", 4)
    reader = _fn("App", "run", 1, reads_globals=(shared.key,))
    writer = _fn("Lib", "set", 1, writes_globals=(private.key,))
    derived = derive(_model(reader, writer, globals_=(shared, private)), GROUPS)
    assert derived.globals[shared.key].published
    assert not derived.globals[private.key].published


def test_direction_is_in_for_any_write() -> None:
    assert direction(_fn("U", "a", 1)) == "Out"
    assert direction(_fn("U", "b", 1, writes_globals=("g",))) == "In"
    assert direction(_fn("U", "c", 1, writes_params=("p",))) == "In"
    assert direction(_fn("U", "d", 1, writes_members=True)) == "In"
    assert direction(_fn("U", "e", 1), writes_global_through_calls=True) == "In"


def test_the_words_set_and_get_decide_first() -> None:
    assert direction(_fn("U", "FtlSetEntry", 1, returns_value=True)) == "In"
    assert direction(_fn("U", "adc_get_value", 1, writes_globals=("g",))) == "Out"
    assert direction(_fn("U", "reset", 1, writes_globals=("g",))) == "In"
    assert direction(_fn("U", "offset", 1, returns_value=True)) == "Out"


def test_a_returned_value_is_out_before_any_write() -> None:
    assert direction(_fn("U", "pop", 1, returns_value=True, writes_globals=("g",))) == "Out"


def test_a_global_written_by_a_callee_makes_its_callers_in() -> None:
    g = _global("Lib", "g_count", 3)
    writer = _fn("Lib", "bump", 1, writes_globals=(g.key,))
    middle = _fn("Lib", "step", 5, calls=(writer.key,))
    top = _fn("App", "run", 1, calls=(middle.key,))
    other = _fn("App", "idle", 9)
    derived = derive(_model(writer, middle, top, other, globals_=(g,)), GROUPS)
    assert [derived.functions[f.key].direction for f in (writer, middle, top, other)] == [
        "In",
        "In",
        "In",
        "Out",
    ]


def test_interface_ids_number_by_file_then_line_per_prefix() -> None:
    late = _fn("Uart1", "late", 30)
    early = _fn("Uart1", "early", 10)
    inline = _fn("Uart1", "inline", 2, file_suffix=".h")
    g = _global("Uart1", "g_count", 50)
    derived = derive(_model(late, early, inline, globals_=(g,)), GROUPS)
    ids = {key: info.interface_id for key, info in derived.functions.items()}
    assert ids[early.key] == "PIF_LAYER1_MYGROUP_UART_01"
    assert ids[late.key] == "PIF_LAYER1_MYGROUP_UART_02"
    assert ids[inline.key] == "PIF_LAYER1_MYGROUP_UART_03"
    assert derived.globals[g.key].interface_id == "PIF_LAYER1_MYGROUP_UART_04"


def test_units_that_give_one_code_share_one_count() -> None:
    a, b = _fn("Map", "load", 10), _fn("Map2", "load", 1)
    ids = {key: info.interface_id for key, info in derive(_model(a, b), GROUPS).functions.items()}
    assert ids == {a.key: "PIF_LAYER1_MYGROUP_MAP_01", b.key: "PIF_LAYER1_MYGROUP_MAP_02"}


def test_published_and_private_entries_are_numbered_apart() -> None:
    api, helper = _fn("Lib", "api", 1), _fn("Lib", "helper", 2)
    caller = _fn("App", "run", 1, calls=(api.key,))
    derived = derive(_model(api, helper, caller), GROUPS)
    assert derived.functions[api.key].interface_id == "IF_LAYER1_MYGROUP_LIB_01"
    assert derived.functions[helper.key].interface_id == "PIF_LAYER1_MYGROUP_LIB_01"


def test_overloads_print_their_parameter_types() -> None:
    one = _fn("U", "scale", 1, types=("int",))
    two = _fn("U", "scale", 5, types=("double",))
    names = {k: v.printed_name for k, v in derive(_model(one, two), GROUPS).functions.items()}
    assert names == {one.key: "scale(int)", two.key: "scale(double)"}


def test_one_name_in_two_namespaces_prints_its_scope() -> None:
    a = _fn("U", "init", 1, namespace="a")
    b = _fn("U", "init", 5, namespace="b")
    names = {k: v.printed_name for k, v in derive(_model(a, b), GROUPS).functions.items()}
    assert names == {a.key: "a::init", b.key: "b::init"}


def test_a_unique_name_prints_bare() -> None:
    only = _fn("U", "run", 1, namespace="app", types=("int",))
    assert derive(_model(only), GROUPS).functions[only.key].printed_name == "run"


def test_a_method_prints_its_own_class_only() -> None:
    method = _fn("U", "bump", 1, namespace="app::Outer::Counter", class_name="app::Outer::Counter")
    assert derive(_model(method), GROUPS).functions[method.key].printed_name == "Counter::bump"
