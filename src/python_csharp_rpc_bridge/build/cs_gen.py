from __future__ import annotations

import html
import json
import keyword
from pathlib import Path

BASE_TYPES = {"int", "float", "str", "bool", "datetime"}
PY2CS = {
    "int": "int",
    "float": "double",
    "str": "string",
    "bool": "bool",
    "datetime": "DateTime",
    "None": "void",
}
CSHARP_KEYWORDS = {
    "abstract", "as", "base", "bool", "break", "byte", "case", "catch",
    "char", "checked", "class", "const", "continue", "decimal", "default",
    "delegate", "do", "double", "else", "enum", "event", "explicit",
    "extern", "false", "finally", "fixed", "float", "for", "foreach",
    "goto", "if", "implicit", "in", "int", "interface", "internal", "is",
    "lock", "long", "namespace", "new", "null", "object", "operator", "out",
    "override", "params", "private", "protected", "public", "readonly", "ref",
    "return", "sbyte", "sealed", "short", "sizeof", "stackalloc", "static",
    "string", "struct", "switch", "this", "throw", "true", "try", "typeof",
    "uint", "ulong", "unchecked", "unsafe", "ushort", "using", "virtual",
    "void", "volatile", "while",
}


def _cs_id(name: str) -> str:
    return f"@{name}" if name in CSHARP_KEYWORDS or keyword.iskeyword(name) else name


def _cs_property(name: str) -> str:
    return _cs_id(name[0].upper() + name[1:])


def _cs_method(name: str) -> str:
    return _cs_id(name[0].upper() + name[1:] + "_pyf")


def _annotation_rank(annotation: str) -> int:
    rank = 0
    while annotation.startswith("list[") and annotation.endswith("]"):
        rank += 1
        annotation = annotation[5:-1]
    return rank


def _annotation_leaf_type(annotation: str) -> str:
    while annotation.startswith("list[") and annotation.endswith("]"):
        annotation = annotation[5:-1]
    return annotation



def _cs_type(annotation: str, dto_names: set[str] | None = None) -> str:
    if annotation.startswith("list[") and annotation.endswith("]"):
        return f"{_cs_type(annotation[5:-1], dto_names)}[]"
    dto_names = dto_names or set()
    if annotation in dto_names:
        return annotation
    return PY2CS[annotation]


def _is_typed_collection(annotation: str) -> bool:
    return annotation.startswith("list[")


def _direction(param: dict) -> str:
    return param.get("direction", "in")


def _has_output_params(params: list[dict]) -> bool:
    return any(_direction(param) in {"ref", "out"} for param in params)


def _strong_sig(params: list[dict], dto_names: set[str] | None = None) -> str:
    declarations = []
    for param in params:
        direction = _direction(param)
        prefix = "ref " if direction == "ref" else "out " if direction == "out" else ""
        declarations.append(
            f"{prefix}{_cs_type(param['annotation'], dto_names)} {_cs_id(param['name'])}"
        )
    return ", ".join(declarations)


def _json_expr(expression: str, annotation: str, dto_names: set[str] | None = None) -> str:
    leaf = _annotation_leaf_type(annotation)
    dto_names = dto_names or set()
    if leaf == "datetime":
        if _annotation_rank(annotation) == 0:
            return f"JsonValue.Create({expression}.ToString(\"O\"))"
        return f"JsonSerializer.SerializeToNode({expression}.Select(value => value.ToString(\"O\")).ToArray())"
    if _is_typed_collection(annotation) or leaf in dto_names:
        return f"JsonSerializer.SerializeToNode({expression})"
    return f"JsonValue.Create({expression})"


def _json_args_expr(params: list[dict], dto_names: set[str] | None = None) -> str:
    pairs = ", ".join(
        f"[{json.dumps(param['name'])}] = {_json_expr(_cs_id(param['name']), param['annotation'], dto_names)}"
        for param in params
        if _direction(param) != "out"
    )
    return f"new JsonObject {{ {pairs} }}" if pairs else "new JsonObject()"


def _ret_cs(annotation: str, dto_names: set[str] | None = None) -> str:
    return _cs_type(annotation, dto_names)


def _rpc_string(method: str) -> str:
    return json.dumps(method)


def _xml_summary(doc: str) -> str:
    summary = " ".join(line.strip() for line in doc.strip().splitlines() if line.strip())
    if not summary:
        summary = "Calls the corresponding Python business function."
    return "        /// <summary>\n        /// " + html.escape(summary, quote=False) + "\n        /// </summary>"


