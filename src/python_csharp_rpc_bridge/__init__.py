from __future__ import annotations

from .ref_out import Out, Ref
from .runtime_log import log_debug, log_error, log_info, log_warn


def main(argv: list[str] | None = None) -> int:
    from .build_tools.build import main as build_main

    return build_main(argv)


__all__ = ["main", "Ref", "Out", "log_debug", "log_info", "log_warn", "log_error"]

