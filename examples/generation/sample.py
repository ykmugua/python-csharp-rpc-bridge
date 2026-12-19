import random

import requests


def send_hearbeats(device_id: str, stationunit: str) -> bool:
    url = "http://localhost:8000/api/device/heartbeat"
    headers = {"Content-Type": "application/json"}
    body = {"device_id": device_id, "stationunit": stationunit}
    try:
        response = requests.post(url, json=body, headers=headers)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def send_test_start(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str
) -> bool:
    url = "http://localhost:8000/api/device/test-start"
    headers = {"Content-Type": "application/json"}
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
    }
    try:
        response = requests.post(url, json=body, headers=headers)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def send_test_end(
    device_id: str, stationunit: int, fixtureunit: int, barcode: str, result: int
) -> bool:
    url = "http://localhost:8000/api/device/test-end"
    headers = {"Content-Type": "application/json"}
    body = {
        "device_id": device_id,
        "stationunit": stationunit,
        "fixtureunit": fixtureunit,
        "barcode": barcode,
        "result": result,
    }
    try:
        response = requests.post(url, json=body, headers=headers)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def random_num() -> float:
    return random.uniform(-5.0, -3.0)
