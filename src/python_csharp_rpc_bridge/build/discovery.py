from __future__ import annotations

import keyword
import shutil
from pathlib import Path

from .scanner import scan_module

SKIPPED_DIRECTORIES = {"__pycache__", "generated", "bak"}


def upper_first(name: str) -> str:
    return name[0].upper() + name[1:] if name else name


def module_namespace(file_stem: str) -> str:
    return f"Py.{upper_first(file_stem)}"


def _check_package_chain(generation_dir: Path, directory: Path) -> None:
    candidate = directory.resolve()
    root = generation_dir.resolve()
    if not candidate.is_relative_to(root):
        raise ValueError(f"[RPC-SCAN-PROJECT] Module file is outside the generation directory: {directory}")
    relative = candidate.relative_to(root)
    for index in range(1, len(relative.parts) + 1):
        package = root.joinpath(*relative.parts[:index])
        if not (package / "__init__.py").is_file():
            raise ValueError(
                f"[RPC-SCAN-PROJECT] Package directory must contain __init__.py for Python imports: {package}"
            )


def _is_skipped_path(relative: Path) -> bool:
    for part in relative.parts[:-1]:
        if part.startswith(".") or part.startswith("_") or part in SKIPPED_DIRECTORIES:
            return True
    name = relative.name
    return (
        name == "__init__.py"
        or name.startswith("_")
        or not name.endswith(".py")
    )


def discover_module_files(generation_dir: Path, module_files: list[str]) -> list[dict]:
    """Expand useModuleFilesList entries into importable RPC module files."""
    generation_dir = Path(generation_dir).resolve()
    discovered: list[dict] = []
    seen_files: set[Path] = set()
    seen_stems: dict[str, Path] = {}
    seen_namespaces: dict[str, Path] = {}

    for pattern in module_files:
        try:
            matches = sorted(generation_dir.glob(pattern), key=lambda path: path.as_posix().casefold())
        except (ValueError, OSError) as exc:
            raise ValueError(f"[RPC-SCAN-PROJECT] Invalid module file pattern {pattern!r}: {exc}") from exc
        matched_files = [path for path in matches if path.is_file() and path.suffix.lower() == ".py"]
        if not matched_files:
            raise ValueError(
                f"[RPC-SCAN-PROJECT] Module file pattern matched no Python files: {pattern!r}"
            )
        for file_path in matched_files:
            resolved = file_path.resolve()
            relative = resolved.relative_to(generation_dir)
            if _is_skipped_path(relative):
                continue
            if resolved in seen_files:
                continue
            seen_files.add(resolved)
            stem = resolved.stem
            if not stem.isidentifier() or keyword.iskeyword(stem):
                raise ValueError(
                    f"[RPC-SCAN-PROJECT] Module file name is not a valid Python identifier: {resolved}"
                )
            _check_package_chain(generation_dir, resolved.parent)

            previous = seen_stems.get(stem.casefold())
            if previous is not None:
                raise ValueError(
                    f"[RPC-SCAN-PROJECT] Module file names must be unique within a project: "
                    f"{previous} and {resolved} both use {stem!r}"
                )
            seen_stems[stem.casefold()] = resolved
            namespace = module_namespace(stem)
            previous_namespace = seen_namespaces.get(namespace.casefold())
            if previous_namespace is not None:
                raise ValueError(
                    f"[RPC-SCAN-PROJECT] Generated namespace collision: "
                    f"{previous_namespace} and {resolved} both map to {namespace!r}"
                )
            seen_namespaces[namespace.casefold()] = resolved
            discovered.append(
                {
                    "name": stem,
                    "python_module": ".".join(relative.with_suffix("").parts),
                    "namespace": namespace,
                    "source_file": resolved,
                    "relative_path": relative,
                }
            )

    if not discovered:
        raise ValueError("[RPC-SCAN-PROJECT] No RPC modules were matched by useModuleFilesList.")
    return sorted(discovered, key=lambda item: item["python_module"].casefold())


def scan_project(generation_dir: Path, module_files: list[str]) -> list[dict]:
    """Discover and scan all RPC modules belonging to one project."""
    modules = []
    matched = discover_module_files(generation_dir, module_files)
    for discovered in matched:
        scanned = scan_module(discovered["source_file"])
        if not scanned["functions"] and not scanned["classes"]:
            continue
        modules.append({**discovered, **scanned})
    if not modules:
        raise ValueError("[RPC-SCAN-PROJECT] No public functions or classes were found in the matched modules.")
    return modules, matched


def copy_project_modules(
    generation_dir: Path,
    modules: list[dict],
    output_dir: Path,
) -> list[Path]:
    """Copy selected modules and their package __init__.py chains into the backend."""
    generation_dir = Path(generation_dir).resolve()
    output_dir = Path(output_dir).resolve()
    copied: list[Path] = []
    seen: set[Path] = set()

    for module in modules:
        source = Path(module["source_file"]).resolve()
        relative = source.relative_to(generation_dir)
        package_directories = [
            generation_dir.joinpath(*relative.parts[:index])
            for index in range(1, len(relative.parts))
        ]
        for package_directory in package_directories:
            init_file = package_directory / "__init__.py"
            if not init_file.is_file():
                continue
            init_relative = init_file.relative_to(generation_dir)
            destination = output_dir / init_relative
            if destination in seen:
                continue
            seen.add(destination)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(init_file, destination)
            copied.append(destination)
        destination = output_dir / relative
        if destination in seen:
            continue
        seen.add(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        copied.append(destination)
    return copied
