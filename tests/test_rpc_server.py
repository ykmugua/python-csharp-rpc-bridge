import json
import struct
import subprocess
import sys
from pathlib import Path

from python_csharp_rpc_bridge.build_tools.rpc_gen import gen_rpc_server
from python_csharp_rpc_bridge.build_tools.scanner import scan_module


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


def _start(business):
    server = gen_rpc_server(scan_module(business), business, business.parent / "backend")
    return subprocess.Popen(
        [sys.executable, str(server)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def test_generated_rpc_server_dispatches_and_isolates_class_instances(tmp_path):
    source = Path("tests/fixtures/business.py").read_text(encoding="utf-8")
    business = tmp_path / "business.py"
    business.write_text(source, encoding="utf-8")
    process = _start(business)
    try:
        assert _send(process, {"id": 1, "method": "__ping", "params": {}})["result"] == {"ok": True}
        assert _send(process, {"id": 2, "method": "add", "params": {"a": 2, "b": 3}})["result"] == 5
        assert _send(process, {"id": 3, "method": "summarize", "params": {"values": [1, 2, 3]}})["result"] == [1, 2, 3]
        for instance_id in ["first", "second"]:
            assert _send(process, {
                "id": 4,
                "method": "__instance",
                "params": {"class_name": "TextProcessor", "instance_id": instance_id, "init_params": {"lang": instance_id, "verbose": instance_id == "first"}},
            })["result"] is None
        assert _send(process, {
            "id": 5,
            "method": "TextProcessor.normalize",
            "instance_id": "first",
            "params": {"text": "  hi  there "},
        })["result"] == "[first] hi there"
        assert _send(process, {
            "id": 6,
            "method": "TextProcessor.get_calls",
            "instance_id": "second",
            "params": {},
        })["result"] == 0
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_round_trips_arrays(tmp_path):
    business = tmp_path / "arrays.py"
    business.write_text(
        "def echo_ints(values: list[int]) -> list[int]:\n    return values\n\n"
        "def echo_matrix(values: list[list[int]]) -> list[list[int]]:\n    return values\n",
        encoding="utf-8",
    )
    process = _start(business)
    try:
        assert _send(process, {"id": 1, "method": "echo_ints", "params": {"values": [1, 2]}})["result"] == [1, 2]
        assert _send(process, {"id": 2, "method": "echo_matrix", "params": {"values": [[1, 2], [3]]}})["result"] == [[1, 2], [3]]
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_generated_rpc_server_round_trips_dto_and_datetime(tmp_path):
    business = tmp_path / "dtos.py"
    business.write_text(
        "from datetime import datetime\n\n"
        "class Point:\n"
        "    def __init__(self, x: int, at: datetime) -> None:\n"
        "        self.x: int = x\n"
        "        self.at: datetime = at\n\n"
        "def make_point(x: int) -> Point:\n"
        "    return Point(x, datetime.fromisoformat('2026-01-02T03:04:05'))\n\n"
        "def read_point(value: Point) -> int:\n"
        "    return value.x\n",
        encoding="utf-8",
    )
    process = _start(business)
    try:
        point = _send(process, {"id": 1, "method": "make_point", "params": {"x": 7}})["result"]
        assert point == {"x": 7, "at": "2026-01-02T03:04:05"}
        assert _send(process, {"id": 2, "method": "read_point", "params": {"value": point}})["result"] == 7
    finally:
        process.terminate()
        process.wait(timeout=5)


