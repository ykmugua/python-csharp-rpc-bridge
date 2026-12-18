# DTO and datetime support

We expose Python business functions and stateful Python classes to C#. The bridge adds by-value DTOs alongside the existing stateful proxy model, treats `datetime` as a regular scalar, supports one- and two-dimensional arrays of supported scalar types, and rejects unsupported shapes during generation.

Considered options: raw JSON strings, weak `JsonObject`/parameterized `dict` payloads, and strongly typed DTOs. Raw strings push parsing to every business function; weak dictionaries do not produce meaningful C# types. DTOs generate explicit C# value objects and keep the C# API typed.

Consequences: classes with no instance methods and fully annotated fields whose `__init__` parameters match those fields are DTOs; classes with methods remain stateful proxies. DTO nesting is limited to three layers and recursive DTO graphs are rejected. Parameterized `dict[...]` annotations, bare `dict`, and dictionaries nested inside arrays are removed; unsupported shapes fail with a coded scan error. Python `datetime` maps to `System.DateTime` and travels as an ISO-8601 JSON string. Arrays support rank one and rank two for scalar/datetime leaves, but DTO arrays are out of scope.
