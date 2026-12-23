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
    create_source_backup,
    execute_build,
    select_build_mode,
    select_output_root,
    select_source_file,
)


def test_run_cli_writes_log_pointer_for_final_echo(tmp_path, monkeypatch):
    project_root = tmp_path / "repo"
    (project_root / "src" / "csharp").mkdir(parents=True)
    (project_root / "src" / "csharp" / "ModulePlatform.csproj").write_text("", encoding="utf-8")
    generation_dir = project_root / "examples" / "generation"
    generation_dir.mkdir(parents=True)
    (generation_dir / "sample.py").write_text(
        "def echo(value: int) -> int:\n    return value\n",
        encoding="utf-8",
    )
    (generation_dir / "build.json").write_text(
        json.dumps({"outputRoot": r"%RPC_PROJECT_ROOT%\out"}),
        encoding="utf-8",
    )
    pointer = tmp_path / "log_pointer.txt"
    captured = []

    def fake_execute(request, logger):
        captured.append(request)
        logger.write("fake build output\n")

    monkeypatch.setattr(build_cli_module, "execute_build", fake_execute)
    answers = iter(["1", "1"])
    output = io.StringIO()

    result = build_cli_module.run_cli(
        project_root,
        generation_dir,
        input_fn=lambda _: next(answers),
        output=output,
        log_pointer=pointer,
    )

    assert result == 0
    assert captured and captured[0].module == "sample"
    assert captured[0].output_root == project_root / "out"
    log_path = Path(pointer.read_text(encoding="utf-8").strip())
    assert log_path.is_file()
    assert log_path.is_relative_to(project_root / "logs" / "build")
    content = log_path.read_text(encoding="utf-8")
    assert "fake build output" in content
    assert "[build] exit_code: 0" in content
    assert str(log_path) in output.getvalue()


def test_source_backup_uses_zero_padded_timestamp_and_collision_suffix(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("def value() -> int:\n    return 1\n", encoding="utf-8")
    backup_dir = tmp_path / "bak"
    moment = datetime(2026, 12, 23, 9, 0, 53)

    first = create_source_backup(source, backup_dir, "sample", now=moment)
    second = create_source_backup(source, backup_dir, "sample", now=moment)

    assert first.name == "sample_20261223_090053.py"
    assert second.name == "sample_20261223_090053_1.py"
    assert first.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
    assert second.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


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


def test_select_source_file_lists_top_level_python_files(tmp_path):
    (tmp_path / "b.py").write_text("", encoding="utf-8")
    (tmp_path / "a.py").write_text("", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("", encoding="utf-8")
    output = io.StringIO()

    selected = select_source_file(tmp_path, input_fn=lambda _: "1", output=output)

    assert selected == tmp_path / "a.py"
    assert "1. a.py" in output.getvalue()
    assert "2. b.py" in output.getvalue()


def test_select_source_file_rejects_invalid_number(tmp_path):
    (tmp_path / "sample.py").write_text("", encoding="utf-8")
    output = io.StringIO()

    selected = select_source_file(tmp_path, input_fn=lambda _: "9", output=output)

    assert selected is None
    assert "Invalid Python file selection." in output.getvalue()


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
    generation_dir.mkdir(parents=True, exist_ok=True)
    source = generation_dir / "sample.py"
    source.write_text("def value() -> int:\n    return 1\n", encoding="utf-8")
    return BuildRequest(
        project_root=tmp_path,
        generation_dir=generation_dir,
        config_file=generation_dir / "build.json",
        source_file=source,
        module="sample",
        mode=mode,
        output_root=tmp_path / "out",
    )


def test_copy_python_sources_skips_nuitka_artifacts(tmp_path):
    generated = tmp_path / "generated"
    (generated / "modules").mkdir(parents=True)
    (generated / "sample.py").write_text("ROOT\n", encoding="utf-8")
    (generated / "modules" / "_helper.py").write_text("HELPER\n", encoding="utf-8")
    for artifact in ("sample_rpc_server.build", "sample_rpc_server.dist", "sample_rpc_server.onefile-build", "__pycache__"):
        directory = generated / artifact
        directory.mkdir()
        (directory / "ignored.py").write_text("IGNORED\n", encoding="utf-8")
    output = tmp_path / "out"

    copied = copy_python_sources(generated, output)

    assert copied == 2
    assert (output / "sample.py").read_text(encoding="utf-8") == "ROOT\n"
    assert (output / "modules" / "_helper.py").read_text(encoding="utf-8") == "HELPER\n"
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


def test_refresh_stages_then_replaces_generated_tree_and_updates_output(tmp_path):
    request = _request(tmp_path)
    old_file = request.generation_dir / "sample" / "generated" / "python" / "stale.py"
    old_file.parent.mkdir(parents=True)
    old_file.write_text("STALE\n", encoding="utf-8")

    def run_build(command, **kwargs):
        output_index = command.index("--output-root") + 1
        staging_root = Path(command[output_index])
        python_dir = staging_root / "generated" / "python"
        csharp_dir = staging_root / "generated" / "csharp"
        python_dir.mkdir(parents=True)
        csharp_dir.mkdir(parents=True)
        (python_dir / "sample.py").write_text("NEW\n", encoding="utf-8")
        (csharp_dir / "SampleFunctions.cs").write_text("// generated\n", encoding="utf-8")
        return 0

    logger = FakeLogger(run_build)
    execute_build(request, logger)

    final_generated = request.generation_dir / "sample" / "generated"
    assert not old_file.exists()
    assert (final_generated / "python" / "sample.py").read_text(encoding="utf-8") == "NEW\n"
    assert (request.output_root / "sample.py").read_text(encoding="utf-8") == "NEW\n"
    assert logger.commands
    assert "--nuitka" not in logger.commands[0]


def test_compile_backup_uses_padded_filename_and_runs_dotnet(tmp_path):
    request = _request(tmp_path, mode="compile")

    def run_build(command, **kwargs):
        if any("build.generator" in part for part in command):
            output_index = command.index("--output-root") + 1
            staging_root = Path(command[output_index])
            python_dir = staging_root / "generated" / "python"
            csharp_dir = staging_root / "generated" / "csharp"
            python_dir.mkdir(parents=True)
            csharp_dir.mkdir(parents=True)
            (python_dir / "sample.py").write_text("NEW\n", encoding="utf-8")
        return 0

    logger = FakeLogger(run_build)
    execute_build(request, logger)

    backups = list((request.generation_dir / "bak").glob("sample_*.py"))
    assert len(backups) == 1
    assert backups[0].name.startswith("sample_20")
    assert "周三" not in backups[0].name
    assert any(command[0] == "dotnet" and command[1] == "build" for command in logger.commands)


def test_build_cli_reports_scan_location_without_traceback(tmp_path):
    source = tmp_path / "bad_module.py"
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
            "--source-file",
            str(source),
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
    assert "docstrings, imports, functions, and classes" in result.stderr