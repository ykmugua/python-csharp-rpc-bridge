import json

import pytest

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
        return pending.pop(0)

    monkeypatch.setattr("modules.mes_contstant.requests.request", fake_request)
    return calls


def test_get_fixture_code_returns_data_and_sends_query_parameter(monkeypatch):
    fixture_data = {
        "fixture_code": "F-ICT-1",
        "fixture_name": "ICT治具",
        "fixture_number": "NB-NO-001",
        "fixture_model": "NB-ICT",
        "unit_count": 2,
        "enabled": True,
        "remark": "",
        "testunit_states": [
            {
                "fixture_unit_no": 0,
                "enabled": True,
                "usage_count": 12,
                "max_usage_count": 100,
                "usage_limit_reached": False,
            }
        ],
    }
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=fixture_data)),
    )

    result = mes_fixture.get_fixture_code("NB-NO-001")

    assert json.loads(result) == fixture_data
    method, url, kwargs = calls[0]
    assert method == "GET"
    assert url == "http://127.0.0.1:8000/api/fixture/code"
    assert kwargs["params"] == {"fixture_number": "NB-NO-001"}
    assert kwargs["json"] is None
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_get_fixture_code_raises_runtime_error_for_business_failure(monkeypatch):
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

    with pytest.raises(
        RuntimeError,
        match="GET /api/fixture/code failed: code=404, message=未找到识别编号对应的治具",
    ):
        mes_fixture.get_fixture_code("UNKNOWN")


def test_get_fixture_code_raises_runtime_error_for_http_failure(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(False, "500", "MES 内部错误", None),
            status_code=500,
        ),
    )

    with pytest.raises(RuntimeError, match="HTTP 500.*500.*MES 内部错误"):
        mes_fixture.get_fixture_code("NB-NO-001")


def test_get_fixture_code_requires_object_data(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=["unexpected"])),
    )

    with pytest.raises(
        RuntimeError,
        match="GET /api/fixture/code failed: response data is not an object",
    ):
        mes_fixture.get_fixture_code("NB-NO-001")