def _gen_methods(
    methods: list[dict],
    class_name: str | None,
    runtime_class: str,
    instance_id: str | None = None,
    dto_names: set[str] | None = None,
) -> str:
    chunks = []
    for method in methods:
        method_name = method.get("name") or method.get("qualname")
        cs_name = _cs_method(method_name)
        rpc_name = f"{class_name}.{method_name}" if class_name else method_name
        ret_type = _ret_cs(method["return_annotation"], dto_names)
        if class_name is None:
            invocation = f"{runtime_class}.Client.Invoke"
            typed_invocation = f"{runtime_class}.Client.Invoke"
            static_modifier = "static "
        else:
            target_id = instance_id or f'{runtime_class}.GetDefaultInstanceId("{class_name}")'
            invocation = f"{runtime_class}.Client.InvokeInstance"
            typed_invocation = f"{runtime_class}.Client.InvokeInstance"
            static_modifier = "" if instance_id else "static "
        invoke_args = _rpc_string(rpc_name)
        if class_name is not None:
            invoke_args += f", {target_id}"
        signature = _strong_sig(method["params"], dto_names)
        args = _json_args_expr(method["params"], dto_names)
        if _has_output_params(method["params"]):
            output_invocation = f"{runtime_class}.Client.InvokeWithOutputs"
            if class_name is None:
                output_args = f"{invoke_args}, {args}"
            else:
                output_args = f"{_rpc_string(rpc_name)}, {args}, instanceId: {target_id}"
            output_params = [p for p in method["params"] if _direction(p) in {"ref", "out"}]
            lines = [
                f"{_xml_summary(method['doc'])}",
                f"        public {static_modifier}{ret_type} {cs_name}({signature})",
                "        {",
                f"            var __pyf_response = {output_invocation}({output_args});",
            ]
            for index, param in enumerate(output_params):
                cs_type = _cs_type(param["annotation"], dto_names)
                lines.append(
                    f"            var __pyf_output_{index} = __pyf_response.GetOutput<{cs_type}>"
                    f"({json.dumps(param['name'])});"
                )
            if ret_type != "void":
                lines.append(f"            var __pyf_return = __pyf_response.GetResult<{ret_type}>({json.dumps(rpc_name)});")
            for index, param in enumerate(output_params):
                lines.append(f"            {_cs_id(param['name'])} = __pyf_output_{index};")
            if ret_type != "void":
                lines.append("            return __pyf_return;")
            lines.append("        }")
            chunks.append("\n".join(lines))
        elif ret_type == "void":
            chunks.append(
                f"{_xml_summary(method['doc'])}\n"
                f"        public {static_modifier}void {cs_name}({signature}) =>\n"
                f"            {invocation}({invoke_args}, {args});"
            )
        else:
            chunks.append(
                f"{_xml_summary(method['doc'])}\n"
                f"        public {static_modifier}{ret_type} {cs_name}({signature}) =>\n"
                f"            {typed_invocation}<{ret_type}>({invoke_args}, {args});"
            )
    return "\n\n".join(chunks)


RUNTIME_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Text.Json.Nodes;
using ModulePlatform.PyfRpc;

