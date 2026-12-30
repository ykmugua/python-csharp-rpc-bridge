"""MES 工件设备端 API 客户端辅助函数。"""

import json

from modules.mes_contstant import request_envelope, require_envelope_success


def _data_json(payload: dict, operation: str) -> str:
    data = require_envelope_success(payload, operation)
    if not isinstance(data, dict):
        raise RuntimeError(f"{operation} failed: response data is not an object")
    return json.dumps(data, ensure_ascii=False)


def inbound_workpiece(
    barcodes: list[str],
    traycode: str,
    devicecode: str,
    componentcode: str,
    processcode: str,
    stepon: str = "/",
) -> str:
    """建立工件当前在制记录并返回入站后的工件上下文。"""
    operation = "POST /api/workpiece/inbound"
    body = {
        "barcodes": barcodes,
        "traycode": traycode,
        "devicecode": devicecode,
        "componentcode": componentcode,
        "processcode": processcode,
    }
    body["stepon"] = stepon
    payload = request_envelope("POST", "/api/workpiece/inbound", body=body)
    return _data_json(payload, operation)


def get_workpiece_context(
    barcode: str = "/",
    traycode: str = "/",
) -> str:
    """按条码或载具查询当前在制工件上下文。"""
    operation = "GET /api/workpiece/context"
    params: dict[str, str] = {}
    if barcode != "/":
        params["barcode"] = barcode
    if traycode != "/":
        params["traycode"] = traycode
    payload = request_envelope(
        "GET",
        "/api/workpiece/context",
        params=params or None,
    )
    return _data_json(payload, operation)


