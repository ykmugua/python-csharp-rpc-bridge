import json

import pytest
import requests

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
        response = pending.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr("modules.mes_contstant.requests.request", fake_request)
    return calls


def context_payload():
    return {
        "traycode": "T02001",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
        "stepon": "1",
        "barcodes": ["123", "456"],
    }


def assert_context(context):
    assert context.traycode == "T02001"
    assert context.componentcode == "L120201091"
    assert context.processcode == "MAX-TEST"
    assert context.stepon == "1"
    assert context.barcodes == ["123", "456"]


def test_inbound_workpiece_success_fills_out_dto_and_posts_body(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=context_payload())),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.inbound_workpiece(
        ["123", "/", "456", "/"],
        "T02001",
        "39C0-L2-1F-DIP16-FCT01",
        "L120201091",
        "MAX-TEST",
        data,
        message,
        "1",
    ) is True
    assert message.value == "成功"
    assert_context(data.value)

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


def test_inbound_workpiece_omits_empty_optional_stepon(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=context_payload())),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.inbound_workpiece(
        ["123"],
        "/",
        "39C0-L2-1F-DIP16-FCT01",
        "L120201091",
        "MAX-TEST",
        data,
        message,
    ) is True
    assert calls[0][2]["json"] == {
        "barcodes": ["123"],
        "traycode": "/",
        "devicecode": "39C0-L2-1F-DIP16-FCT01",
        "componentcode": "L120201091",
        "processcode": "MAX-TEST",
    }


def test_inbound_workpiece_business_failure_returns_false_and_fills_message(monkeypatch):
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
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.inbound_workpiece(
        ["123", "/", "456", "/"],
        "T02001",
        "39C0-L2-1F-DIP16-FCT01",
        "L120201091",
        "MAX-TEST",
        data,
        message,
    ) is False
    assert message.value == "载具 T02001 当前已有在制，设备端不能重复入站"
    empty = data.value
    assert empty.traycode == "/"
    assert empty.barcodes == []


def test_inbound_workpiece_http_failure_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse({"detail": [{"msg": "Field required"}]}, status_code=422),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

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
            data,
            message,
        )


def test_get_workpiece_context_success_fills_out_dto_and_sends_query(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=context_payload())),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.get_workpiece_context(
        data,
        message,
        barcode="123",
        traycode="T02001",
    ) is True
    assert message.value == "成功"
    assert_context(data.value)

    method, url, kwargs = calls[0]
    assert method == "GET"
    assert url == "http://127.0.0.1:8000/api/workpiece/context"
    assert kwargs["params"] == {"barcode": "123", "traycode": "T02001"}
    assert kwargs["json"] is None
    assert kwargs["headers"] == REQUESTS_HEADER
    assert kwargs["timeout"] == REQUESTS_TIMEROUT


def test_get_workpiece_context_placeholder_parameters_are_omitted(monkeypatch):
    calls = install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=context_payload())),
        FakeResponse(envelope(data=context_payload())),
        FakeResponse(envelope(data=context_payload())),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.get_workpiece_context(data, message) is True
    assert mes_workpiece.get_workpiece_context(data, message, barcode="123") is True
    assert mes_workpiece.get_workpiece_context(data, message, traycode="T02001") is True

    assert calls[0][2]["params"] is None
    assert calls[1][2]["params"] == {"barcode": "123"}
    assert calls[2][2]["params"] == {"traycode": "T02001"}


def test_get_workpiece_context_business_failure_returns_false_and_fills_message(
    monkeypatch,
):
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
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    assert mes_workpiece.get_workpiece_context(data, message, barcode="123") is False
    assert message.value == "未找到在制工件，请先入站"
    empty = data.value
    assert empty.traycode == "/"
    assert empty.barcodes == []


def test_get_workpiece_context_network_failure_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        requests.ConnectionError("connection refused"),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    with pytest.raises(RuntimeError, match="request failed: connection refused"):
        mes_workpiece.get_workpiece_context(data, message, barcode="123")


def test_get_workpiece_context_invalid_envelope_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse({"success": True, "code": "200"}),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

    with pytest.raises(RuntimeError, match="missing data, message"):
        mes_workpiece.get_workpiece_context(data, message, barcode="123")


def test_workpiece_invalid_success_data_raises_protocol_error(monkeypatch):
    install_fake_request(
        monkeypatch,
        FakeResponse(envelope(data=[])),
    )
    data = mes_workpiece.Out()
    message = mes_workpiece.Out()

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
            data,
            message,
        )