namespace ModulePlatform
{{
    /// <summary>Manages the Python backend for this module.</summary>
    public static class {module}Runtime
    {{
        private static StdioRpcClient? _client;
        private static bool _started;
        private static readonly object SyncRoot = new();
        private static int _timeoutMs = RpcDefaults.TimeoutMs;
        private static bool _restartOnTimeout = RpcDefaults.RestartOnTimeout;
        private static int _breakerThreshold = RpcDefaults.BreakerThreshold;
        private static int _breakerWindowMs = RpcDefaults.BreakerWindowMs;

        internal static StdioRpcClient Client =>
            _started && _client is not null
                ? _client
                : throw new InvalidOperationException("Runtime has not been started.");

        /// <summary>Configures the runtime before Start, or after Stop. Defaults: 30 second timeout, no restart on timeout, breaker 3 crashes per 60 seconds.</summary>
        /// <param name="timeoutMs">The default RPC timeout, in milliseconds.</param>
        /// <param name="restartOnTimeout">Whether to restart the backend after a timeout stops it.</param>
        /// <param name="breakerThreshold">The crash count that opens the restart breaker; 0 disables it.</param>
        /// <param name="breakerWindowMs">The circuit breaker window, in milliseconds.</param>
        public static void Configure(
            int timeoutMs = RpcDefaults.TimeoutMs,
            bool restartOnTimeout = RpcDefaults.RestartOnTimeout,
            int breakerThreshold = RpcDefaults.BreakerThreshold,
            int breakerWindowMs = RpcDefaults.BreakerWindowMs)
        {{
            lock (SyncRoot)
            {{
                if (_started)
                    throw new InvalidOperationException("Configure must be called before Start or after Stop.");
                if (timeoutMs <= 0)
                    throw new ArgumentOutOfRangeException(nameof(timeoutMs));
                if (breakerThreshold < 0)
                    throw new ArgumentOutOfRangeException(nameof(breakerThreshold));
                if (breakerWindowMs <= 0)
                    throw new ArgumentOutOfRangeException(nameof(breakerWindowMs));
                _timeoutMs = timeoutMs;
                _restartOnTimeout = restartOnTimeout;
                _breakerThreshold = breakerThreshold;
                _breakerWindowMs = breakerWindowMs;
                if (_client is not null)
                {{
                    _client.Dispose();
                    _client = null;
                }}
            }}
        }}

        internal static string CreateInstance(string className, JsonObject initParams)
        {{
            var instanceId = Guid.NewGuid().ToString("N");
            Client.Invoke("__instance", new JsonObject
            {{
                ["class_name"] = className,
                ["instance_id"] = instanceId,
                ["init_params"] = initParams
            }});
            return instanceId;
        }}

        internal static void DestroyInstance(string className, string instanceId) =>
            Client.Invoke("__dispose_instance", new JsonObject
            {{
                ["class_name"] = className,
                ["instance_id"] = instanceId
            }});

        /// <summary>Starts the Python backend.</summary>
        public static void Start()
        {{
            lock (SyncRoot)
            {{
                if (_started)
                    throw new InvalidOperationException("Runtime is already started; call Stop or Restart first.");
                StartCore();
            }}
        }}

        private static void StartCore()
        {{
            var created = false;
            var client = _client;
            if (client is null)
            {{
                client = BackendLocator.CreateClient(
                    {exe_name},
                    {server_script_name},
                    defaultTimeoutMs: _timeoutMs,
                    breakerThreshold: _breakerThreshold,
                    breakerWindow: TimeSpan.FromMilliseconds(_breakerWindowMs),
                    restartOnTimeout: _restartOnTimeout);
                _client = client;
                created = true;
            }}
            try
            {{
                client.Start();
                _started = true;
            }}
            catch (Exception initializationError)
            {{
                _started = false;
                if (!created)
                    throw;
                _client = null;
                try
                {{
                    client.Dispose();
                }}
                catch (Exception cleanupError)
                {{
                    throw new AggregateException(
                        "Runtime initialization and backend cleanup both failed.",
                        initializationError, cleanupError);
                }}
                throw;
            }}
        }}

        /// <summary>Restarts the backend. Existing class instances are no longer available afterward.</summary>
        public static void Restart()
        {{
            lock (SyncRoot)
            {{
                if (!_started)
                    throw new InvalidOperationException("Runtime has not been started.");
                StopCore();
                StartCore();
            }}
        }}

        /// <summary>Stops the Python backend process.</summary>
        public static void Stop()
        {{
            lock (SyncRoot)
                StopCore();
        }}

        private static void StopCore()
        {{
            _started = false;
            _client?.Stop();
        }}
    }}
}}
"""

FUNCTIONS_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ModulePlatform
{{
    /// <summary>Provides access to the Python functions in this module.</summary>
    public static class {module}Functions
    {{
{methods}
    }}
}}
"""

CLASS_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ModulePlatform
{{
    /// <summary>Represents an independent Python {class_name} instance.</summary>
    public sealed class {class_name} : IDisposable
    {{
        private readonly string _instanceId;
        private bool _disposed;

        private {class_name}(string instanceId) => _instanceId = instanceId;

        /// <summary>Creates a Python {class_name} instance.</summary>
        public static {class_name} Create({factory_signature})
        {{
            var initParams = new JsonObject();
{factory_init}
            var instanceId = {module}Runtime.CreateInstance("{class_name}", initParams);
            return new {class_name}(instanceId);
        }}

        /// <summary>Releases this Python class instance.</summary>
        public void Dispose()
        {{
            if (_disposed)
                return;
            {module}Runtime.DestroyInstance("{class_name}", _instanceId);
            _disposed = true;
        }}

{properties}

{methods}
    }}
}}
"""

DTO_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Text.Json.Serialization;

namespace ModulePlatform
{{
    /// <summary>Represents the by-value Python DTO {class_name}.</summary>
    public sealed class {class_name}
    {{
{properties}
    }}
}}
"""


def _factory_init(class_info: dict, dto_names: set[str] | None = None) -> str:
    lines = []
    for param in class_info["init_params"]:
        name = _cs_id(param["name"])
        expression = _json_expr(name, param["annotation"], dto_names)
        if param["has_default"]:
            lines.extend([
                f"            if ({name} is {{ }} value_{name})",
                f'                initParams[{json.dumps(param["name"])}] = {_json_expr("value_" + name, param["annotation"], dto_names)};',
            ])
        else:
            lines.append(f'            initParams[{json.dumps(param["name"])}] = {expression};')
    return "\n".join(lines)


