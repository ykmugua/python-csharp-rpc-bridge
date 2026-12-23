# One-dimensional DTO arrays

The bridge now supports rank-one `list[DTO]` values in function and instance-method parameters and returns, DTO fields, and `Ref`/`Out` parameters. `list[DTO]` maps to `DTO[]` in C#, round-trips as a JSON array of DTO objects, and does not add a DTO nesting layer; `list[list[DTO]]` remains rejected with `RPC-SCAN-DTO-ARRAY`, and cycles such as `Node.children: list[Node]` remain rejected as `RPC-SCAN-DTO-CYCLE`.

Keeping DTO arrays out of scope (the original decision in ADR 0001) and allowing rank-two DTO arrays were considered. Rank one was chosen because it covers typed collections of value objects without introducing `DTO[][]` codec and API complexity; scalar and datetime arrays keep their existing rank-one and rank-two support.