"""MES 工件设备端 API RPC 客户端。"""

from python_csharp_rpc_bridge import Out

from modules.mes_contstant import request_envelope


class WorkpieceContext:
    """入站和上下文查询共用的工件上下文。"""

    def __init__(
        self,
        traycode: str,
        componentcode: str,
        processcode: str,
        stepon: str,
        barcodes: list[str],
    ) -> None:
        self.traycode: str = traycode
        self.componentcode: str = componentcode
        self.processcode: str = processcode
        self.stepon: str = stepon
        self.barcodes: list[str] = barcodes


def _required_text(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string")
    return value


def _parse_context(data: object) -> WorkpieceContext:
    if not isinstance(data, dict):
        raise RuntimeError("response data is not an object")
    barcodes_value = data.get("barcodes")
    if not isinstance(barcodes_value, list) or any(
        not isinstance(item, str) for item in barcodes_value
    ):
        raise RuntimeError("response data field barcodes must be a string array")
    return WorkpieceContext(
        _required_text(data, "traycode"),
        _required_text(data, "componentcode"),
        _required_text(data, "processcode"),
        _required_text(data, "stepon"),
        list(barcodes_value),
    )


def _empty_context() -> WorkpieceContext:
    return WorkpieceContext("/", "", "", "", [])


def inbound_workpiece(
    message: Out[str],
    data: Out[WorkpieceContext],
    barcodes: list[str],
    traycode: str,
    devicecode: str,
    componentcode: str,
    processcode: str,
    stepon: str = "",
) -> bool:
    """建立工件当前在制记录；业务失败返回 False。"""
    body = {
        "barcodes": barcodes,
        "traycode": traycode,
        "devicecode": devicecode,
        "componentcode": componentcode,
        "processcode": processcode,
    }
    if stepon:
        body["stepon"] = stepon
    operation = "POST /api/workpiece/inbound"
    payload = request_envelope("POST", "/api/workpiece/inbound", body=body)
    message.value = payload["message"]
    if not payload["success"]:
        data.value = _empty_context()
        return False
    try:
        data.value = _parse_context(payload["data"])
    except RuntimeError as exc:
        raise RuntimeError(f"{operation} failed: {exc}") from exc
    return True


def get_workpiece_context(
    message: Out[str],
    data: Out[WorkpieceContext],
    barcode: str = "/",
    traycode: str = "/",
) -> bool:
    """按条码或载具查询当前在制工件上下文；业务失败返回 False。"""
    params: dict[str, str] = {}
    if barcode != "/":
        params["barcode"] = barcode
    if traycode != "/":
        params["traycode"] = traycode
    operation = "GET /api/workpiece/context"
    payload = request_envelope(
        "GET",
        "/api/workpiece/context",
        params=params or None,
    )
    message.value = payload["message"]
    if not payload["success"]:
        data.value = _empty_context()
        return False
    try:
        data.value = _parse_context(payload["data"])
    except RuntimeError as exc:
        raise RuntimeError(f"{operation} failed: {exc}") from exc
    return True


__all__ = ["WorkpieceContext", "get_workpiece_context", "inbound_workpiece"]
