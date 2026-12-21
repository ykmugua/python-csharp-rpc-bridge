"""Structured JSON Lines logging helpers for Python business code."""
from __future__ import annotations

import contextvars
import json
import os
import sys
from datetime import datetime
from typing import Any

_LEVELS = {
    "DEBUG": 10,
    "INFO": 20,
    "WARN": 30,
    "WARNING": 30,
    "ERROR": 40,
}
_CONTEXT: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
    "pyf_runtime_log_context", default={}
)


def _normalize_level(level: str) -> str:
    normalized = level.strip().upper()
    if normalized == "WARNING":
        return "WARN"
    if normalized not in _LEVELS:
        return "INFO"
    return normalized


def _threshold() -> int:
    configured = os.environ.get("PYF_LOG_LEVEL", "INFO")
    return _LEVELS.get(configured.strip().upper(), _LEVELS["INFO"])


def set_log_context(*, request_id: Any = None, method: str | None = None, module: str | None = None):
    """Bind request metadata to subsequent business log records."""
    values: dict[str, Any] = {}
    if request_id is not None:
        values["request_id"] = request_id
    if method:
        values["method"] = method
    if module:
        values["module"] = module
    return _CONTEXT.set(values)


def reset_log_context(token: Any) -> None:
    """Restore the previous logging context."""
    if token is not None:
        _CONTEXT.reset(token)


def _emit(level: str, message: Any, fields: dict[str, Any]) -> None:
    normalized = _normalize_level(level)
    if _LEVELS[normalized] < _threshold():
        return
    context = _CONTEXT.get()
    record: dict[str, Any] = {
        "ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "level": normalized,
        "source": "business",
        "event": "business_log",
    }
    if "module" in context:
        record["module"] = context["module"]
    if "request_id" in context:
        record["request_id"] = context["request_id"]
    if "method" in context:
        record["method"] = context["method"]
    record["message"] = str(message)
    if fields:
        record["fields"] = fields
    try:
        sys.stderr.write(json.dumps(record, ensure_ascii=False, default=str, separators=(",", ":")) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


def log_debug(message: Any, **fields: Any) -> None:
    """Write a DEBUG business log record."""
    _emit("DEBUG", message, fields)


def log_info(message: Any, **fields: Any) -> None:
    """Write an INFO business log record."""
    _emit("INFO", message, fields)


def log_warn(message: Any, **fields: Any) -> None:
    """Write a WARN business log record."""
    _emit("WARN", message, fields)


def log_error(message: Any, **fields: Any) -> None:
    """Write an ERROR business log record."""
    _emit("ERROR", message, fields)


__all__ = [
    "log_debug",
    "log_info",
    "log_warn",
    "log_error",
    "reset_log_context",
    "set_log_context",
]
