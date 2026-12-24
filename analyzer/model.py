"""The model of the code: every function and global the tool documents, as facts read from the code.

Keys:
  component  `<layer>.<component>`, spaces as `-`                 `Layer1.Sample-Core`
  unit       `<component>|<file stem>`: Foo.h and Foo.cpp are one unit
  function   `<unit key>|<qualified name>(<parameter types>)`
  global     `<unit key>|<qualified name>`

File paths are relative to the source root, with `/`.
"""

from dataclasses import dataclass, field
from pathlib import PurePosixPath

KEY_SEP = "|"
SOURCE_SUFFIXES = frozenset({".cpp", ".cc", ".cxx"})
HEADER_SUFFIXES = frozenset({".h", ".hpp", ".hh", ".hxx"})


@dataclass(frozen=True, slots=True)
class Unit:
    key: str
    component: str
    name: str
    files: tuple[str, ...]

    @property
    def has_source(self) -> bool:
        return any(PurePosixPath(f).suffix.lower() in SOURCE_SUFFIXES for f in self.files)


@dataclass(frozen=True, slots=True)
class Param:
    name: str
    type: str


@dataclass(frozen=True, slots=True)
class Function:
    key: str
    component: str
    unit: str
    name: str
    qualified_name: str
    params: tuple[Param, ...]
    return_type: str
    file: str
    start_line: int
    end_line: int
    class_name: str | None
    returns_value: bool
    calls: tuple[str, ...] = ()
    """Keys of the functions it calls that the model holds."""
    reads_globals: tuple[str, ...] = ()
    writes_globals: tuple[str, ...] = ()
    writes_params: tuple[str, ...] = ()
    """Names of the parameters through which it writes what the caller passed."""
    writes_members: bool = False
    """A method that writes its own object's members."""


@dataclass(frozen=True, slots=True)
class Global:
    key: str
    component: str
    unit: str
    name: str
    qualified_name: str
    type: str
    file: str
    line: int


@dataclass(frozen=True, slots=True)
class Diagnostic:
    file: str
    line: int
    message: str


@dataclass(frozen=True, slots=True)
class Model:
    functions: dict[str, Function] = field(default_factory=dict)
    globals: dict[str, Global] = field(default_factory=dict)
    units: dict[str, Unit] = field(default_factory=dict)
    diagnostics: tuple[Diagnostic, ...] = ()


def component_id(layer: str, component: str) -> str:
    return f"{layer}.{component.strip().replace(' ', '-')}"


def unit_key(component: str, unit: str) -> str:
    return f"{component}{KEY_SEP}{unit}"


def function_key(component: str, unit: str, qualified_name: str, param_types: tuple[str, ...]) -> str:
    return f"{unit_key(component, unit)}{KEY_SEP}{qualified_name}({', '.join(param_types)})"


def global_key(component: str, unit: str, qualified_name: str) -> str:
    return f"{unit_key(component, unit)}{KEY_SEP}{qualified_name}"
