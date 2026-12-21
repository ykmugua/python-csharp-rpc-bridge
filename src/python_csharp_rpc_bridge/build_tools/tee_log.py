"""Run a build command, teeing its merged output to the console and a daily build log."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def _timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _header_lines(args: argparse.Namespace) -> list[str]:
    fields = [
        ("project_root", args.project_root),
        ("config_file", args.config_file),
        ("output_dir", args.output_dir),
        ("source_file", args.source_file),
        ("module", args.module_name),
        ("mode", args.build_mode),
    ]
    lines = [f"[{_timestamp()}] [build] started"]
    for key, value in fields:
        if value:
            lines.append(f"[{_timestamp()}] [build] {key}: {value}")
    return lines


def _prepare_command(command: list[str]) -> list[str]:
    if not command:
        raise ValueError("No command was provided after --.")
    executable = Path(command[0])
    if os.name == "nt" and executable.suffix.lower() in {".bat", ".cmd"}:
        comspec = os.environ.get("ComSpec", "cmd.exe")
        return [comspec, "/d", "/c", *command]
    return command


def run(args: argparse.Namespace) -> int:
    command = _prepare_command(args.command)
    log_path = Path(args.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("ab") as log_file:
        header = "\n".join(_header_lines(args)) + "\n"
        log_file.write(header.encode("utf-8"))
        log_file.flush()
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
            )
        except Exception as exc:
            message = f"[{_timestamp()}] [build] failed to start command: {exc}\n"
            log_file.write(message.encode("utf-8"))
            log_file.flush()
            sys.stderr.write(message)
            return 1
        try:
            assert process.stdout is not None
            for line in iter(process.stdout.readline, b""):
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
                log_file.write(line)
                log_file.flush()
            exit_code = process.wait()
        finally:
            if process.stdout is not None:
                process.stdout.close()
        footer = f"[{_timestamp()}] [build] exit_code: {exit_code}\n"
        log_file.write(footer.encode("utf-8"))
        log_file.flush()
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-file", required=True)
    parser.add_argument("--project-root")
    parser.add_argument("--config-file")
    parser.add_argument("--output-dir")
    parser.add_argument("--source-file")
    parser.add_argument("--module-name")
    parser.add_argument("--build-mode")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
