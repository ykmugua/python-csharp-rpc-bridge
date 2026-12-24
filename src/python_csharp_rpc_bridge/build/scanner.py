"""Validate business modules and extract the interface used by the generators."""
from __future__ import annotations

import ast
import hashlib
import keyword
import re
from pathlib import Path
from typing import Any

from .errors import ScanError

ALLOWED = {"int", "float", "str", "bool", "datetime", "list", "None"}
BASE_TYPES = {"int", "float", "str", "bool", "datetime"}
MAX_DTO_DEPTH = 3
MAX_ARRAY_RANK = 2
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

def _ann_to_str(node: ast.expr | None) -> str | None:
    if node is None:
        return None
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant) and node.value is None:
        return "None"
    return ast.unparse(node)


def _check_name(name: str, where: str, node: Any | None = None) -> None:
    if not NAME_RE.fullmatch(name):
        raise ScanError(f"{where}: name must match {NAME_RE.pattern}", node=node)
    if keyword.iskeyword(name):
        raise ScanError(f"{where}: Python keyword {name!r} is not allowed", node=node)


def _list_rank(
    node: ast.expr | None,
    dto_names: set[str] | None = None,
) -> int | None:
    if not (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id == "list"
    ):
        return None
    inner = node.slice
    if isinstance(inner, ast.Name) and (
        inner.id in BASE_TYPES or (dto_names is not None and inner.id in dto_names)
    ):
        return 1
    rank = _list_rank(inner, dto_names)
    if rank is None:
        return None
    return rank + 1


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


def _is_ref_out_node(node: ast.expr | None) -> bool:
    return (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id in {"Ref", "Out"}
    )


def _contains_ref_out(node: ast.expr | None) -> bool:
    return node is not None and any(_is_ref_out_node(child) for child in ast.walk(node))


def _check_ann(
    ann: str | None,
    where: str,
    dto_names: set[str] | None = None,
    *,
    node: Any | None = None,
) -> str:
    if ann is None:
        raise ScanError(f"{where}: missing type annotation", node=node)
    if ann in ALLOWED:
        return ann
    try:
        ann_node = ast.parse(ann, mode="eval").body
    except SyntaxError:
        ann_node = None
    if _is_ref_out_node(ann_node):
        raise ScanError(
            f"[RPC-SCAN-REF-LOCATION] {where}: Ref/Out annotations are only allowed "
            "on function or method parameters",
            node=node,
        )
    if ann == "dict" or (
        isinstance(ann_node, ast.Subscript)
        and isinstance(ann_node.value, ast.Name)
        and ann_node.value.id == "dict"
    ):
        raise ScanError(
            f"[RPC-SCAN-TYPE-DICT] {where}: {ann!r} is not supported; "
            "parameterized dict annotations are removed; use a DTO or str.",
            node=node,
        )
    if isinstance(ann_node, ast.Subscript) and isinstance(ann_node.value, ast.Name) and ann_node.value.id == "list":
        inner = ann_node.slice
        if isinstance(inner, ast.Subscript) and isinstance(inner.value, ast.Name) and inner.value.id == "dict":
            raise ScanError(
                f"[RPC-SCAN-TYPE-DICT] {where}: {ann!r} is not supported; "
                "parameterized dict annotations are removed; use a DTO or str.",
                node=node,
            )
    rank = _list_rank(ann_node, dto_names)
    if rank is not None:
        if rank > MAX_ARRAY_RANK:
            raise ScanError(
                f"[RPC-SCAN-ARRAY-RANK] {where}: unsupported array rank {rank}; "
                "only rank 1 and rank 2 are supported",
                node=node,
            )
        leaf = _annotation_leaf_type(ann)
        if dto_names and leaf in dto_names and rank > 1:
            raise ScanError(
                f"[RPC-SCAN-DTO-ARRAY] {where}: nested DTO arrays are not supported; "
                "only one-dimensional list[DTO] is allowed",
                node=node,
            )
        return ann
    if dto_names and isinstance(ann_node, ast.Name) and ann_node.id in dto_names:
        return ann
    allowed = f"{sorted(ALLOWED)}, list[<scalar>], list[<DTO>], list[list[<scalar>]], or a DTO class name"
    raise ScanError(
        f"[RPC-SCAN-TYPE] {where}: unsupported annotation {ann!r}; allowed: {allowed}",
        node=node,
    )


