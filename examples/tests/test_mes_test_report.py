import csv
import inspect
import json
from pathlib import Path

import pytest

from python_csharp_rpc_bridge import Out
from modules import mes_contstant, mes_test_report
from modules.mes_test_report import (
    TestReportUploadRequest as UploadRequest,
    parse_test_report_details,
    set_test_report_info,
    set_test_report_result_info,
    upload_test_report,
)

EXAMPLES_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EXAMPLES_ROOT.parent
RAW_REPORT = EXAMPLES_ROOT / "doc" / "read-report" / "原始数据.csv"

MES_DETAIL_ORDER = [
    "TestItem",
    "TestStep",
    "StandardValue",
    "UpperValue",
    "LowerValue",
    "MeasureValue",
    "MeasureUnit",
    "TestResult",
    "TestBeginTime",
    "TestEndTime",
]


@pytest.fixture(autouse=True)
def rpc_project_root(monkeypatch):
    monkeypatch.setenv("RPC_PROJECT_ROOT", str(REPO_ROOT))


def write_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows(rows)


def test_parse_raw_report_uses_read_report_template():
    result = parse_test_report_details(str(RAW_REPORT))
    assert isinstance(result, str)

    details = json.loads(result)
    assert details == [
        {
            "TestItem": "步骤1",
            "TestStep": "限值1",
            "StandardValue": "/",
            "UpperValue": "2.5",
            "LowerValue": "-2.5",
            "MeasureValue": "-0.595046",
            "MeasureUnit": "/",
            "TestResult": 1,
            "TestBeginTime": "00:05:27.513",
            "TestEndTime": "/",
        },
        {
            "TestItem": "步骤1",
            "TestStep": "限值1",
            "StandardValue": "/",
            "UpperValue": "2.5",
            "LowerValue": "-2.5",
            "MeasureValue": "2.740973",
            "MeasureUnit": "/",
            "TestResult": 0,
            "TestBeginTime": "00:05:32.514",
            "TestEndTime": "/",
        },
    ]
    assert list(details[0]) == MES_DETAIL_ORDER


def test_template_controls_source_and_output_fields(tmp_path, monkeypatch):
    template = tmp_path / "custom-template.csv"
    write_csv(
        template,
        [
            ["检查项名称", "状态", "测试时间"],
            [
                "<TestItem>",
                "<TestResult|/|bool:通过/失败>",
                "<TestBeginTime|/|date:HH:mm:ss.SSS>",
            ],
        ],
    )
    monkeypatch.setattr(mes_contstant, "TEMPLATE_CSV_PATH", str(template))

    details = json.loads(parse_test_report_details(str(RAW_REPORT)))

    assert details == [
        {
            "TestItem": "限值1",
            "TestResult": 1,
            "TestBeginTime": "00:05:27.513",
            "TestEndTime": "/",
        },
        {
            "TestItem": "限值1",
            "TestResult": 0,
            "TestBeginTime": "00:05:32.514",
            "TestEndTime": "/",
        },
    ]
    assert list(details[0]) == ["TestItem", "TestResult", "TestBeginTime", "TestEndTime"]


def test_parser_strictly_falls_back_and_uses_read_bool_mapping(tmp_path):
    raw = tmp_path / "raw.csv"
    write_csv(
        raw,
        [
            ["测试时间", "子测试项", "检查项名称", "测试值", "状态"],
            ["not-a-time", "", "", "1.23", "PASS"],
        ],
    )

    details = json.loads(parse_test_report_details(str(raw)))

    assert details == [
        {
            "TestItem": "/",
            "TestStep": "/",
            "StandardValue": "/",
            "UpperValue": "/",
            "LowerValue": "/",
            "MeasureValue": "1.23",
            "MeasureUnit": "/",
            "TestResult": "/",
            "TestBeginTime": "/",
            "TestEndTime": "/",
        }
    ]


