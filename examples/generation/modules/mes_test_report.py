"""MES 测试报告解析函数"""

import csv
import io
import json
import re
from datetime import datetime
from pathlib import Path

from matplotlib.font_manager import json_dump
from modules import mes_contstant
from python_csharp_rpc_bridge import Out
from python_csharp_rpc_bridge.runtime_log import log_info


class TestReportUploadRequest:
    """MES 测试报告上传请求 DTO。"""

    def __init__(
        self,
        barcode: str,
        componentcode: str,
        devicecode: str,
        stationunit: str,
        fixturecode: str,
        fixtureunit: str,
        programcode: str,
        programversion: str,
        programplanname: str,
        testexecutetime: str,
        testlongtime: str,
        result: int,
        details: str,
        isfinalreport: int,
    ) -> None:
        self.barcode: str = barcode
        self.componentcode: str = componentcode
        self.devicecode: str = devicecode
        self.stationunit: str = stationunit
        self.fixturecode: str = fixturecode
        self.fixtureunit: str = fixtureunit
        self.programcode: str = programcode
        self.programversion: str = programversion
        self.programplanname: str = programplanname
        self.testexecutetime: str = testexecutetime
        self.testlongtime: str = testlongtime
        self.result: int = result
        self.details: str = details
        self.isfinalreport: int = isfinalreport


def _empty_request() -> TestReportUploadRequest:
    return TestReportUploadRequest(
        barcode="",
        componentcode="",
        devicecode="",
        stationunit="",
        fixturecode="/",
        fixtureunit="/",
        programcode="/",
        programversion="/",
        programplanname="/",
        testexecutetime="",
        testlongtime="/",
        result=0,
        details="",
        isfinalreport=0,
    )


def set_test_report_info(
    request: TestReportUploadRequest,
    barcode: str,
    componentcode: str,
    devicecode: str,
    stationunit: str,
    fixturecode: str,
    fixtureunit: str,
    programcode: str,
    programversion: str,
    programplanname: str,
) -> TestReportUploadRequest:
    """设置测试报告的产品、设备、治具和程序信息。"""
    base = request if request is not None else _empty_request()
    return TestReportUploadRequest(
        barcode=barcode,
        componentcode=componentcode,
        devicecode=devicecode,
        stationunit=stationunit,
        fixturecode=fixturecode,
        fixtureunit=fixtureunit,
        programcode=programcode,
        programversion=programversion,
        programplanname=programplanname,
        testexecutetime=base.testexecutetime,
        testlongtime=base.testlongtime,
        result=base.result,
        details=base.details,
        isfinalreport=base.isfinalreport,
    )


def set_test_report_result_info(
    request: TestReportUploadRequest,
    testexecutetime: str,
    testlongtime: str,
    result: int,
    details: str,
    isfinalreport: int,
) -> TestReportUploadRequest:
    """设置测试报告的执行时间、结果和明细。"""
    base = request if request is not None else _empty_request()
    return TestReportUploadRequest(
        barcode=base.barcode,
        componentcode=base.componentcode,
        devicecode=base.devicecode,
        stationunit=base.stationunit,
        fixturecode=base.fixturecode,
        fixtureunit=base.fixtureunit,
        programcode=base.programcode,
        programversion=base.programversion,
        programplanname=base.programplanname,
        testexecutetime=testexecutetime,
        testlongtime=testlongtime,
        result=result,
        details=details,
        isfinalreport=isfinalreport,
    )


def _read_csv_rows(path: str) -> list[list[str]]:
    csv_path = Path(path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"test report CSV file not found: {path}")
    text = csv_path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError(f"CSV file is empty: {path}")
    lines = [line for line in text.splitlines() if line.strip()]
    sample = "\n".join(lines[:3])
    delimiter = "\t" if sample.count("\t") > sample.count(",") else ","
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))


def _find_header_index(rows: list[list[str]]) -> int:
    for index, row in enumerate(rows):
        if any(cell.strip() for cell in row):
            return index
    raise ValueError("CSV header row not found")


