from pathlib import Path
import pytest

from python_csharp_rpc_bridge.build_tools.errors import ScanError
from python_csharp_rpc_bridge.build_tools.meta_gen import write_meta
from python_csharp_rpc_bridge.build_tools.scanner import scan_module


def test_scan_fixture_module_records_supported_api():
    business = Path("tests/fixtures/business.py")
    scanned = scan_module(business)
    assert [f["name"] for f in scanned["functions"]] == ["add", "summarize"]
    assert scanned["classes"][0]["name"] == "TextProcessor"


@pytest.mark.parametrize(
    "source, message",
    [
        ("value = []\n", "module-level"),
        ("def run(*args: int) -> int:\n    return 0\n", "not supported"),
        ("async def run() -> None:\n    pass\n", "async"),
        ("def run(value: tuple) -> int:\n    return 0\n", "unsupported annotation"),
        ("class Worker:\n    def close(self) -> None:\n        pass\n", "close"),
        ("def run() -> int:\n    global value\n    return 0\n", "global"),
    ],
)
def test_scan_rejects_unsupported_constructs(tmp_path, source, message):
    business = tmp_path / "business.py"
    business.write_text(source, encoding="utf-8")
    with pytest.raises(ScanError, match=message):
        scan_module(business)


@pytest.mark.parametrize(
    "annotation",
    [
        "int",
        "float",
        "str",
        "bool",
        "datetime",
        "list[int]",
        "list[float]",
        "list[str]",
        "list[bool]",
        "list[datetime]",
        "list[list[int]]",
        "list[list[float]]",
        "list[list[str]]",
        "list[list[bool]]",
        "list[list[datetime]]",
    ],
)
def test_scan_accepts_supported_annotations(tmp_path, annotation):
    business = tmp_path / "annotations.py"
    imports = "from datetime import datetime\n\n" if "datetime" in annotation else ""
    business.write_text(
        imports + f"def echo(value: {annotation}) -> {annotation}:\n    return value\n",
        encoding="utf-8",
    )
    scanned = scan_module(business)
    assert scanned["functions"][0]["params"][0]["annotation"] == annotation


@pytest.mark.parametrize(
    "annotation, code",
    [
        ("dict[str, int]", "RPC-SCAN-TYPE-DICT"),
        ("dict[str, list[float]]", "RPC-SCAN-TYPE-DICT"),
        ("list[dict[str, int]]", "RPC-SCAN-TYPE-DICT"),
        ("list[list[list[int]]]", "RPC-SCAN-ARRAY-RANK"),
        ("list[tuple]", "RPC-SCAN-TYPE"),
    ],
)
def test_scan_rejects_removed_and_unsupported_annotations(tmp_path, annotation, code):
    business = tmp_path / "annotations.py"
    business.write_text(
        f"def echo(value: {annotation}) -> int:\n    return 0\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match=code):
        scan_module(business)


def test_scan_collects_writable_instance_fields(tmp_path):
    business = tmp_path / "members.py"
    business.write_text(
        "class Counter:\n"
        "    def __init__(self, initial: int = 0) -> None:\n"
        "        self.value: int = initial\n"
        "        self.limit: int = 10\n",
        encoding="utf-8",
    )
    fields = scan_module(business)["classes"][0]["fields"]
    assert fields == [
        {"name": "value", "annotation": "int", "writable": True},
        {"name": "limit", "annotation": "int", "writable": True},
    ]


def test_meta_timestamp_is_reproducible_with_source_date_epoch(tmp_path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    scanned = scan_module(Path("tests/fixtures/business.py"))
    first = write_meta("sample", "sample_rpc.exe", scanned, tmp_path / "first")
    second = write_meta("sample", "sample_rpc.exe", scanned, tmp_path / "second")
    assert first["built_at"] == "1970-01-01T00:00:00+00:00"


def test_scan_records_ref_out_directions_and_supported_inner_types(tmp_path):
    business = tmp_path / "refs.py"
    business.write_text(
        "from datetime import datetime\n"
        "from python_csharp_rpc_bridge import Ref, Out\n\n"
        "class Point:\n"
        "    def __init__(self, x: int) -> None:\n"
        "        self.x: int = x\n\n"
        "def mutate(a: Ref[int], b: Out[datetime], c: Ref[list[int]], "
        "d: Out[list[list[float]]], e: Ref[Point]) -> bool:\n"
        "    return True\n",
        encoding="utf-8",
    )
    params = scan_module(business)["functions"][0]["params"]
    assert [(p["name"], p["annotation"], p["direction"]) for p in params] == [
        ("a", "int", "ref"),
        ("b", "datetime", "out"),
        ("c", "list[int]", "ref"),
        ("d", "list[list[float]]", "out"),
        ("e", "Point", "ref"),
    ]


@pytest.mark.parametrize(
    "source, code",
    [
        (
            "from python_csharp_rpc_bridge import Ref, Out\n"
            "def f(value: Ref[Out[int]]) -> int:\n    return 0\n",
            "RPC-SCAN-REF-NESTED",
        ),
        (
            "from python_csharp_rpc_bridge import Ref\n"
            "def f(value: Ref[None]) -> int:\n    return 0\n",
            "RPC-SCAN-REF-TYPE",
        ),
        (
            "from python_csharp_rpc_bridge import Ref\n"
            "def f(value: Ref[int] = 1) -> int:\n    return 0\n",
            "RPC-SCAN-REF-DEFAULT",
        ),
        (
            "from python_csharp_rpc_bridge import Ref\n"
            "def f(value: Ref[dict[str, int]]) -> int:\n    return 0\n",
            "RPC-SCAN-TYPE-DICT",
        ),
        (
            "from python_csharp_rpc_bridge import Ref\n"
            "def f() -> Ref[int]:\n    return None\n",
            "RPC-SCAN-REF-LOCATION",
        ),
        (
            "from python_csharp_rpc_bridge import Ref\n"
            "class Bad:\n"
            "    def __init__(self, value: Ref[int]) -> None:\n"
            "        self.value: int = 0\n",
            "RPC-SCAN-REF-LOCATION",
        ),
    ],
)
def test_scan_rejects_invalid_ref_out_forms(tmp_path, source, code):
    business = tmp_path / "bad_refs.py"
    business.write_text(source, encoding="utf-8")
    with pytest.raises(ScanError, match=code):
        scan_module(business)
