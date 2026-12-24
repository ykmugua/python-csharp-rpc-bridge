import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from python_csharp_rpc_bridge.build import cli as build_cli_module
from python_csharp_rpc_bridge.build.cli import (
    BuildError,
    BuildLogger,
    BuildRequest,
    copy_python_sources,
    create_build_log_file,
    create_project_backup,
    execute_build,
    replace_generated_directory,
    select_build_mode,
    select_build_project,
    select_output_root,
)
from python_csharp_rpc_bridge.build.config import BuildConfig, ProjectConfig


def _project_config(name: str, module_files: tuple[str, ...], output_roots: tuple[str, ...]) -> ProjectConfig:
    return ProjectConfig(name=name, module_files=module_files, output_roots=output_roots)


def test_run_cli_writes_log_pointer_for_final_echo(tmp_path, monkeypatch):
    project_root = tmp_path / "repo"
    (project_root / "src" / "csharp").mkdir(parents=True)
    (project_root / "src" / "csharp" / "ModulePlatform.csproj").write_text("", encoding="utf-8")
    generation_dir = project_root / "examples" / "generation"
    (generation_dir / "modules").mkdir(parents=True)
    (generation_dir / "modules" / "__init__.py").write_text("", encoding="utf-8")
    (generation_dir / "modules" / "sample.py").write_text(
        "def echo(value: int) -> int:\n    return value\n",
        encoding="utf-8",
    )
    (generation_dir / "build.json").write_text(
        json.dumps(
            {
                "useProject": "sample",
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": ["modules/*.py"],
                        "outputPathList": [r"%RPC_PROJECT_ROOT%\out"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    pointer = tmp_path / "log_pointer.txt"
    captured = []

    def fake_execute(request, logger):
        captured.append(request)
        logger.write("fake build output\n")

    monkeypatch.setattr(build_cli_module, "execute_build", fake_execute)
    answers = iter(["1"])
    output = io.StringIO()

    result = build_cli_module.run_cli(
        project_root,
        generation_dir,
        input_fn=lambda _: next(answers),
        output=output,
        log_pointer=pointer,
    )

    assert result == 0
    assert captured and captured[0].project == "sample"
    assert captured[0].module_files == ("modules/*.py",)
    assert captured[0].output_root == project_root / "out"
    log_path = Path(pointer.read_text(encoding="utf-8").strip())
    assert log_path.is_file()
    assert log_path.is_relative_to(project_root / "logs" / "build")
    content = log_path.read_text(encoding="utf-8")
    assert "fake build output" in content
    assert "[build] project: sample" in content
    assert "[build] exit_code: 0" in content
    assert str(log_path) in output.getvalue()


def test_project_backup_uses_zero_padded_timestamp_and_collision_suffix(tmp_path):
    generation_dir = tmp_path / "generation"
    modules = generation_dir / "modules"
    modules.mkdir(parents=True)
    source = modules / "sample.py"
    source.write_text("def value() -> int:\n    return 1\n", encoding="utf-8")
    backup_dir = tmp_path / "bak"
    moment = datetime(2026, 12, 23, 9, 0, 53)

    first = create_project_backup([source], generation_dir, backup_dir, "sample", now=moment)
    second = create_project_backup([source], generation_dir, backup_dir, "sample", now=moment)

    assert first.name == "sample_20261223_090053"
    assert second.name == "sample_20261223_090053_1"
    assert (first / "modules" / "sample.py").read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
    assert (second / "modules" / "sample.py").read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


def test_build_logger_normalizes_console_and_log_newlines(tmp_path):
    moment = datetime(2026, 12, 23, 9, 0, 53)
    path, handle = create_build_log_file(tmp_path, "sample", now=moment)
    console = io.StringIO()
    logger = BuildLogger(path, handle, console)

    logger.write("first\nsecond\n")
    logger.write_raw(b"third\r\nfourth\n")
    logger.finish(0)

    log_bytes = path.read_bytes()
    assert b"first\r\nsecond\r\nthird\r\nfourth\r\n" in log_bytes
    assert b"\n" not in log_bytes.replace(b"\r\n", b"")
    assert "first\nsecond\nthird\nfourth\n" in console.getvalue()


def test_build_log_uses_local_day_and_collision_suffix(tmp_path):
    moment = datetime(2026, 12, 23, 9, 0, 53)
    first_path, first_handle = create_build_log_file(tmp_path, "sample", now=moment)
    first_handle.close()
    second_path, second_handle = create_build_log_file(tmp_path, "sample", now=moment)
    second_handle.close()

    assert first_path.relative_to(tmp_path) == Path("logs/build/2026-12-23/build_sample_09_00_53.log")
    assert second_path.relative_to(tmp_path) == Path("logs/build/2026-12-23/build_sample_09_00_53_1.log")


def test_select_build_project_uses_valid_use_project_and_prompts_when_missing():
    project = _project_config("sample", ("modules/*.py",), ("I:\\out",))
    config = BuildConfig(use_project="sample", projects={"sample": project})
    assert select_build_project(config, input_fn=lambda _: "", output=io.StringIO()) == "sample"

    auto = BuildConfig(use_project=None, projects={"sample": project})
    output = io.StringIO()
    assert select_build_project(auto, input_fn=lambda _: "1", output=output) == "sample"
    assert "1. sample [modules/*.py]" in output.getvalue()


def test_select_build_project_prompts_when_use_project_is_unknown():
    projects = {
        "sample": _project_config("sample", ("modules/*.py",), ("I:\\out",)),
        "other": _project_config("other", ("plugins/*.py",), ("I:\\out2",)),
    }
    config = BuildConfig(use_project="missing", projects=projects)
    output = io.StringIO()
    assert select_build_project(config, input_fn=lambda _: "2", output=output) == "other"
    assert "Configured useProject 'missing' was not found" in output.getvalue()
    assert "1. sample [modules/*.py]" in output.getvalue()
    assert "2. other [plugins/*.py]" in output.getvalue()


def test_select_build_project_lists_multiple_and_rejects_invalid_number():
    projects = {
        "sample": _project_config("sample", ("modules/*.py",), ("I:\\out",)),
        "other": _project_config("other", ("plugins/*.py",), ("I:\\out2",)),
    }
    config = BuildConfig(use_project=None, projects=projects)
    output = io.StringIO()
    assert select_build_project(config, input_fn=lambda _: "2", output=output) == "other"
    assert "1. sample [modules/*.py]" in output.getvalue()
    assert "2. other [plugins/*.py]" in output.getvalue()

    invalid_output = io.StringIO()
    assert select_build_project(config, input_fn=lambda _: "9", output=invalid_output) is None
    assert "Invalid build project selection." in invalid_output.getvalue()


@pytest.mark.parametrize(
    "answer, expected",
    [("1", "refresh"), ("refresh", "refresh"), ("2", "compile"), ("3", "pack"), ("pack", "pack")],
)
def test_select_build_mode_accepts_number_and_name(answer, expected):
    assert select_build_mode(input_fn=lambda _: answer, output=io.StringIO()) == expected


def test_select_build_mode_rejects_invalid_choice():
    output = io.StringIO()
    assert select_build_mode(input_fn=lambda _: "invalid", output=output) is None
    assert "Invalid build mode selection." in output.getvalue()


def test_select_output_root_auto_selects_single_root_and_rejects_invalid_multi_choice():
    assert select_output_root(["I:\\out"], input_fn=lambda _: "", output=io.StringIO()) == Path("I:\\out")
    output = io.StringIO()
    assert select_output_root(["I:\\one", "I:\\two"], input_fn=lambda _: "3", output=output) is None
    assert "Invalid output root selection." in output.getvalue()


class FakeLogger:
    def __init__(self, run_callback):
        self.run_callback = run_callback
        self.commands = []
        self.output = []

    def write(self, text):
        self.output.append(text)

    def run(self, command, *, cwd=None, env=None):
        self.commands.append(command)
        return self.run_callback(command, cwd=cwd, env=env)


def _request(tmp_path, mode="refresh"):
    generation_dir = tmp_path / "examples" / "generation"
    package = generation_dir / "modules"
    package.mkdir(parents=True, exist_ok=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "sample.py").write_text("def value() -> int:\n    return 1\n", encoding="utf-8")
    config_file = generation_dir / "build.json"
    config_file.write_text(
        json.dumps(
            {
                "useProject": "sample",
                "projectList": [
                    {
                        "projectName": "sample",
                        "useModuleFilesList": ["modules/*.py"],
                        "outputPathList": [str(tmp_path / "out")],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return BuildRequest(
        project_root=tmp_path,
        generation_dir=generation_dir,
        config_file=config_file,
        project="sample",
        module_files=("modules/*.py",),
        mode=mode,
        output_root=tmp_path / "out",
    )


def _write_fake_generation(command, *, module_text="NEW\n", packaged=False):
    output_index = command.index("--output-root") + 1
    staging_root = Path(command[output_index])
    python_dir = staging_root / "generated" / "python"
    csharp_dir = staging_root / "generated" / "csharp"
    (python_dir / "modules").mkdir(parents=True)
    (python_dir / "modules" / "sample.py").write_text(module_text, encoding="utf-8")
    (python_dir / "sample_rpc_server.py").write_text("# generated server\n", encoding="utf-8")
    (python_dir / "meta.json").write_text("{\"modules\": []}\n", encoding="utf-8")
    (csharp_dir / "sample").mkdir(parents=True)
    (csharp_dir / "sample" / "Functions.cs").write_text("// generated\n", encoding="utf-8")
    if packaged:
        (python_dir / "sample_rpc.exe").write_bytes(b"exe")


def test_copy_python_sources_skips_nuitka_artifacts_and_removes_stale_files(tmp_path):
    generated = tmp_path / "generated"
    (generated / "modules").mkdir(parents=True)
    (generated / "sample.py").write_text("ROOT\n", encoding="utf-8")
    (generated / "modules" / "_helper.py").write_text("HELPER\n", encoding="utf-8")
    for artifact in ("sample_rpc_server.build", "sample_rpc_server.dist", "sample_rpc_server.onefile-build", "__pycache__"):
        directory = generated / artifact
        directory.mkdir()
        (directory / "ignored.py").write_text("IGNORED\n", encoding="utf-8")
    output = tmp_path / "out"
    output.mkdir()
    (output / "stale.py").write_text("STALE\n", encoding="utf-8")

    copied = copy_python_sources(generated, output)

    assert copied == 2
    assert (output / "sample.py").read_text(encoding="utf-8") == "ROOT\n"
    assert (output / "modules" / "_helper.py").read_text(encoding="utf-8") == "HELPER\n"
    assert not (output / "stale.py").exists()
    assert not (output / "sample_rpc_server.build").exists()
    assert not (output / "sample_rpc_server.onefile-build").exists()


def test_failed_generation_preserves_existing_generated_tree(tmp_path):
    request = _request(tmp_path)
    old_generated = request.generation_dir / "sample" / "generated" / "python" / "old.py"
    old_generated.parent.mkdir(parents=True)
    old_generated.write_text("OLD\n", encoding="utf-8")
    logger = FakeLogger(lambda command, **kwargs: 1)

    with pytest.raises(BuildError, match="Source generation failed"):
        execute_build(request, logger)

    assert old_generated.read_text(encoding="utf-8") == "OLD\n"
    assert not list((request.generation_dir / "sample").glob(".generated.staging-*"))


def test_replace_generated_directory_retries_transient_windows_lock(tmp_path, monkeypatch):
    final_generated = tmp_path / "generated"
    final_generated.mkdir()
    (final_generated / "old.txt").write_text("OLD\n", encoding="utf-8")
    staged_generated = tmp_path / "staged"
    staged_generated.mkdir()
    (staged_generated / "new.txt").write_text("NEW\n", encoding="utf-8")

    original_rename = Path.rename
    remaining_failures = 2

    def flaky_rename(source, destination):
        nonlocal remaining_failures
        if remaining_failures:
            remaining_failures -= 1
            error = PermissionError("Access denied")
            error.winerror = 5
            raise error
        return original_rename(source, destination)

    monkeypatch.setattr(Path, "rename", flaky_rename)
    monkeypatch.setattr(build_cli_module.time, "sleep", lambda _: None)

    replace_generated_directory(staged_generated, final_generated)

    assert not (final_generated / "old.txt").exists()
    assert (final_generated / "new.txt").read_text(encoding="utf-8") == "NEW\n"


def test_replace_generated_directory_updates_in_place_when_parent_is_locked(tmp_path, monkeypatch):
    final_generated = tmp_path / "generated"
    (final_generated / "csharp").mkdir(parents=True)
    (final_generated / "csharp" / "old.cs").write_text("OLD\n", encoding="utf-8")
    (final_generated / "stale.txt").write_text("STALE\n", encoding="utf-8")
    staged_generated = tmp_path / "staged"
    (staged_generated / "csharp").mkdir(parents=True)
    (staged_generated / "csharp" / "new.cs").write_text("NEW\n", encoding="utf-8")
    (staged_generated / "new.txt").write_text("NEW ROOT\n", encoding="utf-8")

    def locked_rename(source, destination):
        error = PermissionError("Access denied")
        error.winerror = 5
        raise error

    monkeypatch.setattr(Path, "rename", locked_rename)
    monkeypatch.setattr(build_cli_module.time, "sleep", lambda _: None)

    replace_generated_directory(staged_generated, final_generated)

    assert not (final_generated / "csharp" / "old.cs").exists()
    assert not (final_generated / "stale.txt").exists()
    assert (final_generated / "csharp" / "new.cs").read_text(encoding="utf-8") == "NEW\n"
    assert (final_generated / "new.txt").read_text(encoding="utf-8") == "NEW ROOT\n"
    assert not list(tmp_path.glob(".generated.*"))


def test_replace_generated_directory_reports_persistent_file_lock(tmp_path, monkeypatch):
    final_generated = tmp_path / "generated"
    (final_generated / "csharp").mkdir(parents=True)
    old_file = final_generated / "csharp" / "old.cs"
    old_file.write_text("OLD\n", encoding="utf-8")
    staged_generated = tmp_path / "staged"
    (staged_generated / "csharp").mkdir(parents=True)
    (staged_generated / "csharp" / "new.cs").write_text("NEW\n", encoding="utf-8")

    def locked_rename(source, destination):
        error = PermissionError("Access denied")
        error.winerror = 5
        raise error

    def locked_replace(source, destination):
        error = PermissionError("Access denied")
        error.winerror = 5
        raise error

    monkeypatch.setattr(Path, "rename", locked_rename)
    monkeypatch.setattr(build_cli_module.os, "replace", locked_replace)
    monkeypatch.setattr(build_cli_module.time, "sleep", lambda _: None)

    with pytest.raises(BuildError, match="in use by an IDE, file scanner, or running backend"):
        replace_generated_directory(staged_generated, final_generated)

    assert old_file.read_text(encoding="utf-8") == "OLD\n"
    assert not list((final_generated / "csharp").glob("*.tmp-*"))
    assert staged_generated.is_dir()


def test_refresh_stages_then_replaces_generated_tree_and_updates_output(tmp_path):
    request = _request(tmp_path)
    old_file = request.generation_dir / "sample" / "generated" / "python" / "stale.py"
    old_file.parent.mkdir(parents=True)
    old_file.write_text("STALE\n", encoding="utf-8")

    def run_build(command, **kwargs):
        if any("build.generator" in part for part in command):
            _write_fake_generation(command)
        return 0

    logger = FakeLogger(run_build)
    execute_build(request, logger)

    final_generated = request.generation_dir / "sample" / "generated"
    assert not old_file.exists()
    assert (final_generated / "python" / "modules" / "sample.py").read_text(encoding="utf-8") == "NEW\n"
    assert (request.output_root / "modules" / "sample.py").read_text(encoding="utf-8") == "NEW\n"
    assert logger.commands
    command = logger.commands[0]
    assert command[command.index("--project") + 1] == "sample"
    assert command[command.index("--module-file") + 1] == "modules/*.py"
    assert "--nuitka" not in command


def test_compile_backup_uses_padded_project_directory_and_runs_dotnet(tmp_path):
    request = _request(tmp_path, mode="compile")

    def run_build(command, **kwargs):
        if any("build.generator" in part for part in command):
            _write_fake_generation(command)
        return 0

    logger = FakeLogger(run_build)
    execute_build(request, logger)

    backups = list((request.generation_dir / "bak").glob("sample_*"))
    assert len(backups) == 1
    assert backups[0].is_dir()
    assert backups[0].name.startswith("sample_20")
    assert (backups[0] / "modules" / "sample.py").is_file()
    dotnet_commands = [command for command in logger.commands if command[0] == "dotnet" and command[1] == "build"]
    assert dotnet_commands
    assert "-p:PyfModuleName=sample" in dotnet_commands[0]


def test_build_cli_reports_scan_location_without_traceback(tmp_path):
    generation_dir = tmp_path / "generation"
    package = generation_dir / "modules"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    source = package / "bad_module.py"
    source.write_text(
        "def ok() -> int:\n"
        "    return 1\n"
        "\n"
        "if __name__ == \"__main__\":\n"
        "    ok()\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "python_csharp_rpc_bridge.build.generator",
            "--project",
            "sample",
            "--generation-dir",
            str(generation_dir),
            "--module-file",
            "modules/*.py",
            "--output-root",
            str(tmp_path / "out"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert f"{source.resolve()}:4:1" in result.stderr
    assert "4 | if __name__" in result.stderr
    assert "^^^^^^^^^^^^^^^^" in result.stderr
    assert "[RPC-SCAN-MODULE-LEVEL]" in result.stderr
    assert "docstrings, imports, __all__, functions, and classes" in result.stderr


@pytest.mark.parametrize("mode", ["refresh", "compile", "pack"])
def test_build_runs_generator_for_all_modes_without_wrapper_injection(tmp_path, monkeypatch, mode):
    request = _request(tmp_path, mode=mode)
    if mode == "pack":
        monkeypatch.setattr(
            build_cli_module,
            "configure_zig",
            lambda toolchain_root, env: tmp_path,
        )

    def run_build(command, **kwargs):
        if any("build.generator" in part for part in command):
            assert command[command.index("--project") + 1] == "sample"
            assert command[command.index("--module-file") + 1] == "modules/*.py"
            assert "--source-file" not in command
            assert "--dependency-root" not in command
            _write_fake_generation(command, packaged="--nuitka" in command)
        return 0

    execute_build(request, FakeLogger(run_build))

    assert (request.output_root / "modules" / "sample.py").read_text(encoding="utf-8") == "NEW\n"
    assert (request.output_root / "sample_rpc_server.py").is_file()
    assert (request.output_root / "meta.json").is_file()
    if mode == "pack":
        assert (request.output_root / "sample_rpc.exe").read_bytes() == b"exe"
