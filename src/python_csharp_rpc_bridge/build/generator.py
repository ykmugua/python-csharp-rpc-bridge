from __future__ import annotations

import argparse
import ast
import importlib.util
import keyword
import re
import subprocess
import sys
from pathlib import Path

from .cs_gen import gen_csharp
from .dependencies import copy_local_dependencies
from .discovery import copy_project_modules, scan_project
from .errors import ScanError
from .meta_gen import write_meta
from .rpc_gen import gen_rpc_server

ROOT = Path(__file__).resolve().parents[3]
PROJECT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
STDLIB_MODULE_NAMES = set(sys.stdlib_module_names)


def build_project(
    project: str,
    module_files: list[str],
    out_dir: Path,
    csharp_generated_dir: Path,
    *,
    generation_dir: Path,
    nuitka: bool = False,
    nuitka_zig: bool = False,
) -> None:
    if not PROJECT_RE.fullmatch(project) or keyword.iskeyword(project):
        raise ValueError(f"Not a valid project name: {project}")
    generation_dir = Path(generation_dir).resolve()
    if not module_files:
        raise ValueError("[RPC-SCAN-PROJECT] At least one module file pattern is required.")

    scanned_modules, matched_modules = scan_project(generation_dir, module_files)
    exe_name = f"{project}_rpc.exe"
    meta = write_meta(project, exe_name, scanned_modules, out_dir)
    rpc_server = gen_rpc_server(project, scanned_modules, out_dir)
    copy_project_modules(generation_dir, matched_modules, out_dir)
    for module in scanned_modules:
        copy_local_dependencies(module["source_file"], out_dir, dependency_root=generation_dir)
    gen_csharp(meta, csharp_generated_dir)
    print(
        f"[ok] {project}: generated {len(scanned_modules)} module(s), RPC server, and C# namespaces"
    )

    if nuitka:
        local_roots = set()
        for module in matched_modules:
            relative = module["relative_path"]
            local_roots.add(relative.parts[0] if len(relative.parts) > 1 else relative.stem)
            for index in range(1, len(relative.parts)):
                package_dir = generation_dir.joinpath(*relative.parts[:index])
                if (package_dir / "__init__.py").is_file():
                    local_roots.add(relative.parts[0])

        missing = []
        for module in matched_modules:
            source = module["source_file"]
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            for node in ast.walk(tree):
                roots = []
                if isinstance(node, ast.Import):
                    roots = [alias.name.split(".", 1)[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    roots = [node.module.split(".", 1)[0]]
                for root in roots:
                    if root in STDLIB_MODULE_NAMES or root in local_roots:
                        continue
                    try:
                        spec = importlib.util.find_spec(root)
                    except (ImportError, ValueError):
                        spec = None
                    if spec is None:
                        missing.append((root, source.name))
        if missing:
            details = ", ".join(sorted({f"{name} (required by {module})" for name, module in missing}))
            raise ValueError(
                f"[RPC-BUILD-PACK] Missing third-party imports required by selected modules: {details}. "
                "Install them in the build environment before packing."
            )
        command = [
            sys.executable,
            "-m",
            "nuitka",
            "--onefile",
            "--assume-yes-for-downloads",
            f"--output-dir={out_dir.resolve()}",
            f"--output-filename={exe_name}",
            str(rpc_server.resolve()),
        ]
        if nuitka_zig:
            command.insert(4, "--zig")
        print("run:", " ".join(command))
        subprocess.run(command, cwd=ROOT, check=True)


def _run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate RPC backends and C# namespaces for one build project.")
    parser.add_argument("--project", required=True, help="Project name from build.json.")
    parser.add_argument(
        "--generation-dir",
        type=Path,
        default=ROOT / "examples" / "generation",
        help="Directory containing build.json and source packages.",
    )
    parser.add_argument(
        "--module-file",
        action="append",
        default=[],
        help="Module file path or glob relative to the generation directory; may be repeated.",
    )
    parser.add_argument("--output-root", required=True, type=Path, help="Write generated files under this directory.")
    parser.add_argument("--nuitka", action="store_true", help="Package the project backend as a one-file executable.")
    parser.add_argument(
        "--nuitka-zig",
        action="store_true",
        help="Use Nuitka's Zig compiler backend (requires --nuitka).",
    )
    args = parser.parse_args(argv)
    if args.nuitka_zig and not args.nuitka:
        parser.error("--nuitka-zig requires --nuitka.")
    if not args.module_file:
        parser.error("--module-file is required at least once.")

    generation_dir = args.generation_dir.resolve()
    output_root = args.output_root.resolve()
    build_project(
        args.project,
        args.module_file,
        output_root / "generated" / "python",
        output_root / "generated" / "csharp",
        generation_dir=generation_dir,
        nuitka=args.nuitka,
        nuitka_zig=args.nuitka_zig,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ScanError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(
            f"[RPC-BUILD-PACK] Command failed with exit code {exc.returncode}.",
            file=sys.stderr,
        )
        return exc.returncode or 1
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
