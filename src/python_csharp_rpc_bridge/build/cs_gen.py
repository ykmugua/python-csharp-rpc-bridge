from __future__ import annotations

import html
import json
import keyword
from pathlib import Path

from .discovery import upper_first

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
RUNTIME_TYPE = "ModulePlatform.PyfRpc.Runtime"


def _cs_id(name: str) -> str:
    return f"@{name}" if name in CSHARP_KEYWORDS or keyword.iskeyword(name) else name


def _cs_class(name: str) -> str:
    return _cs_id("".join(upper_first(part) for part in name.split("_")))


def _cs_property(name: str) -> str:
    return _cs_id(upper_first(name))


def _cs_method(name: str) -> str:
    return _cs_id(name)


def _wrapper_class_name(module_name: str) -> str:
    return _cs_class(module_name)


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
        return _cs_class(annotation)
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


def _validate_module_names(module: dict, wrapper_name: str, type_names: set[str]) -> None:
    reserved_top = type_names | {wrapper_name}
    for function in module["functions"]:
        cs_method = _cs_method(function["name"])
        if cs_method in reserved_top:
            raise ValueError(
                f"{module['python_module']}: function {function['name']!r} conflicts with the generated "
                f"{wrapper_name} class or one of its nested types."
            )
    for cls in module["classes"]:
        cs_class = _cs_class(cls["name"])
        if cls["name"] in {dto["name"] for dto in module.get("dtos", [])}:
            continue
        reserved = {"Create", "Dispose", "_instanceId", "_disposed"}
        property_names = {_cs_property(field["name"]) for field in cls.get("fields", [])}
        for method in cls["methods"]:
            cs_method = _cs_method(method["name"])
            if cs_method == cs_class:
                raise ValueError(
                    f"{module['python_module']}.{cls['name']}: method {method['name']!r} conflicts with its class name."
                )
            if cs_method in reserved:
                raise ValueError(
                    f"{module['python_module']}.{cls['name']}: method {method['name']!r} conflicts with a generated class member."
                )
            if cs_method in property_names:
                raise ValueError(
                    f"{module['python_module']}.{cls['name']}: method {method['name']!r} conflicts with a generated property."
                )


def _gen_methods(
    methods: list[dict],
    module_name: str,
    class_name: str | None,
    *,
    instance_id: str | None = None,
    dto_names: set[str] | None = None,
) -> str:
    chunks = []
    for method in methods:
        method_name = method["name"]
        cs_name = _cs_method(method_name)
        rpc_name = f"{module_name}.{class_name}.{method_name}" if class_name else f"{module_name}.{method_name}"
        ret_type = _ret_cs(method["return_annotation"], dto_names)
        if class_name is None:
            invocation = f"{RUNTIME_TYPE}.Client.Invoke"
            typed_invocation = f"{RUNTIME_TYPE}.Client.Invoke"
            static_modifier = "static "
        else:
            target_id = instance_id or "_instanceId"
            invocation = f"{RUNTIME_TYPE}.Client.InvokeInstance"
            typed_invocation = f"{RUNTIME_TYPE}.Client.InvokeInstance"
            static_modifier = ""
        invoke_args = _rpc_string(rpc_name)
        if class_name is not None:
            invoke_args += f", {target_id}"
        signature = _strong_sig(method["params"], dto_names)
        args = _json_args_expr(method["params"], dto_names)
        if _has_output_params(method["params"]):
            output_invocation = f"{RUNTIME_TYPE}.Client.InvokeWithOutputs"
            if class_name is None:
                output_args = f"{invoke_args}, {args}"
            else:
                output_args = f"{_rpc_string(rpc_name)}, {args}, instanceId: {target_id}"
            output_params = [p for p in method["params"] if _direction(p) in {"ref", "out"}]
            lines = [
                f"{_xml_summary(method['doc'])}",
                f"        public {static_modifier}{ret_type} {cs_name}({signature})",
                "        {",
                f"            var __rpc_response = {output_invocation}({output_args});",
            ]
            for index, param in enumerate(output_params):
                cs_type = _cs_type(param["annotation"], dto_names)
                lines.append(
                    f"            var __rpc_output_{index} = __rpc_response.GetOutput<{cs_type}>"
                    f"({json.dumps(param['name'])});"
                )
            if ret_type != "void":
                lines.append(f"            var __rpc_return = __rpc_response.GetResult<{ret_type}>({json.dumps(rpc_name)});")
            for index, param in enumerate(output_params):
                lines.append(f"            {_cs_id(param['name'])} = __rpc_output_{index};")
            if ret_type != "void":
                lines.append("            return __rpc_return;")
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
using System.IO;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using ModulePlatform.PyfRpc;

