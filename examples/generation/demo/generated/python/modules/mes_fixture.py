"""MES 治具设备端 API RPC 客户端。"""

from os import name

from python_csharp_rpc_bridge import Out

from modules.mes_contstant import request_envelope


class FixtureUnitState:
    """治具测试单元状态。"""

    def __init__(
        self,
        fixture_unit_no: int,
        enabled: bool,
        usage_count: int,
        usage_limit_reached: bool,
    ) -> None:
        self.fixture_unit_no: int = fixture_unit_no
        self.enabled: bool = enabled
        self.usage_count: int = usage_count
        self.usage_limit_reached: bool = usage_limit_reached


class FixtureInfo:
    """按识别编号查询到的治具信息。"""

    def __init__(
        self,
        fixture_code: str,
        fixture_name: str,
        fixture_number: str,
        fixture_model: str,
        unit_count: int,
        enabled: bool,
        remark: str,
        testunit_states: list[FixtureUnitState],
    ) -> None:
        self.fixture_code: str = fixture_code
        self.fixture_name: str = fixture_name
        self.fixture_number: str = fixture_number
        self.fixture_model: str = fixture_model
        self.unit_count: int = unit_count
        self.enabled: bool = enabled
        self.remark: str = remark
        self.testunit_states: list[FixtureUnitState] = testunit_states


def _required_text(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string")
    return value


def _optional_text(value: object, field: str) -> str:
    if value is None:
        return "/"
    if not isinstance(value, str):
        raise RuntimeError(f"response data field {field} must be a string or null")
    return value


def _required_int(data: dict, field: str) -> int:
    value = data.get(field)
    if type(value) is not int:
        raise RuntimeError(f"response data field {field} must be an integer")
    return value


def _required_bool(data: dict, field: str) -> bool:
    value = data.get(field)
    if type(value) is not bool:
        raise RuntimeError(f"response data field {field} must be a boolean")
    return value


def _parse_unit_state(item: object) -> FixtureUnitState:
    if not isinstance(item, dict):
        raise RuntimeError("response data testunit_states item is not an object")
    return FixtureUnitState(
        _required_int(item, "fixture_unit_no"),
        _required_bool(item, "enabled"),
        _required_int(item, "usage_count"),
        _required_bool(item, "usage_limit_reached"),
    )


def _parse_fixture_info(data: object) -> FixtureInfo:
    if not isinstance(data, dict):
        raise RuntimeError("response data is not an object")
    states_value = data.get("testunit_states")
    if not isinstance(states_value, list):
        raise RuntimeError("response data field testunit_states must be an array")
    return FixtureInfo(
        _required_text(data, "fixture_code"),
        _required_text(data, "fixture_name"),
        _required_text(data, "fixture_number"),
        _optional_text(data.get("fixture_model"), "fixture_model"),
        _required_int(data, "unit_count"),
        _required_bool(data, "enabled"),
        _required_text(data, "remark"),
        [_parse_unit_state(item) for item in states_value],
    )


def _empty_fixture_info() -> FixtureInfo:
    return FixtureInfo("", "", "", "/", 0, False, "", [])


def get_fixture_code(
    message: Out[str],
    data: Out[FixtureInfo],
    fixture_number: str,
) -> bool:
    """按治具识别编号查询治具信息；业务失败返回 False。"""
    operation = "GET /api/fixture/code"
    payload = request_envelope(
        "GET",
        "/api/fixture/code",
        params={"fixture_number": fixture_number},
    )
    message.value = payload["message"]
    if not payload["success"]:
        data.value = _empty_fixture_info()
        return False
    try:
        data.value = _parse_fixture_info(payload["data"])
    except RuntimeError as exc:
        raise RuntimeError(f"{operation} failed: {exc}") from exc
    return True


def get_state_by_index(data: FixtureInfo, index: int) -> FixtureUnitState:
    """获取载具信息中的，指定索引单元信息"""
    if data is None:
        raise ValueError("original data is null")
    states = data.testunit_states
    if index < 0 or index >= len(states):
        raise IndexError(f"index:{index} out of range, list length:{len(states)}")
    state = states[index]
    if state is None:
        raise ValueError(f"index:{index} value is null")
    return state


__all__ = ["FixtureInfo", "FixtureUnitState", "get_fixture_code", "get_state_by_index"]