def _parse_placeholder(cell: str) -> tuple[str, str, str] | None:
    text = cell.strip()
    if not text.startswith("<") or not text.endswith(">"):
        return None
    match = re.fullmatch(r"<([^<>]+)>", text)
    if match is None:
        return None
    parts = match.group(1).split("|")
    output_field = parts[0].strip()
    if not output_field:
        return None
    default = parts[1].strip() if len(parts) > 1 else "/"
    transform = parts[2].strip() if len(parts) > 2 else ""
    return output_field, default, transform


def _load_mappings(template_path: str) -> list[tuple[str, str, str, str]]:
    rows = _read_csv_rows(template_path)
    header_index = _find_header_index(rows)
    header = [cell.strip() for cell in rows[header_index]]

    mapping_row = None
    for row in rows[header_index + 1 :]:
        if any(_parse_placeholder(cell) is not None for cell in row):
            mapping_row = row
            break
    if mapping_row is None:
        raise ValueError("CSV template mapping row with <...> placeholders not found")

    mappings = []
    for index, cell in enumerate(mapping_row):
        placeholder = _parse_placeholder(cell)
        if placeholder is None:
            continue
        output_field, default, transform = placeholder
        source_field = header[index].strip() if index < len(header) else ""
        mappings.append((output_field, source_field, default, transform))
    if not mappings:
        raise ValueError("CSV template mapping row has no valid placeholders")
    return mappings


def _parse_datetime(value: str) -> datetime | None:
    text = value.strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        pass
    formats = (
        "%Y/%m/%d %H:%M:%S.%f",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d",
        "%Y-%m-%d",
        "%H:%M:%S.%f",
        "%H:%M:%S",
        "%H:%M",
    )
    for date_format in formats:
        try:
            return datetime.strptime(text, date_format)
        except ValueError:
            continue
    return None


def _format_date(value: str, pattern: str) -> str | None:
    parsed = _parse_datetime(value)
    if parsed is None:
        return None
    tokens = {
        "YYYY": f"{parsed.year:04d}",
        "MM": f"{parsed.month:02d}",
        "DD": f"{parsed.day:02d}",
        "HH": f"{parsed.hour:02d}",
        "mm": f"{parsed.minute:02d}",
        "ss": f"{parsed.second:02d}",
        "SSS": f"{parsed.microsecond // 1000:03d}",
    }
    result = pattern
    for token, replacement in tokens.items():
        result = result.replace(token, replacement)
    return result


def _apply_transform(value: str, default: str, transform: str) -> str | int:
    text = value.strip()
    if not text or text == "/":
        return default
    if not transform:
        return text
    if transform.startswith("bool:"):
        mapping = transform[5:]
        true_text, separator, false_text = mapping.partition("/")
        if not separator:
            return default
        normalized = text.casefold()
        if normalized == true_text.strip().casefold():
            return 1
        if normalized == false_text.strip().casefold():
            return 0
        return default
    if transform.startswith("date:"):
        formatted = _format_date(text, transform[5:])
        return formatted if formatted is not None else default
    return default


def _row_context(headers: list[str], row: list[str]) -> dict[str, str]:
    context = {}
    for index, header in enumerate(headers):
        if not header:
            continue
        context[header] = row[index].strip() if index < len(row) else ""
    return context


def _order_detail(detail: dict[str, str | int]) -> dict[str, str | int]:
    field_order = (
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
    )
    ordered: dict[str, str | int] = {}
    for field in field_order:
        if field in detail:
            ordered[field] = detail[field]
    for field, value in detail.items():
        if field not in ordered:
            ordered[field] = value
    return ordered


def _parse_details(
    raw_path: str,
    mappings: list[tuple[str, str, str, str]],
) -> list[dict[str, str | int]]:
    rows = _read_csv_rows(raw_path)
    header_index = _find_header_index(rows)
    headers = [cell.strip() for cell in rows[header_index]]
    source_fields = [source for _, source, _, _ in mappings if source]
    details = []

    for row in rows[header_index + 1 :]:
        context = _row_context(headers, row)
        if not any(context.get(field, "") for field in source_fields):
            continue

        detail: dict[str, str | int] = {}
        for output_field, source_field, default, transform in mappings:
            value = context.get(source_field, "") if source_field else ""
            detail[output_field] = _apply_transform(value, default, transform)
        detail["TestEndTime"] = "/"
        details.append(_order_detail(detail))

    return details