namespace ModulePlatform.PyfRpc
{{
    /// <summary>Manages the Python backend for this target.</summary>
    public static class Runtime
    {{
        private static StdioRpcClient? _client;
        private static bool _started;
        private static readonly object SyncRoot = new();
        private static int _timeoutMs = RpcDefaults.TimeoutMs;
        private static bool _restartOnTimeout = RpcDefaults.RestartOnTimeout;
        private static int _breakerThreshold = RpcDefaults.BreakerThreshold;
        private static int _breakerWindowMs = RpcDefaults.BreakerWindowMs;
        private static string? _metaHash;
        private static bool _packagedBackend;

        internal static StdioRpcClient Client
        {{
            get
            {{
                RefreshIfUpdated();
                return _started && _client is not null
                    ? _client
                    : throw new InvalidOperationException("Runtime has not been started.");
            }}
        }}

        private static string? ReadMetaHash()
        {{
            var path = Path.Combine(BackendLocator.ResolveDirectory(), "meta.json");
            if (!File.Exists(path))
                return null;
            using var sha = SHA256.Create();
            using var stream = File.OpenRead(path);
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "");
        }}

        private static void RefreshIfUpdated()
        {{
            if (!_started || _packagedBackend)
                return;
            var current = ReadMetaHash();
            if (current is not null && current != _metaHash)
                Restart();
        }}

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

        internal static string CreateInstance(string moduleName, string className, JsonObject initParams)
        {{
            var instanceId = Guid.NewGuid().ToString("N");
            Client.Invoke("__instance", new JsonObject
            {{
                ["module_name"] = moduleName,
                ["class_name"] = className,
                ["instance_id"] = instanceId,
                ["init_params"] = initParams
            }});
            return instanceId;
        }}

        internal static void DestroyInstance(string moduleName, string className, string instanceId) =>
            Client.Invoke("__dispose_instance", new JsonObject
            {{
                ["module_name"] = moduleName,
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
                _packagedBackend = File.Exists(Path.Combine(BackendLocator.ResolveDirectory(), {exe_name}));
                _metaHash = _packagedBackend ? null : ReadMetaHash();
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
            _metaHash = null;
            _packagedBackend = false;
        }}
    }}
}}
"""

WRAPPER_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace {namespace}
{{
    {class_summary}
    public static class {class_name}
    {{
{methods}

{nested_types}
    }}
}}
"""

