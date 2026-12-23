from __future__ import annotations

import json
import keyword
import re
from pathlib import Path

TEMPLATE = (Path(__file__).parent / "templates" / "rpc_server.py.j2").read_text(encoding="utf-8")
PROJECT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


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


def _module_interface(module: dict) -> dict:
    return {
        "functions": {
            f["name"]: {
                "params": _params(f["params"]),
                "return_annotation": f["return_annotation"],
            }
            for f in module["functions"]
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
            for c in module["classes"]
        },
        "dtos": {
            dto["name"]: {"fields": {field["name"]: field["annotation"] for field in dto["fields"]}}
            for dto in module.get("dtos", [])
        },
    }


def gen_rpc_server(project: str, scanned_modules: list[dict], out_dir: Path) -> Path:
    if not PROJECT_RE.fullmatch(project) or keyword.iskeyword(project):
        raise ValueError(f"Not a valid project name: {project}")

    interface = {
        "modules": {
            module["python_module"]: _module_interface(module)
            for module in scanned_modules
        }
    }
    substitutions = {
        "__INTERFACE_JSON__": json.dumps(interface, ensure_ascii=False),
        "__PROJECT_NAME__": project,
    }
    generated = TEMPLATE
    for placeholder, value in substitutions.items():
        generated = generated.replace(placeholder, value)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{project}_rpc_server.py"
    out.write_text(generated, encoding="utf-8", newline="\n")
    return out
