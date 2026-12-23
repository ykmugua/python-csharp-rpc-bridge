"""Interactive build orchestration for the generation example."""
from __future__ import annotations

import argparse
import keyword
import os
import shutil
import subprocess
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Callable, TextIO
from uuid import uuid4

from .config import BuildConfigError, read_output_roots
from .errors import ScanError

MODES = {
    "1": "refresh",
    "refresh": "refresh",
    "2": "compile",
    "compile": "compile",
    "3": "pack",
    "pack": "pack",
}


class BuildError(RuntimeError):
    """Raised for expected build failures that should not print a traceback."""


@dataclass(frozen=True)
class BuildRequest:
    project_root: Path
    generation_dir: Path
    config_file: Path
    source_file: Path
    module: str
    mode: str
    output_root: Path

    @property
    def do_compile(self) -> bool:
        return self.mode in {"compile", "pack"}

    @property
    def do_pack(self) -> bool:
        return self.mode == "pack"


def _timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read_input(input_fn: Callable[[str], str], prompt: str) -> str:
    try:
        return input_fn(prompt)
    except EOFError:
        return ""


def _first_token(value: str) -> str:
    parts = value.strip().split()
    return parts[0] if parts else ""


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


class BuildLogger:
    """Write build output to both the console and a per-build log file."""

    def __init__(self, path: Path, handle: BinaryIO, console: TextIO | None = None) -> None:
        self.path = path
        self._handle = handle
        self.console = console or sys.stdout

    def write(self, text: str) -> None:
        normalized = _normalize_newlines(text)
        self.console.write(normalized)
        self.console.flush()
        self._handle.write(normalized.replace("\n", "\r\n").encode("utf-8"))
        self._handle.flush()

    def write_header(self, request: BuildRequest) -> None:
        stamp = _timestamp()
        lines = [
            f"[{stamp}] [build] started",
            f"[{stamp}] [build] project_root: {request.project_root}",
            f"[{stamp}] [build] config_file: {request.config_file}",
            f"[{stamp}] [build] output_dir: {request.output_root}",
            f"[{stamp}] [build] source_file: {request.source_file}",
            f"[{stamp}] [build] module: {request.module}",
            f"[{stamp}] [build] mode: {request.mode}",
        ]
        self.write("\n".join(lines) + "\n")

    def write_raw(self, raw: bytes) -> None:
        text = _normalize_newlines(raw.decode("utf-8", errors="replace"))
        self.console.write(text)
        self.console.flush()
        self._handle.write(text.replace("\n", "\r\n").encode("utf-8"))
        self._handle.flush()

    def run(
        self,
        command: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> int:
        try:
            process = subprocess.Popen(
                command,
                cwd=cwd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
            )
        except FileNotFoundError as exc:
            raise BuildError(f"Required executable was not found: {command[0]}") from exc
        except OSError as exc:
            raise BuildError(f"Failed to start {command[0]}: {exc}") from exc
        assert process.stdout is not None
        with process.stdout:
            for line in iter(process.stdout.readline, b""):
                self.write_raw(line)
        return process.wait()

    def finish(self, exit_code: int) -> None:
        self.write(f"[{_timestamp()}] [build] exit_code: {exit_code}\n")
        self._handle.close()


def create_source_backup(
    source_file: Path,
    backup_dir: Path,
    module: str,
    *,
    now: datetime | None = None,
) -> Path:
    """Copy the selected source to bak/<module>_<yyyyMMdd_HHmmss>[_N].py."""
    source_file = Path(source_file)
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    index = 0
    while True:
        suffix = "" if index == 0 else f"_{index}"
        candidate = backup_dir / f"{module}_{stamp}{suffix}.py"
        try:
            with candidate.open("xb") as destination, source_file.open("rb") as source:
                shutil.copyfileobj(source, destination)
        except FileExistsError:
            index += 1
            continue
        except Exception:
            candidate.unlink(missing_ok=True)
            raise
        return candidate


def create_build_log_file(
    project_root: Path,
    module: str,
    *,
    now: datetime | None = None,
) -> tuple[Path, BinaryIO]:
    """Reserve logs/build/<yyyy-MM-dd>/build_<module>_<HH_mm_ss>[_N].log."""
    moment = now or datetime.now()
    day_dir = Path(project_root) / "logs" / "build" / moment.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)
    stem = f"build_{module}_{moment.strftime('%H_%M_%S')}"
    index = 0
    while True:
        suffix = "" if index == 0 else f"_{index}"
        candidate = day_dir / f"{stem}{suffix}.log"
        try:
            return candidate, candidate.open("xb")
        except FileExistsError:
            index += 1


