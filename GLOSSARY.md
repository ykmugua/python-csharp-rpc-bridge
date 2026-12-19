# Python-C# RPC Bridge

This context exposes Python business functions and remote objects to C#.

## Language

**DTO / value object**:
A plain data contract sent across one RPC call by value, with no remote lifetime and no persistent identity.
_Avoid_: data class, POCO, model

**Stateful proxy**:
A C# object that represents one remote Python object whose state persists across calls.
_Avoid_: DTO, value object, wrapper

**Raw JSON string payload**:
A JSON document passed across the RPC boundary as the contents of a Python `str` parameter and parsed explicitly by the business function.
_Avoid_: DTO, JSON object payload, JsonObject

**Nested DTO**:
A **DTO** whose field is another **DTO**.
_Avoid_: recursive DTO, deep object

**DTO nesting depth**:
The number of **DTO** layers along a field path, counting the outermost **DTO** as layer one. A three-layer limit means the third layer **DTO** contains only scalar or datetime fields.
_Avoid_: arbitrary nesting, recursion depth

**Recursive DTO graph**:
A set of **DTO** types whose fields can refer back to an already visited **DTO** type, directly or indirectly.
_Avoid_: arbitrary nesting, nested DTO

**Array rank**:
The number of list layers in a Python annotation. `list[int]` has array rank one; `list[list[int]]` has array rank two. A rank limit is separate from **DTO nesting depth**.
_Avoid_: dimensions, matrix depth

**Build output root**:
An absolute directory configured by `build.json`. `build.bat` writes build artifacts directly into it, independently of the selected module.
_Avoid_: output dir, publish dir, target dir

**Pre-build source backup**:
A timestamped copy of the selected Python business source file created before compile or pack and stored in the `bak` directory next to `build.bat`.
_Avoid_: git snapshot, commit, version history

**Generation example**:
The checked-in Python business module, its local dependency package, and its build entry used to demonstrate the scan-and-generate workflow.
_Avoid_: sample module, demo project

**Local dependency package**:
A Python package under a **generation example** whose modules the entry module imports; the generator copies it beside the generated backend.
_Avoid_: helper folder, shared library, model package

**Calling example**:
The checked-in C# program used to demonstrate calling a generated module through the bridge runtime.
_Avoid_: client demo, usage sample, test app

**Project root variable**:
The user-level `RPC_PROJECT_ROOT` environment variable that points at the repository root; `build.bat` reads it to locate `src` and `toolchain` when invoked from any working directory, and the runtime uses it as a fallback location for the project virtual environment Python.
_Avoid_: install path, home directory variable

**Restart circuit breaker**:
A sliding-window limit on backend crashes and timeouts (default three within 60 seconds) that blocks starting the backend until older crashes leave the window; a threshold of zero disables it.
_Avoid_: restart throttle, crash limit

**Restart on timeout**:
An opt-in runtime policy that starts a fresh backend after a timeout stops the previous one; disabled by default, and failed calls are never replayed.
_Avoid_: auto-retry, transparent reconnect

Build output roots are absolute paths only; relative paths are rejected with a clear build error.

Pre-build source backups are relative to the directory containing build.bat; the configured build output root remains absolute.

