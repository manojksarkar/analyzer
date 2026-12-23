# Sample project

`SampleCppProject/` is a small C++ code base written by the team as a test fixture: every case the
analyzer must handle appears in it at least once — overloads, one name in two namespaces, `#if` regions,
virtual dispatch, calls through function pointers, writes through pointer parameters, loops, `switch`
with fall-through, early returns. It holds no code from any product. `sample.config.json` maps its folders
to groups and components.

| Folder | What it tests |
|---|---|
| `Layer1/Sample` | The basic group: a core, a library and utilities calling each other |
| `Layer1/Flow` | Flowchart shapes: every branch, loop and jump statement |
| `Layer1/Direction`, `Layer1/Access` | In/Out direction: globals, pointer parameters, members |
| `Layer1/Hub`, `Layer1/Poly` | Calls across components, virtual calls, function-pointer tables |
| `Layer1/Math`, `Layer1/App`, `Layer1/Outer` | Namespaces, overloads, nested folders |
| `Layer1/Signal`, `Layer1/Types`, `Layer1/Diag` | Types, enums, structs, macros, headers that do not compile alone |
| `ExternalLib` | Headers outside every component, included from the layer |
