"""MES开放性变量相关函数"""

import json
from modules.mes_contstant import BASE_URL, REQUESTS_HEADER, REQUESTS_TIMEROUT
import requests


def get_variables(variable_path: str) -> str:
    """按路径查询变量的完整 JSON 响应。"""
    url = BASE_URL + "api/open-variables/query"
    params = {"path": variable_path}
    response = requests.get(url, params=params, timeout=REQUESTS_TIMEROUT)
    response.raise_for_status()
    return json.dumps(response.json(), ensure_ascii=False)


def update_variables(payload_json: str) -> str:
    """按原始 JSON 请求体批量设置或删除变量。"""
    url = BASE_URL + "api/open-variables/update"
    try:
        payload = json.loads(payload_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid payload_json: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("payload_json must be a JSON object")

    response = requests.patch(
        url,
        json=payload,
        headers=REQUESTS_HEADER,
        timeout=REQUESTS_TIMEROUT,
    )
    if not 200 <= response.status_code < 300:
        raise RuntimeError(
            f"update variables failed: HTTP {response.status_code}, {response.text}"
        )
    data = response.json()
    if data.get("code") != 0:
        raise RuntimeError(
            f"update variables failed: HTTP {response.status_code}, {response.text}"
        )
    return json.dumps(data, ensure_ascii=False)


def _call_update(payload_json: str) -> bool:
    update_variables(payload_json)
    return True


def _coerce_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def set_int_value(variable_path: str, value: int) -> bool:
    """按路径设置单个整数变量。"""
    return _call_update(
        json.dumps({"set": {variable_path: int(value)}}, ensure_ascii=False)
    )


def set_float_value(variable_path: str, value: float) -> bool:
    """按路径设置单个浮点变量。"""
    return _call_update(
        json.dumps({"set": {variable_path: float(value)}}, ensure_ascii=False)
    )


def set_str_value(variable_path: str, value: str) -> bool:
    """按路径设置单个字符串变量。"""
    return _call_update(
        json.dumps({"set": {variable_path: str(value)}}, ensure_ascii=False)
    )


def set_bool_value(variable_path: str, value: bool) -> bool:
    """按路径设置单个布尔变量。"""
    return _call_update(
        json.dumps({"set": {variable_path: _coerce_bool(value)}}, ensure_ascii=False)
    )


def set_int_arr(variable_path: str, values: list[int]) -> bool:
    """按路径设置单个整数数组变量。"""
    return _call_update(
        json.dumps(
            {"set": {variable_path: [int(item) for item in values]}}, ensure_ascii=False
        )
    )


def set_float_arr(variable_path: str, values: list[float]) -> bool:
    """按路径设置单个浮点数组变量。"""
    return _call_update(
        json.dumps(
            {"set": {variable_path: [float(item) for item in values]}},
            ensure_ascii=False,
        )
    )


def set_str_arr(variable_path: str, values: list[str]) -> bool:
    """按路径设置单个字符串数组变量。"""
    return _call_update(
        json.dumps(
            {"set": {variable_path: [str(item) for item in values]}}, ensure_ascii=False
        )
    )


def set_bool_arr(variable_path: str, values: list[bool]) -> bool:
    """按路径设置单个布尔数组变量。"""
    return _call_update(
        json.dumps(
            {"set": {variable_path: [_coerce_bool(item) for item in values]}},
            ensure_ascii=False,
        )
    )


def delete_variable(variable_path: str) -> bool:
    """按路径删除单个变量。"""
    return _call_update(json.dumps({"delete": [variable_path]}, ensure_ascii=False))


def _query_data(variable_path: str):
    url = BASE_URL + "api/open-variables/query"
    params = {"path": variable_path}
    response = requests.get(url, params=params, timeout=REQUESTS_TIMEROUT)
    response.raise_for_status()
    payload = response.json()
    return payload["data"]


def get_int_value(variable_path: str) -> int:
    """按路径读取单个整数变量。"""
    val = _query_data(variable_path)
    return int(val)


def get_float_value(variable_path: str) -> float:
    """按路径读取单个浮点变量。"""
    val = _query_data(variable_path)
    return float(val)


def get_str_value(variable_path: str) -> str:
    """按路径读取单个字符串变量。"""
    val = _query_data(variable_path)
    return str(val)


def get_bool_value(variable_path: str) -> bool:
    """按路径读取单个布尔变量。"""
    val = _query_data(variable_path)
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in {"1", "true", "yes", "on"}
    return bool(val)


def get_int_arr(variable_path: str) -> list[int]:
    """按路径读取单个整数数组变量。"""
    val = _query_data(variable_path)
    return [int(item) for item in val]


def get_float_arr(variable_path: str) -> list[float]:
    """按路径读取单个浮点数组变量。"""
    val = _query_data(variable_path)
    return [float(item) for item in val]


def get_str_arr(variable_path: str) -> list[str]:
    """按路径读取单个字符串数组变量。"""
    val = _query_data(variable_path)
    return [str(item) for item in val]


def get_bool_arr(variable_path: str) -> list[bool]:
    """按路径读取单个布尔数组变量。"""
    val = _query_data(variable_path)
    return [_coerce_bool(item) for item in val]
