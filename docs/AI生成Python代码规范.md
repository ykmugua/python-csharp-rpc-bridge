# AI 生成 Python 代码规范

本规范用于在生成示例 `examples/generation/` 下生成可被 Python-C# RPC Bridge 扫描、生成和调用的 Python 业务模块。

## 1. 顶层结构

入口模块只允许：

- 模块文档字符串
- 静态导入
- 函数定义
- 类定义

禁止模块级赋值、可执行语句、装饰器、异步函数、位置专用参数、`*args`、`**kwargs`、`global`、`nonlocal` 和 `await`。

## 2. 函数规则

- 函数名必须符合 Python 标识符规则，且生成后的 C# 方法名不能冲突。
- 所有参数和返回值都必须有受支持的类型注解。
- 函数文档字符串会生成到 C# XML 注释中。
- 返回值不支持 `None` 以外的空值语义；`None` 只表示无返回值。

示例：

```python
def echo_matrix(values: list[list[int]]) -> list[list[int]]:
    """Return a two-dimensional integer array unchanged."""
    return values
```

## 3. 支持的类型和 C# 映射

| Python 注解 | C# 类型 | 用法 |
| --- | --- | --- |
| `int` | `int` | 整数 |
| `float` | `double` | 浮点数 |
| `str` | `string` | 文本 |
| `bool` | `bool` | 布尔值 |
| `datetime` | `System.DateTime` | ISO-8601 日期时间 |
| `list[int]` | `int[]` | 整数数组 |
| `list[float]` | `double[]` | 浮点数组 |
| `list[str]` | `string[]` | 字符串数组 |
| `list[bool]` | `bool[]` | 布尔数组 |
| `list[datetime]` | `DateTime[]` | 日期时间数组 |
| `list[list[int]]` | `int[][]` | 二维整数数组 |
| `list[list[float]]` | `double[][]` | 二维浮点数组 |
| `list[list[str]]` | `string[][]` | 二维字符串数组 |
| `list[list[bool]]` | `bool[][]` | 二维布尔数组 |
| `list[list[datetime]]` | `DateTime[][]` | 二维日期时间数组 |
| DTO 类 | 同名 C# DTO 类 | 按值数据对象 |
| `None`（仅返回值） | `void` | 无返回值 |

数组只支持一维和二维，元素只能是基础标量或 `datetime`。三维及以上数组会报 `RPC-SCAN-ARRAY-RANK`。

以下写法不支持：

```python
dict
dict[str, int]
dict[str, list[float]]
list[dict[str, int]]
list[list[list[int]]]
Optional[int]
int | str
tuple
set
enum
Any
```

`dict`、`dict[...]` 和包含 `dict` 的 `list` 会报 `RPC-SCAN-TYPE-DICT`。如果确实需要动态 JSON，请用 `str` 作为接口参数或返回值，并在 Python 函数内部调用 `json.loads` / `json.dumps`。

## 4. DTO 规则

DTO 是按值传输的普通数据类，不是远程对象。

一个类被识别为 DTO，必须满足：

- 没有实例方法；
- 有 `__init__`；
- `__init__` 返回注解为 `None`；
- 所有字段在 `__init__` 中显式注解并初始化；
- `__init__` 参数名和顺序与字段一致；
- 字段类型为本规范支持的基础类型、`datetime` 或其他 DTO。

示例：

```python
from datetime import datetime

class Class_a:
    def __init__(self, data_1: str, data_2: int, data_3: datetime) -> None:
        self.data_1: str = data_1
        self.data_2: int = data_2
        self.data_3: datetime = data_3

class Class_b:
    def __init__(self, data_1: Class_a, data_2: int) -> None:
        self.data_1: Class_a = data_1
        self.data_2: int = data_2
```

DTO 限制：

- 最多三层；最外层为第 1 层，第 3 层只能包含基础标量或 `datetime`。
- 不支持循环引用。
- 不支持 DTO 数组，例如 `list[Class_a]`。
- 违反规则会分别报 `RPC-SCAN-DTO-DEPTH`、`RPC-SCAN-DTO-CYCLE`、`RPC-SCAN-DTO-ARRAY`。

## 5. 有状态类规则

不满足 DTO 条件的类继续作为有状态远程代理。

规则：

- 只支持普通类，不使用继承、元类、类装饰器或方法装饰器。
- 类体中只允许类文档字符串、`__init__` 和实例方法。
- 实例方法第一个参数必须是 `self`。
- 实例方法的文档字符串必须说明读/写状态，可使用 `Read`/`Write` 或“读”/“写”。
- 构造参数只支持 `int`、`float`、`str`、`bool`、`datetime`，默认值为标量字面值。
- 不支持 `__del__`、`close` 或其他双下划线方法。
- 未标注的 `self` 成员变量不会成为 C# 属性。

有状态代理通过 `instance_id` 维护 Python 端对象生命周期，不能作为 DTO 参数按值传递。

## 6. 代码行为限制

- 不使用 `global`、`nonlocal`、`await` 或嵌套异步函数。
- 不导入或使用 `asyncio`、`threading`、`concurrent`、`socket`。
- 不在业务接口实现中创建线程、套接字、显式文件句柄或网络请求。
- 不要把业务逻辑写成模块级可执行语句。
- 本地依赖必须使用静态导入，并随后端一起部署。

静态扫描不是安全沙箱。不要用它执行不可信代码；隔离和资源限制必须由操作系统或容器提供。

## 7. 推荐结构

