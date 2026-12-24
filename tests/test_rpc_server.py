import json
import struct
import subprocess
import sys
from pathlib import Path

from python_csharp_rpc_bridge.build.discovery import copy_project_modules, scan_project
from python_csharp_rpc_bridge.build.rpc_gen import gen_rpc_server


def _send(process, request):
    payload = json.dumps(request).encode("utf-8")
    process.stdin.write(struct.pack("<I", len(payload)) + payload)
    process.stdin.flush()
    header = process.stdout.read(4)
    assert len(header) == 4
    length = struct.unpack("<I", header)[0]
    response = process.stdout.read(length)
    assert len(response) == length
    return json.loads(response)


def _prepare_backend(tmp_path, module_name, source):
    generation_dir = tmp_path / "generation"
    package = generation_dir / "modules"
    package.mkdir(parents=True, exist_ok=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / f"{module_name}.py").write_text(source, encoding="utf-8")
    backend_dir = tmp_path / "backend"
    scanned, matched = scan_project(generation_dir, ["modules/*.py"])
    server = gen_rpc_server("sample", scanned, backend_dir)
    copy_project_modules(generation_dir, matched, backend_dir)
    return backend_dir, server


def _start(tmp_path, module_name, source):
    backend_dir, server = _prepare_backend(tmp_path, module_name, source)
    process = subprocess.Popen(
        [sys.executable, str(server)],
        cwd=backend_dir,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return process


def test_generated_rpc_server_dispatches_and_isolates_class_instances(tmp_path):
    source = Path("tests/fixtures/business.py").read_text(encoding="utf-8")
    process = _start(tmp_path, "business", source)
    try:
        assert _send(process, {"id": 1, "method": "__ping", "params": {}})["result"] == {"ok": True}
        assert _send(process, {"id": 2, "method": "modules.business.add", "params": {"a": 2, "b": 3}})["result"] == 5
        assert _send(process, {"id": 3, "method": "modules.business.summarize", "params": {"values": [1, 2, 3]}})["result"] == [1, 2, 3]
        for instance_id in ["first", "second"]:
            assert _send(process, {
                "id": 4,
                "method": "__instance",
                "params": {
                    "module_name": "modules.business",
                    "class_name": "TextProcessor",
                    "instance_id": instance_id,
                    "init_params": {"lang": instance_id, "verbose": instance_id == "first"},
                },
            })["result"] is None
        assert _send(process, {
            "id": 5,
            "method": "modules.business.TextProcessor.normalize",
            "instance_id": "first",
            "params": {"text": "  hi  there "},
        })["result"] == "[first] hi there"
        assert _send(process, {
            "id": 6,
            "method": "modules.business.TextProcessor.get_calls",
            "instance_id": "second",
            "params": {},
        })["result"] == 0
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_round_trips_arrays(tmp_path):
    process = _start(
        tmp_path,
        "arrays",
        "def echo_ints(values: list[int]) -> list[int]:\n    return values\n\n"
        "def echo_matrix(values: list[list[int]]) -> list[list[int]]:\n    return values\n",
    )
    try:
        assert _send(process, {"id": 1, "method": "modules.arrays.echo_ints", "params": {"values": [1, 2]}})["result"] == [1, 2]
        assert _send(process, {"id": 2, "method": "modules.arrays.echo_matrix", "params": {"values": [[1, 2], [3]]}})["result"] == [[1, 2], [3]]
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_round_trips_dto_and_datetime(tmp_path):
    process = _start(
        tmp_path,
        "dtos",
        "from datetime import datetime\n\n"
        "class Point:\n"
        "    def __init__(self, x: int, at: datetime) -> None:\n"
        "        self.x: int = x\n"
        "        self.at: datetime = at\n\n"
        "def make_point(x: int) -> Point:\n"
        "    return Point(x, datetime.fromisoformat('2026-01-02T03:04:05'))\n\n"
        "def read_point(value: Point) -> int:\n"
        "    return value.x\n",
    )
    try:
        point = _send(process, {"id": 1, "method": "modules.dtos.make_point", "params": {"x": 7}})["result"]
        assert point == {"x": 7, "at": "2026-01-02T03:04:05"}
        assert _send(process, {"id": 2, "method": "modules.dtos.read_point", "params": {"value": point}})["result"] == 7
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_round_trips_dto_arrays(tmp_path):
    process = _start(
        tmp_path,
        "dto_arrays",
        "from python_csharp_rpc_bridge import Ref\n\n"
        "class Item:\n"
        "    def __init__(self, name: str, qty: int) -> None:\n"
        "        self.name: str = name\n"
        "        self.qty: int = qty\n\n"
        "class Bag:\n"
        "    def __init__(self, items: list[Item]) -> None:\n"
        "        self.items: list[Item] = items\n\n"
        "def echo_items(items: list[Item]) -> list[Item]:\n"
        "    return items\n\n"
        "def make_bag(items: list[Item]) -> Bag:\n"
        "    return Bag(items)\n\n"
        "def read_bag(bag: Bag) -> list[Item]:\n"
        "    return bag.items\n\n"
        "def append_item(items: Ref[list[Item]]) -> None:\n"
        "    items.value.append(Item('new', 3))\n",
    )
    try:
        items = [{"name": "a", "qty": 1}, {"name": "b", "qty": 2}]
        assert _send(process, {"id": 1, "method": "modules.dto_arrays.echo_items", "params": {"items": items}})["result"] == items
        bag = _send(process, {"id": 2, "method": "modules.dto_arrays.make_bag", "params": {"items": items}})["result"]
        assert bag == {"items": items}
        assert _send(process, {"id": 3, "method": "modules.dto_arrays.read_bag", "params": {"bag": bag}})["result"] == items
        appended = _send(process, {"id": 4, "method": "modules.dto_arrays.append_item", "params": {"items": items}})
        assert appended["result"] is None
        assert appended["outputs"] == {"items": items + [{"name": "new", "qty": 3}]}
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_emits_business_log_with_request_context(tmp_path):
    backend_dir, server = _prepare_backend(
        tmp_path,
        "logged",
        "from python_csharp_rpc_bridge import log_info\n\n"
        "def run(value: int) -> int:\n"
        "    log_info('inside business', value=value)\n"
        "    return value + 1\n",
    )
    request = {"id": 17, "method": "modules.logged.run", "params": {"value": 5}}
    payload = json.dumps(request).encode("utf-8")
    frame = struct.pack("<I", len(payload)) + payload
    result = subprocess.run(
        [sys.executable, str(server)],
        cwd=backend_dir,
        input=frame,
        capture_output=True,
        timeout=10,
    )
    header = result.stdout[:4]
    length = struct.unpack("<I", header)[0]
    response = json.loads(result.stdout[4 : 4 + length])
    assert response["result"] == 6
    stderr_lines = [json.loads(line) for line in result.stderr.decode("utf-8").splitlines() if line.strip().startswith("{")]
    business_lines = [line for line in stderr_lines if line.get("event") == "business_log"]
    assert business_lines
    record = business_lines[0]
    assert record["source"] == "business"
    assert record["module"] == "sample"
    assert record["request_id"] == 17
    assert record["method"] == "modules.logged.run"
    assert record["message"] == "inside business"
    assert record["fields"] == {"value": 5}


def test_generated_rpc_server_round_trips_ref_and_out(tmp_path):
    process = _start(
        tmp_path,
        "refs",
        "from python_csharp_rpc_bridge import Ref, Out\n\n"
        "def swap(a: Ref[int], b: Ref[int]) -> None:\n"
        "    temp = a.value\n"
        "    a.value = b.value\n"
        "    b.value = temp\n\n"
        "def try_parse(text: str, result: Out[int]) -> bool:\n"
        "    try:\n"
        "        result.value = int(text)\n"
        "        return True\n"
        "    except ValueError:\n"
        "        result.value = 0\n"
        "        return False\n\n"
        "def missing_out(value: Out[int]) -> bool:\n"
        "    return True\n",
    )
    try:
        swapped = _send(process, {"id": 1, "method": "modules.refs.swap", "params": {"a": 1, "b": 2}})
        assert swapped["result"] is None
        assert swapped["outputs"] == {"a": 2, "b": 1}

        parsed = _send(process, {"id": 2, "method": "modules.refs.try_parse", "params": {"text": "42"}})
        assert parsed["result"] is True
        assert parsed["outputs"] == {"result": 42}

        failed = _send(process, {"id": 3, "method": "modules.refs.try_parse", "params": {"text": "bad"}})
        assert failed["result"] is False
        assert failed["outputs"] == {"result": 0}

        missing = _send(process, {"id": 4, "method": "modules.refs.missing_out", "params": {}})
        assert missing["error"]["type"] == "OutputNotAssigned"
    finally:
        process.terminate()
        process.wait(timeout=5)
