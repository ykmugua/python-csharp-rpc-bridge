"""MES设备面板相关函数"""

from modules.mes_contstant import BASE_URL, REQUESTS_HEADER
import requests

from python_csharp_rpc_bridge.ref_out import Ref
from python_csharp_rpc_bridge.runtime_log import log_info


def send_hearbeats(device_id: str, stationunit: str, is_enable: Ref[bool]) -> bool:
    """发送心跳"""
    url = BASE_URL + "api/device/heartbeat"
    headers = REQUESTS_HEADER
    body = {"device_id": device_id, "stationunit": stationunit}
    response = requests.post(url, json=body, headers=headers)

    if response.status_code == 200:
        is_enable.value = bool(response.json()["enabled"])
    else:
        is_enable.value = False

    return response.status_code == 200


def send_test_start(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str
) -> bool:
    """发送测试开始"""
    url = BASE_URL + "api/device/test-start"
    headers = REQUESTS_HEADER
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
    }
    response = requests.post(url, json=body, headers=headers)
    return response.status_code == 200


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
    """ "发送测试结束"""
    url = BASE_URL + "api/device/test-end"
    headers = REQUESTS_HEADER
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
        "result": result,
    }
    response = requests.post(url, json=body, headers=headers)
    return response.status_code == 200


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
