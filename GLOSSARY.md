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
An absolute directory configured by `build.json`. `build.bat` appends the fixed `out\net48` artifact path to it, independently of the selected module.
_Avoid_: output dir, publish dir, target dir

**Pre-build source backup**:
A timestamped copy of the selected Python business source file created before compile or pack and stored in the `bak` directory next to `build.bat`.
_Avoid_: git snapshot, commit, version history

Build output roots are absolute paths only; relative paths are rejected with a clear build error.

Pre-build source backups are relative to the directory containing uild.bat; the configured build output root remains absolute.

