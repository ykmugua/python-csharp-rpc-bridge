from __future__ import annotations

import json
import sys
from pathlib import Path, PureWindowsPath


class BuildConfigError(ValueError):
    """Raised when build.json does not contain usable output roots."""


def read_output_roots(config_file: Path) -> list[str]:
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
        path = PureWindowsPath(raw)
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
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m python_csharp_rpc_bridge.build.config <build.json>", file=sys.stderr)
        return 2
    try:
        roots = read_output_roots(Path(args[0]))
    except (OSError, BuildConfigError) as error:
        print(str(error), file=sys.stderr)
        return 1
    for root in roots:
        print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
