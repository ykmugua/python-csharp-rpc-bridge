"""MES 设备 API 公共请求、路径与响应信封辅助。"""

import os
from pathlib import Path

import requests

TEMPLATE_CSV_PATH = r"%RPC_PROJECT_ROOT%/examples/doc/read-report/示例模板.csv"
BASE_URL = "http://127.0.0.1:8000/"
REQUESTS_HEADER = {"Content-Type": "application/json; charset=UTF-8"}
REQUESTS_TIMEROUT = 30

_ENVELOPE_KEYS = {"success", "code", "message", "data"}


def request_envelope(
    method: str,
    path: str,
    *,
    params: dict | None = None,
    body: dict | None = None,
) -> dict:
    """发送 MES 设备 API 请求并校验统一响应信封。"""
    operation = f"{method.upper()} {path}"
    try:
        response = requests.request(
            method.upper(),
            BASE_URL.rstrip("/") + "/" + path.lstrip("/"),
            params=params,
            json=body,
            headers=REQUESTS_HEADER,
            timeout=REQUESTS_TIMEROUT,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"{operation} request failed: {exc}") from exc

    try:
        payload = response.json()
    except ValueError:
        payload = None

    if not 200 <= response.status_code < 300:
        detail = _format_error_payload(payload) or f"response={response.text!r}"
        raise RuntimeError(f"{operation} failed: HTTP {response.status_code}, {detail}")

    if not isinstance(payload, dict):
        raise RuntimeError(f"{operation} failed: response is not a JSON object")

    missing = sorted(_ENVELOPE_KEYS - payload.keys())
    if missing:
        raise RuntimeError(
            f"{operation} failed: response envelope is missing {', '.join(missing)}"
        )
    if not isinstance(payload["success"], bool):
        raise RuntimeError(
            f"{operation} failed: response envelope success must be bool"
        )
    if not isinstance(payload["code"], str):
        raise RuntimeError(f"{operation} failed: response envelope code must be str")
    if not isinstance(payload["message"], str):
        raise RuntimeError(f"{operation} failed: response envelope message must be str")
    return payload


def require_envelope_success(payload: dict, operation: str):
    """返回业务成功的 data；业务失败时抛出包含 code 和 message 的异常。"""
    if payload["success"]:
        return payload["data"]
    raise RuntimeError(
        f"{operation} failed: code={payload['code']}, message={payload['message']}"
    )


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string")
    return value


def _optional_text(value: object, field: str) -> str:
    if value is None:
        return "/"
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string or null")
    return value


def _required_int(value: object, field: str) -> int:
    if type(value) is not int:
        raise RuntimeError(f"response data field {field} must be an integer")
    return value


def _required_bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise RuntimeError(f"response data field {field} must be a boolean")
    return value


def _strict_int(value: object, field: str) -> int:
    if type(value) is not int:
        raise RuntimeError(f"response data field {field} must be an integer")
    return value


def _strict_float(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError(f"response data field {field} must be a number")
    return float(value)


def _strict_bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise RuntimeError(f"response data field {field} must be a boolean")
    return value


def _strict_str(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string")
    return value


def _strict_int_arr(value: object) -> list[int]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be an integer array")
    return [_strict_int(item, "item") for item in value]


def _strict_float_arr(value: object) -> list[float]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a number array")
    return [_strict_float(item, "item") for item in value]


def _strict_bool_arr(value: object) -> list[bool]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a boolean array")
    return [_strict_bool(item, "item") for item in value]


def _strict_str_arr(value: object) -> list[str]:
    if not isinstance(value, list):
        raise RuntimeError("response data must be a string array")
    return [_strict_str(item, "item") for item in value]

def _format_error_payload(payload: object) -> str:
    if not isinstance(payload, dict):
        return ""
    code = payload.get("code")
    message = payload.get("message")
    if code is None and message is None:
        return ""
    return f"code={code!r}, message={message!r}"


def _find_project_root() -> Path | None:
    starts = (Path.cwd(), Path(__file__).resolve().parent)
    checked: set[Path] = set()
    for start in starts:
        for candidate in (start, *start.parents):
            resolved = candidate.resolve()
            if resolved in checked:
                continue
            checked.add(resolved)
            template_path = (
                resolved / "examples" / "doc" / "read-report" / "示例模板.csv"
            )
            if template_path.is_file():
                return resolved
    return None


def resolve_project_path(value: str) -> str:
    """展开路径中的 %RPC_PROJECT_ROOT% 占位符。"""
    token = "%RPC_PROJECT_ROOT%"
    if token not in value:
        return value.replace("\\", os.sep)

    root = os.environ.get("RPC_PROJECT_ROOT", "").strip()
    if not root:
        inferred = _find_project_root()
        if inferred is None:
            raise RuntimeError(
                "RPC_PROJECT_ROOT is not set and project root could not be inferred "
                "from the current directory or module path; cannot resolve "
                "TEMPLATE_CSV_PATH."
            )
        root = str(inferred)

    trimmed = root.rstrip("\\/")
    root = trimmed if trimmed else root
    return value.replace(token, root).replace("\\", os.sep)


__all__ = []