def _check_param_ann(
    ann: str | None,
    where: str,
    dto_names: set[str] | None = None,
    *,
    allow_ref_out: bool = False,
    node: Any | None = None,
) -> tuple[str, str]:
    if ann is None:
        raise ScanError(f"{where}: missing type annotation", node=node)
    try:
        ann_node = ast.parse(ann, mode="eval").body
    except SyntaxError:
        ann_node = None
    if not _is_ref_out_node(ann_node):
        return "in", _check_ann(ann, where, dto_names, node=node)
    if not allow_ref_out:
        raise ScanError(
            f"[RPC-SCAN-REF-LOCATION] {where}: Ref/Out annotations are only allowed "
            "on function or method parameters",
            node=node,
        )
    direction = "ref" if ann_node.value.id == "Ref" else "out"
    inner_node = ann_node.slice
    if _contains_ref_out(inner_node):
        raise ScanError(
            f"[RPC-SCAN-REF-NESTED] {where}: nested Ref/Out annotations are not supported",
            node=node,
        )
    inner = _ann_to_str(inner_node)
    if inner == "None":
        raise ScanError(
            f"[RPC-SCAN-REF-TYPE] {where}: {direction} parameters cannot use None",
            node=node,
        )
    checked = _check_ann(inner, where, dto_names, node=node)
    return direction, checked


def _collect_raw_fields(init: ast.FunctionDef, class_name: str) -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    seen: set[str] = set()
    property_names: set[str] = set()
    for node in ast.walk(init):
        if not isinstance(node, ast.AnnAssign):
            continue
        target = node.target
        if not (
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id == "self"
        ):
            continue
        if node.value is None:
            raise ScanError(f"{class_name}.{target.attr}: instance fields must be initialized", node=node)
        _check_name(target.attr, f"{class_name} instance field", target)
        annotation = _ann_to_str(node.annotation)
        if annotation is None:
            raise ScanError(f"{class_name}.{target.attr}: missing field annotation", node=node)
        property_name = target.attr[0].upper() + target.attr[1:]
        if target.attr in seen or property_name in property_names:
            raise ScanError(
                f"{class_name}: duplicate or colliding generated field {target.attr!r}",
                node=node,
            )
        if property_name in {"Dispose", class_name}:
            raise ScanError(
                f"{class_name}.{target.attr}: collides with a generated C# member",
                node=node,
            )
        seen.add(target.attr)
        property_names.add(property_name)
        fields.append({"name": target.attr, "annotation": annotation, "_node": node})
    return fields


def _literal_default(node: ast.expr, where: str) -> Any:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError) as exc:
        raise ScanError(f"{where}: default must be a literal JSON value", node=node) from exc
    if value is not None and not isinstance(value, (str, int, float, bool)):
        raise ScanError(f"{where}: default must be a scalar literal", node=node)
    return value


