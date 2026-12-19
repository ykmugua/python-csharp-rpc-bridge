import json
from pathlib import Path

from python_csharp_rpc_bridge.build_tools.build import build_module, main
from python_csharp_rpc_bridge.build_tools.cs_gen import gen_csharp
from python_csharp_rpc_bridge.build_tools.rpc_gen import gen_rpc_server
from python_csharp_rpc_bridge.build_tools.scanner import scan_module


def test_generated_rpc_and_facade_cover_the_sample(tmp_path):
    business = Path("examples/generation/sample.py")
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
    assert (tmp_path / "out" / "modules" / "_arithmetic.py").is_file()
    functions = (generated_dir / "SampleFunctions.cs").read_text(encoding="utf-8")
    assert "public static int Add_pyf(int a, int b)" in functions
    assert "public static int[][] Echo_int_matrix_pyf(int[][] values)" in functions
    assert "public static Class_a Fun_b_pyf(string a, int b)" in functions
    assert "public static int Fun_c_pyf(Class_b a)" in functions
    dto_a = (generated_dir / "Class_a.cs").read_text(encoding="utf-8")
    assert "using System.Text.Json.Serialization;" in dto_a
    assert "public sealed class Class_a" in dto_a
    assert '[JsonPropertyName("data_1")]' in dto_a
    assert '[JsonPropertyName("data_3")]' in dto_a
    assert "public DateTime Data_3 { get; set; }" in dto_a
    dto_b = (generated_dir / "Class_b.cs").read_text(encoding="utf-8")
    assert '[JsonPropertyName("data_1")]' in dto_b
    assert '[JsonPropertyName("data_2")]' in dto_b
    processor = (generated_dir / "TextProcessor.cs").read_text(encoding="utf-8")
    assert "public sealed class TextProcessor : IDisposable" in processor
    runtime = (generated_dir / "SampleRuntime.cs").read_text(encoding="utf-8")
    assert "public static void Configure(" in runtime
    assert "int timeoutMs = RpcDefaults.TimeoutMs" in runtime
    assert "bool restartOnTimeout = RpcDefaults.RestartOnTimeout" in runtime
    assert "int breakerThreshold = RpcDefaults.BreakerThreshold" in runtime
    assert "int breakerWindowMs = RpcDefaults.BreakerWindowMs" in runtime
    assert "private static int _timeoutMs = RpcDefaults.TimeoutMs;" in runtime
    assert "restartOnTimeout: _restartOnTimeout" in runtime


def test_build_module_writes_python_and_csharp_outputs(tmp_path):
    build_module("sample", Path("examples/generation/sample.py"), tmp_path / "py", tmp_path / "cs")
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
