"""MES 治具设备端 API 客户端辅助函数。"""

import json

from modules.mes_contstant import request_envelope, require_envelope_success


def _data_json(payload: dict, operation: str) -> str:
    data = require_envelope_success(payload, operation)
    if not isinstance(data, dict):
        raise RuntimeError(f"{operation} failed: response data is not an object")
    return json.dumps(data, ensure_ascii=False)


def get_fixture_code(fixture_number: str) -> str:
    """按治具识别编号查询治具码与完整治具信息。"""
    operation = "GET /api/fixture/code"
    payload = request_envelope(
        "GET",
        "/api/fixture/code",
        params={"fixture_number": fixture_number},
    )
    return _data_json(payload, operation)


