import json
from pathlib import Path

import pytest

from python_csharp_rpc_bridge.build.generator import build_project, main


def _make_generation(tmp_path: Path, files: dict[str, str]) -> Path:
    generation_dir = tmp_path / "generation"
    package = generation_dir / "modules"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    for relative, content in files.items():
        target = generation_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return generation_dir


def _build(tmp_path: Path, generation_dir: Path, module_files: list[str] | None = None):
    out = tmp_path / "out"
    build_project(
        "sample",
        module_files or ["modules/*.py"],
        out / "generated" / "python",
        out / "generated" / "csharp",
        generation_dir=generation_dir,
    )
    return out / "generated" / "python", out / "generated" / "csharp"


def test_build_project_generates_namespaced_runtime_functions_and_classes(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/sample.py": (
                "from python_csharp_rpc_bridge import Ref, Out\n\n"
                "class Point:\n"
                "    def __init__(self, x: int) -> None:\n"
                "        self.x: int = x\n\n"
                "class State:\n"
                "    def __init__(self) -> None:\n"
                "        self.value: int = 0\n\n"
                "    def update(self, value: Ref[int], label: Out[str]) -> bool:\n"
                "        \"\"\"Write shared state and return a label.\"\"\"\n"
                "        self.value = value.value\n"
                "        label.value = 'updated'\n"
                "        return True\n\n"
                "def add(a: int, b: int) -> int:\n"
                "    return a + b\n"
            ),
            "modules/clac.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
        },
    )

    python_dir, csharp_dir = _build(
        tmp_path,
        generation_dir,
        ["modules/clac.py", "modules/*.py"],
    )

    assert (python_dir / "sample_rpc_server.py").is_file()
    assert (python_dir / "modules" / "sample.py").is_file()
    assert (python_dir / "modules" / "clac.py").is_file()
    meta = json.loads((python_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["project"] == "sample"
    assert [module["namespace"] for module in meta["modules"]] == ["Py.Clac", "Py.Sample"]

    runtime = (csharp_dir / "Runtime.cs").read_text(encoding="utf-8")
    assert "namespace ModulePlatform.PyfRpc" in runtime
    assert "public static class Runtime" in runtime
    assert "public static void Configure(" in runtime
    assert "CreateInstance(string moduleName, string className, JsonObject initParams)" in runtime

    sample_functions = (csharp_dir / "sample" / "Functions.cs").read_text(encoding="utf-8")
    assert "namespace Py.Sample" in sample_functions
    assert "public static class Sample_Functions" in sample_functions
    assert "public static int add(int a, int b)" in sample_functions
    assert "modules.sample.add" in sample_functions
    assert "_pyf" not in sample_functions

    point = (csharp_dir / "sample" / "Point.cs").read_text(encoding="utf-8")
    assert "namespace Py.Sample" in point
    assert "public sealed class Point" in point
    assert '[JsonPropertyName("x")]' in point
    assert "public int X { get; set; }" in point

    state = (csharp_dir / "sample" / "State.cs").read_text(encoding="utf-8")
    assert "public sealed class State : IDisposable" in state
    assert 'CreateInstance("modules.sample", "State", initParams)' in state
    assert "public bool update(ref int value, out string label)" in state
    assert 'InvokeWithOutputs("modules.sample.State.update"' in state
    assert "instanceId: _instanceId" in state

    clac_functions = (csharp_dir / "clac" / "Functions.cs").read_text(encoding="utf-8")
    assert "namespace Py.Clac" in clac_functions
    assert "public static class Clac_Functions" in clac_functions
    assert "modules.clac.add" in clac_functions


def test_build_project_capitalizes_only_the_first_character(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/device_api.py": (
                "class order_item:\n"
                "    def __init__(self, value: int) -> None:\n"
                "        self.value: int = value\n\n"
                "def get_item(value: int) -> order_item:\n"
                "    return order_item(value)\n"
            )
        },
    )

    _, csharp_dir = _build(tmp_path, generation_dir)

    functions = (csharp_dir / "device_api" / "Functions.cs").read_text(encoding="utf-8")
    assert "namespace Py.Device_api" in functions
    assert "public static Order_item get_item(int value)" in functions
    assert (csharp_dir / "device_api" / "Order_item.cs").is_file()


