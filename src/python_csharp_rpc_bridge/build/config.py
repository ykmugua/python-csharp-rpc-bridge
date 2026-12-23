from __future__ import annotations

import argparse
import json
import keyword
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

PROJECT_ROOT_TOKEN = "%RPC_PROJECT_ROOT%"
PROJECT_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class BuildConfigError(ValueError):
    """Raised when build.json is missing or contains invalid project settings."""


@dataclass(frozen=True)
class ProjectConfig:
    name: str
    module_files: tuple[str, ...]
    output_roots: tuple[str, ...]


@dataclass(frozen=True)
class BuildConfig:
    use_project: str | None
    projects: dict[str, ProjectConfig]


def _expand_project_root(value: str, project_root: str | Path | None) -> str:
    if PROJECT_ROOT_TOKEN.lower() not in value.lower():
        return value

    root_value = os.environ.get("RPC_PROJECT_ROOT", "") if project_root is None else str(project_root)
    root_value = root_value.strip()
    if not root_value:
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] {PROJECT_ROOT_TOKEN} cannot be resolved; "
            "pass --project-root or set RPC_PROJECT_ROOT."
        )
    root = PureWindowsPath(root_value)
    if not root.is_absolute():
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] project root for {PROJECT_ROOT_TOKEN} must be an absolute path: {root_value}"
        )
    return re.sub(
        re.escape(PROJECT_ROOT_TOKEN),
        lambda _match: str(root),
        value,
        flags=re.IGNORECASE,
    )


def _load_config(config_file: Path) -> dict:
    try:
        data = json.loads(config_file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise BuildConfigError(f"[RPC-BUILD-CONFIG] build.json is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise BuildConfigError("[RPC-BUILD-CONFIG] build.json must contain a JSON object.")
    return data


def _normalize_module_files(project_name: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].useModuleFilesList must be an array of relative paths or globs."
        )
    normalized: list[str] = []
    seen: set[str] = set()
    for entry in value:
        if not isinstance(entry, str):
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].useModuleFilesList entries must be strings."
            )
        raw = entry.strip()
        path = Path(raw)
        if not raw or not path.parts or path.is_absolute() or ".." in path.parts:
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].useModuleFilesList must contain "
                f"relative paths or globs inside the generation directory: {entry!r}"
            )
        normalized_entry = path.as_posix()
        key = normalized_entry.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(normalized_entry)
    if not normalized:
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].useModuleFilesList requires at least one entry."
        )
    return tuple(normalized)


def _normalize_output_paths(
    project_name: str,
    value: object,
    project_root: str | Path | None,
) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].outputPathList must be an array of absolute paths."
        )
    roots: list[str] = []
    seen: set[str] = set()
    for entry in value:
        if not isinstance(entry, str):
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].outputPathList entries must be strings."
            )
        raw = entry.strip()
        if not raw:
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].outputPathList entries must be non-empty strings."
            )
        expanded = _expand_project_root(raw, project_root)
        path = PureWindowsPath(expanded)
        if not path.is_absolute():
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].outputPathList must contain absolute paths: {raw}"
            )
        normalized = str(path)
        key = normalized.casefold()
        if key in seen:
            continue
        seen.add(key)
        roots.append(normalized)
    if not roots:
        raise BuildConfigError(
            f"[RPC-BUILD-CONFIG] projectList[{project_name!r}].outputPathList requires at least one absolute path."
        )
    return tuple(roots)


def load_build_config(
    config_file: Path,
    project_root: str | Path | None = None,
) -> BuildConfig:
    """Load and validate the projectList configuration from build.json."""
    data = _load_config(config_file)
    project_list = data.get("projectList")
    if not isinstance(project_list, list):
        raise BuildConfigError(
            "[RPC-BUILD-CONFIG] projectList must be an array of project settings."
        )
    if not project_list:
        raise BuildConfigError("[RPC-BUILD-CONFIG] projectList requires at least one project.")

    projects: dict[str, ProjectConfig] = {}
    seen_names: set[str] = set()
    for index, item in enumerate(project_list):
        if not isinstance(item, dict):
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{index}] must be a JSON object."
            )
        raw_name = item.get("projectName")
        if not isinstance(raw_name, str):
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{index}].projectName must be a string."
            )
        name = raw_name.strip()
        if not PROJECT_NAME_RE.fullmatch(name) or keyword.iskeyword(name):
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectName must be a valid Python identifier: {raw_name!r}"
            )
        key = name.casefold()
        if key in seen_names:
            raise BuildConfigError(f"[RPC-BUILD-CONFIG] duplicate projectName: {name!r}")
        if "useModuleFilesList" not in item:
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{name!r}].useModuleFilesList is required."
            )
        if "outputPathList" not in item:
            raise BuildConfigError(
                f"[RPC-BUILD-CONFIG] projectList[{name!r}].outputPathList is required."
            )
        projects[name] = ProjectConfig(
            name=name,
            module_files=_normalize_module_files(name, item["useModuleFilesList"]),
            output_roots=_normalize_output_paths(name, item["outputPathList"], project_root),
        )
        seen_names.add(key)

    raw_use_project = data.get("useProject")
    if raw_use_project is None:
        use_project = None
    elif not isinstance(raw_use_project, str):
        raise BuildConfigError("[RPC-BUILD-CONFIG] useProject must be a project name string or null.")
    else:
        use_project = raw_use_project.strip() or None
    return BuildConfig(use_project=use_project, projects=projects)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and print projects from build.json.")
    parser.add_argument("config_file", type=Path)
    parser.add_argument(
        "--project-root",
        type=Path,
        help="Project root used to expand %%RPC_PROJECT_ROOT%% (defaults to the RPC_PROJECT_ROOT environment variable).",
    )
    args = parser.parse_args(argv)
    try:
        config = load_build_config(args.config_file, args.project_root)
    except (OSError, BuildConfigError) as error:
        print(str(error), file=sys.stderr)
        return 1
    for project in config.projects.values():
        print(project.name)
        for root in project.output_roots:
            print(f"  {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
