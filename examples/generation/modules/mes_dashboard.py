"""MES设备面板相关函数"""

from python_csharp_rpc_bridge import Out

from modules.mes_contstant import request_envelope


class StationHeartbeat:
    """工位心跳返回的工位状态。"""

    def __init__(
        self,
        device_id: str,
        station_no: int,
        enabled: bool,
        online: bool,
        status: str,
        heartbeat_timeout_seconds: int,
        last_seen_at: str,
    ) -> None:
        self.device_id: str = device_id
        self.station_no: int = station_no
        self.enabled: bool = enabled
        self.online: bool = online
        self.status: str = status
        self.heartbeat_timeout_seconds: int = heartbeat_timeout_seconds
        self.last_seen_at: str = last_seen_at


def _barcode_text(value: object) -> str:
    if value is None:
        return "/"
    text = str(value).strip()
    return text if text else "/"


def _required_text(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string")
    return value


def _required_int(data: dict, field: str) -> int:
    value = data.get(field)
    if type(value) is not int:
        raise RuntimeError(f"response data field {field} must be an integer")
    return value


def _required_bool(data: dict, field: str) -> bool:
    value = data.get(field)
    if type(value) is not bool:
        raise RuntimeError(f"response data field {field} must be a boolean")
    return value


def _parse_heartbeat(data: object) -> StationHeartbeat:
    if not isinstance(data, dict):
        raise RuntimeError("response data is not an object")
    return StationHeartbeat(
        _required_text(data, "device_id"),
        _required_int(data, "station_no"),
        _required_bool(data, "enabled"),
        _required_bool(data, "online"),
        _required_text(data, "status"),
        _required_int(data, "heartbeat_timeout_seconds"),
        _required_text(data, "last_seen_at"),
    )


def _empty_heartbeat() -> StationHeartbeat:
    return StationHeartbeat("", 0, False, False, "", 0, "")


def _post_with_message(path: str, body: dict, message: Out[str]) -> bool:
    payload = request_envelope("POST", path, body=body)
    message.value = payload["message"]
    return payload["success"]


def send_hearbeats(
    message: Out[str],
    data: Out[StationHeartbeat],
    device_id: str,
    stationunit: int,
) -> bool:
    """发送心跳并返回工位状态；业务失败返回 False。"""
    operation = "POST /api/device/heartbeat"
    payload = request_envelope(
        "POST",
        "/api/device/heartbeat",
        body={"device_id": device_id, "stationunit": stationunit},
    )
    message.value = payload["message"]
    if not payload["success"]:
        data.value = _empty_heartbeat()
        return False
    try:
        data.value = _parse_heartbeat(payload["data"])
    except RuntimeError as exc:
        raise RuntimeError(f"{operation} failed: {exc}") from exc
    return True


def send_test_start(
    message: Out[str],
    device_id: str,
    stationunit: int,
    fixtureunit: int,
    barcode: str,
) -> bool:
    """发送测试开始；业务失败返回 False。"""
    return _post_with_message(
        "/api/device/test-start",
        {
            "device_id": device_id,
            "stationunit": stationunit,
            "fixtureunit": fixtureunit,
            "barcode": _barcode_text(barcode),
        },
        message,
    )


def send_test_group_start(
    message: Out[str],
    device_id: str,
    stationunit: int,
    barcodes: list[str],
) -> bool:
    """按组发送测试开始；第一条业务失败立即停止。"""
    message.value = ""
    for index, barcode in enumerate(barcodes):
        if not send_test_start(message, device_id, stationunit, index, barcode):
            return False
    return True


def send_test_end(
    message: Out[str],
    device_id: str,
    stationunit: int,
    fixtureunit: int,
    barcode: str,
    result: int,
) -> bool:
    """发送测试结束；业务失败返回 False。"""
    return _post_with_message(
        "/api/device/test-end",
        {
            "device_id": device_id,
            "stationunit": stationunit,
            "fixtureunit": fixtureunit,
            "barcode": _barcode_text(barcode),
            "result": result,
        },
        message,
    )


def send_test_group_end(
    message: Out[str],
    device_id: str,
    stationunit: int,
    barcodes: list[str],
    results: list[int],
) -> bool:
    """按组发送测试结束；第一条业务失败立即停止。"""
    message.value = ""
    for index, (barcode, result) in enumerate(zip(barcodes, results)):
        if not send_test_end(message, device_id, stationunit, index, barcode, result):
            return False
    return True


__all__ = [
    "StationHeartbeat",
    "send_hearbeats",
    "send_test_end",
    "send_test_group_end",
    "send_test_group_start",
    "send_test_start",
]