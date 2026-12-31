"""Generated single-threaded framed-JSON RPC server; do not edit."""
import json
import struct
import sys
import traceback
from datetime import datetime

from python_csharp_rpc_bridge.ref_out import Out, OutputNotAssigned, Ref

import modules.mes_dashboard as __rpc_module_0
import modules.mes_fixture as __rpc_module_1
import modules.mes_test_report as __rpc_module_2
import modules.mes_variables as __rpc_module_3
import modules.mes_workpiece as __rpc_module_4
import modules.sample as __rpc_module_5

try:
    from python_csharp_rpc_bridge.runtime_log import reset_log_context, set_log_context
except ImportError:
    def set_log_context(**_kwargs):
        return None

    def reset_log_context(_token):
        return None


MAX_FRAME = 64 * 1024 * 1024
PROJECT_NAME = "demo"
INTERFACE = json.loads(r'''{"modules": {"modules.mes_dashboard": {"functions": {"send_hearbeats": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "StationHeartbeat", "direction": "out", "has_default": false, "default": null}, {"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_start": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_group_start": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcodes", "annotation": "list[str]", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_end": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "result", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "send_test_group_end": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "barcodes", "annotation": "list[str]", "direction": "in", "has_default": false, "default": null}, {"name": "results", "annotation": "list[int]", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}}, "classes": {"StationHeartbeat": {"methods": {}, "init_params": [{"name": "device_id", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "station_no", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "enabled", "annotation": "bool", "direction": "in", "has_default": false, "default": null}, {"name": "online", "annotation": "bool", "direction": "in", "has_default": false, "default": null}, {"name": "status", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "heartbeat_timeout_seconds", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "last_seen_at", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "members": {"device_id": "str", "station_no": "int", "enabled": "bool", "online": "bool", "status": "str", "heartbeat_timeout_seconds": "int", "last_seen_at": "str"}, "writable_members": ["device_id", "station_no", "enabled", "online", "status", "heartbeat_timeout_seconds", "last_seen_at"]}}, "dtos": {"StationHeartbeat": {"fields": {"device_id": "str", "station_no": "int", "enabled": "bool", "online": "bool", "status": "str", "heartbeat_timeout_seconds": "int", "last_seen_at": "str"}}}}, "modules.mes_fixture": {"functions": {"get_fixture_code": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "FixtureInfo", "direction": "out", "has_default": false, "default": null}, {"name": "fixture_number", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_state_by_index": {"params": [{"name": "data", "annotation": "FixtureInfo", "direction": "in", "has_default": false, "default": null}, {"name": "index", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "FixtureUnitState"}}, "classes": {"FixtureUnitState": {"methods": {}, "init_params": [{"name": "fixture_unit_no", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "enabled", "annotation": "bool", "direction": "in", "has_default": false, "default": null}, {"name": "usage_count", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "usage_limit_reached", "annotation": "bool", "direction": "in", "has_default": false, "default": null}], "members": {"fixture_unit_no": "int", "enabled": "bool", "usage_count": "int", "usage_limit_reached": "bool"}, "writable_members": ["fixture_unit_no", "enabled", "usage_count", "usage_limit_reached"]}, "FixtureInfo": {"methods": {}, "init_params": [{"name": "fixture_code", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixture_name", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixture_number", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixture_model", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "unit_count", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "enabled", "annotation": "bool", "direction": "in", "has_default": false, "default": null}, {"name": "remark", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "testunit_states", "annotation": "list[FixtureUnitState]", "direction": "in", "has_default": false, "default": null}], "members": {"fixture_code": "str", "fixture_name": "str", "fixture_number": "str", "fixture_model": "str", "unit_count": "int", "enabled": "bool", "remark": "str", "testunit_states": "list[FixtureUnitState]"}, "writable_members": ["fixture_code", "fixture_name", "fixture_number", "fixture_model", "unit_count", "enabled", "remark", "testunit_states"]}}, "dtos": {"FixtureUnitState": {"fields": {"fixture_unit_no": "int", "enabled": "bool", "usage_count": "int", "usage_limit_reached": "bool"}}, "FixtureInfo": {"fields": {"fixture_code": "str", "fixture_name": "str", "fixture_number": "str", "fixture_model": "str", "unit_count": "int", "enabled": "bool", "remark": "str", "testunit_states": "list[FixtureUnitState]"}}}}, "modules.mes_test_report": {"functions": {"set_test_report_info": {"params": [{"name": "request", "annotation": "TestReportUploadRequest", "direction": "in", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "componentcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "devicecode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixturecode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programversion", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programplanname", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "TestReportUploadRequest"}, "set_test_report_result_info": {"params": [{"name": "request", "annotation": "TestReportUploadRequest", "direction": "in", "has_default": false, "default": null}, {"name": "testexecutetime", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "testlongtime", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "result", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "details", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "isfinalreport", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "TestReportUploadRequest"}, "parse_test_report_details": {"params": [{"name": "csv_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "str"}, "upload_test_report": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "request", "annotation": "TestReportUploadRequest", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "calculate_datetime_diff": {"params": [{"name": "start", "annotation": "datetime", "direction": "in", "has_default": false, "default": null}, {"name": "end", "annotation": "datetime", "direction": "in", "has_default": false, "default": null}], "return_annotation": "str"}}, "classes": {"TestReportUploadRequest": {"methods": {}, "init_params": [{"name": "barcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "componentcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "devicecode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stationunit", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixturecode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "fixtureunit", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programversion", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "programplanname", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "testexecutetime", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "testlongtime", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "result", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "details", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "isfinalreport", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "members": {"barcode": "str", "componentcode": "str", "devicecode": "str", "stationunit": "str", "fixturecode": "str", "fixtureunit": "str", "programcode": "str", "programversion": "str", "programplanname": "str", "testexecutetime": "str", "testlongtime": "str", "result": "int", "details": "str", "isfinalreport": "int"}, "writable_members": ["barcode", "componentcode", "devicecode", "stationunit", "fixturecode", "fixtureunit", "programcode", "programversion", "programplanname", "testexecutetime", "testlongtime", "result", "details", "isfinalreport"]}}, "dtos": {"TestReportUploadRequest": {"fields": {"barcode": "str", "componentcode": "str", "devicecode": "str", "stationunit": "str", "fixturecode": "str", "fixtureunit": "str", "programcode": "str", "programversion": "str", "programplanname": "str", "testexecutetime": "str", "testlongtime": "str", "result": "int", "details": "str", "isfinalreport": "int"}}}}, "modules.mes_variables": {"functions": {"set_int_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "value", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_float_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "value", "annotation": "float", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_str_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "value", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_bool_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "value", "annotation": "bool", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_int_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "values", "annotation": "list[int]", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_float_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "values", "annotation": "list[float]", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_str_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "values", "annotation": "list[str]", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "set_bool_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "values", "annotation": "list[bool]", "direction": "in", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "delete_variable": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_int_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "int", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_float_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "float", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_str_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_bool_value": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "bool", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_int_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "list[int]", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_float_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "list[float]", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_str_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "list[str]", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}, "get_bool_arr": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "list[bool]", "direction": "out", "has_default": false, "default": null}, {"name": "variable_path", "annotation": "str", "direction": "in", "has_default": false, "default": null}], "return_annotation": "bool"}}, "classes": {}, "dtos": {}}, "modules.mes_workpiece": {"functions": {"inbound_workpiece": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "WorkpieceContext", "direction": "out", "has_default": false, "default": null}, {"name": "barcodes", "annotation": "list[str]", "direction": "in", "has_default": false, "default": null}, {"name": "traycode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "devicecode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "componentcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "processcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stepon", "annotation": "str", "direction": "in", "has_default": true, "default": ""}], "return_annotation": "bool"}, "get_workpiece_context": {"params": [{"name": "message", "annotation": "str", "direction": "out", "has_default": false, "default": null}, {"name": "data", "annotation": "WorkpieceContext", "direction": "out", "has_default": false, "default": null}, {"name": "barcode", "annotation": "str", "direction": "in", "has_default": true, "default": "/"}, {"name": "traycode", "annotation": "str", "direction": "in", "has_default": true, "default": "/"}], "return_annotation": "bool"}}, "classes": {"WorkpieceContext": {"methods": {}, "init_params": [{"name": "traycode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "componentcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "processcode", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "stepon", "annotation": "str", "direction": "in", "has_default": false, "default": null}, {"name": "barcodes", "annotation": "list[str]", "direction": "in", "has_default": false, "default": null}], "members": {"traycode": "str", "componentcode": "str", "processcode": "str", "stepon": "str", "barcodes": "list[str]"}, "writable_members": ["traycode", "componentcode", "processcode", "stepon", "barcodes"]}}, "dtos": {"WorkpieceContext": {"fields": {"traycode": "str", "componentcode": "str", "processcode": "str", "stepon": "str", "barcodes": "list[str]"}}}}, "modules.sample": {"functions": {"random_num": {"params": [], "return_annotation": "float"}, "random_number_arr": {"params": [{"name": "number_num", "annotation": "int", "direction": "in", "has_default": false, "default": null}, {"name": "digit", "annotation": "int", "direction": "in", "has_default": false, "default": null}], "return_annotation": "list[str]"}, "random_num_out": {"params": [{"name": "data", "annotation": "float", "direction": "ref", "has_default": false, "default": null}], "return_annotation": "bool"}}, "classes": {}, "dtos": {}}}}''')
INSTANCES = {}
MODULES = {
    "modules.mes_dashboard": __rpc_module_0,
    "modules.mes_fixture": __rpc_module_1,
    "modules.mes_test_report": __rpc_module_2,
    "modules.mes_variables": __rpc_module_3,
    "modules.mes_workpiece": __rpc_module_4,
    "modules.sample": __rpc_module_5,
}
_FRAME_OUT = sys.stdout.buffer

