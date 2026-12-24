"""MES设备api"""

from modules.mes_contstant import BASE_URL, REQUESTS_HEADER
import requests


def send_hearbeats(device_id: str, stationunit: str) -> bool:
    """发送心跳"""
    url = BASE_URL + "api/device/heartbeat"
    headers = REQUESTS_HEADER
    body = {"device_id": device_id, "stationunit": stationunit}
    response = requests.post(url, json=body, headers=headers)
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