def test_build_project_respects_module_all_and_skips_private_names(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/orders.py": (
                "class Point:\n"
                "    def __init__(self, x: int) -> None:\n"
                "        self.x: int = x\n\n"
                "def exported(value: int) -> int:\n"
                "    return value\n\n"
                "def hidden(value: int) -> int:\n"
                "    return value\n\n"
                "def _private(value: int) -> int:\n"
                "    return value\n\n"
                "__all__ = ['exported', 'Point']\n"
            )
        },
    )

    python_dir, csharp_dir = _build(tmp_path, generation_dir)
    meta = json.loads((python_dir / "meta.json").read_text(encoding="utf-8"))
    functions = [fn["name"] for fn in meta["modules"][0]["functions"]]
    classes = [cls["name"] for cls in meta["modules"][0]["classes"]]
    assert functions == ["exported"]
    assert classes == ["Point"]
    assert not (csharp_dir / "orders" / "Hidden.cs").exists()


def test_build_project_rejects_duplicate_module_file_names(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/a/api.py": "def one() -> int:\n    return 1\n",
            "modules/b/api.py": "def two() -> int:\n    return 2\n",
            "modules/a/__init__.py": "",
            "modules/b/__init__.py": "",
        },
    )

    with pytest.raises(ValueError, match="Module file names must be unique"):
        _build(tmp_path, generation_dir, ["modules/**/*.py"])


def test_build_project_requires_source_packages(tmp_path):
    generation_dir = tmp_path / "generation"
    package = generation_dir / "modules"
    package.mkdir(parents=True)
    (package / "sample.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    with pytest.raises(ValueError, match="__init__.py"):
        _build(tmp_path, generation_dir, ["modules/sample.py"])


def test_build_project_copies_local_dependencies(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/_helper.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
            "modules/sample.py": (
                "from modules import _helper\n\n"
                "def add(a: int, b: int) -> int:\n"
                "    return _helper.add(a, b)\n"
            ),
        },
    )

    python_dir, _ = _build(tmp_path, generation_dir)
    assert (python_dir / "modules" / "_helper.py").is_file()
    assert (python_dir / "modules" / "sample.py").is_file()


def test_build_project_maps_ref_out_and_dto_arrays(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/refs.py": (
                "from datetime import datetime\n"
                "from python_csharp_rpc_bridge import Ref, Out\n\n"
                "class Point:\n"
                "    def __init__(self, x: int) -> None:\n"
                "        self.x: int = x\n\n"
                "class Item:\n"
                "    def __init__(self, value: int) -> None:\n"
                "        self.value: int = value\n\n"
                "def mutate(point: Ref[Point], values: Out[list[int]]) -> datetime:\n"
                "    values.value = [point.value.x]\n"
                "    return datetime.fromisoformat('2026-01-02T03:04:05')\n\n"
                "def update_items(items: Ref[list[Item]], extra: Out[list[Item]]) -> Item:\n"
                "    extra.value = items.value\n"
                "    return items.value[0]\n"
            )
        },
    )

    _, csharp_dir = _build(tmp_path, generation_dir)
    functions = (csharp_dir / "refs" / "Functions.cs").read_text(encoding="utf-8")
    assert "public static DateTime mutate(ref Point point, out int[] values)" in functions
    assert 'InvokeWithOutputs("modules.refs.mutate"' in functions
    assert 'GetOutput<Point>("point")' in functions
    assert 'GetOutput<int[]>("values")' in functions
    assert "public static Item update_items(ref Item[] items, out Item[] extra)" in functions


def test_generator_cli_builds_target(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {"modules/sample.py": "def add(a: int, b: int) -> int:\n    return a + b\n"},
    )
    output_root = tmp_path / "output"
    assert (
        main(
            [
                "--project",
                "sample",
                "--generation-dir",
                str(generation_dir),
                "--module-file",
                "modules/*.py",
                "--output-root",
                str(output_root),
            ]
        )
        == 0
    )
    functions = (output_root / "generated" / "csharp" / "sample" / "Functions.cs").read_text(encoding="utf-8")
    assert "public static int add(int a, int b)" in functions