sys.stdout = sys.stderr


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


def _module_info(module_name):
    info = INTERFACE["modules"].get(module_name)
    if info is None:
        raise KeyError(f"unknown module: {module_name}")
    return info


def _dto_fields(module_name, dto_name):
    return _module_info(module_name).get("dtos", {}).get(dto_name)


def _decode_value(value, annotation, module_name):
    if annotation in {"int", "float", "str", "bool"} or value is None:
        return value
    if annotation == "datetime":
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value)
    if annotation and _annotation_rank(annotation) > 0:
        inner = annotation[5:-1]
        return [_decode_value(item, inner, module_name) for item in value]
    leaf = _leaf_type(annotation) if annotation else ""
    dto = _dto_fields(module_name, leaf)
    if dto is not None:
        if not isinstance(value, dict):
            raise TypeError(f"{leaf} must be a JSON object")
        cls = getattr(MODULES[module_name], leaf)
        fields = dto["fields"]
        kwargs = {
            name: _decode_value(value.get(name), field_ann, module_name)
            for name, field_ann in fields.items()
        }
        return cls(**kwargs)
    return value


def _encode_value(value, annotation, module_name):
    if annotation in {"int", "float", "str", "bool"} or value is None:
        return value
    if annotation == "datetime":
        if isinstance(value, datetime):
            return value.isoformat()
        return value
    if annotation and annotation.startswith("list[") and annotation.endswith("]"):
        inner = annotation[5:-1]
        return [_encode_value(item, inner, module_name) for item in value]
    leaf = _leaf_type(annotation) if annotation else ""
    dto = _dto_fields(module_name, leaf)
    if dto is not None:
        fields = dto["fields"]
        return {
            name: _encode_value(getattr(value, name), field_ann, module_name)
            for name, field_ann in fields.items()
        }
    return value