def _resolve_template_path() -> str:
    return mes_contstant.resolve_project_path(mes_contstant.TEMPLATE_CSV_PATH)


def parse_test_report_details(csv_path: str) -> str:
    """按 read-report 模板解析原始 CSV，返回 MES details JSON 数组字符串。"""
    template_path = _resolve_template_path()
    mappings = _load_mappings(template_path)
    details = _parse_details(csv_path, mappings)
    if not details:
        raise ValueError("test report CSV contains no detail rows")
    return json.dumps(details, ensure_ascii=False)


def _required_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    text = value.strip()
    if not text or text == "/":
        raise ValueError(f"{field_name} cannot be empty or '/'")
    return text


def _optional_text(value: object, field_name: str) -> str:
    if value is None:
        return "/"
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    text = value.strip()
    return text if text and text != "/" else "/"


def _enum_flag(value: object, field_name: str) -> int:
    if type(value) is not int or value not in (0, 1):
        raise ValueError(f"{field_name} must be integer 0 or 1")
    return value


def _details_from_json(value: object) -> list[dict[str, object]]:
    if not isinstance(value, str):
        raise ValueError("details must be a JSON string")
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"details must be valid JSON: {exc}") from exc
    if not isinstance(parsed, list) or not parsed:
        raise ValueError("details must be a non-empty JSON array")
    for index, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise ValueError(f"details[{index}] must be a JSON object")
        test_result = item.get("TestResult")
        if type(test_result) is not int or test_result not in (0, 1):
            raise ValueError(f"details[{index}].TestResult must be integer 0 or 1")
    return parsed


def _build_upload_payload(request: TestReportUploadRequest) -> dict:
    programcode = _optional_text(request.programcode, "programcode")
    programversion = _optional_text(request.programversion, "programversion")
    programplanname = _optional_text(request.programplanname, "programplanname")
    if programcode == "/":
        if programversion != "/":
            raise ValueError("programversion must be '/' when programcode is '/'")
        if programplanname != "/":
            raise ValueError("programplanname must be '/' when programcode is '/'")
    elif programversion == "/":
        raise ValueError("programversion cannot be '/' when programcode is not '/'")
    return {
        "barcode": _required_text(request.barcode, "barcode"),
        "componentcode": _required_text(request.componentcode, "componentcode"),
        "devicecode": _required_text(request.devicecode, "devicecode"),
        "stationunit": _required_text(request.stationunit, "stationunit"),
        "fixturecode": _optional_text(request.fixturecode, "fixturecode"),
        "fixtureunit": _optional_text(request.fixtureunit, "fixtureunit"),
        "programcode": programcode,
        "programversion": programversion,
        "programplanname": programplanname,
        "testexecutetime": _required_text(request.testexecutetime, "testexecutetime"),
        "testlongtime": _optional_text(request.testlongtime, "testlongtime"),
        "result": _enum_flag(request.result, "result"),
        "details": _details_from_json(request.details),
        "isfinalreport": _enum_flag(request.isfinalreport, "isfinalreport"),
    }


def upload_test_report(
    message: Out[str],
    request: TestReportUploadRequest,
) -> bool:
    """上传 MES 测试报告；业务失败返回 False，协议异常抛出异常。"""
    if request is None:
        raise ValueError("request must not be null")
    log_info(request.__dict__)
    payload = _build_upload_payload(request)
    response = mes_contstant.request_envelope(
        "POST",
        "/api/v1/test-results",
        body=payload,
    )
    message.value = response["message"]
    log_info(
        "MES 测试报告上传结果",
        success=response["success"],
        code=response["code"],
        response_message=response["message"],
    )
    return response["success"]


def calculate_datetime_diff(start: datetime, end: datetime) -> str:
    """计算时间差值，返回毫秒级时间文本"""
    diff = end - start
    return f"{diff.total_seconds():.3f}"


