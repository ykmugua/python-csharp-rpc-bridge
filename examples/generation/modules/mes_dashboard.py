"""MES设备面板相关函数"""

from modules.mes_contstant import request_envelope
from python_csharp_rpc_bridge.ref_out import Ref


def _barcode_text(value: object) -> str:
    if value is None:
        return "/"
    text = str(value).strip()
    return text if text else "/"


def _post_success(path: str, body: dict) -> bool:
    payload = request_envelope("POST", path, body=body)
    return bool(payload["success"])


def send_hearbeats(device_id: str, stationunit: int, is_enable: Ref[bool]) -> bool:
    """发送心跳"""
    payload = request_envelope(
        "POST",
        "/api/device/heartbeat",
        body={"device_id": device_id, "stationunit": stationunit},
    )
    if not payload["success"]:
        is_enable.value = False
        return False

    data = payload["data"]
    if not isinstance(data, dict):
        raise RuntimeError(
            "POST /api/device/heartbeat failed: response data is not an object"
        )
    is_enable.value = bool(data.get("enabled", False))
    return True


def send_test_start(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str
) -> bool:
    """发送测试开始"""
    return _post_success(
        "/api/device/test-start",
        {
            "device_id": device_id,
            "stationunit": stationunit,
            "fixtureunit": fixtureunit,
            "barcode": _barcode_text(barcode),
        },
    )


def send_test_group_start(
    device_id: str, stationunit: int, barcodes: list[str]
) -> bool:
    """按组发送测试开始"""
    is_successful: bool = True
    for index, barcode in enumerate(barcodes):
        is_successful = is_successful & send_test_start(
            device_id, stationunit, index, barcode
        )
    return is_successful


def send_test_end(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str, result: int
) -> bool:
    """发送测试结束"""
    return _post_success(
        "/api/device/test-end",
        {
            "device_id": device_id,
            "stationunit": stationunit,
            "fixtureunit": fixtureunit,
            "barcode": _barcode_text(barcode),
            "result": result,
        },
    )


def send_test_group_end(
    device_id: str, stationunit: int, barcodes: list[str], results: list[int]
) -> bool:
    """按组发送测试结束"""
    is_successful: bool = True
    for index, (barcode, result) in enumerate(zip(barcodes, results)):
        is_successful = is_successful & send_test_end(
            device_id, stationunit, index, barcode, result
        )
    return is_successful
