"""The model and what was derived from it, as plain data for JSON: sorted, no path outside the source
root, the same on every machine. `analyzer model` writes it; the golden test compares it."""

import json
from typing import Any

from analyzer.derive import Derived
from analyzer.model import Model


def snapshot(model: Model, derived: Derived) -> dict[str, Any]:
    functions = {}
    for key, fn in model.functions.items():
        info = derived.functions[key]
        functions[key] = {
            "interface_id": info.interface_id,
            "printed_name": info.printed_name,
            "published": info.published,
            "direction": info.direction,
            "params": [[p.name, p.type] for p in fn.params],
            "return_type": fn.return_type,
            "returns_value": fn.returns_value,
            "lines": [fn.file, fn.start_line, fn.end_line],
            "class_name": fn.class_name,
            "calls": list(fn.calls),
            "reads_globals": list(fn.reads_globals),
            "writes_globals": list(fn.writes_globals),
            "writes_params": list(fn.writes_params),
            "writes_members": fn.writes_members,
        }
    globals_ = {
        key: {
            "interface_id": derived.globals[key].interface_id,
            "published": derived.globals[key].published,
            "type": g.type,
            "line": [g.file, g.line],
        }
        for key, g in model.globals.items()
    }
    return {
        "units": {key: list(unit.files) for key, unit in model.units.items()},
        "functions": functions,
        "globals": globals_,
        "diagnostics": [[d.file, d.line, d.message] for d in model.diagnostics],
    }


def to_json(data: object) -> str:
    """Keys sorted, two-space indent, one final newline: write it with `newline="\\n"`."""
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
