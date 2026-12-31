import json

import pytest
import requests

from modules import mes_dashboard, mes_variables
from modules.mes_contstant import REQUESTS_HEADER, REQUESTS_TIMEROUT
from python_csharp_rpc_bridge import Out


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload, ensure_ascii=False)

    def json(self):
        return self._payload


def envelope(success=True, code="200", message="成功", data=None):
    return {
        "success": success,
        "code": code,
        "message": message,
        "data": data,
    }


def install_fake_request(monkeypatch, *responses):
    calls = []
    pending = list(responses)

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        response = pending.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr("modules.mes_contstant.requests.request", fake_request)
    return calls


def heartbeat_payload():
    return {
        "device_id": "D100-1",
        "station_no": 0,
        "enabled": False,
        "online": True,
        "status": "在线",
        "heartbeat_timeout_seconds": 90,
        "last_seen_at": "2026/12/18 10:00:00.000",
    }


def test_send_hearbeats_success_fills_out_dto_and_message(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=heartbeat_payload())),
    )
    message = Out()
    data = Out()

    assert mes_dashboard.send_hearbeats(message, data, "D100-1", 0) is True
    assert message.value == "成功"
    heartbeat = data.value
    assert heartbeat.device_id == "D100-1"
    assert heartbeat.station_no == 0
    assert heartbeat.enabled is False
    assert heartbeat.online is True
    assert heartbeat.status == "在线"
    assert heartbeat.heartbeat_timeout_seconds == 90
    assert heartbeat.last_seen_at == "2026/12/18 10:00:00.000"

    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:8000/api/device/heartbeat"
    assert kwargs["json"] == {"device_id": "D100-1", "stationunit": 0}
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_send_hearbeats_business_failure_returns_false_and_empty_data(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "设备未启用", None)),
    )
    message = Out()
    data = Out()

    assert mes_dashboard.send_hearbeats(message, data, "D100-1", 0) is False
    assert message.value == "设备未启用"
    assert data.value.device_id == ""
    assert data.value.station_no == 0
    assert data.value.online is False


def test_send_hearbeats_invalid_success_data_raises_protocol_error(monkeypatch):
    install_fake_request(monkeypatch, FakeResponse(envelope(data=[])))
    message = Out()
    data = Out()

    with pytest.raises(RuntimeError, match="response data is not an object"):
        mes_dashboard.send_hearbeats(message, data, "D100-1", 0)


def test_send_test_start_success_message_and_protocol(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(message="测试开始上报成功")),
    )
    message = Out()

    assert mes_dashboard.send_test_start(message, "D100-1", 0, 0, "SN001") is True
    assert message.value == "测试开始上报成功"
    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:8000/api/device/test-start"
    assert kwargs["json"] == {
        "device_id": "D100-1",
        "stationunit": 0,
        "fixtureunit": 0,
        "barcode": "SN001",
    }


def test_send_test_start_business_failure_returns_false(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "工位不存在", None)),
    )
    message = Out()

    assert mes_dashboard.send_test_start(message, "D100-1", 0, 0, "SN001") is False
    assert message.value == "工位不存在"


def test_send_test_group_start_stops_on_first_business_failure(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "测试单元不存在", None)),
    )
    message = Out()

    assert (
        mes_dashboard.send_test_group_start(message, "D100-1", 0, ["SN001", "SN002"])
        is False
    )
    assert message.value == "测试单元不存在"
    assert len(calls) == 1
    assert calls[0][2]["json"]["fixtureunit"] == 0


def test_send_test_group_start_uses_zero_based_fixture_units(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(message="第 1 个成功")),
        FakeResponse(envelope(message="第 2 个成功")),
    )
    message = Out()

    assert (
        mes_dashboard.send_test_group_start(message, "D100-1", 0, ["SN001", "SN002"])
        is True
    )
    assert [call[2]["json"]["fixtureunit"] for call in calls] == [0, 1]
    assert message.value == "第 2 个成功"


def test_send_test_end_success_and_null_barcode_mapping(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(message="测试结束上报成功")),
    )
    message = Out()

    assert mes_dashboard.send_test_end(message, "D100-1", 0, 0, "", 1) is True
    assert message.value == "测试结束上报成功"
    assert calls[0][2]["json"]["barcode"] == "/"


def test_send_test_group_end_stops_on_first_business_failure(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "409", "条码已在测试中", None)),
    )
    message = Out()

    assert (
        mes_dashboard.send_test_group_end(
            message,
            "D100-1",
            0,
            ["SN001", "SN002"],
            [1, 0],
        )
        is False
    )
    assert message.value == "条码已在测试中"
    assert len(calls) == 1


