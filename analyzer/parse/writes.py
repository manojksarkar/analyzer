"""A call that writes is a write. Resolved once every function is known, and repeated until nothing
changes, so a write passes up any number of calls.

For a callee the project defines, its own writes decide: an argument lands where the callee writes its
parameter, and the object of a method that writes its own members is written. A callee the project only
declares (a library function such as `memset`) is taken at its declaration: a non-const pointer or
reference parameter is written, and so is the object of a non-const method.
"""

from analyzer.parse.body import MEMBER, CallSite, Target
from analyzer.parse.extract import RawFunction


def resolve_call_writes(functions: dict[str, RawFunction]) -> None:
    changed = True
    while changed:
        changed = False
        for fn in functions.values():
            for site in fn.call_sites:
                for target in _written_by(site, functions.get(site.callee)):
                    if target == MEMBER and fn.class_name is None:
                        continue
                    if target not in fn.writes:
                        fn.writes.add(target)
                        changed = True


def _written_by(site: CallSite, callee: RawFunction | None) -> set[Target]:
    written: set[Target] = set()
    if callee is None:
        written.update(target for index, target in site.args if index in site.writable_params)
        if site.object is not None and not site.const_method:
            written.add(site.object)
        return written
    names = {name for kind, name in callee.writes if kind == "param"}
    for index, target in site.args:
        if index < len(callee.params) and callee.params[index].name in names:
            written.add(target)
    if site.object is not None and MEMBER in callee.writes:
        written.add(site.object)
    return written