def test_date_and_bool_expressions(tmp_path, monkeypatch):
    template = tmp_path / "expressions.csv"
    write_csv(
        template,
        [
            ["测试时间", "状态"],
            [
                "<TestBeginTime|/|date:HH:mm:ss.SSS>",
                "<TestResult|/|bool:通过/失败>",
            ],
        ],
    )
    raw = tmp_path / "raw.csv"
    write_csv(
        raw,
        [
            ["测试时间", "状态"],
            ["2026/12/25 00:05:27", "通过"],
            ["00:05:28.123", "失败"],
        ],
    )
    monkeypatch.setattr(mes_contstant, "TEMPLATE_CSV_PATH", str(template))

    details = json.loads(parse_test_report_details(str(raw)))

    assert [detail["TestBeginTime"] for detail in details] == [
        "00:05:27.000",
        "00:05:28.123",
    ]
    assert [detail["TestResult"] for detail in details] == [1, 0]


def test_parser_rejects_template_without_mapping_row(tmp_path, monkeypatch):
    template = tmp_path / "no-mapping.csv"
    write_csv(template, [["测试时间"], ["子板1"]])
    monkeypatch.setattr(mes_contstant, "TEMPLATE_CSV_PATH", str(template))

    with pytest.raises(ValueError, match="mapping row"):
        parse_test_report_details(str(RAW_REPORT))


def test_parser_rejects_report_without_detail_rows(tmp_path):
    raw = tmp_path / "no-details.csv"
    write_csv(raw, [["测试时间", "子测试项", "检查项名称", "状态"]])

    with pytest.raises(ValueError, match="no detail rows"):
        parse_test_report_details(str(raw))


def test_parser_falls_back_to_repo_root_when_env_missing(monkeypatch):
    monkeypatch.delenv("RPC_PROJECT_ROOT", raising=False)

    details = json.loads(parse_test_report_details(str(RAW_REPORT)))
    assert len(details) == 2


def test_parser_reports_error_when_project_root_cannot_be_resolved(monkeypatch):
    monkeypatch.delenv("RPC_PROJECT_ROOT", raising=False)
    monkeypatch.setattr(mes_contstant, "_find_project_root", lambda: None)

    with pytest.raises(RuntimeError, match="RPC_PROJECT_ROOT"):
        parse_test_report_details(str(RAW_REPORT))


def test_parser_missing_template_file_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(
        mes_contstant,
        "TEMPLATE_CSV_PATH",
        str(tmp_path / "missing-template.csv"),
    )

    with pytest.raises(FileNotFoundError):
        parse_test_report_details(str(RAW_REPORT))

MES_UPLOAD_FIELD_ORDER = [
    "barcode",
    "componentcode",
    "devicecode",
    "stationunit",
    "fixturecode",
    "fixtureunit",
    "programcode",
    "programversion",
    "programplanname",
    "testexecutetime",
    "testlongtime",
    "result",
    "details",
    "isfinalreport",
]


def make_upload_request(details: str, **overrides):
    values = {
        "barcode": "SN001",
        "componentcode": "C100",
        "devicecode": "D100-1",
        "stationunit": "0",
        "fixturecode": "F100-1",
        "fixtureunit": "0",
        "programcode": "ICT_Program",
        "programversion": "V0.0.2",
        "programplanname": "ICT-PLAN",
        "testexecutetime": "2025/4/22 13:55:35.123",
        "testlongtime": "00:00:06.300",
        "result": 1,
        "details": details,
        "isfinalreport": 1,
    }
    values.update(overrides)
    return UploadRequest(**values)


def test_upload_dto_field_order_matches_mes_definition():
    params = list(inspect.signature(UploadRequest.__init__).parameters)[1:]

    assert params == MES_UPLOAD_FIELD_ORDER


def test_upload_test_report_posts_payload_in_mes_order(monkeypatch):
    details = parse_test_report_details(str(RAW_REPORT))
    request = make_upload_request(details)
    calls = []

    def fake_request_envelope(method, path, *, body=None, params=None):
        calls.append((method, path, body, params))
        return {"success": True, "code": "200", "message": "上传成功", "data": None}

    monkeypatch.setattr(mes_contstant, "request_envelope", fake_request_envelope)

    assert upload_test_report(Out(), request) is True
    method, path, body, params = calls[0]
    assert method == "POST"
    assert path == "/api/v1/test-results"
    assert params is None
    assert list(body) == MES_UPLOAD_FIELD_ORDER
    assert body["result"] == 1
    assert body["isfinalreport"] == 1
    assert body["details"][0]["TestResult"] == 1
    assert body["details"][1]["TestResult"] == 0