def test_dashboard_raises_for_http_error_and_invalid_envelope(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "500", "MES 内部错误", None), status_code=500),
    )
    message = Out()
    with pytest.raises(RuntimeError, match="HTTP 500.*500.*MES 内部错误"):
        mes_dashboard.send_test_end(message, "D100-1", 0, 0, "SN001", 1)

    install_fake_request(
        monkeypatch,
        FakeResponse({"success": True, "code": "200"}),
    )
    message = Out()
    with pytest.raises(RuntimeError, match="missing data, message"):
        mes_dashboard.send_test_start(message, "D100-1", 0, 0, "SN001")


def test_request_network_failure_raises_runtime_error(monkeypatch):
    install_fake_request(monkeypatch, requests.ConnectionError("connection refused"))
    message = Out()
    with pytest.raises(RuntimeError, match="request failed: connection refused"):
        mes_dashboard.send_test_start(message, "D100-1", 0, 0, "SN001")


@pytest.mark.parametrize(
    ("getter", "data", "expected"),
    [
        (mes_variables.get_int_value, 42, 42),
        (mes_variables.get_float_value, 4, 4.0),
        (mes_variables.get_float_value, 4.2, 4.2),
        (mes_variables.get_str_value, "hello", "hello"),
        (mes_variables.get_bool_value, True, True),
        (mes_variables.get_int_arr, [1, 2], [1, 2]),
        (mes_variables.get_float_arr, [1, 2.5], [1.0, 2.5]),
        (mes_variables.get_str_arr, ["a"], ["a"]),
        (mes_variables.get_bool_arr, [True, False], [True, False]),
    ],
)
def test_typed_variable_getters_success(getter, data, expected):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse(envelope(data=data))

    import unittest.mock

    with unittest.mock.patch(
        "modules.mes_contstant.requests.request", side_effect=fake_request
    ):
        message = Out()
        value = Out()
        assert getter(message, value, "a.b.c") is True
        assert message.value == "成功"
        assert value.value == expected
    assert calls[0][2]["params"] == {"path": "a.b.c"}


def test_typed_variable_getter_business_failure_returns_false_and_empty_data(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "404", "path not found", None)),
    )
    message = Out()
    value = Out()

    assert mes_variables.get_int_value(message, value, "a.b.c") is False
    assert message.value == "path not found"
    assert value.value == 0


@pytest.mark.parametrize(
    ("getter", "data", "pattern"),
    [
        (mes_variables.get_int_value, True, "integer"),
        (mes_variables.get_float_value, True, "number"),
        (mes_variables.get_str_value, 1, "string"),
        (mes_variables.get_bool_value, 1, "boolean"),
        (mes_variables.get_int_arr, [1, True], "integer"),
        (mes_variables.get_float_arr, [1.0, True], "number"),
        (mes_variables.get_str_arr, ["a", 1], "string"),
        (mes_variables.get_bool_arr, [True, 1], "boolean"),
    ],
)
def test_typed_variable_getters_reject_invalid_types(getter, data, pattern, monkeypatch):
    install_fake_request(monkeypatch, FakeResponse(envelope(data=data)))
    message = Out()
    value = Out()
    with pytest.raises(RuntimeError, match=pattern):
        getter(message, value, "a.b.c")


@pytest.mark.parametrize(
    ("setter", "value", "payload"),
    [
        (mes_variables.set_int_value, 7, {"set": {"a.b.c": 7}}),
        (mes_variables.set_float_value, 7.5, {"set": {"a.b.c": 7.5}}),
        (mes_variables.set_str_value, "world", {"set": {"a.b.c": "world"}}),
        (mes_variables.set_bool_value, True, {"set": {"a.b.c": True}}),
        (mes_variables.set_int_arr, [1, 2], {"set": {"a.b.c": [1, 2]}}),
        (mes_variables.set_float_arr, [1.5], {"set": {"a.b.c": [1.5]}}),
        (mes_variables.set_str_arr, ["a"], {"set": {"a.b.c": ["a"]}}),
        (mes_variables.set_bool_arr, [True], {"set": {"a.b.c": [True]}}),
        (mes_variables.delete_variable, None, {"delete": ["a.b.c"]}),
    ],
)
def test_typed_variable_setters_and_delete_success(setter, value, payload):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse(envelope(data={"a": {"b": {"c": value}}}))

    import unittest.mock

    with unittest.mock.patch(
        "modules.mes_contstant.requests.request", side_effect=fake_request
    ):
        message = Out()
        if setter is mes_variables.delete_variable:
            assert setter(message, "a.b.c") is True
        else:
            assert setter(message, value, "a.b.c") is True
        assert message.value == "成功"
    method, url, kwargs = calls[0]
    assert method == "PATCH"
    assert url == "http://127.0.0.1:8000/api/open-variables/update"
    assert kwargs["json"] == payload


def test_typed_variable_setter_business_failure_returns_false(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "参数错误", None)),
    )
    message = Out()
    assert mes_variables.set_int_value(message, 7, "a.b.c") is False
    assert message.value == "参数错误"