def write_log_pointer(pointer: Path, log_path: Path) -> None:
    """Write the current build log path for the launcher's final log replay."""
    pointer = Path(pointer)
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text(f"{Path(log_path).resolve()}\n", encoding="utf-8")


def replace_generated_directory(staged_generated: Path, final_generated: Path) -> None:
    """Replace generated/ only after a complete staged generation succeeds."""
    if not staged_generated.is_dir():
        raise BuildError(f"Staged generated directory is missing: {staged_generated}")
    old_generated: Path | None = None
    if final_generated.exists():
        old_generated = final_generated.with_name(f".{final_generated.name}.old-{uuid4().hex}")
        final_generated.rename(old_generated)
    try:
        staged_generated.rename(final_generated)
    except Exception as exc:
        if old_generated is not None and old_generated.exists() and not final_generated.exists():
            old_generated.rename(final_generated)
        raise BuildError(f"Failed to replace generated directory: {exc}") from exc
    if old_generated is not None:
        if old_generated.is_dir():
            shutil.rmtree(old_generated, ignore_errors=True)
        else:
            old_generated.unlink(missing_ok=True)


def copy_python_sources(generated_python: Path, output_root: Path) -> int:
    copied = 0
    for source in sorted(generated_python.rglob("*.py")):
        relative = source.relative_to(generated_python)
        if any(
            part == "__pycache__" or part.endswith((".build", ".dist", ".onefile-build"))
            for part in relative.parts[:-1]
        ):
            continue
        destination = output_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied += 1
    if copied == 0:
        raise BuildError(f"No generated Python files were found under {generated_python}.")
    return copied


def configure_zig(toolchain_root: Path, env: dict[str, str]) -> Path:
    candidates = sorted(
        (
            candidate / "zig.exe"
            for candidate in toolchain_root.glob("zig-*")
            if candidate.is_dir() and (candidate / "zig.exe").is_file()
        ),
        key=lambda path: str(path).casefold(),
    )
    if not candidates:
        raise BuildError(
            f"No Zig compiler was found under {toolchain_root}\\zig-*.\n"
            "Expected a path such as toolchain\\zig-x86_64-windows-version\\zig.exe."
        )
    if len(candidates) != 1:
        raise BuildError(
            f"Found {len(candidates)} Zig compilers. Keep only one version under {toolchain_root}."
        )
    zig_dir = candidates[0].parent
    env["PATH"] = str(zig_dir) + os.pathsep + env.get("PATH", "")
    if shutil.which("zig.exe", path=env["PATH"]) is None:
        raise BuildError("Zig was not available on PATH after configuration.")
    return zig_dir


def select_source_file(
    generation_dir: Path,
    input_fn: Callable[[str], str] = input,
    output: TextIO | None = None,
) -> Path | None:
    out = output or sys.stdout
    files = sorted(
        (path for path in Path(generation_dir).iterdir() if path.is_file() and path.suffix.lower() == ".py"),
        key=lambda path: path.name.casefold(),
    )
    print(f"Python files in {generation_dir}:", file=out)
    if not files:
        print("No Python source files were found beside this build entry.", file=out)
        return None
    for index, source in enumerate(files, start=1):
        print(f"  {index}. {source.name}", file=out)
    raw = _read_input(input_fn, "Select a Python file by number: ")
    token = _first_token(raw)
    try:
        selected = int(token)
    except ValueError:
        selected = 0
    if not 1 <= selected <= len(files):
        print("Invalid Python file selection.", file=out)
        return None
    return files[selected - 1]


def select_build_mode(
    input_fn: Callable[[str], str] = input,
    output: TextIO | None = None,
) -> str | None:
    out = output or sys.stdout
    print("", file=out)
    print("Select build mode:", file=out)
    print("  1 / refresh - regenerate sources, update Python files in the selected output root, remove packaged exe", file=out)
    print("  2 / compile - refresh + rebuild the C# DLL", file=out)
    print("  3 / pack    - compile + package the Python backend with Nuitka/Zig", file=out)
    raw = _read_input(input_fn, "Select mode (1/2/3 or refresh/compile/pack): ")
    mode = MODES.get(_first_token(raw).lower())
    if mode is None:
        print("Invalid build mode selection.", file=out)
        return None
    return mode


