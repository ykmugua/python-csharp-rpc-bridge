import json
import subprocess
import sys
from pathlib import Path

from python_csharp_rpc_bridge import log_debug, log_error, log_info, log_warn
from python_csharp_rpc_bridge.runtime_log import reset_log_context, set_log_context


def test_business_logging_helpers_emit_structured_json_lines(capsys, monkeypatch):
    monkeypatch.setenv("PYF_LOG_LEVEL", "DEBUG")
    token = set_log_context(request_id=17, method="run", module="sample")
    try:
        log_debug("debug message", count=1)
        log_info("info message", count=2)
        log_warn("warn message", count=3)
        log_error("error message", count=4)
    finally:
        reset_log_context(token)

    lines = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert [line["level"] for line in lines] == ["DEBUG", "INFO", "WARN", "ERROR"]
    assert all(line["event"] == "business_log" for line in lines)
    assert all(line["source"] == "business" for line in lines)
    assert all(line["request_id"] == 17 and line["method"] == "run" and line["module"] == "sample" for line in lines)
    assert lines[1]["message"] == "info message"
    assert lines[1]["fields"] == {"count": 2}


def test_business_logging_respects_pyf_log_level(capsys, monkeypatch):
    monkeypatch.setenv("PYF_LOG_LEVEL", "WARN")
    log_info("hidden")
    log_warn("visible")

    output = capsys.readouterr().err
    assert "hidden" not in output
    assert "visible" in output


def test_business_logging_does_not_throw_for_unserializable_fields(capsys, monkeypatch):
    monkeypatch.setenv("PYF_LOG_LEVEL", "INFO")
    log_info("object", value=object())

    line = json.loads(capsys.readouterr().err.strip())
    assert line["message"] == "object"
    assert line["fields"]["value"].startswith("<object object at ")


def test_tee_log_writes_headers_output_and_exit_code(tmp_path):
    log_file = tmp_path / "logs" / "2026-12-21" / "build_sample.log"
    command = [
        sys.executable,
        "-m",
        "python_csharp_rpc_bridge.build_tools.tee_log",
        "--log-file",
        str(log_file),
        "--project-root",
        str(tmp_path),
        "--config-file",
        str(tmp_path / "build.json"),
        "--output-dir",
        str(tmp_path / "out"),
        "--source-file",
        str(tmp_path / "sample.py"),
        "--module-name",
        "sample",
        "--build-mode",
        "refresh",
        "--",
        sys.executable,
        "-c",
        "import sys; print('hello stdout'); print('hello stderr', file=sys.stderr); sys.exit(3)",
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 3
    assert "hello stdout" in result.stdout
    assert "hello stderr" in result.stdout
    log_text = log_file.read_text(encoding="utf-8")
    assert "started" in log_text
    assert "module: sample" in log_text
    assert "mode: refresh" in log_text
    assert "hello stdout" in log_text
    assert "hello stderr" in log_text
    assert "exit_code: 3" in log_text
