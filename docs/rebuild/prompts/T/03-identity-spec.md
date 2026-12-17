# T.3 Identity and naming spec

**Release:** rule-book track · **Depends on:** 0.1 · **Covers:** C-04 · **Estimate:** 2 days

## Goal
Add exact formats and worked examples to the identity rules in `docs/rebuild/GROUND_RULES.md`, and write
`analyzer/derive/ids.py` so that every id in the system is made in one place.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`, section "Identity and names"
- `OLD_REPO/engine/core/function_names.py`; `OLD_REPO/engine/utils.py` (`make_function_key`, `_path_to_component_unit`)
- `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md`, Risk 6 (interface id collisions)

## Files
- edit `docs/rebuild/GROUND_RULES.md`: add a section "Identity examples"; change no existing rule
- create `analyzer/derive/__init__.py`, `analyzer/derive/ids.py`, `tests/unit/test_ids.py`

## Steps
1. Add a table `Id kind | Format | Regex | Example 1 | Example 2` covering layer, group, component, unit,
   function key, printed function name, interface id, version id (CLI and API).
2. Examples must include: the same group name in two layers; `Foo.h` + `Foo.cpp`; two overloads; one name in
   two namespaces; units `Uart1` and `Uart2`.
3. Pure functions in `ids.py`:
   - `group_id(layer: str, group: str) -> str`
   - `component_id(layer: str, component: str) -> str` (spaces become `-`)
   - `unit_name(path: PurePosixPath) -> str` (file stem)
   - `function_key(component_id: str, unit: str, qualified_name: str, param_types: Sequence[str]) -> str`
   - `printed_names(functions: Sequence[FunctionIdentity]) -> dict[str, str]`: function key -> printed name;
     parameter types or scope added only where two functions of one unit would otherwise print alike
   - `interface_id(prefix: Literal['IF', 'PIF'], layer: str, group: str, unit: str, index: int) -> str`
   - `FunctionIdentity`: a frozen dataclass (key, unit, qualified_name, param_types)
4. Every example in the new table is a test case in `test_ids.py`.

## Do not
- strip digits from any id segment.
- add or change rules; examples only.

## Passing criteria
1. `pytest tests/unit/test_ids.py -q` passes with at least one test per id kind.
2. A test shows `interface_id` for unit `Uart1` differs from unit `Uart2`.
3. A test shows two overloads print differently and a lone function prints without parameter types.
4. A test parses the new Markdown table and checks every regex matches both of its examples.
5. `mypy analyzer` passes.
