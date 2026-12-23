# Python-C# RPC Bridge

将 Python 业务模块接入 C# 应用。构建工具扫描 Python 接口，生成 RPC 服务端、接口元数据和 C# 调用 API；C# 桥接库启动独立 Python 进程，通过长度前缀 JSON 请求调用业务代码。

支持强类型 DTO、Python `datetime`、一维/二维标量数组和有状态的 Python 类实例代理。`dict`、`dict[...]` 和包含 `dict` 的 `list` 已移除；需要弱类型 JSON 时使用 `str`，需要字段语义时使用 DTO。

## 工作流程

1. 在生成示例 `examples/generation/` 编写 Python 模块，例如 `sample.py`。
2. 生成器检查函数和类接口，输出 Python RPC 服务端与 C# API。
3. .NET 构建将通用桥接库和生成的 C# API 编译成 DLL。
4. C# Runtime 启动 Python 后端，再转发函数、DTO 参数和类实例调用。

Python 代码不会被翻译成 C#；业务逻辑仍由 Python 进程执行。

## 快速开始

### 环境

- Python 3.14 或更高版本（由 uv 管理）
- [uv](https://docs.astral.sh/uv/)
- .NET SDK 8 或更高版本，用于构建目标为 .NET Framework 4.8 的桥接库
- `pack` 独立打包需要 Nuitka 和 Zig；`refresh`、`compile` 不需要 Zig

### 初始化环境

首次使用先运行环境初始化脚本（Windows PowerShell）：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

脚本会先一次性检查全部环境项，打印完整状态和缺失项编号，再由你输入索引选择要安装的项目；安装后自动复查并继续显示缺失菜单。

固定索引：

```text
1 = uv
2 = Python 3.14
3 = Python 依赖 (.venv)
4 = .NET SDK 8+
5 = Zig 0.17.0（可选，只有 pack 需要）
```

输入格式支持单个索引（`1`）、多个索引（`1,3`）、`all` 和 `0`（退出）。`RPC_PROJECT_ROOT` 在 setup 模式自动写入用户环境变量，不占用下载索引。

下载源优先国内镜像，失败后回退官方源：

- uv：优先用 pip 从清华/阿里 PyPI 安装，再回退 winget/官方安装脚本；
- Python：优先使用 npmmirror 的 python-build-standalone，失败回退 uv 默认源；
- Python 依赖：优先清华/阿里 PyPI，失败回退默认 PyPI；
- Zig：优先 `fs.liujiacai.net` 镜像并校验 SHA256，失败回退官方 `ziglang.org`；
- .NET SDK：暂未找到可靠国内直链，优先 winget，否则打印官方下载链接。

只检查当前环境、不提示也不做任何修改时加 `-CheckOnly`：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -CheckOnly
```

### 构建示例

在仓库根目录运行（设置 `RPC_PROJECT_ROOT` 后可在任意目录运行 `%RPC_PROJECT_ROOT%\examples\generation\build.bat`）：

```powershell
uv sync --locked
uv run --locked python -m pytest -q
.\examples\generation\build.bat
```

`build.bat` 是 Windows 薄启动器：读取 `RPC_PROJECT_ROOT`（未设置时回退到相对自身位置的 `..\..`）定位项目根，查找 `uv`，切换到 UTF-8 后调用 Python 构建编排器 `python_csharp_rpc_bridge.build.cli`，最后恢复代码页、保留退出码并暂停。模块与备份目录相对 `build.bat` 自身位置，产物目录取自 `build.json` 的 `outputRoot` 列表；设置 `RPC_PROJECT_ROOT` 后可在任意目录用 `%RPC_PROJECT_ROOT%\examples\generation\build.bat` 调用。编排器会列出 `examples/generation/` 顶层的 Python 文件。选择 `sample.py`、再选择构建模式后，若 `outputRoot` 有多条路径会再列出编号让你选择输出目录（只有一条时自动使用）：

构建编排器位于 `src\python_csharp_rpc_bridge\build\cli.py`，低层扫描/生成/打包入口位于 `src\python_csharp_rpc_bridge\build\generator.py`。

- **refresh**：刷新 `generated/` 内容，把生成的 Python 文件更新到输出目录，并删除旧的打包 EXE。不重新编译 DLL，也不打包。
- **compile**：在 `refresh` 的基础上，用 .NET Framework 4.8 重新编译模块 DLL。
- **pack**：在 `compile` 的基础上，通过 Nuitka + Zig 生成独立后端 EXE 并放入输出目录；需要在 `toolchain/zig-*` 下放置一个 Zig 发行目录。

三种模式都会刷新 `generated/`。本地构建输出目录由 `examples/generation/build.json` 的 `outputRoot` 决定（不再追加子目录）。`outputRoot` 可以是单个绝对路径字符串（兼容旧格式），也可以是绝对路径数组；数组有多条时构建编排器会列出编号让你选择输出目录，只有一条时自动使用。每项在展开 `%RPC_PROJECT_ROOT%` 后必须是非空绝对路径（自动去掉首尾空白/末尾斜杠并去重）。当前仓库配置为：

```json
{
  "outputRoot": [
    "I:\\WoLei\\python-csharp-rpc-bridge\\examples\\out",
    "%RPC_PROJECT_ROOT%\\examples\\out"
  ]
}
```

`%RPC_PROJECT_ROOT%` 由 `python_csharp_rpc_bridge.build.config` 用当前项目根展开；`build.bat` 通过 `build.cli` 传入项目根，单独运行配置命令时可用 `--project-root` 指定，未指定时读取 `RPC_PROJECT_ROOT` 环境变量。选中的输出根就是最终输出目录（例如本机展开为 `E:\personal\xqk\python-csharp-rpc-bridge\examples\out`）。

构建编排器会先在同目录的临时暂存目录中扫描并生成，扫描和生成都成功后才替换旧的 `<module>/generated/`；扫描或生成失败时保留上一次完整的 `generated/`。扫描错误会输出源文件绝对路径、`行:列`、源码行、`^` 指针和规则说明，预期构建错误不会打印 traceback。

`compile` 和 `pack` 会在执行前把当前选中的 Python 入口文件备份到 `examples/generation/bak/`，文件名使用本地时间并零填充为 `<module>_<yyyyMMdd_HHmmss>.py`，同一秒冲突时追加 `_1`、`_2` 等后缀。每次构建还会把完整控制台输出同步写入 `logs/build/<yyyy-MM-dd>/build_<module>_<HH_mm_ss>.log`（每次构建一个新文件；tee 行为），控制台仍实时显示。`uv run` 返回后、`pause` 前，`build.bat` 会再次回显完整构建日志，避免终端刷新导致内容丢失；设置 `RPC_BUILD_ECHO_LOG=0` 可关闭成功构建的回显；构建失败时仍强制回显完整日志。`refresh` 产出的 Python 脚本后端运行时需要 Python 解释器：优先用 `PYF_PYTHON`；未设置时若 `RPC_PROJECT_ROOT` 已设置且 `%RPC_PROJECT_ROOT%\.venv\Scripts\python.exe` 存在则用它；否则回退到 PATH 中的 `python`。

详细的 Zig 放置要求见[工具链说明](./toolchain/README.md)。

## 构建产物

以 `sample.py` 为例，构建后目录如下：

```text
examples/generation/
├── build.bat / build.json     Windows 薄启动器与输出根配置
├── modules/                   本地依赖包（__init__.py、_arithmetic.py）
├── sample.py                  示例业务模块
├── bak/                       compile/pack 前的 Python 源码备份
└── sample/
    └── generated/
        ├── python/             元数据、RPC 服务端、业务源码和本地依赖副本
        └── csharp/             Runtime、函数门面、DTO 和类代理

<outputRoot>/                   sample.dll、Python 后端及运行依赖
```

DLL 和后端使用 Python 文件基名命名：`sample.py` 对应 `sample.dll`、`sample_rpc_server.py` 和 `sample_rpc.exe`。`generated/` 中的文件由工具生成，不要手工编辑。修改 Python 源码后重新构建，并部署同一次构建生成的 DLL 和后端。

## C# 调用

示例模块提供普通函数、DTO 示例 `Class_a` / `Class_b`，以及带状态的 `TextProcessor`：

```csharp
using System;
using ModulePlatform;

SampleRuntime.Start();
try
{
    Console.WriteLine(SampleFunctions.Add_pyf(20, 22));

    var a = SampleFunctions.Fun_b_pyf("hello", 7);
    Console.WriteLine(a.Data_1);
    Console.WriteLine(a.Data_3);

    using var processor = TextProcessor.Create(lang: "fr", verbose: true);
    Console.WriteLine(processor.Normalize_pyf("  hello   world "));
}
finally
{
    SampleRuntime.Stop();
}
```

可运行的完整调用示例见 [examples/csharp/Program.cs](./examples/csharp/Program.cs)。一键构建只生成模块 DLL 和后端，不会编译该可选示例程序。

## ref / out 参数

C# 的 `ref` / `out` 通过跨进程值语义模拟，不共享内存引用。Python 业务函数用 `Ref[T]` / `Out[T]` 声明：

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

生成的 C# 方法：

```csharp
public static void Swap_pyf(ref int a, ref int b);
public static bool Try_parse_pyf(string text, out int result);
```

规则：

- 包装内支持当前类型：标量、`datetime`、一维/二维标量或 datetime 数组、DTO；
- 不支持 `dict`、`None`、嵌套 `Ref[Out[T]]`、DTO 数组；
- `Ref` / `Out` 参数不能有默认值，不能用于构造函数、DTO 字段或返回值；
- 带 `ref/out` 的响应增加顶层 `outputs`，普通方法保持原响应格式；
- Python 正常返回前必须给 `Out.value` 赋值，否则返回 `OutputNotAssigned`；
- 只有成功响应且全部输出解码成功后才回写 `ref/out`，异常、超时或解码失败不会修改调用方 `ref` 值；
- DTO 和数组按值复制并替换 C# 变量，不保留对象身份或别名。

## 日志

所有日志统一放在项目根目录的 `logs/` 下，并分 `build/` 与 `runtime/`，各自按本地日期分文件夹（可用 `PYF_LOG_DIR` 覆盖日志根目录）。历史日期目录不会自动清理：

```text
logs/
├── build/
│   └── 2026-12-22/
│       └── build_sample_14_25_30.log
└── runtime/
    └── 2026-12-22/
        └── runtime_sample_14_25_31.log
```

- **编译阶段日志**：`build_<module>_<HH_mm_ss>.log`，每次由 `build.bat` 进入构建编排器（`refresh` / `compile` / `pack`，选择源文件之后）生成一个新文件，完整记录构建信息并 tee 到控制台；`uv` 返回后、`pause` 前默认再次回显完整日志，设置 `RPC_BUILD_ECHO_LOG=0` 可关闭成功构建的回显；构建失败时仍强制回显完整日志。
- **运行阶段日志**：`runtime_<module>_<HH_mm_ss>.log`，每次 C# `StdioRpcClient.Start()` 启动尝试生成一个新文件（包括 `Restart`、超时自动重启、启动失败或 breaker 阻止启动），采用 JSON Lines，只记录重要生命周期事件、严重 RPC 错误和业务显式写入的日志。
- 同一秒内如果文件名已存在，追加 `_1`、`_2` 等后缀，不覆盖已有日志；源文件选择前的项目根/配置错误只显示控制台。

`PYF_LOG_LEVEL` 控制运行日志级别，默认 `INFO`，可用 `DEBUG`、`INFO`、`WARN`、`ERROR`。C# 桥接库负责写入 runtime 日志并捕获 Python stderr 中的结构化业务日志；不会污染 RPC 协议 stdout。

Python 业务函数可以直接调用日志模块：

```python
from python_csharp_rpc_bridge import log_info, log_warn, log_error

def process(value: int) -> int:
    log_info("start process", value=value)
    if value < 0:
        log_warn("negative value", value=value)
    return value
```

业务记录会自动附带当前 `request_id`、`method` 和 `module`，消息与显式传入的 `fields` 会以 JSON Lines 写出，并由 C# 端捕获进入 `runtime_<module>_<HH_mm_ss>.log`。

## 运行时配置

生成的 `<模块名>Runtime` 默认按 30 秒超时、超时不自动重启、3 次/60 秒熔断运行。不调用 `Configure` 时按默认值；默认值统一在 `src\csharp\ModulePlatform.PyfRpc\RpcDefaults.cs` 的 `RpcDefaults` 常量里定义（生成 Runtime、`StdioRpcClient`、`BackendLocator` 共用）。需要特殊配置时在 `Start()` 之前（或 `Stop()` 之后）调用一次：

```csharp
SampleRuntime.Configure(
    timeoutMs: 60_000,        // 默认 30_000
    restartOnTimeout: true,   // 默认 false
    breakerThreshold: 3,      // 默认 3；0 = 禁用熔断
    breakerWindowMs: 60_000); // 默认 60_000
```

- 超时：杀掉后端进程；当前调用抛 `RpcException(ErrorType="Timeout")`，其它 pending 调用抛 `BackendCrashed`；不重试、不重放。
- `restartOnTimeout: true`：超时杀进程后立即启动新后端（旧的有状态代理失效）；默认 `false` 只杀不启，后续调用报 `NotRunning`，需手动 `Restart()`。
- 熔断：窗口内超时/崩溃次数达到阈值后拒绝自动重启和 `Start`/`Restart`（`Restart circuit breaker is open.`），等最早的崩溃滑出窗口后恢复；`breakerThreshold = 0` 禁用熔断。

## Python 接口约束

- 基础类型：`int`、`float`、`str`、`bool`、`datetime`。
- `datetime` 在 C# 侧映射为 `System.DateTime`，线上使用 ISO-8601 字符串。
- 数组支持 `list[T]` 与 `list[list[T]]`，其中 `T` 只能是基础标量或 `datetime`；三维及以上数组会在构建时报错。
- DTO 是无实例方法、字段全部显式注解且 `__init__` 参数与字段一一对应的普通类。DTO 最多嵌套三层，循环引用和超过三层的嵌套会在构建时报错。
- 有状态代理类通过 `instance_id` 调用实例方法；其构造参数仅支持基础标量。
- 函数和实例方法参数可使用 `Ref[T]` / `Out[T]` 模拟 C# `ref/out`；内部类型沿用当前受支持类型，不能嵌套、不能带默认值，不能用于构造函数或 DTO 字段。
- `dict`、`dict[str, int]`、`list[dict[str, int]]`、`dict[str, list[float]]` 等字典注解已移除，会报 `RPC-SCAN-TYPE-DICT`。需要动态 JSON 时写 `str` 并在 Python 函数内部解析。
- 不支持装饰器、继承、元类、异步函数、仅位置参数、变长参数、模块级赋值和类变量等结构。

生成期错误使用统一错误码，例如 `RPC-SCAN-TYPE-DICT`、`RPC-SCAN-ARRAY-RANK`、`RPC-SCAN-DTO-DEPTH`、`RPC-SCAN-DTO-CYCLE`、`RPC-SCAN-DTO-ARRAY`、`RPC-SCAN-REF-NESTED`、`RPC-SCAN-REF-DEFAULT` 和 `RPC-SCAN-REF-LOCATION`。

## 目录

```text
src/python_csharp_rpc_bridge/  Python 扫描器与生成器
src/csharp/                   C# RPC 桥接库
setup.ps1                     环境检查与依赖安装脚本
examples/generation/          生成示例：Python 模块、构建入口和生成物
examples/csharp/              C# 调用示例源码
tests/                        自动化测试
toolchain/                    本地 Zig 工具链目录
docs/                         项目介绍、需求说明、AI 规范
docs/adr/                     架构决策记录
GLOSSARY.md                   项目术语表
logs/                         编译/运行阶段日志（build/runtime → 日期 → 按次文件）
```

## 其他文档

- [项目介绍](./docs/项目介绍.md)：架构、模块接入、运行时和手动构建说明。
- [需求说明](./docs/需求说明.md)：功能范围、接口约束和验收标准。
- [AI 生成 Python 代码规范](./docs/AI生成Python代码规范.md)：规范 AI 生成的业务模块结构、注解和限制。
- [ADR 0001：DTO 与有状态代理](./docs/adr/0001-dto-by-value-vs-stateful-proxy.md)：DTO、datetime、二维数组与移除 dict 的决策记录。
- [ADR 0004：按次日志文件](./docs/adr/0004-per-run-log-files.md)：每次构建/每次 runtime 启动独立日志文件、日期分层和业务日志 API。
- [ADR 0003：ref/out 值语义](./docs/adr/0003-ref-out-value-semantics.md)：Ref/Out 包装、outputs 协议和原子回写规则。
- [Zig 工具链](./toolchain/README.md)：`pack` 打包所需的 Zig 配置。