def _check_func(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    cls: str | None,
    *,
    is_init: bool = False,
    dto_names: set[str] | None = None,
    allow_ref_out: bool = False,
) -> dict[str, Any]:
    where = f"{cls + '.' if cls else ''}{fn.name}"
    _check_name(fn.name, where, fn)
    if isinstance(fn, ast.AsyncFunctionDef):
        raise ScanError(f"{where}: async functions are not supported", node=fn)
    if fn.decorator_list:
        raise ScanError(f"{where}: decorators are not supported", node=fn.decorator_list[0])
    if fn.args.posonlyargs:
        raise ScanError(f"{where}: positional-only parameters are not supported", node=fn.args.posonlyargs[0])
    if fn.args.vararg or fn.args.kwarg:
        raise ScanError(f"{where}: *args and **kwargs are not supported", node=fn.args.vararg or fn.args.kwarg)
    doc = ast.get_docstring(fn) or ""
    if cls and not is_init and not re.search(r"\b(?:read|write)\b|[读写]", doc, re.IGNORECASE):
        raise ScanError(f"{where}: docstring must identify whether it reads or writes shared state", node=fn)
    for child in ast.walk(fn):
        if child is not fn and isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if isinstance(child, ast.AsyncFunctionDef):
                raise ScanError(f"{where}: nested async functions are not supported", node=child)
        if isinstance(child, ast.Import) and any(
            alias.name.split(".", 1)[0] in {"asyncio", "threading", "concurrent", "socket"}
            for alias in child.names
        ):
            raise ScanError(f"{where}: asyncio, threads, and sockets are not supported", node=child)
        if isinstance(child, ast.ImportFrom) and child.module and child.module.split(".", 1)[0] in {
            "asyncio", "threading", "concurrent", "socket"
        }:
            raise ScanError(f"{where}: asyncio, threads, and sockets are not supported", node=child)
        if isinstance(child, (ast.Global, ast.Nonlocal)):
            raise ScanError(f"{where}: global and nonlocal statements are not supported", node=child)
        if isinstance(child, ast.Await):
            raise ScanError(f"{where}: asyncio is not supported", node=child)
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
            if child.func.id in {"open", "socket", "create_connection", "urlopen", "Thread"}:
                raise ScanError(f"{where}: explicit resource and thread creation is not supported", node=child)
        if isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name):
            if child.value.id in {"asyncio", "threading", "concurrent"}:
                raise ScanError(f"{where}: asyncio and thread-based code is not supported", node=child)

    args = list(fn.args.args)
    if cls:
        if not args or args[0].arg != "self":
            raise ScanError(f"{where}: instance methods must declare self as the first parameter", node=fn)
        args = args[1:]
    elif any(a.arg in {"self", "cls"} for a in args):
        invalid_self = next(a for a in args if a.arg in {"self", "cls"})
        raise ScanError(f"{where}: self/cls parameters are only valid on instance methods", node=invalid_self)

    all_args = args + list(fn.args.kwonlyargs)
    positional_default_start = len(args) - len(fn.args.defaults)
    defaults = [None] * positional_default_start + list(fn.args.defaults)
    defaults += list(fn.args.kw_defaults)
    params = []
    for index, (arg, default) in enumerate(zip(all_args, defaults, strict=True)):
        _check_name(arg.arg, f"{where}.{arg.arg}", arg)
        direction, ann = _check_param_ann(
            _ann_to_str(arg.annotation),
            f"{where}.{arg.arg}",
            dto_names,
            allow_ref_out=allow_ref_out,
            node=arg,
        )
        if index < len(args):
            has_default = index >= positional_default_start
        else:
            has_default = fn.args.kw_defaults[index - len(args)] is not None
        if direction in {"ref", "out"} and has_default:
            raise ScanError(
                f"[RPC-SCAN-REF-DEFAULT] {where}.{arg.arg}: {direction} parameters cannot have defaults",
                node=default if default is not None else arg,
            )
        params.append({
            "name": arg.arg,
            "annotation": ann,
            "direction": direction,
            "has_default": has_default,
            "default": _literal_default(default, f"{where}.{arg.arg}") if has_default else None,
            "_node": arg,
        })

    ret = _ann_to_str(fn.returns)
    if ret is None:
        raise ScanError(f"{where}: missing return annotation", node=fn)
    if ret != "None":
        _check_ann(ret, f"{where} return value", dto_names, node=fn.returns or fn)
    if is_init and ret != "None":
        raise ScanError(f"{where}: __init__ must return None", node=fn.returns or fn)
    return {
        "name": fn.name,
        "params": params,
        "return_annotation": ret,
        "doc": doc,
        "_node": fn,
    }


def _validate_function_names(functions: list[dict[str, Any]], where: str) -> None:
    seen: set[str] = set()
    for fn in functions:
        name = fn["name"]
        if name in seen:
            raise ScanError(
                f"{where}: duplicate RPC method name: {name}",
                node=fn.get("_node"),
            )
        seen.add(name)


def _validate_dto_usage(
    annotation: str,
    where: str,
    dto_names: set[str],
    class_map: dict[str, dict[str, Any]],
    *,
    node: Any | None = None,
) -> None:
    leaf = _annotation_leaf_type(annotation)
    if leaf not in dto_names:
        return
    if _annotation_rank(annotation) > 1:
        raise ScanError(
            f"[RPC-SCAN-DTO-ARRAY] {where}: nested DTO arrays are not supported; "
            "only one-dimensional list[DTO] is allowed",
            node=node,
        )
    stack: list[tuple[str, int, tuple[str, ...]]] = [(leaf, 1, (leaf,))]
    while stack:
        name, depth, path = stack.pop()
        if depth > MAX_DTO_DEPTH:
            raise ScanError(
                f"[RPC-SCAN-DTO-DEPTH] {where}: DTO nesting depth exceeds {MAX_DTO_DEPTH}; path={' -> '.join(path)}",
                node=node,
            )
        cls = class_map.get(name)
        if cls is None:
            continue
        for field in cls["fields"]:
            field_leaf = _annotation_leaf_type(field["annotation"])
            if field_leaf in BASE_TYPES:
                continue
            if field_leaf in path:
                raise ScanError(
                    f"[RPC-SCAN-DTO-CYCLE] {where}: recursive DTO graph is not supported; path={' -> '.join(path + (field_leaf,))}",
                    node=node,
                )
            stack.append((field_leaf, depth + 1, path + (field_leaf,)))


