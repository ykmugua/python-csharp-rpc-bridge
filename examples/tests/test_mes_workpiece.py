import json

import pytest

from modules import mes_workpiece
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


def test_inbound_workpiece_returns_data_and_posts_full_body(monkeypatch):
    workpiece_data = {
        "traycode": "T02001",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
        "stepon": "1",
        "next_step": "2",
        "count": 2,
        "barcodes": ["123", "456"],
    }
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=workpiece_data)),
    )

    result = mes_workpiece.inbound_workpiece(
        ["123", "/", "456", "/"],
        "T02001",
        "39C0-L2-1F-DIP16-FCT01",
        "L120201091",
        "MAX-TEST",
        "1",
    )

    assert json.loads(result) == workpiece_data
    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:8000/api/workpiece/inbound"
    assert kwargs["params"] is None
    assert kwargs["json"] == {
        "barcodes": ["123", "/", "456", "/"],
        "traycode": "T02001",
        "devicecode": "39C0-L2-1F-DIP16-FCT01",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
        "stepon": "1",
    }
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_inbound_workpiece_sends_default_stepon_when_not_provided(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data={"traycode": "/", "barcodes": ["123"]})),
    )

    mes_workpiece.inbound_workpiece(
        ["123"],
        "/",
        "39C0-L2-1F-DIP16-FCT01",
        "L120201091",
        "MAX-TEST",
    )

    assert calls[0][2]["json"] == {
        "barcodes": ["123"],
        "traycode": "/",
        "devicecode": "39C0-L2-1F-DIP16-FCT01",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
        "processcode": "MAX-TEST",
        "stepon": "/",
    }
def test_inbound_workpiece_raises_runtime_error_for_business_failure(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(
                success=False,
                code="409",
                message="载具 T02001 当前已有在制，设备端不能重复入站",
                data=None,
            )
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="POST /api/workpiece/inbound failed: code=409, message=载具 T02001 当前已有在制，设备端不能重复入站",
    ):
        mes_workpiece.inbound_workpiece(
            ["123", "/", "456", "/"],
            "T02001",
            "39C0-L2-1F-DIP16-FCT01",
            "L120201091",
            "MAX-TEST",
        )


def test_inbound_workpiece_raises_runtime_error_for_http_failure(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse({"detail": [{"msg": "Field required"}]}, status_code=422),
    )

    with pytest.raises(
        RuntimeError,
        match="POST /api/workpiece/inbound failed: HTTP 422",
    ):
        mes_workpiece.inbound_workpiece(
            ["123"],
            "/",
            "39C0-L2-1F-DIP16-FCT01",
            "L120201091",
            "MAX-TEST",
        )


def test_get_workpiece_context_returns_data_and_sends_query_parameters(monkeypatch):
    context_data = {
        "traycode": "T02001",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
        "stepon": "1",
        "barcodes": ["123", "456"],
    }
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=context_data)),
    )

    result = mes_workpiece.get_workpiece_context(
        barcode="123",
        traycode="T02001",
    )

    assert json.loads(result) == context_data
    method, url, kwargs = calls[0]
    assert method == "GET"
    assert url == "http://127.0.0.1:8000/api/workpiece/context"
    assert kwargs["params"] == {"barcode": "123", "traycode": "T02001"}
    assert kwargs["json"] is None
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_get_workpiece_context_preserves_explicit_values_and_omits_missing_ones(
    monkeypatch,
):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data={"traycode": "T02001", "barcodes": ["123"]})),
        FakeResponse(envelope(data={"traycode": "/", "barcodes": ["123"]})),
        FakeResponse(envelope(data={"traycode": "/", "barcodes": ["123"]})),
    )

    mes_workpiece.get_workpiece_context(barcode="", traycode="T02001")
    mes_workpiece.get_workpiece_context(traycode="T02001")
    mes_workpiece.get_workpiece_context()

    assert calls[0][2]["params"] == {"barcode": "", "traycode": "T02001"}
    assert calls[1][2]["params"] == {"traycode": "T02001"}
    assert calls[2][2]["params"] is None


def test_get_workpiece_context_raises_runtime_error_for_business_failure(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(
                success=False,
                code="404",
                message="未找到在制工件，请先入站",
                data=None,
            )
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="GET /api/workpiece/context failed: code=404, message=未找到在制工件，请先入站",
    ):
        mes_workpiece.get_workpiece_context(barcode="123")


def test_get_workpiece_context_raises_runtime_error_for_http_failure(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(
            envelope(False, "500", "MES 内部错误", None),
            status_code=500,
        ),
    )

    with pytest.raises(RuntimeError, match="HTTP 500.*500.*MES 内部错误"):
        mes_workpiece.get_workpiece_context(barcode="123")


def test_workpiece_endpoints_require_object_data(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=["unexpected"])),
    )
    with pytest.raises(
        RuntimeError,
        match="POST /api/workpiece/inbound failed: response data is not an object",
    ):
        mes_workpiece.inbound_workpiece(
            ["123"],
            "/",
            "39C0-L2-1F-DIP16-FCT01",
            "L120201091",
            "MAX-TEST",
        )

    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=None)),
    )
    with pytest.raises(
        RuntimeError,
        match="GET /api/workpiece/context failed: response data is not an object",
    ):
        mes_workpiece.get_workpiece_context(barcode="123")