def test_upload_test_report_returns_false_for_business_failure(monkeypatch):
    request = make_upload_request(parse_test_report_details(str(RAW_REPORT)))
    monkeypatch.setattr(
        mes_contstant,
        "request_envelope",
        lambda *args, **kwargs: {
            "success": False,
            "code": "400",
            "message": "测试报告上传失败",
            "data": None,
        },
    )

    message = Out()
    assert upload_test_report(message, request) is False
    assert message.value == "测试报告上传失败"


def test_upload_test_report_normalizes_optional_fields(monkeypatch):
    request = make_upload_request(
        parse_test_report_details(str(RAW_REPORT)),
        fixturecode="",
        fixtureunit=" ",
        programcode="",
        programversion="",
        programplanname="",
        testlongtime="",
    )
    captured = {}

    def fake_request_envelope(method, path, *, body=None, params=None):
        captured.update(body)
        return {"success": True, "code": "200", "message": "上传成功", "data": None}

    monkeypatch.setattr(mes_contstant, "request_envelope", fake_request_envelope)

    assert upload_test_report(Out(), request) is True
    assert captured["fixturecode"] == "/"
    assert captured["fixtureunit"] == "/"
    assert captured["programcode"] == "/"
    assert captured["programversion"] == "/"
    assert captured["programplanname"] == "/"
    assert captured["testlongtime"] == "/"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("barcode", ""),
        ("componentcode", "/"),
        ("devicecode", " "),
        ("stationunit", " / "),
        ("testexecutetime", ""),
    ],
)
def test_upload_test_report_rejects_invalid_required_fields(field, value):
    request = make_upload_request(
        parse_test_report_details(str(RAW_REPORT)),
        **{field: value},
    )

    with pytest.raises(ValueError, match=field):
        upload_test_report(Out(), request)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("result", 2),
        ("result", True),
        ("isfinalreport", -1),
        ("isfinalreport", False),
    ],
)
def test_upload_test_report_rejects_invalid_enum_flags(field, value):
    request = make_upload_request(
        parse_test_report_details(str(RAW_REPORT)),
        **{field: value},
    )

    with pytest.raises(ValueError, match=field):
        upload_test_report(Out(), request)


@pytest.mark.parametrize(
    "details",
    [
        "",
        "{bad json",
        "[]",
        '[{"TestResult": "/"}]',
        '[{"TestResult": "true"}]',
        '[{"TestResult": true}]',
        "[1]",
    ],
)
def test_upload_test_report_rejects_invalid_details(details):
    request = make_upload_request(details)

    with pytest.raises(ValueError, match="details"):
        upload_test_report(Out(), request)

def test_set_test_report_info_updates_first_group_only():
    original = make_upload_request(parse_test_report_details(str(RAW_REPORT)))

    updated = set_test_report_info(
        original,
        "SN999",
        "C999",
        "D999",
        "2",
        "F999",
        "1",
        "NEW-PROGRAM-CODE",
        "V9.9.9",
        "NEW-PLAN",
    )

    assert updated is not original
    assert updated.barcode == "SN999"
    assert updated.componentcode == "C999"
    assert updated.devicecode == "D999"
    assert updated.stationunit == "2"
    assert updated.fixturecode == "F999"
    assert updated.fixtureunit == "1"
    assert updated.programcode == "NEW-PROGRAM-CODE"
    assert updated.programversion == "V9.9.9"
    assert updated.programplanname == "NEW-PLAN"
    assert updated.testexecutetime == original.testexecutetime
    assert updated.testlongtime == original.testlongtime
    assert updated.result == original.result
    assert updated.details == original.details
    assert updated.isfinalreport == original.isfinalreport
    assert original.barcode == "SN001"