def _all_assignment_value(node: ast.stmt) -> tuple[bool, ast.expr | None]:
    if isinstance(node, ast.Assign):
        targets = [target for target in node.targets if isinstance(target, ast.Name) and target.id == "__all__"]
        if not targets:
            return False, None
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise ScanError("[RPC-SCAN-ALL] __all__ must be assigned directly as a name.", node=node)
        return True, node.value
    if (
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "__all__"
    ):
        return True, node.value
    return False, None


def _extract_all(tree: ast.Module) -> set[str] | None:
    exported: set[str] | None = None
    for node in tree.body:
        is_all, value = _all_assignment_value(node)
        if not is_all:
            continue
        if exported is not None:
            raise ScanError("[RPC-SCAN-ALL] __all__ must be assigned only once.", node=node)
        if value is None or not isinstance(value, (ast.List, ast.Tuple)):
            raise ScanError("[RPC-SCAN-ALL] __all__ must be a list or tuple of names.", node=node)
        names: list[str] = []
        for element in value.elts:
            if not isinstance(element, ast.Constant) or not isinstance(element.value, str):
                raise ScanError("[RPC-SCAN-ALL] __all__ must contain only string literals.", node=element)
            _check_name(element.value, "__all__ entry", element)
            names.append(element.value)
        if len(names) != len(set(names)):
            raise ScanError("[RPC-SCAN-ALL] __all__ contains duplicate names.", node=node)
        exported = set(names)
    return exported