def _decode_params(params, signature, module_name):
    result = {}
    items = signature.get("params", signature.get("init_params", []))
    by_name = {p["name"]: p["annotation"] for p in items}
    for name, value in params.items():
        result[name] = _decode_value(value, by_name[name], module_name) if name in by_name else value
    return result


def _prepare_call_params(params, signature, module_name):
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
        value = _decode_value(params[name], param["annotation"], module_name)
        if direction == "ref":
            kwargs[name] = Ref(value)
            output_params.append(param)
        else:
            kwargs[name] = value
    return kwargs, output_params


def _collect_outputs(kwargs, output_params, module_name):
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
        outputs[name] = _encode_value(value, param["annotation"], module_name)
    return outputs


def _split_method(method):
    for module_name in sorted(INTERFACE["modules"], key=len, reverse=True):
        prefix = module_name + "."
        if method.startswith(prefix):
            return module_name, method[len(prefix):]
    return None, None


def _class_info(module_name, class_name):
    module_info = INTERFACE["modules"].get(module_name)
    if module_info is None:
        return None
    return module_info["classes"].get(class_name)


def _instance_key(module_name, class_name, instance_id):
    return module_name, class_name, instance_id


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
            module_name = params.get("module_name")
            class_name = params.get("class_name")
            instance_id = params.get("instance_id")
            if not isinstance(module_name, str):
                return _error(request_id, "InvalidRequest", "module_name must be a string")
            if not isinstance(class_name, str):
                return _error(request_id, "InvalidRequest", "class_name must be a string")
            class_info = _class_info(module_name, class_name)
            if class_info is None:
                return _error(request_id, "NoSuchClass", f"{module_name}.{class_name}")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            key = _instance_key(module_name, class_name, instance_id)
            if key in INSTANCES:
                return _error(request_id, "AlreadyInitialized", f"{module_name}.{class_name}:{instance_id}")
            init_params = params.get("init_params", {})
            if not isinstance(init_params, dict):
                return _error(request_id, "InvalidRequest", "init_params must be a JSON object")
            init_params = _decode_params(init_params, class_info, module_name)
            cls = getattr(MODULES[module_name], class_name)
            INSTANCES[key] = cls(**init_params)
            return {"id": request_id, "result": None}
        if method == "__dispose_instance":
            module_name = params.get("module_name")
            class_name = params.get("class_name")
            instance_id = params.get("instance_id")
            if not isinstance(module_name, str) or not isinstance(class_name, str):
                return _error(request_id, "InvalidRequest", "module_name and class_name must be strings")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            key = _instance_key(module_name, class_name, instance_id)
            if key not in INSTANCES:
                return _error(request_id, "NoSuchInstance", f"{module_name}.{class_name}:{instance_id}")
            del INSTANCES[key]
            return {"id": request_id, "result": None}
        if method in {"__get_member", "__set_member"}:
            module_name = params.get("module_name")
            class_name = params.get("class_name")
            member_name = params.get("member_name")
            if not isinstance(module_name, str):
                return _error(request_id, "InvalidRequest", "module_name must be a string")
            if not isinstance(class_name, str):
                return _error(request_id, "InvalidRequest", "class_name must be a string")
            if not isinstance(member_name, str):
                return _error(request_id, "InvalidRequest", "member_name must be a string")
            class_info = _class_info(module_name, class_name)
            if class_info is None:
                return _error(request_id, "NoSuchClass", f"{module_name}.{class_name}")
            if member_name not in class_info["members"]:
                return _error(request_id, "NoSuchMember", str(member_name))
            if method == "__set_member" and member_name not in class_info["writable_members"]:
                return _error(request_id, "ReadOnlyMember", f"{module_name}.{class_name}.{member_name}")
            instance_id = request.get("instance_id")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            instance = INSTANCES.get(_instance_key(module_name, class_name, instance_id))
            if instance is None:
                return _error(request_id, "NotInitialized", f"{module_name}.{class_name}:{instance_id}")
            annotation = class_info["members"][member_name]
            if method == "__get_member":
                return {
                    "id": request_id,
                    "result": _encode_value(getattr(instance, member_name), annotation, module_name),
                }
            if "value" not in params:
                return _error(request_id, "InvalidRequest", "value is required")
            setattr(instance, member_name, _decode_value(params["value"], annotation, module_name))
            return {"id": request_id, "result": None}

        module_name, member_path = _split_method(method)
        if module_name is None:
            return _error(request_id, "NoSuchMethod", method)
        module_info = INTERFACE["modules"][module_name]

        if member_path in module_info["functions"]:
            signature = module_info["functions"][member_path]
            call_params, output_params = _prepare_call_params(params, signature, module_name)
            result = getattr(MODULES[module_name], member_path)(**call_params)
            response = {
                "id": request_id,
                "result": _encode_value(result, signature["return_annotation"], module_name),
            }
            if output_params:
                response["outputs"] = _collect_outputs(call_params, output_params, module_name)
            return response

        if "." in member_path:
            class_name, member = member_path.split(".", 1)
            class_info = module_info["classes"].get(class_name)
            if class_info is None or member not in class_info["methods"]:
                return _error(request_id, "NoSuchMethod", method)
            instance_id = request.get("instance_id")
            if not isinstance(instance_id, str) or not instance_id:
                return _error(request_id, "InvalidRequest", "instance_id must be a non-empty string")
            instance = INSTANCES.get(_instance_key(module_name, class_name, instance_id))
            if instance is None:
                return _error(request_id, "NotInitialized", f"{module_name}.{class_name}:{instance_id}")
            signature = class_info["methods"][member]
            call_params, output_params = _prepare_call_params(params, signature, module_name)
            result = getattr(instance, member)(**call_params)
            response = {
                "id": request_id,
                "result": _encode_value(result, signature["return_annotation"], module_name),
            }
            if output_params:
                response["outputs"] = _collect_outputs(call_params, output_params, module_name)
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
                module=PROJECT_NAME,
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
