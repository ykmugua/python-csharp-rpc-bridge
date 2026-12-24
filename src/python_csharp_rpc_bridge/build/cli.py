"""Interactive build orchestration for the generation example."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Callable, TextIO
from uuid import uuid4

from .config import BuildConfig, BuildConfigError, load_build_config
from .discovery import discover_module_files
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
    project: str
    module_files: tuple[str, ...]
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
            f"[{stamp}] [build] project: {request.project}",
            f"[{stamp}] [build] module_files: {', '.join(request.module_files)}",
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


def create_project_backup(
    module_files: list[Path],
    generation_dir: Path,
    backup_dir: Path,
    project: str,
    *,
    now: datetime | None = None,
) -> Path:
    """Copy all project source modules into bak/<project>_<yyyyMMdd_HHmmss>[_N]/."""
    generation_dir = Path(generation_dir).resolve()
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    index = 0
    while True:
        suffix = "" if index == 0 else f"_{index}"
        candidate = backup_dir / f"{project}_{stamp}{suffix}"
        try:
            candidate.mkdir()
        except FileExistsError:
            index += 1
            continue
        try:
            for source_file in module_files:
                relative = Path(source_file).resolve().relative_to(generation_dir)
                destination = candidate / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_file, destination)
        except Exception:
            shutil.rmtree(candidate, ignore_errors=True)
            raise
        return candidate


def create_build_log_file(
    project_root: Path,
    project: str,
    *,
    now: datetime | None = None,
) -> tuple[Path, BinaryIO]:
    """Reserve logs/build/<yyyy-MM-dd>/build_<project>_<HH_mm_ss>[_N].log."""
    moment = now or datetime.now()
    day_dir = Path(project_root) / "logs" / "build" / moment.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)
    stem = f"build_{project}_{moment.strftime('%H_%M_%S')}"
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


_WINDOWS_LOCK_ERRORS = {5, 32}


def _is_windows_lock_error(exc: OSError) -> bool:
    return getattr(exc, "winerror", None) in _WINDOWS_LOCK_ERRORS


def _run_with_windows_lock_retry(
    operation: Callable[[], None],
    *,
    attempts: int = 15,
    delay_seconds: float = 0.2,
) -> None:
    """Run a filesystem operation, retrying transient Windows sharing violations."""
    for attempt in range(attempts):
        try:
            operation()
            return
        except OSError as exc:
            if not _is_windows_lock_error(exc) or attempt == attempts - 1:
                raise
            time.sleep(delay_seconds)


def _rename_with_retry(
    source: Path,
    destination: Path,
    *,
    attempts: int = 15,
    delay_seconds: float = 0.2,
) -> None:
    _run_with_windows_lock_retry(
        lambda: source.rename(destination),
        attempts=attempts,
        delay_seconds=delay_seconds,
    )


def _copy_file_with_retry(source: Path, destination: Path) -> None:
    temporary = destination.with_name(f".{destination.name}.tmp-{uuid4().hex}")
    try:
        _run_with_windows_lock_retry(lambda: shutil.copy2(source, temporary))
        _run_with_windows_lock_retry(lambda: os.replace(temporary, destination))
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _copy_directory_with_retry(source: Path, destination: Path) -> None:
    def copy() -> None:
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(source, destination)

    _run_with_windows_lock_retry(copy)


def _sync_directory_contents(source_root: Path, destination_root: Path) -> None:
    """Update destination_root in place so directory watchers keep valid handles."""
    destination_root.mkdir(parents=True, exist_ok=True)
    source_entries = list(source_root.rglob("*"))
    source_directories = sorted(
        (entry for entry in source_entries if entry.is_dir()),
        key=lambda entry: len(entry.parts),
    )
    source_files = sorted(entry for entry in source_entries if entry.is_file())

    for source_directory in source_directories:
        relative = source_directory.relative_to(source_root)
        destination_directory = destination_root / relative
        if destination_directory.exists() and not destination_directory.is_dir():
            _run_with_windows_lock_retry(lambda path=destination_directory: path.unlink())
        destination_directory.mkdir(parents=True, exist_ok=True)

    for source_file in source_files:
        relative = source_file.relative_to(source_root)
        destination_file = destination_root / relative
        destination_file.parent.mkdir(parents=True, exist_ok=True)
        if destination_file.is_dir():
            _run_with_windows_lock_retry(
                lambda path=destination_file: shutil.rmtree(path)
            )
        _copy_file_with_retry(source_file, destination_file)

    desired = {entry.relative_to(source_root) for entry in source_entries}
    destination_entries = sorted(
        destination_root.rglob("*"),
        key=lambda entry: len(entry.parts),
        reverse=True,
    )
    for destination_entry in destination_entries:
        relative = destination_entry.relative_to(destination_root)
        if relative in desired:
            continue
        if destination_entry.is_dir():
            _run_with_windows_lock_retry(lambda path=destination_entry: path.rmdir())
        else:
            _run_with_windows_lock_retry(lambda path=destination_entry: path.unlink())


def _replace_generated_directory_in_place(
    staged_generated: Path,
    final_generated: Path,
) -> None:
    backup = final_generated.with_name(f".{final_generated.name}.backup-{uuid4().hex}")
    try:
        _copy_directory_with_retry(final_generated, backup)
        _sync_directory_contents(staged_generated, final_generated)
    except Exception:
        if backup.exists():
            try:
                _sync_directory_contents(backup, final_generated)
            except OSError:
                pass
        raise
    finally:
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)


def _replacement_error(final_generated: Path, exc: Exception) -> BuildError:
    return BuildError(
        f"Failed to replace generated directory {final_generated}: {exc}\n"
        "The directory may be in use by an IDE, file scanner, or running backend. "
        "Close programs that are scanning or using it, then retry."
    )


def replace_generated_directory(staged_generated: Path, final_generated: Path) -> None:
    """Replace generated/ only after a complete staged generation succeeds."""
    if not staged_generated.is_dir():
        raise BuildError(f"Staged generated directory is missing: {staged_generated}")
    old_generated: Path | None = None
    try:
        if final_generated.exists():
            old_generated = final_generated.with_name(f".{final_generated.name}.old-{uuid4().hex}")
            try:
                _rename_with_retry(final_generated, old_generated)
            except OSError as exc:
                if _is_windows_lock_error(exc):
                    # IDEs such as VS Code can hold a read handle on generated
                    # subdirectories, which prevents renaming the parent. Update
                    # the files in place instead of requiring the editor to close.
                    _replace_generated_directory_in_place(staged_generated, final_generated)
                    return
                raise
        _rename_with_retry(staged_generated, final_generated)
    except Exception as exc:
        if old_generated is not None and old_generated.exists() and not final_generated.exists():
            try:
                _rename_with_retry(old_generated, final_generated)
            except OSError:
                pass
        raise _replacement_error(final_generated, exc) from exc
    if old_generated is not None:
        if old_generated.is_dir():
            shutil.rmtree(old_generated, ignore_errors=True)
        else:
            old_generated.unlink(missing_ok=True)


def copy_python_sources(generated_python: Path, output_root: Path) -> int:
    desired: set[Path] = set()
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
        desired.add(relative)
    if not desired:
        raise BuildError(f"No generated Python files were found under {generated_python}.")
    for existing in sorted(output_root.rglob("*.py"), reverse=True):
        relative = existing.relative_to(output_root)
        if relative not in desired:
            existing.unlink(missing_ok=True)
    return len(desired)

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


def select_build_project(
    config: BuildConfig,
    input_fn: Callable[[str], str] = input,
    output: TextIO | None = None,
) -> str | None:
    out = output or sys.stdout
    if config.use_project is not None and config.use_project in config.projects:
        return config.use_project
    if config.use_project is not None:
        print(
            f"Configured useProject {config.use_project!r} was not found in projectList; select a project.",
            file=out,
        )
    names = list(config.projects)
    print("Select build project:", file=out)
    for index, name in enumerate(names, start=1):
        project = config.projects[name]
        print(f"  {index}. {name} [{', '.join(project.module_files)}]", file=out)
    raw = _read_input(input_fn, "Select project by number: ")
    token = _first_token(raw)
    try:
        selected = int(token)
    except ValueError:
        selected = 0
    if not 1 <= selected <= len(names):
        print("Invalid build project selection.", file=out)
        return None
    return names[selected - 1]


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
    generation_dir = request.generation_dir.resolve()
    project = request.project
    project_root_dir = generation_dir / project
    final_generated = project_root_dir / "generated"
    output_root = request.output_root

    backup_path: Path | None = None
    if request.do_compile:
        try:
            discovered = discover_module_files(generation_dir, list(request.module_files))
        except ValueError as exc:
            raise BuildError(str(exc)) from exc
        try:
            backup_path = create_project_backup(
                [module["source_file"] for module in discovered],
                generation_dir,
                generation_dir / "bak",
                project,
            )
        except OSError as exc:
            raise BuildError(f"Failed to back up sources for {project}: {exc}") from exc
        logger.write(
            f"[{request.mode}] Backed up {len(discovered)} source module(s) to {backup_path}\n"
        )

    staging_root = project_root_dir / f".generated.staging-{uuid4().hex}"
    staging_generated = staging_root / "generated"
    try:
        logger.write(f"[{request.mode}] Refreshing generated sources for {project}...\n")
        env = os.environ.copy()
        env["SOURCE_DATE_EPOCH"] = "0"
        if request.do_pack:
            zig_dir = configure_zig(project_root / "toolchain", env)
            logger.write(f"[{request.mode}] Using Zig compiler: {zig_dir / 'zig.exe'}\n")

        command = [
            sys.executable,
            "-m",
            "python_csharp_rpc_bridge.build.generator",
            "--project",
            project,
            "--generation-dir",
            str(generation_dir),
            "--output-root",
            str(staging_root),
        ]
        for module_file in request.module_files:
            command.extend(["--module-file", module_file])
        if request.do_pack:
            command.extend(["--nuitka", "--nuitka-zig"])
        exit_code = logger.run(command, cwd=project_root, env=env)
        if exit_code != 0:
            raise BuildError(f"Source generation failed with exit code {exit_code}.")
        if request.do_pack:
            staged_exe = staging_generated / "python" / f"{project}_rpc.exe"
            if not staged_exe.is_file():
                raise BuildError(f"Packaging did not produce {staged_exe.name}.")
        replace_generated_directory(staging_generated, final_generated)
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root, ignore_errors=True)

    try:
        output_root.mkdir(parents=True, exist_ok=True)
        logger.write(f"[{request.mode}] Removing stale packaged executable...\n")
        (output_root / f"{project}_rpc.exe").unlink(missing_ok=True)
        logger.write(f"[{request.mode}] Updating Python source files in {output_root}...\n")
        copy_python_sources(final_generated / "python", output_root)
        meta_source = final_generated / "python" / "meta.json"
        if meta_source.is_file():
            _copy_file_with_retry(meta_source, output_root / "meta.json")
    except OSError as exc:
        raise BuildError(f"Failed to update output directory {output_root}: {exc}") from exc

    if request.do_compile:
        logger.write(f"[{request.mode}] Building .NET Framework 4.8 DLL: {project}.dll\n")
        dotnet_command = [
            "dotnet",
            "build",
            str(project_root / "src" / "csharp" / "ModulePlatform.csproj"),
            "-c",
            "Release",
            "-o",
            str(output_root),
            f"-p:PyfModuleName={project}",
            f"-p:PyfGeneratedDir={final_generated / 'csharp'}",
            f"-p:PyfBackendDir={output_root}",
        ]
        exit_code = logger.run(dotnet_command, cwd=project_root, env=os.environ.copy())
        if exit_code != 0:
            raise BuildError(f"dotnet build failed with exit code {exit_code}.")

    if request.do_pack:
        logger.write(f"[{request.mode}] Copying Zig/Nuitka packaged executable to {output_root}...\n")
        source_exe = final_generated / "python" / f"{project}_rpc.exe"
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
        config = load_build_config(config_file, project_root)
    except (OSError, BuildConfigError) as exc:
        print(str(exc), file=out)
        return 1

    project = select_build_project(config, input_fn=input_fn, output=out)
    if project is None:
        return 1
    project_config = config.projects[project]
    mode = select_build_mode(input_fn=input_fn, output=out)
    if mode is None:
        return 1
    output_root = select_output_root(list(project_config.output_roots), input_fn=input_fn, output=out)
    if output_root is None:
        return 1

    log_path, log_handle = create_build_log_file(project_root, project)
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
        project=project,
        module_files=project_config.module_files,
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