def _scan_tree(src: str, tree: ast.Module) -> dict[str, Any]:
    exported_names = _extract_all(tree)
    if exported_names == set():
        return {
            "functions": [],
            "classes": [],
            "dtos": [],
            "source_hash": hashlib.sha256(src.encode("utf-8")).hexdigest(),
        }
    top_level_functions = {
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    top_level_classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    if exported_names is not None:
        unknown = sorted(exported_names - top_level_functions - top_level_classes)
        if unknown:
            raise ScanError(
                f"[RPC-SCAN-ALL] __all__ entries must be top-level functions or classes: {', '.join(unknown)}",
                node=tree.body[0] if tree.body else None,
            )

    def is_exported(name: str) -> bool:
        if exported_names is not None:
            return name in exported_names
        return not name.startswith("_")

    function_nodes: list[ast.FunctionDef] = []
    raw_classes: list[dict[str, Any]] = []
    for node in tree.body:
        if _all_assignment_value(node)[0]:
            continue
        if isinstance(node, ast.Import):
            if any(alias.name.split(".", 1)[0] in {"asyncio", "threading", "concurrent", "socket"} for alias in node.names):
                raise ScanError("asyncio, threads, and sockets are not supported", node=node)
            continue
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".", 1)[0] in {"asyncio", "threading", "concurrent", "socket"}:
                raise ScanError("asyncio, threads, and sockets are not supported", node=node)
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue
        if isinstance(node, ast.FunctionDef):
            if is_exported(node.name):
                function_nodes.append(node)
            continue
        if isinstance(node, ast.AsyncFunctionDef):
            if is_exported(node.name):
                raise ScanError("async functions are not supported", node=node)
            continue
        if isinstance(node, ast.ClassDef):
            if not is_exported(node.name):
                continue
            _check_name(node.name, f"line {node.lineno} class", node)
            if node.bases or node.keywords or node.decorator_list:
                raise ScanError(
                    f"{node.name}: inheritance, metaclasses, and decorators are not supported",
                    node=node,
                )
            init_node = None
            methods: list[ast.FunctionDef] = []
            fields: list[dict[str, Any]] = []
            init_seen = False
            for item in node.body:
                if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str):
                    continue
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    raise ScanError(
                        f"{node.name}: class body may contain only a docstring and instance methods",
                        node=item,
                    )
                if item.name == "__init__":
                    if init_seen:
                        raise ScanError(f"{node.name}: duplicate __init__", node=item)
                    init_seen = True
                    init_node = item
                    fields = _collect_raw_fields(item, node.name)
                elif item.name in {"__del__", "close"}:
                    raise ScanError(
                        f"{node.name}.{item.name}: resource finalizers/close methods are forbidden",
                        node=item,
                    )
                elif item.name.startswith("__") and item.name.endswith("__"):
                    raise ScanError(
                        f"{node.name}.{item.name}: dunder methods are not supported",
                        node=item,
                    )
                else:
                    methods.append(item)
            init_param_names = [arg.arg for arg in init_node.args.args[1:]] if init_node else []
            is_dto = (
                init_node is not None
                and not methods
                and bool(fields)
                and init_param_names == [field["name"] for field in fields]
            )
            raw_classes.append({
                "name": node.name,
                "init_node": init_node,
                "methods": methods,
                "fields": fields,
                "is_dto": is_dto,
                "_node": node,
            })
            continue
        raise ScanError(
            "[RPC-SCAN-MODULE-LEVEL] Only module docstrings, imports, __all__, functions, and classes "
            "are allowed at module level; module-level variables and executable statements are "
            "forbidden. Move executable code into a function or a separate script.",
            node=node,
        )

    dto_names = {c["name"] for c in raw_classes if c["is_dto"]}
    classes: list[dict[str, Any]] = []
    class_map: dict[str, dict[str, Any]] = {}
    for raw in raw_classes:
        cls_name = raw["name"]
        init_params = (
            _check_func(raw["init_node"], cls_name, is_init=True, dto_names=dto_names)["params"]
            if raw["init_node"] else []
        )
        fields = [
            {
                "name": field["name"],
                "annotation": _check_ann(
                    field["annotation"],
                    f"{cls_name}.{field['name']}",
                    dto_names,
                    node=field.get("_node"),
                ),
                "writable": True,
                "_node": field.get("_node"),
            }
            for field in raw["fields"]
        ]
        methods = [
            _check_func(method, cls_name, dto_names=dto_names, allow_ref_out=True)
            for method in raw["methods"]
        ]
        if cls_name not in dto_names:
            for param in init_params:
                if param["annotation"] not in BASE_TYPES:
                    raise ScanError(
                        f"[RPC-SCAN-PROXY-INIT] {cls_name}.__init__.{param['name']}: "
                        "stateful proxy constructor parameters must be int/float/str/bool/datetime",
                        node=param.get("_node") or raw.get("_node"),
                    )
        cls = {
            "name": cls_name,
            "init_params": init_params,
            "methods": methods,
            "fields": fields,
            "_node": raw.get("_node"),
        }
        classes.append(cls)
        class_map[cls_name] = cls

    for cls in classes:
        if cls["name"] in dto_names:
            for field in cls["fields"]:
                _validate_dto_usage(
                    field["annotation"],
                    f"{cls['name']}.{field['name']}",
                    dto_names,
                    class_map,
                    node=field.get("_node"),
                )

    functions = []
    for node in function_nodes:
        checked = _check_func(node, None, dto_names=dto_names, allow_ref_out=True)
        for param in checked["params"]:
            _validate_dto_usage(
                param["annotation"],
                f"{checked['name']}.{param['name']}",
                dto_names,
                class_map,
                node=param.get("_node"),
            )
        _validate_dto_usage(
            checked["return_annotation"],
            f"{checked['name']} return value",
            dto_names,
            class_map,
            node=checked.get("_node"),
        )
        functions.append(checked)

    _validate_function_names(functions, "module")
    for cls in classes:
        _validate_function_names(cls["methods"], cls["name"])

    class_names: set[str] = set()
    generated_class_names: dict[str, str] = {}
    for cls in classes:
        if cls["name"] in class_names:
            raise ScanError(f"duplicate class name: {cls['name']}", node=cls.get("_node"))
        class_names.add(cls["name"])
        generated_name = cls["name"][0].upper() + cls["name"][1:]
        if generated_name in generated_class_names:
            raise ScanError(
                f"[RPC-SCAN-CS-NAME] C# class name collision after capitalization: "
                f"{cls['name']!r} and {generated_class_names[generated_name]!r} both become {generated_name!r}",
                node=cls.get("_node"),
            )
        generated_class_names[generated_name] = cls["name"]

    for fn in functions:
        fn.pop("_node", None)
        for param in fn["params"]:
            param.pop("_node", None)
    for cls in classes:
        cls.pop("_node", None)
        for param in cls["init_params"]:
            param.pop("_node", None)
        for method in cls["methods"]:
            method.pop("_node", None)
            for param in method["params"]:
                param.pop("_node", None)
        for field in cls["fields"]:
            field.pop("_node", None)

    return {
        "doc": ast.get_docstring(tree) or "",
        "functions": functions,
        "classes": classes,
        "dtos": [cls for cls in classes if cls["name"] in dto_names],
        "source_hash": hashlib.sha256(src.encode("utf-8")).hexdigest(),
    }

def scan_module(business_py: Path) -> dict[str, Any]:
    source_path = business_py.resolve()
    src = source_path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src, filename=str(source_path))
    except SyntaxError as exc:
        raise ScanError(
            f"[RPC-SCAN-SYNTAX] {exc.msg}",
            path=source_path,
            line=exc.lineno,
            column=exc.offset,
            end_line=exc.end_lineno,
            end_column=exc.end_offset,
            source_text=src,
        ) from exc
    try:
        return _scan_tree(src, tree)
    except ScanError as exc:
        exc.attach_source(source_path, src)
        raise

