from pathlib import Path
import pytest

from python_csharp_rpc_bridge.build.errors import ScanError
from python_csharp_rpc_bridge.build.meta_gen import write_meta
from python_csharp_rpc_bridge.build.scanner import scan_module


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
    module = {
        "name": "business",
        "python_module": "modules.business",
        "namespace": "Py.Business",
        **scanned,
    }
    first = write_meta("sample", "sample_rpc.exe", [module], tmp_path / "first")
    second = write_meta("sample", "sample_rpc.exe", [module], tmp_path / "second")
    assert first["project"] == "sample"
    assert first["modules"][0]["namespace"] == "Py.Business"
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


def test_scan_accepts_rank_one_dto_arrays_in_functions_fields_and_ref_out(tmp_path):
    business = tmp_path / "dto_arrays.py"
    business.write_text(
        "from python_csharp_rpc_bridge import Ref, Out\n\n"
        "class Item:\n"
        "    def __init__(self, value: int) -> None:\n"
        "        self.value: int = value\n\n"
        "class Bag:\n"
        "    def __init__(self, items: list[Item]) -> None:\n"
        "        self.items: list[Item] = items\n\n"
        "class Store:\n"
        "    def __init__(self) -> None:\n"
        "        self.items: list[Item] = []\n\n"
        "    def echo(self, items: list[Item]) -> list[Item]:\n"
        "        \"\"\"Read items.\"\"\"\n"
        "        return items\n\n"
        "def echo_items(items: list[Item]) -> list[Item]:\n"
        "    return items\n\n"
        "def update_items(items: Ref[list[Item]], extra: Out[list[Item]]) -> Bag:\n"
        "    extra.value = items.value\n"
        "    return Bag(items.value)\n",
        encoding="utf-8",
    )
    scanned = scan_module(business)
    functions = {fn["name"]: fn for fn in scanned["functions"]}
    assert functions["echo_items"]["params"][0]["annotation"] == "list[Item]"
    assert functions["echo_items"]["return_annotation"] == "list[Item]"
    assert functions["update_items"]["params"][0]["direction"] == "ref"
    assert functions["update_items"]["params"][0]["annotation"] == "list[Item]"
    assert functions["update_items"]["params"][1]["direction"] == "out"
    assert functions["update_items"]["params"][1]["annotation"] == "list[Item]"
    assert functions["update_items"]["return_annotation"] == "Bag"
    assert {dto["name"] for dto in scanned["dtos"]} == {"Item", "Bag"}
    bag = next(dto for dto in scanned["dtos"] if dto["name"] == "Bag")
    assert bag["fields"][0]["annotation"] == "list[Item]"
    store = next(cls for cls in scanned["classes"] if cls["name"] == "Store")
    assert store["methods"][0]["params"][0]["annotation"] == "list[Item]"
    assert store["methods"][0]["return_annotation"] == "list[Item]"


def test_scan_rejects_rank_two_dto_arrays(tmp_path):
    business = tmp_path / "nested_dto_arrays.py"
    business.write_text(
        "class Item:\n"
        "    def __init__(self, value: int) -> None:\n"
        "        self.value: int = value\n\n"
        "def echo_items(items: list[list[Item]]) -> int:\n"
        "    return 0\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match="RPC-SCAN-DTO-ARRAY"):
        scan_module(business)


def test_scan_rejects_recursive_dto_through_list(tmp_path):
    business = tmp_path / "recursive_node.py"
    business.write_text(
        "class Node:\n"
        "    def __init__(self, children: list[Node]) -> None:\n"
        "        self.children: list[Node] = children\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match="RPC-SCAN-DTO-CYCLE"):
        scan_module(business)


def test_scan_dto_array_fields_keep_three_layer_depth_and_reject_fourth(tmp_path):
    allowed = tmp_path / "allowed_depth.py"
    allowed.write_text(
        "class Leaf:\n"
        "    def __init__(self, value: int) -> None:\n"
        "        self.value: int = value\n\n"
        "class Mid:\n"
        "    def __init__(self, leaves: list[Leaf]) -> None:\n"
        "        self.leaves: list[Leaf] = leaves\n\n"
        "class Root:\n"
        "    def __init__(self, mid: Mid) -> None:\n"
        "        self.mid: Mid = mid\n\n"
        "def make(root: Root) -> Root:\n"
        "    return root\n",
        encoding="utf-8",
    )
    scan_module(allowed)

    too_deep = tmp_path / "too_deep.py"
    too_deep.write_text(
        "class Extra:\n"
        "    def __init__(self, value: int) -> None:\n"
        "        self.value: int = value\n\n"
        "class Leaf:\n"
        "    def __init__(self, extra: Extra) -> None:\n"
        "        self.extra: Extra = extra\n\n"
        "class Mid:\n"
        "    def __init__(self, leaf: Leaf) -> None:\n"
        "        self.leaf: Leaf = leaf\n\n"
        "class Root:\n"
        "    def __init__(self, mid: Mid) -> None:\n"
        "        self.mid: Mid = mid\n\n"
        "def make(root: Root) -> Root:\n"
        "    return root\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match="RPC-SCAN-DTO-DEPTH"):
        scan_module(too_deep)


def test_scan_still_rejects_dto_array_in_stateful_proxy_constructor(tmp_path):
    business = tmp_path / "proxy_constructor.py"
    business.write_text(
        "class Item:\n"
        "    def __init__(self, value: int) -> None:\n"
        "        self.value: int = value\n\n"
        "class Store:\n"
        "    def __init__(self, items: list[Item]) -> None:\n"
        "        self.items: list[Item] = items\n\n"
        "    def count(self) -> int:\n"
        "        \"\"\"Read the count.\"\"\"\n"
        "        return len(self.items)\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match="RPC-SCAN-PROXY-INIT"):
        scan_module(business)


def test_scan_all_controls_exported_functions_and_classes(tmp_path):
    business = tmp_path / "orders.py"
    business.write_text(
        "class Point:\n"
        "    def __init__(self, x: int) -> None:\n"
        "        self.x: int = x\n\n"
        "def exported(value: int) -> int:\n"
        "    return value\n\n"
        "def hidden(value: int) -> int:\n"
        "    return value\n\n"
        "def _private(value: int) -> int:\n"
        "    return value\n\n"
        "__all__ = ['exported', 'Point']\n",
        encoding="utf-8",
    )
    scanned = scan_module(business)
    assert [fn["name"] for fn in scanned["functions"]] == ["exported"]
    assert [cls["name"] for cls in scanned["classes"]] == ["Point"]
    assert [dto["name"] for dto in scanned["dtos"]] == ["Point"]


def test_scan_without_all_skips_private_definitions(tmp_path):
    business = tmp_path / "helpers.py"
    business.write_text(
        "def public(value: int) -> int:\n"
        "    return value\n\n"
        "def _private(value: int) -> int:\n"
        "    return value\n\n"
        "class _Hidden:\n"
        "    pass\n",
        encoding="utf-8",
    )
    scanned = scan_module(business)
    assert [fn["name"] for fn in scanned["functions"]] == ["public"]
    assert scanned["classes"] == []


def test_scan_rejects_unknown_all_entry(tmp_path):
    business = tmp_path / "orders.py"
    business.write_text(
        "def exported(value: int) -> int:\n"
        "    return value\n\n"
        "__all__ = ['missing']\n",
        encoding="utf-8",
    )
    with pytest.raises(ScanError, match="RPC-SCAN-ALL"):
        scan_module(business)
