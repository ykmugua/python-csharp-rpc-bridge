"""MES开放性变量相关函数"""

import json

from python_csharp_rpc_bridge import Out

from modules.mes_contstant import request_envelope


def _get_variables(variable_path: str) -> dict:
    """按路径查询变量并返回统一响应信封。"""
    return request_envelope(
        "GET",
        "/api/open-variables/query",
        params={"path": variable_path} if variable_path else None,
    )


def _update_variables(payload_json: str) -> dict:
    """按原始 JSON 请求体批量设置或删除变量并返回统一响应信封。"""
    try:
        payload = json.loads(payload_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid payload_json: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("payload_json must be a JSON object")
    return request_envelope(
        "PATCH",
        "/api/open-variables/update",
        body=payload,
    )


def _strict_int(value: object) -> int:
    if type(value) is not int:
        raise RuntimeError("response data must be an integer")
    return value


def _strict_float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError("response data must be a number")
    return float(value)


def _strict_bool(value: object) -> bool:
    if type(value) is not bool:
        raise RuntimeError("response data must be a boolean")
    return value


def _strict_str(value: object) -> str:
    if not isinstance(value, str):
        raise RuntimeError("response data must be a string")
    return value


def _strict_int_arr(value: object) -> list[int]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be an integer array")
    return [_strict_int(item) for item in value]


def _strict_float_arr(value: object) -> list[float]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a number array")
    return [_strict_float(item) for item in value]


def _strict_bool_arr(value: object) -> list[bool]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a boolean array")
    return [_strict_bool(item) for item in value]


def _strict_str_arr(value: object) -> list[str]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a string array")
    return [_strict_str(item) for item in value]


def _send_update(payload_json: str, message: Out[str]) -> bool:
    payload = _update_variables(payload_json)
    message.value = payload["message"]
    return payload["success"]


def set_int_value(message: Out[str], value: int, variable_path: str) -> bool:
    """按路径设置单个整数变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: int(value)}}, ensure_ascii=False),
        message,
    )


def set_float_value(message: Out[str], value: float, variable_path: str) -> bool:
    """按路径设置单个浮点变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: float(value)}}, ensure_ascii=False),
        message,
    )


def set_str_value(message: Out[str], value: str, variable_path: str) -> bool:
    """按路径设置单个字符串变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: value}}, ensure_ascii=False),
        message,
    )


def set_bool_value(message: Out[str], value: bool, variable_path: str) -> bool:
    """按路径设置单个布尔变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: value}}, ensure_ascii=False),
        message,
    )


def set_int_arr(
    message: Out[str], values: list[int], variable_path: str
) -> bool:
    """按路径设置单个整数数组变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: list(values)}}, ensure_ascii=False),
        message,
    )


def set_float_arr(
    message: Out[str], values: list[float], variable_path: str
) -> bool:
    """按路径设置单个浮点数组变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: list(values)}}, ensure_ascii=False),
        message,
    )


def set_str_arr(
    message: Out[str], values: list[str], variable_path: str
) -> bool:
    """按路径设置单个字符串数组变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: list(values)}}, ensure_ascii=False),
        message,
    )


def set_bool_arr(
    message: Out[str], values: list[bool], variable_path: str
) -> bool:
    """按路径设置单个布尔数组变量；业务失败返回 False。"""
    return _send_update(
        json.dumps({"set": {variable_path: list(values)}}, ensure_ascii=False),
        message,
    )


def delete_variable(message: Out[str], variable_path: str) -> bool:
    """按路径删除单个变量；业务失败返回 False。"""
    return _send_update(json.dumps({"delete": [variable_path]}), message)


def get_int_value(
    message: Out[str], data: Out[int], variable_path: str
) -> bool:
    """按路径读取单个整数变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = 0
        return False
    data.value = _strict_int(payload["data"])
    return True


def get_float_value(
    message: Out[str], data: Out[float], variable_path: str
) -> bool:
    """按路径读取单个浮点变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = 0.0
        return False
    data.value = _strict_float(payload["data"])
    return True


def get_str_value(
    message: Out[str], data: Out[str], variable_path: str
) -> bool:
    """按路径读取单个字符串变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = ""
        return False
    data.value = _strict_str(payload["data"])
    return True


def get_bool_value(
    message: Out[str], data: Out[bool], variable_path: str
) -> bool:
    """按路径读取单个布尔变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = False
        return False
    data.value = _strict_bool(payload["data"])
    return True


def get_int_arr(
    message: Out[str], data: Out[list[int]], variable_path: str
) -> bool:
    """按路径读取单个整数数组变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = []
        return False
    data.value = _strict_int_arr(payload["data"])
    return True


def get_float_arr(
    message: Out[str], data: Out[list[float]], variable_path: str
) -> bool:
    """按路径读取单个浮点数组变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = []
        return False
    data.value = _strict_float_arr(payload["data"])
    return True


def get_str_arr(
    message: Out[str], data: Out[list[str]], variable_path: str
) -> bool:
    """按路径读取单个字符串数组变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = []
        return False
    data.value = _strict_str_arr(payload["data"])
    return True


def get_bool_arr(
    message: Out[str], data: Out[list[bool]], variable_path: str
) -> bool:
    """按路径读取单个布尔数组变量；业务失败返回 False。"""
    payload = _get_variables(variable_path)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = []
        return False
    data.value = _strict_bool_arr(payload["data"])
    return True


__all__ = [
    "delete_variable",
    "get_bool_arr",
    "get_bool_value",
    "get_float_arr",
    "get_float_value",
    "get_int_arr",
    "get_int_value",
    "get_str_arr",
    "get_str_value",
    "set_bool_arr",
    "set_bool_value",
    "set_float_arr",
    "set_float_value",
    "set_int_arr",
    "set_int_value",
    "set_str_arr",
    "set_str_value",
]