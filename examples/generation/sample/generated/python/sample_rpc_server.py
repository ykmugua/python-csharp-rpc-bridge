"""Generated single-threaded framed-JSON RPC server; do not edit."""
import json
import struct
import sys
import traceback
from datetime import datetime


MAX_FRAME = 64 * 1024 * 1024
INTERFACE = json.loads(r'''{"functions": {"show_chart": {"params": [{"name": "values", "annotation": "list[float]", "has_default": false, "default": null}, {"name": "kind", "annotation": "str", "has_default": true, "default": "line"}, {"name": "title", "annotation": "str", "has_default": true, "default": "Chart"}], "return_annotation": "None"}, "add": {"params": [{"name": "a", "annotation": "int", "has_default": false, "default": null}, {"name": "b", "annotation": "int", "has_default": false, "default": null}], "return_annotation": "int"}, "delete_item": {"params": [{"name": "values", "annotation": "list[int]", "has_default": false, "default": null}, {"name": "index", "annotation": "int", "has_default": false, "default": null}], "return_annotation": "list[int]"}, "echo_floats": {"params": [{"name": "values", "annotation": "list[float]", "has_default": false, "default": null}], "return_annotation": "list[float]"}, "echo_strings": {"params": [{"name": "values", "annotation": "list[str]", "has_default": false, "default": null}], "return_annotation": "list[str]"}, "echo_bools": {"params": [{"name": "values", "annotation": "list[bool]", "has_default": false, "default": null}], "return_annotation": "list[bool]"}, "echo_int_matrix": {"params": [{"name": "values", "annotation": "list[list[int]]", "has_default": false, "default": null}], "return_annotation": "list[list[int]]"}, "echo_aaa": {"params": [{"name": "values", "annotation": "str", "has_default": false, "default": null}], "return_annotation": "str"}, "fun_b": {"params": [{"name": "a", "annotation": "str", "has_default": false, "default": null}, {"name": "b", "annotation": "int", "has_default": false, "default": null}], "return_annotation": "Class_a"}, "fun_c": {"params": [{"name": "a", "annotation": "Class_b", "has_default": false, "default": null}], "return_annotation": "int"}}, "classes": {"Class_a": {"methods": {}, "init_params": [{"name": "data_1", "annotation": "str", "has_default": false, "default": null}, {"name": "data_2", "annotation": "int", "has_default": false, "default": null}, {"name": "data_3", "annotation": "datetime", "has_default": false, "default": null}], "members": {"data_1": "str", "data_2": "int", "data_3": "datetime"}, "writable_members": ["data_1", "data_2", "data_3"]}, "Class_b": {"methods": {}, "init_params": [{"name": "data_1", "annotation": "Class_a", "has_default": false, "default": null}, {"name": "data_2", "annotation": "int", "has_default": false, "default": null}], "members": {"data_1": "Class_a", "data_2": "int"}, "writable_members": ["data_1", "data_2"]}, "TextProcessor": {"methods": {"normalize": {"params": [{"name": "text", "annotation": "str", "has_default": false, "default": null}], "return_annotation": "str"}, "get_calls": {"params": [], "return_annotation": "int"}}, "init_params": [{"name": "lang", "annotation": "str", "has_default": false, "default": null}, {"name": "verbose", "annotation": "bool", "has_default": false, "default": null}], "members": {"lang": "str", "verbose": "bool", "calls": "int"}, "writable_members": ["lang", "verbose", "calls"]}}, "dtos": {"Class_a": {"fields": {"data_1": "str", "data_2": "int", "data_3": "datetime"}}, "Class_b": {"fields": {"data_1": "Class_a", "data_2": "int"}}}}''')
INSTANCES = {}
_FRAME_OUT = sys.stdout.buffer

sys.stdout = sys.stderr
import sample as BUSINESS


