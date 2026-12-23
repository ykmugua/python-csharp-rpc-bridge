# Ref and out parameters

C# `ref` and `out` are in-process reference semantics, while this bridge crosses a process boundary through framed JSON values. The bridge therefore emulates them: a C# `ref` value is sent in the request and returned in a top-level `outputs` object; a C# `out` value is omitted from the request and returned in `outputs`. Python business code receives `Ref[T]` wrappers for `ref` parameters and empty `Out[T]` wrappers for `out` parameters, and writes updated values through `.value`.

The supported inner types are the existing scalar, `datetime`, one- and two-dimensional scalar/datetime arrays, DTO types, and one-dimensional DTO arrays. `dict`, `None`, nested wrappers, nested DTO arrays, defaults on `ref/out`, and wrappers on constructors or DTO fields are rejected by the scanner. `Out` must be assigned before a normal return; otherwise the server returns `OutputNotAssigned`.

Outputs are applied atomically on the C# side only after a successful response and successful decoding of every output. Exceptions, timeouts, missing outputs, and decode failures leave `ref` values unchanged and do not produce normal `out` values. DTO and array values remain by-value copies; no shared C#/Python object identity or alias preservation is promised.