def test_set_test_report_result_info_updates_second_group_only():
    original = make_upload_request(parse_test_report_details(str(RAW_REPORT)))
    new_details = '[{"TestResult": 0}]'

    updated = set_test_report_result_info(
        original,
        "2026/12/25 01:02:03.456",
        "00:00:02.500",
        0,
        new_details,
        0,
    )

    assert updated is not original
    assert updated.barcode == original.barcode
    assert updated.componentcode == original.componentcode
    assert updated.devicecode == original.devicecode
    assert updated.stationunit == original.stationunit
    assert updated.fixturecode == original.fixturecode
    assert updated.fixtureunit == original.fixtureunit
    assert updated.programcode == original.programcode
    assert updated.programversion == original.programversion
    assert updated.programplanname == original.programplanname
    assert updated.testexecutetime == "2026/12/25 01:02:03.456"
    assert updated.testlongtime == "00:00:02.500"
    assert updated.result == 0
    assert updated.details == new_details
    assert updated.isfinalreport == 0
    assert original.testexecutetime == "2025/4/22 13:55:35.123"


def test_setters_defer_validation_to_upload():
    original = make_upload_request(parse_test_report_details(str(RAW_REPORT)))

    invalid = set_test_report_info(
        original,
        "",
        "C100",
        "D100-1",
        "0",
        "/",
        "/",
        "/",
        "/",
        "/",
    )
    invalid = set_test_report_result_info(invalid, "", "/", 2, "[]", 2)

    with pytest.raises(ValueError, match="barcode"):
        upload_test_report(Out(), invalid)

def test_setters_accept_none_request_and_build_request_step_by_step():
    details = '[{"TestResult": 1}]'
    request = set_test_report_info(
        None,
        "SN001",
        "C100",
        "D100-1",
        "0",
        "F100-1",
        "0",
        "TEST-PROGRAM-CODE",
        "V1.0.0",
        "TEST-PLAN",
    )
    request = set_test_report_result_info(
        request,
        "2026/12/25 16:17:00.000",
        "00:00:01.000",
        1,
        details,
        1,
    )

    assert request.barcode == "SN001"
    assert request.programversion == "V1.0.0"
    assert request.programplanname == "TEST-PLAN"
    assert request.testexecutetime == "2026/12/25 16:17:00.000"
    assert request.result == 1
    assert request.details == details
    assert request.isfinalreport == 1

    result_only = set_test_report_result_info(
        None,
        "2026/12/25 16:17:00.000",
        "00:00:01.000",
        0,
        '[{"TestResult": 0}]',
        0,
    )
    assert result_only.barcode == ""
    assert result_only.fixturecode == "/"
    assert result_only.result == 0


@pytest.mark.parametrize(
    ("programcode", "programversion", "programplanname"),
    [
        ("/", "V1.0.0", "/"),
        ("/", "/", "PLAN"),
        ("ICT_Program", "/", "/"),
    ],
)
def test_upload_test_report_rejects_invalid_program_fields(
    programcode,
    programversion,
    programplanname,
):
    request = make_upload_request(
        parse_test_report_details(str(RAW_REPORT)),
        programcode=programcode,
        programversion=programversion,
        programplanname=programplanname,
    )

    with pytest.raises(ValueError):
        upload_test_report(Out(), request)


def test_upload_test_report_accepts_program_without_plan(monkeypatch):
    request = make_upload_request(
        parse_test_report_details(str(RAW_REPORT)),
        programcode="ICT_Program",
        programversion="V1.0.0",
        programplanname="/",
    )
    monkeypatch.setattr(
        mes_contstant,
        "request_envelope",
        lambda *args, **kwargs: {
            "success": True,
            "code": "200",
            "message": "上传成功",
            "data": None,
        },
    )

    assert upload_test_report(Out(), request) is True

def test_upload_test_report_logs_structured_request_and_rejects_null(monkeypatch):
    request = make_upload_request(parse_test_report_details(str(RAW_REPORT)))
    logged = {}

    def fake_log_info(message, **fields):
        logged["message"] = message
        logged.update(fields)

    monkeypatch.setattr(mes_test_report, "log_info", fake_log_info)
    monkeypatch.setattr(
        mes_contstant,
        "request_envelope",
        lambda *args, **kwargs: {
            "success": True,
            "code": "200",
            "message": "上传成功",
            "data": None,
        },
    )

    message = Out()
    assert upload_test_report(message, request) is True
    assert message.value == "上传成功"
    assert logged["success"] is True
    assert logged["code"] == "200"
    assert logged["response_message"] == "上传成功"
    assert "request" not in logged

    with pytest.raises(ValueError, match="request must not be null"):
        upload_test_report(Out(), None)
