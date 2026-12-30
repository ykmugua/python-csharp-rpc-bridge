import json

import pytest
import requests

from modules import mes_fixture
from modules.mes_contstant import REQUESTS_HEADER, REQUESTS_TIMEROUT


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


def fixture_payload():
    return {
        "fixture_code": "F-ICT-1",
        "fixture_name": "ICT治具",
        "fixture_number": "NB-NO-001",
        "fixture_model": None,
        "unit_count": 2,
        "enabled": True,
        "remark": "",
        "testunit_states": [
            {
                "fixture_unit_no": 0,
                "enabled": True,
                "usage_count": 12,
                "usage_limit_reached": False,
            },
            {
                "fixture_unit_no": 1,
                "enabled": False,
                "usage_count": 100,
                "usage_limit_reached": True,
            },
        ],
    }


def test_get_fixture_code_success_fills_out_dto_and_message(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=fixture_payload())),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    assert mes_fixture.get_fixture_code("NB-NO-001", data, message) is True
    assert message.value == "成功"

    info = data.value
    assert info.fixture_code == "F-ICT-1"
    assert info.fixture_name == "ICT治具"
    assert info.fixture_number == "NB-NO-001"
    assert info.fixture_model == "/"
    assert info.unit_count == 2
    assert info.enabled is True
    assert info.remark == ""
    assert [(item.fixture_unit_no, item.enabled, item.usage_count, item.usage_limit_reached) for item in info.testunit_states] == [
        (0, True, 12, False),
        (1, False, 100, True),
    ]

    method, url, kwargs = calls[0]
    assert method == "GET"
    assert url == "http://127.0.0.1:8000/api/fixture/code"
    assert kwargs["params"] == {"fixture_number": "NB-NO-001"}
    assert kwargs["json"] is None
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_get_fixture_code_business_failure_returns_false_and_fills_message(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(
                success=False,
                code="404",
                message="未找到识别编号对应的治具",
                data=None,
            )
        ),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    assert mes_fixture.get_fixture_code("UNKNOWN", data, message) is False
    assert message.value == "未找到识别编号对应的治具"
    empty = data.value
    assert empty.fixture_code == ""
    assert empty.fixture_model == "/"
    assert empty.unit_count == 0
    assert empty.testunit_states == []


def test_get_fixture_code_http_failure_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(False, "500", "MES 内部错误", None),
            status_code=500,
        ),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    with pytest.raises(RuntimeError, match="HTTP 500.*500.*MES 内部错误"):
        mes_fixture.get_fixture_code("NB-NO-001", data, message)


def test_get_fixture_code_invalid_envelope_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse({"success": True, "code": "200"}),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    with pytest.raises(RuntimeError, match="missing data, message"):
        mes_fixture.get_fixture_code("NB-NO-001", data, message)


def test_get_fixture_code_network_failure_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        requests.ConnectionError("connection refused"),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    with pytest.raises(RuntimeError, match="request failed: connection refused"):
        mes_fixture.get_fixture_code("NB-NO-001", data, message)


def test_get_fixture_code_invalid_success_data_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=[])),
    )
    data = mes_fixture.Out()
    message = mes_fixture.Out()

    with pytest.raises(
        RuntimeError,
        match="response data is not an object",
    ):
        mes_fixture.get_fixture_code("NB-NO-001", data, message)