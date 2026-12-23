from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path, PureWindowsPath

PROJECT_ROOT_TOKEN = "%RPC_PROJECT_ROOT%"


class BuildConfigError(ValueError):
    """Raised when build.json does not contain usable output roots."""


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


def read_output_roots(
    config_file: Path,
    project_root: str | Path | None = None,
) -> list[str]:
    """Return the validated, de-duplicated absolute output roots from build.json."""
    try:
        data = json.loads(config_file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise BuildConfigError(f"[RPC-BUILD-CONFIG] build.json is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise BuildConfigError("[RPC-BUILD-CONFIG] build.json must contain a JSON object.")

    value = data.get("outputRoot")
    if isinstance(value, str):
        entries: list[object] = [value]
    elif isinstance(value, list):
        entries = value
    elif value is None:
        entries = []
    else:
        raise BuildConfigError(
            "[RPC-BUILD-CONFIG] outputRoot must be an absolute path string or an array of absolute path strings."
        )

    roots: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, str):
            raise BuildConfigError("[RPC-BUILD-CONFIG] outputRoot entries must be strings.")
        raw = entry.strip()
        if not raw:
            raise BuildConfigError("[RPC-BUILD-CONFIG] outputRoot entries must be non-empty strings.")
        expanded = _expand_project_root(raw, project_root)
        path = PureWindowsPath(expanded)
        if not path.is_absolute():
            raise BuildConfigError(f"[RPC-BUILD-CONFIG] outputRoot must be an absolute path: {raw}")
        normalized = str(path)
        key = normalized.casefold()
        if key in seen:
            continue
        seen.add(key)
        roots.append(normalized)

    if not roots:
        raise BuildConfigError("[RPC-BUILD-CONFIG] outputRoot requires at least one absolute path.")
    return roots


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and print output roots from build.json.")
    parser.add_argument("config_file", type=Path)
    parser.add_argument(
        "--project-root",
        type=Path,
        help="Project root used to expand %%RPC_PROJECT_ROOT%% (defaults to the RPC_PROJECT_ROOT environment variable).",
    )
    args = parser.parse_args(argv)
    try:
        roots = read_output_roots(args.config_file, args.project_root)
    except (OSError, BuildConfigError) as error:
        print(str(error), file=sys.stderr)
        return 1
    for root in roots:
        print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())