```python
"""Short description of this business module."""

from datetime import datetime

from helpers.validation import validate_value


def process_values(values: list[int]) -> list[int]:
    """Process integer values and return the result."""
    validate_value(values)
    return [value * 2 for value in values]


class Point:
    def __init__(self, x: int, at: datetime) -> None:
        self.x: int = x
        self.at: datetime = at


class ValueProcessor:
    """Processes values with per-instance state."""

    def __init__(self, name: str = "default") -> None:
        self.name: str = name
        self.calls: int = 0

    def process(self, values: list[int]) -> list[int]:
        """Write state by recording a call, then process the values."""
        self.calls += 1
        return [value * 2 for value in values]

    def get_calls(self) -> int:
        """Read state by returning the number of calls."""
        return self.calls
```

## 8. 生成前自检

1. 入口模块是否只有允许的顶层结构？
2. 所有暴露的参数和返回值是否使用受支持注解？
3. 是否误用了 `dict`、`dict[...]` 或包含 `dict` 的 `list`？
4. 数组是否不超过二维？
5. DTO 是否有显式字段注解，且 `__init__` 参数与字段一致？
6. DTO 是否不超过三层、无循环、无 DTO 数组？
7. 每个实例方法文档字符串是否标记读/写状态？
8. 本地依赖是否为静态导入并随后端部署？
9. 是否只修改业务源码，而不是手工编辑生成文件？

## 9. 构建和验收

```powershell
uv run --locked python -m pytest -q
uv run python -m python_csharp_rpc_bridge.build.generator --source-file examples\generation\my_module.py --output-root examples\generation\my_module
```

首次使用先运行根目录 `setup.ps1`（`powershell -ExecutionPolicy Bypass -File .\setup.ps1`）：它先一次性检查环境并列出固定索引缺失项，由用户输入索引安装（`1=uv`、`2=Python 3.14`、`3=Python 依赖`、`4=.NET SDK 8+`、`5=Zig 可选`），国内源优先、失败回退官方源；只检查时用 `-CheckOnly`。

使用 `examples\generation\build.bat` 时，薄启动器会调用 `python_csharp_rpc_bridge.build.cli` 完成交互编排：`refresh` 刷新 `generated` 与后端 Python 文件，`compile` 还会重新构建模块 DLL，`pack` 再用 Nuitka + Zig 打包 Python 后端及依赖。`examples\generation\build.json` 的 `outputRoot` 是绝对路径或绝对路径数组（每项可为 `%RPC_PROJECT_ROOT%` 占位符，展开后须为非空绝对路径），多条时会要求选择输出根，产物直接写入所选的 `<outputRoot>\`；生成物先写入临时暂存目录，扫描和生成成功后才替换旧的 `generated/`，失败时保留旧生成物。扫描错误会显示源文件绝对路径、`行:列`、源码行、`^` 指针和规则说明，预期错误不打印 traceback。`compile`/`pack` 前会把选中的入口源码备份到 `examples\generation\bak\<module>_<yyyyMMdd_HHmmss>.py`，同一秒冲突时追加 `_1`/`_2`。修改业务源码后必须重新生成，并部署同一次构建产出的 DLL 和后端。构建输出同时写入 `logs/build/<yyyy-MM-dd>/build_<module>_<HH_mm_ss>.log`（每次构建独立文件，同秒冲突追加 `_1`/`_2`），并在 `uv` 返回后、`pause` 前默认再次回显完整日志；设置 `RPC_BUILD_ECHO_LOG=0` 可关闭成功构建的回显，构建失败时仍强制回显完整日志。

## 10. 业务日志

业务 Python 方法可以显式写日志：

```python
from python_csharp_rpc_bridge import log_info, log_warn, log_error

def process(value: int) -> int:
    log_info("start process", value=value)
    if value < 0:
        log_warn("negative value", value=value)
    return value
```

- 可用函数：`log_debug`、`log_info`、`log_warn`、`log_error`。
- 日志写入 stderr 的结构化 JSON Lines，并由 C# 桥接库捕获到当前 runtime 启动对应的 `logs/runtime/<yyyy-MM-dd>/runtime_<module>_<HH_mm_ss>.log`。
- 自动附带当前 `request_id`、`method` 和 `module`；调用方显式传入的 `fields` 会记录在 `fields` 中。
- 不要用 `print` 或写 stdout；stdout 是 RPC 协议通道。
- 不要自动记录完整请求参数和返回值；`PYF_LOG_LEVEL` 默认 `INFO`，可用 `DEBUG`、`INFO`、`WARN`、`ERROR`。

## 11. Ref / Out 参数

需要模拟 C# `ref` / `out` 时使用包导出的包装类型：

```python
from python_csharp_rpc_bridge import Ref, Out


def swap(a: Ref[int], b: Ref[int]) -> None:
    temp = a.value
    a.value = b.value
    b.value = temp


def try_parse(text: str, result: Out[int]) -> bool:
    try:
        result.value = int(text)
        return True
    except ValueError:
        result.value = 0
        return False
```

规则：

- `Ref[T]` 映射 C# `ref T`；`Out[T]` 映射 C# `out T`；
- 仅允许用于函数和实例方法的参数，不允许用于返回值、构造函数或 DTO 字段；
- 包装内复用当前类型约束：基础标量、`datetime`、一维/二维标量或 datetime 数组、DTO；
- 禁止 `Ref[Out[T]]`、`Out[Ref[T]]`、`Ref[None]`、`Ref[dict[...]]`、`Out[list[Class_a]]`；
- `Ref` / `Out` 参数不能有默认值；
- `Out` 在正常返回前必须通过 `.value` 赋值，否则服务端返回 `OutputNotAssigned`；
- 失败时 C# 不修改 `ref` 参数；只有成功 RPC 且全部输出解码成功后才原子回写；
- DTO/数组按值复制，不保留对象身份。

