from __future__ import annotations

import json
import keyword
from pathlib import Path

from .dependencies import copy_local_dependencies

TEMPLATE = (Path(__file__).parent / "templates" / "rpc_server.py.j2").read_text(encoding="utf-8")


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


def gen_rpc_server(scanned: dict, business_py: Path, out_dir: Path) -> Path:
    module = business_py.stem
    if not module.isidentifier() or keyword.iskeyword(module):
        raise ValueError(f"Not a valid Python module name: {module}")

    interface = {
        "functions": {
            f["name"]: {
                "params": _params(f["params"]),
                "return_annotation": f["return_annotation"],
            }
            for f in scanned["functions"]
        },
        "classes": {
            c["name"]: {
                "methods": {
                    m["name"]: {
                        "params": _params(m["params"]),
                        "return_annotation": m["return_annotation"],
                    }
                    for m in c["methods"]
                },
                "init_params": _params(c["init_params"]),
                "members": {field["name"]: field["annotation"] for field in c["fields"]},
                "writable_members": [field["name"] for field in c["fields"] if field["writable"]],
            }
            for c in scanned["classes"]
        },
        "dtos": {
            dto["name"]: {"fields": {field["name"]: field["annotation"] for field in dto["fields"]}}
            for dto in scanned.get("dtos", [])
        },
    }
    substitutions = {
        "__INTERFACE_JSON__": json.dumps(interface, ensure_ascii=False),
        "__BUSINESS_MODULE__": module,
        "__MODULE_NAME__": module,
    }
    generated = TEMPLATE
    for placeholder, value in substitutions.items():
        generated = generated.replace(placeholder, value)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{module}.py").write_text(
        business_py.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
    )
    out = out_dir / f"{module}_rpc_server.py"
    out.write_text(generated, encoding="utf-8", newline="\n")
    copy_local_dependencies(business_py, out_dir)
    return out