CLASS_TEMPLATE = """// <auto-generated/> Do not edit.
#nullable enable
using System;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace {namespace}
{{
    /// <summary>Represents an independent Python {python_class_name} instance.</summary>
    public sealed class {class_name} : IDisposable
    {{
        private readonly string _instanceId;
        private bool _disposed;

        private {class_name}(string instanceId) => _instanceId = instanceId;

        /// <summary>Creates a Python {python_class_name} instance.</summary>
        public static {class_name} Create({factory_signature})
        {{
            var initParams = new JsonObject();
{factory_init}
            var instanceId = ModulePlatform.PyfRpc.Runtime.CreateInstance("{python_module}", "{python_class_name}", initParams);
            return new {class_name}(instanceId);
        }}

        /// <summary>Releases this Python class instance.</summary>
        public void Dispose()
        {{
            if (_disposed)
                return;
            ModulePlatform.PyfRpc.Runtime.DestroyInstance("{python_module}", "{python_class_name}", _instanceId);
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

namespace {namespace}
{{
    /// <summary>Represents the by-value Python DTO {python_class_name}.</summary>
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
    known_dtos = dto_names or set()
    for field in class_info["fields"]:
        cs_name = _cs_property(field["name"])
        cs_type = _cs_type(field["annotation"], known_dtos)
        annotation_rank = _annotation_rank(field["annotation"])
        leaf_type = _annotation_leaf_type(field["annotation"])
        is_reference_type = (
            leaf_type == "str" or annotation_rank > 0 or leaf_type in known_dtos
        )
        initializer = " = null!;" if is_reference_type else ""
        lines.append(
            f"        /// <summary>Gets or sets the Python field {field['name']}.</summary>\n"
            f"        [JsonPropertyName({json.dumps(field['name'])})]\n"
            f"        public {cs_type} {cs_name} {{ get; set; }}{initializer}"
        )
    return "\n\n".join(lines)


def _gen_properties(
    fields: list[dict],
    module_name: str,
    class_name: str,
    dto_names: set[str] | None = None,
) -> str:
    properties = []
    for field in fields:
        name = _cs_property(field["name"])
        cs_type = _cs_type(field["annotation"], dto_names)
        request = (
            f'new JsonObject {{ ["module_name"] = "{module_name}", '
            f'["class_name"] = "{class_name}", ["member_name"] = "{field["name"]}" }}'
        )
        getter = (
            f'{RUNTIME_TYPE}.Client.Invoke<{cs_type}>('
            f'"__get_member", {request}, instanceId: _instanceId)'
        )
        access = "read and write" if field["writable"] else "read-only"
        summary = f"Gets the {access} Python instance field {field['name']}."
        if field["writable"]:
            value = _json_expr("value", field["annotation"], dto_names)
            setter_request = (
                f'new JsonObject {{ ["module_name"] = "{module_name}", '
                f'["class_name"] = "{class_name}", ["member_name"] = "{field["name"]}", '
                f'["value"] = {value} }}'
            )
            properties.append(
                f"        /// <summary>{html.escape(summary, quote=False)}</summary>\n"
                f"        public {cs_type} {name}\n"
                f"        {{\n"
                f"            get => {getter};\n"
                f"            set => _ = {RUNTIME_TYPE}.Client.InvokeRaw("
                f'"__set_member", {setter_request}, instanceId: _instanceId);\n'
                f"        }}"
            )
        else:
            properties.append(
                f"        /// <summary>{html.escape(summary, quote=False)}</summary>\n"
                f"        public {cs_type} {name} => {getter};"
            )
    return "\n\n".join(properties)


def _indent_block(text: str) -> str:
    start = text.index("{\n") + 2
    body = text[start:].rstrip("\n")
    if body.endswith("}"):
        body = body[:-1].rstrip("\n")
    body = body.strip("\n")
    return "\n".join(f"    {line}" if line.strip() else line for line in body.splitlines())


def gen_csharp(meta: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    project = meta["project"]
    runtime = RUNTIME_TEMPLATE.format(
        exe_name=json.dumps(meta["exe_name"]),
        server_script_name=json.dumps(f"{project}_rpc_server.py"),
    )
    written = {out_dir / "Runtime.cs"}
    (out_dir / "Runtime.cs").write_text(runtime, encoding="utf-8", newline="\n")

    for module in meta["modules"]:
        wrapper_name = _wrapper_class_name(module["name"])
        dto_names = {dto["name"] for dto in module.get("dtos", [])}
        type_names = {_cs_class(item["name"]) for item in [*module["classes"], *module.get("dtos", [])]}
        _validate_module_names(module, wrapper_name, type_names)
        namespace = "Py"
        python_module = module["python_module"]

        module_doc = module.get("doc", "")
        class_summary = (
            "/// <summary>" + html.escape(" ".join(line.strip() for line in module_doc.strip().splitlines() if line.strip()), quote=False) + "</summary>"
            if module_doc.strip()
            else "/// <summary>Provides access to the Python functions in this module.</summary>"
        )

        nested_types = []
        proxy_classes = [cls for cls in module["classes"] if cls["name"] not in dto_names]
        for cls in proxy_classes:
            class_name = _cs_class(cls["name"])
            generated = CLASS_TEMPLATE.format(
                namespace=namespace,
                class_name=class_name,
                python_class_name=cls["name"],
                python_module=python_module,
                factory_signature=_factory_signature(cls, dto_names),
                factory_init=_factory_init(cls, dto_names),
                properties=_gen_properties(cls.get("fields", []), python_module, cls["name"], dto_names),
                methods=_gen_methods(
                    cls["methods"],
                    python_module,
                    cls["name"],
                    instance_id="_instanceId",
                    dto_names=dto_names,
                ),
            )
            nested_types.append(_indent_block(generated))

        for dto in module.get("dtos", []):
            class_name = _cs_class(dto["name"])
            generated = DTO_TEMPLATE.format(
                namespace=namespace,
                class_name=class_name,
                python_class_name=dto["name"],
                properties=_dto_properties(dto, dto_names),
            )
            nested_types.append(_indent_block(generated))

        wrapper = WRAPPER_TEMPLATE.format(
            namespace=namespace,
            class_name=wrapper_name,
            class_summary=class_summary,
            methods=_gen_methods(module["functions"], python_module, None, dto_names=dto_names),
            nested_types="\n\n".join(nested_types),
        )
        target = out_dir / f"{wrapper_name}.cs"
        target.write_text(wrapper, encoding="utf-8", newline="\n")
        written.add(target)

    stale_dirs = set()
    for path in out_dir.glob("**/*.cs"):
        if path not in written:
            path.unlink()
            stale_dirs.add(path.parent)
    for directory in stale_dirs:
        while directory != out_dir:
            try:
                directory.rmdir()
            except OSError:
                break
            directory = directory.parent
