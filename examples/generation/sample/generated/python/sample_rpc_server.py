"""Generated single-threaded framed-JSON RPC server; do not edit."""
import json
import struct
import sys
import traceback
from datetime import datetime

from python_csharp_rpc_bridge.ref_out import Out, OutputNotAssigned, Ref

try:
    from python_csharp_rpc_bridge.runtime_log import reset_log_context, set_log_context
except ImportError:
    def set_log_context(**_kwargs):
        return None

    def reset_log_context(_token):
        return None


MAX_FRAME = 64 * 1024 * 1024
MODULE_NAME = "sample"
INTERFACE = json.loads(r'''{"functions": {"send_hearbeats": {"params": [{"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_start": {"params": [{"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_end": {"params": [{"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "result", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "random_num": {"params": [], "return_annotation": "float"}, "random_num_out": {"params": [{"name": "data", "annotation": "float", "direction": "ref", "has_default": false, "default": null}], "return_annotation": "bool"}}, "classes": {}, "dtos": {}}''')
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
    items = signature.get("params", signature.get("init_params", []))
    by_name = {p["name"]: p["annotation"] for p in items}
    for name, value in params.items():
        result[name] = _decode_value(value, by_name[name]) if name in by_name else value
    return result


def _prepare_call_params(params, signature):
    kwargs = {}
    output_params = []
    for param in signature.get("params", []):
        name = param["name"]
        direction = param.get("direction", "in")
        if direction == "out":
            kwargs[name] = Out()
            output_params.append(param)
            continue
        if name not in params:
            if direction == "ref":
                raise ValueError(f"missing ref parameter: {name}")
            continue
        value = _decode_value(params[name], param["annotation"])
        if direction == "ref":
            kwargs[name] = Ref(value)
            output_params.append(param)
        else:
            kwargs[name] = value
    return kwargs, output_params


def _collect_outputs(kwargs, output_params):
    outputs = {}
    for param in output_params:
        name = param["name"]
        wrapper = kwargs[name]
        if isinstance(wrapper, Out):
            if not wrapper.assigned:
                raise OutputNotAssigned(f"Out parameter '{name}' was not assigned.")
            value = wrapper.value
        else:
            value = wrapper.value
        outputs[name] = _encode_value(value, param["annotation"])
    return outputs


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
            call_params, output_params = _prepare_call_params(params, signature)
            result = getattr(BUSINESS, method)(**call_params)
            response = {
                "id": request_id,
                "result": _encode_value(result, signature["return_annotation"]),
            }
            if output_params:
                response["outputs"] = _collect_outputs(call_params, output_params)
            return response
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
            call_params, output_params = _prepare_call_params(params, signature)
            result = getattr(instance, member)(**call_params)
            response = {
                "id": request_id,
                "result": _encode_value(result, signature["return_annotation"]),
            }
            if output_params:
                response["outputs"] = _collect_outputs(call_params, output_params)
            return response
        return _error(request_id, "NoSuchMethod", method)
    except OutputNotAssigned as exc:
        return _error(request_id, "OutputNotAssigned", str(exc), traceback.format_exc())
    except Exception as exc:
        return _error(request_id, type(exc).__name__, str(exc), traceback.format_exc())


def main():
    while True:
        try:
            request = _read_frame()
            if request is None:
                return
            token = set_log_context(
                request_id=request.get("id"),
                method=request.get("method") if isinstance(request.get("method"), str) else None,
                module=MODULE_NAME,
            )
            try:
                response = _handle(request)
            finally:
                reset_log_context(token)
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
