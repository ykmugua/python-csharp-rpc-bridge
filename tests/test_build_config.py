import json
import subprocess
import sys
from pathlib import Path

import pytest

from python_csharp_rpc_bridge.build.config import BuildConfigError, load_build_config


def _write_config(tmp_path: Path, payload: str) -> Path:
    config = tmp_path / "build.json"
    config.write_text(payload, encoding="utf-8")
    return config


def test_load_build_config_accepts_project_list_and_normalizes_entries(tmp_path):
    root = "E:\\personal\\xqk\\python-csharp-rpc-bridge"
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "useProject": "sample",
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": [
                            "modules/clac.py",
                            "modules/*.py",
                            "modules/clac.py",
                        ],
                        "outputPathList": [
                            " I:\\WoLei\\out\\ ",
                            "%RPC_PROJECT_ROOT%\\examples\\out",
                            "I:/WoLei/out",
                        ],
                    }
                ],
            }
        ),
    )
    loaded = load_build_config(config, project_root=root)
    assert loaded.use_project == "sample"
    project = loaded.projects["sample"]
    assert project.name == "sample"
    assert project.module_files == ("modules/clac.py", "modules/*.py")
    assert project.output_roots == (
        "I:\\WoLei\\out",
        root + "\\examples\\out",
    )


def test_load_build_config_omitted_or_empty_use_project_is_none(tmp_path):
    payload = {
        "projectList": [
            {
                "projectName": "sample",
                "useModuleFilesList": ["modules/sample.py"],
                "outputPathList": ["I:\\out"],
            }
        ]
    }
    config = _write_config(tmp_path, json.dumps(payload))
    assert load_build_config(config).use_project is None

    payload["useProject"] = ""
    config.write_text(json.dumps(payload), encoding="utf-8")
    assert load_build_config(config).use_project is None


def test_load_build_config_expands_placeholder_from_environment(tmp_path, monkeypatch):
    root = "E:\\personal\\xqk\\python-csharp-rpc-bridge"
    monkeypatch.setenv("RPC_PROJECT_ROOT", root)
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": ["modules/*.py"],
                        "outputPathList": ["%RPC_PROJECT_ROOT%\\examples\\out"],
                    }
                ]
            }
        ),
    )
    loaded = load_build_config(config)
    assert loaded.projects["sample"].output_roots == (root + "\\examples\\out",)


@pytest.mark.parametrize(
    "payload, message",
    [
        ({}, "projectList must be an array"),
        ({"projectList": []}, "requires at least one project"),
        ({"projectList": ["sample"]}, r"projectList\[0\] must be a JSON object"),
        ({"projectList": [{"useModuleFilesList": ["a.py"], "outputPathList": ["I:\\out"]}]}, "projectName must be a string"),
        ({"projectList": [{"projectName": "bad-name", "useModuleFilesList": ["a.py"], "outputPathList": ["I:\\out"]}]}, "valid Python identifier"),
        ({"projectList": [{"projectName": "class", "useModuleFilesList": ["a.py"], "outputPathList": ["I:\\out"]}]}, "valid Python identifier"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"], "outputPathList": ["I:\\out"]}, {"projectName": "sample", "useModuleFilesList": ["b.py"], "outputPathList": ["I:\\out"]}]}, "duplicate projectName"),
        ({"projectList": [{"projectName": "sample", "outputPathList": ["I:\\out"]}]}, "useModuleFilesList is required"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": "a.py", "outputPathList": ["I:\\out"]}]}, "must be an array"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["../outside.py"], "outputPathList": ["I:\\out"]}]}, "relative paths or globs"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["C:\\absolute.py"], "outputPathList": ["I:\\out"]}]}, "relative paths or globs"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": [], "outputPathList": ["I:\\out"]}]}, "requires at least one entry"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"]}]}, "outputPathList is required"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"], "outputPathList": "I:\\out"}]}, "must be an array"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"], "outputPathList": ["relative\\out"]}]}, "must contain absolute paths"),
        ({"projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"], "outputPathList": []}]}, "requires at least one absolute path"),
        ({"useProject": 123, "projectList": [{"projectName": "sample", "useModuleFilesList": ["a.py"], "outputPathList": ["I:\\out"]}]}, "useProject must be a project name string"),
    ],
)
def test_load_build_config_rejects_invalid_shapes(tmp_path, payload, message):
    config = _write_config(tmp_path, json.dumps(payload))
    with pytest.raises(BuildConfigError, match=message):
        load_build_config(config)


def test_load_build_config_rejects_unresolved_project_root_placeholder(tmp_path, monkeypatch):
    monkeypatch.delenv("RPC_PROJECT_ROOT", raising=False)
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": ["a.py"],
                        "outputPathList": ["%RPC_PROJECT_ROOT%\\examples\\out"],
                    }
                ]
            }
        ),
    )
    with pytest.raises(BuildConfigError, match="%RPC_PROJECT_ROOT% cannot be resolved"):
        load_build_config(config)


def test_config_module_cli_prints_projects_and_roots(tmp_path):
    config = _write_config(
        tmp_path,
        json.dumps(
            {
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": ["modules/*.py"],
                        "outputPathList": ["I:\\one", "E:\\two"],
                    }
                ]
            }
        ),
    )
    result = subprocess.run(
        [sys.executable, "-m", "python_csharp_rpc_bridge.build.config", str(config)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["sample", "  I:\\one", "  E:\\two"]
