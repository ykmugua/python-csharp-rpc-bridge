"""MES 工件设备端 API 客户端辅助函数。"""

from modules.mes_contstant import request_envelope, require_envelope_success


def _require_data_dict(payload: dict, operation: str) -> dict:
    data = require_envelope_success(payload, operation)
    if not isinstance(data, dict):
        raise RuntimeError(f"{operation} failed: response data is not an object")
    return data


def inbound_workpiece(
    barcodes: list[str],
    traycode: str,
    devicecode: str,
    componentcode: str,
    processcode: str,
    stepon: str | None = None,
) -> dict:
    """建立工件当前在制记录并返回入站后的工件上下文。"""
    operation = "POST /api/workpiece/inbound"
    body = {
        "barcodes": barcodes,
        "traycode": traycode,
        "devicecode": devicecode,
        "componentcode": componentcode,
        "processcode": processcode,
    }
    if stepon is not None:
        body["stepon"] = stepon
    payload = request_envelope("POST", "/api/workpiece/inbound", body=body)
    return _require_data_dict(payload, operation)


def get_workpiece_context(
    barcode: str | None = None,
    traycode: str | None = None,
) -> dict:
    """按条码或载具查询当前在制工件上下文。"""
    operation = "GET /api/workpiece/context"
    params: dict[str, str] = {}
    if barcode is not None:
        params["barcode"] = barcode
    if traycode is not None:
        params["traycode"] = traycode
    payload = request_envelope(
        "GET",
        "/api/workpiece/context",
        params=params or None,
    )
    return _require_data_dict(payload, operation)


__all__ = []