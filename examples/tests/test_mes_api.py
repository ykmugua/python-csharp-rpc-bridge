import json

import pytest
import requests

from modules import mes_dashboard, mes_variables
from modules.mes_contstant import REQUESTS_HEADER, REQUESTS_TIMEROUT
from python_csharp_rpc_bridge.ref_out import Ref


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


def test_send_hearbeats_reads_enabled_from_data_and_uses_protocol(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data={"enabled": False, "online": True})),
    )
    is_enable = Ref(True)

    assert mes_dashboard.send_hearbeats("D100-1", 0, is_enable) is True
    assert is_enable.value is False

    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:8000/api/device/heartbeat"
    assert kwargs["json"] == {"device_id": "D100-1", "stationunit": 0}
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_send_hearbeats_business_failure_returns_false(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "设备未启用", None)),
    )
    is_enable = Ref(True)

    assert mes_dashboard.send_hearbeats("D100-1", 0, is_enable) is False
    assert is_enable.value is False


def test_send_test_start_returns_false_for_business_failure(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "工位不存在", None)),
    )

    assert mes_dashboard.send_test_start("D100-1", 0, 0, "SN001") is False

    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:8000/api/device/test-start"
    assert kwargs["json"] == {
        "device_id": "D100-1",
        "stationunit": 0,
        "fixtureunit": 0,
        "barcode": "SN001",
    }


def test_send_test_group_start_uses_zero_based_fixture_units(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(True)),
        FakeResponse(envelope(False, "400", "测试单元不存在", None)),
    )

    assert (
        mes_dashboard.send_test_group_start("D100-1", 0, ["SN001", "SN002"])
        is False
    )
    assert [call[2]["json"]["fixtureunit"] for call in calls] == [0, 1]


def test_dashboard_raises_for_http_error_and_invalid_envelope(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "500", "MES 内部错误", None), status_code=500),
    )
    with pytest.raises(RuntimeError, match="HTTP 500.*500.*MES 内部错误"):
        mes_dashboard.send_test_end("D100-1", 0, 0, "SN001", 1)

    install_fake_request(
        monkeypatch,
        FakeResponse({"success": True, "code": "200"}),
    )
    with pytest.raises(RuntimeError, match="missing data, message"):
        mes_dashboard.send_test_end("D100-1", 0, 0, "SN001", 1)


def test_request_network_failure_raises_runtime_error(monkeypatch):
    install_fake_request(monkeypatch, requests.ConnectionError("connection refused"))

    with pytest.raises(RuntimeError, match="request failed: connection refused"):
        mes_dashboard.send_test_start("D100-1", 0, 0, "SN001")


def test_get_variables_supports_optional_path_and_returns_full_envelope(monkeypatch):
    response_payload = envelope(
        success=False,
        code="404",
        message='path "a.b.c" not found',
        data=None,
    )
    calls = install_fake_request(monkeypatch, FakeResponse(response_payload))

    result = json.loads(mes_variables.get_variables())

    assert result == response_payload
    assert calls[0][2]["params"] is None


def test_get_variables_sends_requested_path(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data="hello")),
    )

    result = json.loads(mes_variables.get_variables("a.b.c"))

    assert result["data"] == "hello"
    assert calls[0][2]["params"] == {"path": "a.b.c"}


def test_update_variables_raises_with_business_error(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "400", "参数错误", None)),
    )

    with pytest.raises(RuntimeError, match="code=400, message=参数错误"):
        mes_variables.update_variables(
            json.dumps({"set": {"a.b.c": "world"}}, ensure_ascii=False)
        )

    method, url, kwargs = calls[0]
    assert method == "PATCH"
    assert url == "http://127.0.0.1:8000/api/open-variables/update"
    assert kwargs["json"] == {"set": {"a.b.c": "world"}}


def test_typed_variable_setter_returns_true_on_success(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data={"a": {"b": {"c": 7}}})),
    )

    assert mes_variables.set_int_value("a.b.c", 7) is True
    assert calls[0][2]["json"] == {"set": {"a.b.c": 7}}


def test_typed_variable_getter_uses_data_and_checks_success(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=42)),
    )
    assert mes_variables.get_int_value("a.b.c") == 42

    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(False, "404", "path not found", None)),
    )
    with pytest.raises(RuntimeError, match="code=404, message=path not found"):
        mes_variables.get_int_value("a.b.c")

def test_test_start_and_end_map_null_barcode_to_missing_value(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(True)),
        FakeResponse(envelope(True)),
    )

    assert mes_dashboard.send_test_start("D100-1", 0, 0, None) is True
    assert mes_dashboard.send_test_end("D100-1", 0, 0, "", 1) is True
    assert calls[0][2]["json"]["barcode"] == "/"
    assert calls[1][2]["json"]["barcode"] == "/"
