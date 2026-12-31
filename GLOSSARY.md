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

**Business result**:
The MES API result convention in which every public client function returns `bool`, places `message: Out[str]` before `data: Out[...]` and business arguments, fills both from the MES response envelope, returns `false` for a business failure, and fills `data` with an empty default.
_Avoid_: business success flag, envelope result, return-only result

**Protocol exception**:
A transport failure, HTTP 4xx/5xx response, invalid MES response envelope, or invalid success-data shape that propagates as an exception because no valid business result can be interpreted.
_Avoid_: protocol error result, envelope exception

**Single-variable typed write/delete wrapper**:
A generated business helper that accepts one variable path and one strongly typed value (or only one path for deletion), converts it into a single `set` or `delete` entry, and delegates to the underlying raw JSON update payload. It returns `bool` on success and raises on failed HTTP or non-zero response codes.
_Avoid_: batch update, raw PATCH payload

**Nested DTO**:
A **DTO** whose field is another **DTO**, directly or through a **DTO array**.
_Avoid_: recursive DTO, deep object

**DTO nesting depth**:
The number of **DTO** layers along a field path, counting the outermost **DTO** as layer one. List containers do not add a layer. A three-layer limit means the third layer **DTO** contains only scalar or datetime fields.
_Avoid_: arbitrary nesting, recursion depth

**Recursive DTO graph**:
A set of **DTO** types whose fields can refer back to an already visited **DTO** type, directly or indirectly, including through a **DTO array**.
_Avoid_: arbitrary nesting, nested DTO

**Array rank**:
The number of list layers in a Python annotation. `list[int]` has array rank one; `list[list[int]]` has array rank two. A **DTO array** supports rank one only. A rank limit is separate from **DTO nesting depth**.
_Avoid_: dimensions, matrix depth

**DTO array**:
A Python `list[D]` whose element type is a **DTO**. It is supported only at rank one, maps to `D[]` in C#, and its list container does not add a **DTO nesting depth** layer.
_Avoid_: DTO collection, nested DTO list

**Build launcher**:
The Windows entry point `examples/generation/build.bat` that locates the project root and `uv`, starts the **Build orchestrator**, restores the console code page, replays the **Build-stage log** before pausing (failed builds always; successful builds disable replay with `RPC_BUILD_ECHO_LOG=0`), preserves the exit code, and pauses before closing.
_Avoid_: build engine, generator

**Build project**:
A named entry in `build.json`'s `projectList` that owns `useModuleFilesList`, `outputPathList`, and produces one C# DLL and one Python backend. A matching `useProject` selects the current default **Build project**; when it is missing or unknown, the **Build orchestrator** lists `projectList` and asks for a numeric selection.
_Avoid_: source file, build target

**RPC module**:
A Python source file matched by a **Build project**'s `useModuleFilesList` patterns. Each RPC module maps to one C# namespace `Py.<FirstUpperFileName>` and can expose functions, DTOs, and stateful classes.
_Avoid_: entry file, helper package

**Build orchestrator**:
The Python module `python_csharp_rpc_bridge.build.cli` that performs the interactive build workflow: **Build project**, mode, and **Build output root** selection; source backup; staged generation; .NET compilation; packaging; and **Build-stage log** output.
_Avoid_: generator, batch logic

**Build generator**:
The low-level Python module `python_csharp_rpc_bridge.build.generator` that scans all **RPC modules** in one **Build project** and writes metadata, one Python RPC server, local dependency copies, the generated **Runtime**, and C# namespaces; it can also invoke Nuitka when packaging is requested.
_Avoid_: build orchestrator, batch script

**Build output root**:
One of the absolute output directories in a **Build project**'s `outputPathList`; `%RPC_PROJECT_ROOT%` placeholders are expanded against the current project root before validation. The **Build orchestrator** lets the user choose one when several are configured and writes build artifacts directly into the chosen directory.
_Avoid_: output dir, publish dir, target dir