def _factory_signature(class_info: dict, dto_names: set[str] | None = None) -> str:
    parameters = []
    for param in class_info["init_params"]:
        name = _cs_id(param["name"])
        cs_type = _cs_type(param["annotation"], dto_names)
        if param["has_default"]:
            parameters.append(f"{cs_type}? {name} = null")
        else:
            parameters.append(f"{cs_type} {name}")
    return ", ".join(parameters)


def _dto_properties(class_info: dict, dto_names: set[str] | None = None) -> str:
    lines = []
    for field in class_info["fields"]:
        cs_name = _cs_property(field["name"])
        cs_type = _cs_type(field["annotation"], dto_names)
        lines.append(
            f"        /// <summary>Gets or sets the Python field {field['name']}.</summary>\n"
            f"        [JsonPropertyName({json.dumps(field['name'])})]\n"
            f"        public {cs_type} {cs_name} {{ get; set; }}"
        )
    return "\n\n".join(lines)


def _gen_properties(fields: list[dict], class_name: str, runtime_class: str, dto_names: set[str] | None = None) -> str:
    properties = []
    for field in fields:
        name = _cs_property(field["name"])
        cs_type = _cs_type(field["annotation"], dto_names)
        request = (
            f'new JsonObject {{ ["class_name"] = "{class_name}", '
            f'["member_name"] = "{field["name"]}" }}'
        )
        getter = (
            f'{runtime_class}.Client.Invoke<{cs_type}>('
            f'"__get_member", {request}, instanceId: _instanceId)'
        )
        access = "read and write" if field["writable"] else "read-only"
        summary = f"Gets the {access} Python instance field {field['name']}."
        if field["writable"]:
            value = _json_expr("value", field["annotation"], dto_names)
            setter_request = (
                f'new JsonObject {{ ["class_name"] = "{class_name}", '
                f'["member_name"] = "{field["name"]}", ["value"] = {value} }}'
            )
            properties.append(
                f"        /// <summary>{html.escape(summary, quote=False)}</summary>\n"
                f"        public {cs_type} {name}\n"
                f"        {{\n"
                f"            get => {getter};\n"
                f"            set => _ = {runtime_class}.Client.InvokeRaw("
                f'"__set_member", {setter_request}, instanceId: _instanceId);\n'
                f"        }}"
            )
        else:
            properties.append(
                f"        /// <summary>{html.escape(summary, quote=False)}</summary>\n"
                f"        public {cs_type} {name} => {getter};"
            )
    return "\n\n".join(properties)


def gen_csharp(meta: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    module = "".join(part.capitalize() for part in meta["module"].split("_"))
    dto_names = {dto["name"] for dto in meta.get("dtos", [])}
    runtime = RUNTIME_TEMPLATE.format(
        module=module,
        exe_name=json.dumps(meta["exe_name"]),
        server_script_name=json.dumps(f'{meta["module"]}_rpc_server.py'),
    )
    (out_dir / f"{module}Runtime.cs").write_text(runtime, encoding="utf-8", newline="\n")

    functions = FUNCTIONS_TEMPLATE.format(
        module=module,
        methods=_gen_methods(meta["functions"], None, f"{module}Runtime", dto_names=dto_names),
    )
    (out_dir / f"{module}Functions.cs").write_text(functions, encoding="utf-8", newline="\n")

    proxy_classes = [cls for cls in meta["classes"] if cls["name"] not in dto_names]
    for cls in proxy_classes:
        generated = CLASS_TEMPLATE.format(
            module=module,
            class_name=cls["name"],
            factory_signature=_factory_signature(cls, dto_names),
            factory_init=_factory_init(cls, dto_names),
            properties=_gen_properties(cls.get("fields", []), cls["name"], f"{module}Runtime", dto_names),
            methods=_gen_methods(
                cls["methods"], cls["name"], f"{module}Runtime", instance_id="_instanceId", dto_names=dto_names
            ),
        )
        (out_dir / f"{cls['name']}.cs").write_text(generated, encoding="utf-8", newline="\n")
        obsolete_proxy = out_dir / f"{cls['name']}Instance.cs"
        if obsolete_proxy.exists():
            obsolete_proxy.unlink()

    for dto in meta.get("dtos", []):
        generated = DTO_TEMPLATE.format(
            class_name=dto["name"],
            properties=_dto_properties(dto, dto_names),
        )
        (out_dir / f"{dto['name']}.cs").write_text(generated, encoding="utf-8", newline="\n")