def select_output_root(
    roots: list[str],
    input_fn: Callable[[str], str] = input,
    output: TextIO | None = None,
) -> Path | None:
    out = output or sys.stdout
    if len(roots) == 1:
        return Path(roots[0])
    print("", file=out)
    print("Select output root:", file=out)
    for index, root in enumerate(roots, start=1):
        print(f"  {index}. {root}", file=out)
    raw = _read_input(input_fn, "Select output root by number: ")
    token = _first_token(raw)
    try:
        selected = int(token)
    except ValueError:
        selected = 0
    if not 1 <= selected <= len(roots):
        print("Invalid output root selection.", file=out)
        return None
    return Path(roots[selected - 1])

def execute_build(request: BuildRequest, logger: BuildLogger) -> None:
    project_root = request.project_root.resolve()
    source_file = request.source_file.resolve()
    generation_dir = request.generation_dir.resolve()
    module_root = generation_dir / request.module
    final_generated = module_root / "generated"
    output_root = request.output_root

    if not source_file.is_file():
        raise BuildError(f"Missing business source file: {source_file}")
    if not request.module.isidentifier() or keyword.iskeyword(request.module):
        raise BuildError(f"Source file name is not a valid Python module name: {source_file.name}")

    module_root.mkdir(parents=True, exist_ok=True)
    backup_path: Path | None = None
    if request.do_compile:
        try:
            backup_path = create_source_backup(source_file, generation_dir / "bak", request.module)
        except OSError as exc:
            raise BuildError(f"Failed to back up {source_file}: {exc}") from exc
        logger.write(f"[{request.mode}] Backed up source to {backup_path}\n")

    logger.write(f"[{request.mode}] Refreshing generated sources for {request.module}...\n")

    env = os.environ.copy()
    env["SOURCE_DATE_EPOCH"] = "0"
    if request.do_pack:
        zig_dir = configure_zig(project_root / "toolchain", env)
        logger.write(f"[{request.mode}] Using Zig compiler: {zig_dir / 'zig.exe'}\n")

    staging_root = module_root / f".generated.staging-{uuid4().hex}"
    staging_generated = staging_root / "generated"
    try:
        command = [
            sys.executable,
            "-m",
            "python_csharp_rpc_bridge.build.generator",
            "--source-file",
            str(source_file),
            "--output-root",
            str(staging_root),
        ]
        if request.do_pack:
            command.extend(["--nuitka", "--nuitka-zig"])
        exit_code = logger.run(command, cwd=project_root, env=env)
        if exit_code != 0:
            raise BuildError(f"Source generation failed with exit code {exit_code}.")
        if request.do_pack:
            staged_exe = staging_generated / "python" / f"{request.module}_rpc.exe"
            if not staged_exe.is_file():
                raise BuildError(f"Packaging did not produce {staged_exe.name}.")
        replace_generated_directory(staging_generated, final_generated)
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root, ignore_errors=True)

    try:
        output_root.mkdir(parents=True, exist_ok=True)
        logger.write(f"[{request.mode}] Removing stale packaged executable...\n")
        (output_root / f"{request.module}_rpc.exe").unlink(missing_ok=True)
        logger.write(f"[{request.mode}] Updating Python source files in {output_root}...\n")
        copy_python_sources(final_generated / "python", output_root)
    except OSError as exc:
        raise BuildError(f"Failed to update output directory {output_root}: {exc}") from exc

    if request.do_compile:
        logger.write(f"[{request.mode}] Building .NET Framework 4.8 DLL: {request.module}.dll\n")
        dotnet_command = [
            "dotnet",
            "build",
            str(project_root / "src" / "csharp" / "ModulePlatform.csproj"),
            "-c",
            "Release",
            "-o",
            str(output_root),
            f"-p:PyfModuleName={request.module}",
            f"-p:PyfGeneratedDir={final_generated / 'csharp'}",
            f"-p:PyfBackendDir={output_root}",
        ]
        exit_code = logger.run(dotnet_command, cwd=project_root, env=os.environ.copy())
        if exit_code != 0:
            raise BuildError(f"dotnet build failed with exit code {exit_code}.")

    if request.do_pack:
        logger.write(f"[{request.mode}] Copying Zig/Nuitka packaged executable to {output_root}...\n")
        source_exe = final_generated / "python" / f"{request.module}_rpc.exe"
        if not source_exe.is_file():
            raise BuildError(f"Packaged executable is missing: {source_exe}")
        try:
            shutil.copy2(source_exe, output_root / source_exe.name)
        except OSError as exc:
            raise BuildError(f"Failed to copy packaged executable to {output_root}: {exc}") from exc

    logger.write("\n")
    logger.write(f"Build completed successfully ({request.mode}).\n")
    logger.write(f"Generated sources: {final_generated}\n")
    logger.write(f"Build output:      {output_root}\n")
    if backup_path is not None:
        logger.write(f"Source backup:     {backup_path}\n")


