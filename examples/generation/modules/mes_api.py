import requests
from python_csharp_rpc_bridge import log_info


def send_hearbeats(device_id: str, stationunit: str) -> bool:
    url = "http://127.0.0.1:8000/api/device/heartbeat"
    headers = {"Content-Type": "application/json"}
    body = {"device_id": device_id, "stationunit": stationunit}
    response = requests.post(url, json=body, headers=headers)
    return response.status_code == 200


def send_test_start(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str
) -> bool:
    url = "http://127.0.0.1:8000/api/device/test-start"
    headers = {"Content-Type": "application/json"}
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
    }
    log_info(f"send_test_start:{body}")
    response = requests.post(url, json=body, headers=headers)
    return response.status_code == 200


def send_test_end(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str, result: int
) -> bool:
    url = "http://127.0.0.1:8000/api/device/test-end"
    headers = {"Content-Type": "application/json"}
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
        "result": result,
    }
    log_info(f"send_test_end:{body}")
    response = requests.post(url, json=body, headers=headers)
    return response.status_code == 200