def _read_exact(size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sys.stdin.buffer.read(remaining)
        if not chunk:
            if remaining == size:
                return None
            raise EOFError("truncated RPC frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _read_frame():
    header = _read_exact(4)
    if header is None:
        return None
    size = struct.unpack("<I", header)[0]
    if not 0 < size <= MAX_FRAME:
        raise ValueError(f"invalid RPC frame length: {size}")
    payload = _read_exact(size)
    if payload is None:
        raise EOFError("truncated RPC payload")
    request = json.loads(payload.decode("utf-8"))
    if not isinstance(request, dict):
        raise ValueError("RPC request must be a JSON object")
    return request


def _write_frame(response):
    payload = json.dumps(response, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if not 0 < len(payload) <= MAX_FRAME:
        raise ValueError(f"invalid RPC response length: {len(payload)}")
    _FRAME_OUT.write(struct.pack("<I", len(payload)))
    _FRAME_OUT.write(payload)
    _FRAME_OUT.flush()


def _error(request_id, kind, message, trace=""):
    return {
        "id": request_id,
        "error": {"type": kind, "message": message, "trace": trace},
    }


def _annotation_rank(annotation):
    rank = 0
    while isinstance(annotation, str) and annotation.startswith("list[") and annotation.endswith("]"):
        rank += 1
        annotation = annotation[5:-1]
    return rank


def _leaf_type(annotation):
    while isinstance(annotation, str) and annotation.startswith("list[") and annotation.endswith("]"):
        annotation = annotation[5:-1]
    return annotation


def _decode_value(value, annotation):
    if annotation in {"int", "float", "str", "bool"} or value is None:
        return value
    if annotation == "datetime":
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value)
    if annotation and _annotation_rank(annotation) > 0:
        inner = annotation[5:-1]
        return [_decode_value(item, inner) for item in value]
    leaf = _leaf_type(annotation) if annotation else ""
    if leaf in INTERFACE.get("dtos", {}):
        if not isinstance(value, dict):
            raise TypeError(f"{leaf} must be a JSON object")
        cls = getattr(BUSINESS, leaf)
        fields = INTERFACE["dtos"][leaf]["fields"]
        kwargs = {name: _decode_value(value.get(name), field_ann) for name, field_ann in fields.items()}
        return cls(**kwargs)
    return value


def _encode_value(value, annotation):
    if annotation in {"int", "float", "str", "bool"} or value is None:
        return value
    if annotation == "datetime":
        if isinstance(value, datetime):
            return value.isoformat()
        return value
    if annotation and annotation.startswith("list[") and annotation.endswith("]"):
        inner = annotation[5:-1]
        return [_encode_value(item, inner) for item in value]
    leaf = _leaf_type(annotation) if annotation else ""
    if leaf in INTERFACE.get("dtos", {}):
        fields = INTERFACE["dtos"][leaf]["fields"]
        return {
            name: _encode_value(getattr(value, name), field_ann)
            for name, field_ann in fields.items()
        }
    return value


def _decode_params(params, signature):
    result = {}
    by_name = {p["name"]: p["annotation"] for p in signature.get("params", [])}
    for name, value in params.items():
        result[name] = _decode_value(value, by_name[name]) if name in by_name else value
    return result


def _handle(request):
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params", {})
    if not isinstance(method, str):
        return _error(request_id, "InvalidRequest", "method must be a string")
    if not isinstance(params, dict):
        return _error(request_id, "InvalidRequest", "params must be a JSON object")

    try:
        if method == "__ping":
            return {"id": request_id, "result": {"ok": True}}
        if method == "__instance":
            class_name = params.get("class_name")
            instance_id = params.get("instance_id")
            if class_name not in INTERFACE["classes"]:
                return _error(request_id, "NoSuchClass", str(class_name))
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            key = (class_name, instance_id)
            if key in INSTANCES:
                return _error(request_id, "AlreadyInitialized", f"{class_name}:{instance_id}")
            init_params = params.get("init_params", {})
            if not isinstance(init_params, dict):
                return _error(request_id, "InvalidRequest", "init_params must be a JSON object")
            init_params = _decode_params(init_params, INTERFACE["classes"][class_name])
            cls = getattr(BUSINESS, class_name)
            INSTANCES[key] = cls(**init_params)
            return {"id": request_id, "result": None}
        if method == "__dispose_instance":
            class_name = params.get("class_name")
            instance_id = params.get("instance_id")
            if class_name not in INTERFACE["classes"]:
                return _error(request_id, "NoSuchClass", str(class_name))
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            key = (class_name, instance_id)
            if key not in INSTANCES:
                return _error(request_id, "NoSuchInstance", f"{class_name}:{instance_id}")
            del INSTANCES[key]
            return {"id": request_id, "result": None}
        if method in {"__get_member", "__set_member"}:
            class_name = params.get("class_name")
            member_name = params.get("member_name")
            if not isinstance(class_name, str):
                return _error(request_id, "InvalidRequest", "class_name must be a string")
            if not isinstance(member_name, str):
                return _error(request_id, "InvalidRequest", "member_name must be a string")
            class_info = INTERFACE["classes"].get(class_name)
            if class_info is None:
                return _error(request_id, "NoSuchClass", str(class_name))
            if member_name not in class_info["members"]:
                return _error(request_id, "NoSuchMember", str(member_name))
            if method == "__set_member" and member_name not in class_info["writable_members"]:
                return _error(request_id, "ReadOnlyMember", f"{class_name}.{member_name}")
            instance_id = request.get("instance_id")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            instance = INSTANCES.get((class_name, instance_id))
            if instance is None:
                return _error(request_id, "NotInitialized", f"{class_name}:{instance_id}")
            annotation = class_info["members"][member_name]
            if method == "__get_member":
                return {"id": request_id, "result": _encode_value(getattr(instance, member_name), annotation)}
            if "value" not in params:
                return _error(request_id, "InvalidRequest", "value is required")
            setattr(instance, member_name, _decode_value(params["value"], annotation))
            return {"id": request_id, "result": None}

        if method in INTERFACE["functions"]:
            signature = INTERFACE["functions"][method]
            decoded = _decode_params(params, signature)
            result = getattr(BUSINESS, method)(**decoded)
            return {"id": request_id, "result": _encode_value(result, signature["return_annotation"])}
        if "." in method:
            class_name, member = method.split(".", 1)
            class_info = INTERFACE["classes"].get(class_name)
            if class_info is None or member not in class_info["methods"]:
                return _error(request_id, "NoSuchMethod", method)
            instance_id = request.get("instance_id")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            instance = INSTANCES.get((class_name, instance_id))
            if instance is None:
                return _error(request_id, "NotInitialized", f"{class_name}:{instance_id}")
            signature = class_info["methods"][member]
            decoded = _decode_params(params, signature)
            result = getattr(instance, member)(**decoded)
            return {"id": request_id, "result": _encode_value(result, signature["return_annotation"])}
        return _error(request_id, "NoSuchMethod", method)
    except Exception as exc:
        return _error(request_id, type(exc).__name__, str(exc), traceback.format_exc())


def main():
    while True:
        try:
            request = _read_frame()
            if request is None:
                return
            response = _handle(request)
            try:
                _write_frame(response)
            except (TypeError, ValueError) as exc:
                _write_frame(_error(request.get("id"), "SerializationError", str(exc)[:2048]))
        except (EOFError, BrokenPipeError):
            return
        except Exception as exc:
            try:
                _write_frame(_error(None, type(exc).__name__, str(exc), traceback.format_exc()))
            except (BrokenPipeError, OSError):
                return


if __name__ == "__main__":
    main()