**Pre-build source backup**:
A timestamped copy of all matched source modules in the selected **Build project** created before compile or pack and stored under `bak/<projectName>_<yyyyMMdd_HHmmss>/` next to the **Build launcher**, preserving each module's relative package path. Same-second collisions append `_1`, `_2`, and so on.
_Avoid_: git snapshot, commit, version history

**Generation example**:
The checked-in build configuration, source module package, generated outputs, and calling examples used to demonstrate the scan-and-generate workflow.
_Avoid_: sample module, demo project

**Module namespace**:
The C# namespace generated for one **RPC module**, formed as `Py.<FirstUpperFileName>`; for example, `device_api.py` maps to `Py.Device_api`. Only the first character is uppercased.
_Avoid_: wrapper namespace, package namespace

**Module docstring**:
The string literal at the top of a Python module that documents the module's purpose; it becomes the XML `<summary>` of the generated **Functions facade**.
_Avoid_: namespace comment

**Function docstring**:
The string literal immediately below a Python function definition that documents the function's purpose.
_Avoid_: signature

**Functions facade**:
The generated `<FirstUpperFileName>_Functions` static class inside a **Module namespace** that exposes the **RPC module**'s Python functions as static C# methods with the same names; for example `sample.py` exposes `Sample_Functions`. Its XML `<summary>` comes from the Python **Module docstring** when present, otherwise a default description; namespace declarations do not carry XML comments.
_Avoid_: function wrapper, proxy class

**Helper module**:
A Python file matched by `useModuleFilesList` that declares `__all__ = []`. It is copied beside the generated backend for imports but does not produce an RPC namespace or trigger RPC module-level validation.
_Avoid_: RPC module, constant namespace

**Metadata reload signal**:
The `meta.json` file copied into a **Build output root** by `refresh`/`compile`. A running script backend watches its SHA-256 hash and restarts before the next RPC call when the hash changes, so Python source updates take effect without restarting the host process. Packaged onefile backends do not use this signal.
_Avoid_: file timestamp polling, DLL reload

**Standalone backend**:
A self-contained onefile executable produced by `pack` with Nuitka/Zig. Generated RPC servers use static module imports so transitive third-party dependencies are discoverable at build time.
_Avoid_: dynamic import backend, Python-script backend

**Runtime engine namespace**:
The dedicated C# namespace `ModulePlatform.PyfRpc` containing the generated `Runtime` entry point and low-level RPC client, transport, protocol, and logging classes. It is separate from **Module namespace** business APIs.
_Avoid_: business namespace, generated namespace

**Local dependency package**:
A Python package under a **generation example** whose modules a matched **RPC module** imports; the generator copies it beside the generated backend without exposing it as a C# namespace unless it is also matched by `useModuleFilesList`.
_Avoid_: helper folder, shared library, model package

**Calling example**:
The checked-in C# program used to demonstrate calling a generated module through the bridge runtime.
_Avoid_: client demo, usage sample, test app

**Project root variable**:
The user-level `RPC_PROJECT_ROOT` environment variable that points at the repository root; the **Build launcher** reads it and passes it to the **Build orchestrator** so the workflow can be invoked from any working directory, and the runtime uses it as a fallback location for the project virtual environment Python.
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
A per-build file under `logs/build/<yyyy-MM-dd>/`, named `build_<projectName>_<HH_mm_ss>.log`, recording one **Build orchestrator** run including source backup, generation, compile, pack, and failure diagnostics.
_Avoid_: runtime log, stderr tail, build output

**Runtime-stage log**:
A per-session JSON Lines file under `logs/runtime/<yyyy-MM-dd>/`, named `runtime_<projectName>_<HH_mm_ss>.log`, recording significant backend lifecycle events, serious RPC failures, and explicit entries emitted through the **Business logging API**. A runtime session that crosses local midnight continues in a new dated session file.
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

