import json
import subprocess
import sys
from pathlib import Path

import pytest

from python_csharp_rpc_bridge.build.config import BuildConfigError, read_output_roots


def _write_config(tmp_path: Path, payload: str) -> Path:
    config = tmp_path / "build.json"
    config.write_text(payload, encoding="utf-8")
    return config


def test_read_output_roots_accepts_arrays_and_normalizes_duplicates(tmp_path):
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "outputRoot": [
                    " I:\\WoLei\\out\\ ",
                    "E:/personal/xqk/out",
                    "I:/WoLei/out",
                    "E:\\personal\\xqk\\out\\\\",
                ]
            }
        ),
    )
    assert read_output_roots(config) == ["I:\\WoLei\\out", "E:\\personal\\xqk\\out"]


def test_read_output_roots_expands_project_root_placeholder(tmp_path):
    root = "E:\\personal\\xqk\\python-csharp-rpc-bridge"
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "outputRoot": [
                    "%RPC_PROJECT_ROOT%/examples/out",
                    "%rpc_project_root%\\examples\\out\\",
                    "I:\\WoLei\\out",
                ]
            }
        ),
    )
    assert read_output_roots(config, project_root=root) == [
        "E:\\personal\\xqk\\python-csharp-rpc-bridge\\examples\\out",
        "I:\\WoLei\\out",
    ]


def test_read_output_roots_expands_placeholder_from_environment(tmp_path, monkeypatch):
    root = "E:\\personal\\xqk\\python-csharp-rpc-bridge"
    monkeypatch.setenv("RPC_PROJECT_ROOT", root)
    config = _write_config(tmp_path, json.dumps({"outputRoot": "%RPC_PROJECT_ROOT%\\examples\\out"}))
    assert read_output_roots(config) == [root + "\\examples\\out"]


def test_read_output_roots_rejects_unresolved_project_root_placeholder(tmp_path, monkeypatch):
    monkeypatch.delenv("RPC_PROJECT_ROOT", raising=False)
    config = _write_config(tmp_path, json.dumps({"outputRoot": ["%RPC_PROJECT_ROOT%\\examples\\out"]}))
    with pytest.raises(BuildConfigError, match="%RPC_PROJECT_ROOT% cannot be resolved"):
        read_output_roots(config)


def test_read_output_roots_rejects_relative_project_root(tmp_path):
    config = _write_config(tmp_path, json.dumps({"outputRoot": ["%RPC_PROJECT_ROOT%\\examples\\out"]}))
    with pytest.raises(BuildConfigError, match="project root for %RPC_PROJECT_ROOT% must be an absolute path"):
        read_output_roots(config, project_root="relative-root")


def test_read_output_roots_accepts_legacy_single_string(tmp_path):
    config = _write_config(tmp_path, json.dumps({"outputRoot": "I:/WoLei/out"}))
    assert read_output_roots(config) == ["I:\\WoLei\\out"]


@pytest.mark.parametrize(
    "value, message",
    [
        (None, "outputRoot requires at least one absolute path"),
        ([], "outputRoot requires at least one absolute path"),
        ([""], "outputRoot entries must be non-empty strings"),
        ([123], "outputRoot entries must be strings"),
        (["relative\\out"], "outputRoot must be an absolute path"),
        (["I:drive-relative"], "outputRoot must be an absolute path"),
        ({"path": "I:\\out"}, "outputRoot must be an absolute path string or an array"),
    ],
)
def test_read_output_roots_rejects_invalid_shapes(tmp_path, value, message):
    config = _write_config(tmp_path, json.dumps({"outputRoot": value}))
    with pytest.raises(BuildConfigError, match=message):
        read_output_roots(config)


def test_read_output_roots_rejects_missing_output_root(tmp_path):
    config = _write_config(tmp_path, "{}")
    with pytest.raises(BuildConfigError, match="outputRoot requires at least one absolute path"):
        read_output_roots(config)


def test_read_output_roots_rejects_invalid_json(tmp_path):
    config = _write_config(tmp_path, "{")
    with pytest.raises(BuildConfigError, match="build.json is not valid JSON"):
        read_output_roots(config)


def test_config_module_cli_prints_one_root_per_line(tmp_path):
    config = _write_config(
        tmp_path,
        json.dumps({"outputRoot": ["I:\\WoLei\\out", "E:\\personal\\out"]}),
    )
    result = subprocess.run(
        [sys.executable, "-m", "python_csharp_rpc_bridge.build.config", str(config)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["I:\\WoLei\\out", "E:\\personal\\out"]

    bad = _write_config(tmp_path, json.dumps({"outputRoot": ["relative"]}))
    result = subprocess.run(
        [sys.executable, "-m", "python_csharp_rpc_bridge.build.config", str(bad)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 1
    assert "[RPC-BUILD-CONFIG] outputRoot must be an absolute path: relative" in result.stderr


def test_config_module_cli_expands_project_root_placeholder(tmp_path):
    root = "E:\\personal\\xqk\\python-csharp-rpc-bridge"
    config = _write_config(tmp_path, json.dumps({"outputRoot": ["%RPC_PROJECT_ROOT%\\examples\\out"]}))
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "python_csharp_rpc_bridge.build.config",
            "--project-root",
            root,
            str(config),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0
    assert result.stdout.splitlines() == [root + "\\examples\\out"]
