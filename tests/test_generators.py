import json
from pathlib import Path

from python_csharp_rpc_bridge.build.generator import build_module, main
from python_csharp_rpc_bridge.build.cs_gen import gen_csharp
from python_csharp_rpc_bridge.build.rpc_gen import gen_rpc_server
from python_csharp_rpc_bridge.build.scanner import scan_module


def test_generated_rpc_and_facade_cover_the_sample(tmp_path):
    business = tmp_path / "sample.py"
    business.write_text("def echo(value: int) -> int:\n    return value\n", encoding="utf-8")
    scanned = scan_module(business)
    rpc_path = gen_rpc_server(scanned, business, tmp_path / "out")
    meta = {
        "module": "sample",
        "exe_name": "sample_rpc.exe",
        "source_hash": scanned["source_hash"],
        "functions": scanned["functions"],
        "classes": scanned["classes"],
        "dtos": scanned["dtos"],
    }
    generated_dir = tmp_path / "generated"
    gen_csharp(meta, generated_dir)
    assert rpc_path.is_file()
    functions = (generated_dir / "SampleFunctions.cs").read_text(encoding="utf-8")
    assert "public static class SampleFunctions" in functions
    assert "jsonArgs" not in functions
    runtime = (generated_dir / "SampleRuntime.cs").read_text(encoding="utf-8")
    assert "public static void Configure(" in runtime
    assert "int timeoutMs = RpcDefaults.TimeoutMs" in runtime
    assert "bool restartOnTimeout = RpcDefaults.RestartOnTimeout" in runtime
    assert "int breakerThreshold = RpcDefaults.BreakerThreshold" in runtime
    assert "int breakerWindowMs = RpcDefaults.BreakerWindowMs" in runtime
    assert "private static int _timeoutMs = RpcDefaults.TimeoutMs;" in runtime
    assert "restartOnTimeout: _restartOnTimeout" in runtime


def test_generated_facade_covers_dto_and_local_dependency(tmp_path):
    package = tmp_path / "modules"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "_helper.py").write_text(
        '"""Helper module."""\n\n\n'
        "def add(a: int, b: int) -> int:\n"
        '    """Return the sum of two integers."""\n'
        "    return a + b\n",
        encoding="utf-8",
    )
    source = tmp_path / "order_service.py"
    source.write_text(
        "from modules import _helper\n\n"
        "class Class_a:\n"
        "    def __init__(self, data_1: str, data_2: int) -> None:\n"
        "        self.data_1: str = data_1\n"
        "        self.data_2: int = data_2\n\n"
        "def make_a(value: str) -> Class_a:\n"
        "    return Class_a(value, 1)\n\n"
        "def read_a(value: Class_a) -> int:\n"
        "    return value.data_2\n\n"
        "def add(a: int, b: int) -> int:\n"
        "    return _helper.add(a, b)\n",
        encoding="utf-8",
    )
    generated_dir = tmp_path / "csharp"
    build_module("order_service", source, tmp_path / "python", generated_dir)
    assert (tmp_path / "python" / "modules" / "_helper.py").is_file()
    functions = (generated_dir / "OrderServiceFunctions.cs").read_text(encoding="utf-8")
    assert "public static Class_a Make_a_pyf(string value)" in functions
    assert "public static int Read_a_pyf(Class_a value)" in functions
    assert "public static int Add_pyf(int a, int b)" in functions
    assert "jsonArgs" not in functions
    dto = (generated_dir / "Class_a.cs").read_text(encoding="utf-8")
    assert "using System.Text.Json.Serialization;" in dto
    assert "public sealed class Class_a" in dto
    assert '[JsonPropertyName("data_1")]' in dto
    assert '[JsonPropertyName("data_2")]' in dto


def test_build_module_writes_python_and_csharp_outputs(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("def echo(value: int) -> int:\n    return value\n", encoding="utf-8")
    build_module("sample", source, tmp_path / "py", tmp_path / "cs")
    assert (tmp_path / "py" / "sample_rpc_server.py").is_file()
    assert (tmp_path / "cs" / "SampleFunctions.cs").is_file()


def test_standalone_build_generates_python_and_csharp_under_output_root(tmp_path):
    source = tmp_path / "order_service.py"
    source.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    output_root = tmp_path / "sample"
    assert main(["--source-file", str(source), "--output-root", str(output_root)]) == 0
    functions = (output_root / "generated" / "csharp" / "OrderServiceFunctions.cs").read_text(encoding="utf-8")
    assert "Add_pyf(int a, int b)" in functions


def test_generated_facades_map_supported_arrays_and_reject_dict_via_scanner(tmp_path):
    source = tmp_path / "collections.py"
    source.write_text(
        "def echo_numbers(values: list[float]) -> list[float]:\n    return values\n\n"
        "def echo_matrix(values: list[list[int]]) -> list[list[int]]:\n    return values\n\n"
        "class CollectionStore:\n"
        "    def replace(self, values: list[str]) -> list[str]:\n"
        "        \"\"\"Write the stored string values.\"\"\"\n"
        "        return values\n",
        encoding="utf-8",
    )
    generated_dir = tmp_path / "csharp"
    build_module("collections", source, tmp_path / "python", generated_dir)
    functions = (generated_dir / "CollectionsFunctions.cs").read_text(encoding="utf-8")
    assert "Echo_numbers_pyf(double[] values)" in functions
    assert "Echo_matrix_pyf(int[][] values)" in functions
    store = (generated_dir / "CollectionStore.cs").read_text(encoding="utf-8")
    assert "public string[] Replace_pyf(string[] values)" in store


def test_generated_facade_supports_ref_and_out(tmp_path):
    source = tmp_path / "refs.py"
    source.write_text(
        "from datetime import datetime\n"
        "from python_csharp_rpc_bridge import Ref, Out\n\n"
        "class Point:\n"
        "    def __init__(self, x: int) -> None:\n"
        "        self.x: int = x\n\n"
        "def mutate(point: Ref[Point], values: Out[list[int]]) -> datetime:\n"
        "    values.value = [point.value.x]\n"
        "    return datetime.fromisoformat('2026-01-02T03:04:05')\n\n"
        "class State:\n"
        "    \"\"\"Keeps state.\"\"\"\n"
        "    def __init__(self) -> None:\n"
        "        self.value: int = 0\n\n"
        "    def update(self, value: Ref[int], label: Out[str]) -> bool:\n"
        "        \"\"\"Write state by updating the value.\"\"\"\n"
        "        self.value = value.value\n"
        "        label.value = 'updated'\n"
        "        return True\n",
        encoding="utf-8",
    )
    generated_dir = tmp_path / "csharp"
    build_module("refs", source, tmp_path / "python", generated_dir)
    functions = (generated_dir / "RefsFunctions.cs").read_text(encoding="utf-8")
    assert "public static DateTime Mutate_pyf(ref Point point, out int[] values)" in functions
    assert "InvokeWithOutputs(\"mutate\"" in functions
    assert 'GetOutput<Point>("point")' in functions
    assert 'GetOutput<int[]>("values")' in functions
    assert 'GetResult<DateTime>("mutate")' in functions
    state = (generated_dir / "State.cs").read_text(encoding="utf-8")
    assert "public bool Update_pyf(ref int value, out string label)" in state
    assert "InvokeWithOutputs(\"State.update\", new JsonObject { [\"value\"]" in state
    assert "instanceId: _instanceId" in state