def run_cli(
    project_root: Path,
    generation_dir: Path,
    *,
    input_fn: Callable[[str], str] = input,
    output: TextIO | None = None,
    log_pointer: Path | None = None,
) -> int:
    out = output or sys.stdout
    project_root = Path(project_root).resolve()
    generation_dir = Path(generation_dir).resolve()
    csproj = project_root / "src" / "csharp" / "ModulePlatform.csproj"
    if not csproj.is_file():
        print(
            "[RPC-BUILD-ENV] Cannot locate the project root. Set RPC_PROJECT_ROOT or run setup.ps1.",
            file=out,
        )
        return 1

    config_file = generation_dir / "build.json"
    if not config_file.is_file():
        print("[RPC-BUILD-CONFIG] build.json is required next to the build entry.", file=out)
        return 1
    try:
        roots = read_output_roots(config_file, project_root)
    except (OSError, BuildConfigError) as exc:
        print(str(exc), file=out)
        return 1

    source_file = select_source_file(generation_dir, input_fn=input_fn, output=out)
    if source_file is None:
        return 1
    mode = select_build_mode(input_fn=input_fn, output=out)
    if mode is None:
        return 1
    output_root = select_output_root(roots, input_fn=input_fn, output=out)
    if output_root is None:
        return 1

    module = source_file.stem
    if not module.isidentifier() or keyword.iskeyword(module):
        print(f"Source file name is not a valid Python module name: {source_file.name}", file=out)
        return 1

    log_path, log_handle = create_build_log_file(project_root, module)
    if log_pointer is not None:
        try:
            write_log_pointer(log_pointer, log_path)
        except OSError as exc:
            print(f"[RPC-BUILD-LOG] Unable to write log pointer: {exc}", file=out)
    logger = BuildLogger(log_path, log_handle, out)
    request = BuildRequest(
        project_root=project_root,
        generation_dir=generation_dir,
        config_file=config_file,
        source_file=source_file,
        module=module,
        mode=mode,
        output_root=output_root,
    )
    logger.write_header(request)

    exit_code = 0
    try:
        execute_build(request, logger)
    except ScanError as exc:
        logger.write(f"\n{exc}\n")
        exit_code = 1
    except (BuildError, OSError) as exc:
        logger.write(f"\n[build] failed: {exc}\n")
        exit_code = 1
    except KeyboardInterrupt:
        logger.write("\nBuild interrupted.\n")
        exit_code = 130
    except Exception:
        logger.write("\n" + traceback.format_exc())
        exit_code = 1
    finally:
        if exit_code:
            logger.write("Build failed. Review the error messages above.\n")
        logger.finish(exit_code)

    print(f"Build log: {log_path}", file=out)
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the generation example with a Python orchestration workflow.")
    parser.add_argument("--project-root", type=Path, help="Repository root (defaults to RPC_PROJECT_ROOT).")
    parser.add_argument("--generation-dir", type=Path, help="Directory containing build.json and source modules.")
    parser.add_argument("--log-pointer", type=Path, help="File receiving the final build log path.")
    args = parser.parse_args(argv)

    env_root = os.environ.get("RPC_PROJECT_ROOT")
    project_root = args.project_root or (Path(env_root) if env_root else Path(__file__).resolve().parents[3])
    project_root = project_root.resolve()
    generation_dir = args.generation_dir or project_root / "examples" / "generation"
    return run_cli(project_root, generation_dir, log_pointer=args.log_pointer)


if __name__ == "__main__":
    raise SystemExit(main())