def test_build_project_rejects_csharp_name_conflicts(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/sample.py": (
                "class Sample_Functions:\n"
                "    def __init__(self, value: int) -> None:\n"
                "        self.value: int = value\n"
            )
        },
    )
    with pytest.raises(ValueError, match="conflicts with the generated Sample_Functions class"):
        _build(tmp_path, generation_dir)


def test_generated_rpc_server_uses_static_module_imports(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/clac.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
            "modules/sample.py": "def value() -> int:\n    return 1\n",
        },
    )

    python_dir, _ = _build(tmp_path, generation_dir, ["modules/*.py"])
    server = (python_dir / "sample_rpc_server.py").read_text(encoding="utf-8")

    assert "import modules.clac as __rpc_module_0" in server
    assert "import modules.sample as __rpc_module_1" in server
    assert '"modules.clac": __rpc_module_0,' in server
    assert '"modules.sample": __rpc_module_1,' in server
    assert "importlib.import_module" not in server


def test_pack_fails_early_when_third_party_import_is_missing(tmp_path, monkeypatch):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/broken.py": (
                "import definitely_missing_rpc_dependency_xyz\n\n"
                "def value() -> int:\n"
                "    return 1\n"
            )
        },
    )
    outdir = tmp_path / "out"
    with pytest.raises(ValueError, match="Missing third-party imports"):
        build_project(
            "sample",
            ["modules/*.py"],
            outdir / "generated" / "python",
            outdir / "generated" / "csharp",
            generation_dir=generation_dir,
            nuitka=True,
        )


def test_all_empty_marks_helper_module_and_is_copied_without_namespace(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/mes_contstant.py": (
                "BASE_URL = 'http://127.0.0.1:8000/'\n"
                "REQUESTS_HEADER = {'Content-Type': 'application/json'}\n"
                "__all__ = []\n"
            ),
            "modules/service.py": (
                "from modules.mes_contstant import BASE_URL\n\n"
                "def url() -> str:\n"
                "    return BASE_URL\n"
            ),
        },
    )

    python_dir, csharp_dir = _build(tmp_path, generation_dir, ["modules/*.py"])
    meta = json.loads((python_dir / "meta.json").read_text(encoding="utf-8"))
    assert [module["name"] for module in meta["modules"]] == ["service"]
    assert (python_dir / "modules" / "mes_contstant.py").is_file()
    assert not (csharp_dir / "mes_contstant").exists()
    server = (python_dir / "sample_rpc_server.py").read_text(encoding="utf-8")
    assert "import modules.service as __rpc_module_0" in server
    assert "import modules.mes_contstant" not in server


def test_module_docstring_becomes_functions_class_summary(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/service.py": (
                '"""MES设备api"""\n\n'
                "def ping() -> bool:\n"
                "    return True\n"
            ),
        },
    )

    python_dir, csharp_dir = _build(tmp_path, generation_dir, ["modules/*.py"])
    meta = json.loads((python_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["modules"][0]["doc"] == "MES设备api"
    functions = (csharp_dir / "service" / "Functions.cs").read_text(encoding="utf-8")
    assert "    /// <summary>MES设备api</summary>" in functions
    assert "/// ///" not in functions
    assert "Provides access to the Python functions in this module." not in functions

def test_build_project_initializes_reference_dto_properties(tmp_path):
    generation_dir = _make_generation(
        tmp_path,
        {
            "modules/sample.py": (
                "class Item:\n"
                "    def __init__(self, name: str, count: int, tags: list[str]) -> None:\n"
                "        self.name: str = name\n"
                "        self.count: int = count\n"
                "        self.tags: list[str] = tags\n"
            )
        },
    )

    _, csharp_dir = _build(tmp_path, generation_dir)
    item = (csharp_dir / "sample" / "Item.cs").read_text(encoding="utf-8")

    assert '[JsonPropertyName("name")]' in item
    assert "public string Name { get; set; } = null!;" in item
    assert "public int Count { get; set; }" in item
    assert "public int Count { get; set; } = null!;" not in item
    assert "public string[] Tags { get; set; } = null!;" in item
