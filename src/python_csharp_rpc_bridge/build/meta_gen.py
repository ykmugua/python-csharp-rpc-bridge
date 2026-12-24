from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def _params(params: list[dict]) -> list[dict]:
    return [
        {
            "name": p["name"],
            "annotation": p["annotation"],
            "direction": p.get("direction", "in"),
            "has_default": p["has_default"],
            "default": p["default"],
        }
        for p in params
    ]


def _built_at() -> str:
    source_date_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if source_date_epoch is not None:
        try:
            return datetime.fromtimestamp(int(source_date_epoch), timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("SOURCE_DATE_EPOCH must be a valid Unix timestamp") from exc
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_meta(project: str, exe_name: str, scanned_modules: list[dict], out_dir: Path) -> dict:
    meta = {
        "project": project,
        "exe_name": exe_name,
        "built_at": _built_at(),
        "modules": [
            {
                "name": module["name"],
                "python_module": module["python_module"],
                "namespace": module["namespace"],
                "source_hash": module["source_hash"],
                "doc": module.get("doc", ""),
                "functions": [
                    {
                        "name": f["name"],
                        "params": _params(f["params"]),
                        "return_annotation": f["return_annotation"],
                        "doc": f["doc"],
                    }
                    for f in module["functions"]
                ],
                "classes": [
                    {
                        "name": c["name"],
                        "init_params": _params(c["init_params"]),
                        "fields": [
                            {
                                "name": field["name"],
                                "annotation": field["annotation"],
                                "writable": field["writable"],
                            }
                            for field in c.get("fields", [])
                        ],
                        "methods": [
                            {
                                "name": m["name"],
                                "params": _params(m["params"]),
                                "return_annotation": m["return_annotation"],
                                "doc": m["doc"],
                            }
                            for m in c["methods"]
                        ],
                    }
                    for c in module["classes"]
                ],
                "dtos": [
                    {
                        "name": dto["name"],
                        "init_params": _params(dto["init_params"]),
                        "fields": [
                            {
                                "name": field["name"],
                                "annotation": field["annotation"],
                                "writable": field["writable"],
                            }
                            for field in dto.get("fields", [])
                        ],
                    }
                    for dto in module.get("dtos", [])
                ],
            }
            for module in scanned_modules
        ],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return meta
