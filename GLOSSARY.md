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
A sliding-window limit on backend crashes and timeouts that blocks starting the backend until older crashes leave the window; a threshold of zero disables it.
_Avoid_: restart throttle, crash limit

**Restart on timeout**:
An opt-in runtime policy that starts a fresh backend after a timeout stops the previous one; disabled by default, and failed calls are never replayed.
_Avoid_: auto-retry, transparent reconnect

**RPC protocol channel**:
The stdout byte stream reserved for length-prefixed JSON frames. Business output and diagnostics must not write to it.
_Avoid_: stdout, console, diagnostic stream

**Diagnostic stream**:
The stderr stream used for Python backend diagnostics and redirected business `print()` output.
_Avoid_: stdout, RPC protocol channel, log file

**RPC error response**:
A framed JSON response carrying `error.type`, `error.message`, and an optional traceback for one failed request.
_Avoid_: log, exception, diagnostic stream

**Backend stderr tail**:
The bounded in-memory tail of Python stderr captured by the C# client and attached to diagnostic exceptions.
_Avoid_: log file, trace, console log

**Log root**:
The top-level `logs/` directory containing separate `build/` and `runtime/` partitions, each subdivided into local date folders.
_Avoid_: output dir, bak, diagnostics file

**Build-stage log**:
A per-build file under `logs/build/<yyyy-MM-dd>/`, named `build_<module>_<HH_mm_ss>.log`, recording one `build.bat` run including source backup, generation, compile, pack, and failure diagnostics.
_Avoid_: runtime log, stderr tail, build output

**Runtime-stage log**:
A per-start JSON Lines file under `logs/runtime/<yyyy-MM-dd>/`, named `runtime_<module>_<HH_mm_ss>.log`, recording significant backend lifecycle events, serious RPC failures, and explicit entries emitted through the **Business logging API**.
_Avoid_: build-stage log, RPC error response, backend stderr tail

**Business logging API**:
A Python helper module that business code imports to emit runtime-stage log entries through the bridge's logging pipeline.
_Avoid_: print, stdout, RPC response, ad hoc file writes

**Ref parameter**:
A parameter whose initial value is sent to Python and whose C# caller variable is replaced by the returned value after a successful call. Python marks it with `Ref[T]`.
_Avoid_: shared object, pointer, mutable argument

**Out parameter**:
A parameter with no caller input that receives a Python-produced value after a successful call. Python marks it with `Out[T]`.
_Avoid_: return value, nullable parameter, optional output

**RpcException**:
The single C# exception type raised for RPC failures; its `ErrorType` string identifies the bridge, protocol, transport, or Python-originated failure category.
_Avoid_: Python exception, RPC error response, error code

**Outputs envelope**:
The optional top-level `outputs` object in an RPC response that carries updated **Ref parameter** and **Out parameter** values by parameter name.
_Avoid_: result object, ref result, output params


