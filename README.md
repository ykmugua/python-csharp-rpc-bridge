# Python-C# RPC Bridge

将 Python 业务模块接入 C# 应用。构建工具扫描 Python 接口，生成 RPC 服务端、接口元数据和 C# 调用 API；C# 桥接库启动独立 Python 进程，通过长度前缀 JSON 请求调用业务代码。

支持强类型 DTO、Python `datetime`、一维/二维标量数组、一维 DTO 数组和有状态的 Python 类实例代理。`dict`、`dict[...]` 和包含 `dict` 的 `list` 已移除；需要弱类型 JSON 时使用 `str`，需要字段语义时使用 DTO。

## 工作流程

1. 在生成示例 `examples/generation/modules/` 中编写一个或多个 Python 模块，例如 `sample.py`、`clac.py`。
2. `build.json` 的 `projectList` 定义构建项目；每个项目通过 `useModuleFilesList` 选择要暴露的模块文件或通配符。
3. 生成器扫描匹配到的模块，输出一个 Python RPC 后端和多个 C# 命名空间。
4. .NET 构建将通用桥接库和生成的 C# API 编译成一个项目 DLL。
5. C# `Runtime` 启动 Python 后端，再转发函数、DTO、`Ref/Out` 和类实例调用。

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

`build.bat` 是 Windows 薄启动器：读取 `RPC_PROJECT_ROOT`（未设置时回退到相对自身位置的 `..\..`）定位项目根，查找 `uv`，切换到 UTF-8 后调用 Python 构建编排器 `python_csharp_rpc_bridge.build.cli`，最后恢复代码页、保留退出码并暂停。

构建编排器先确定构建项目：

- `build.json` 的 `useProject` 非空且匹配 `projectList` 时，直接使用该项目；
- `useProject` 未配置、为空或找不到对应项目时，列出 `projectList` 并输入数字选择；
- 然后选择构建模式；项目的 `outputPathList` 有多条时再选择输出目录，只有一条时自动使用。

构建编排器位于 `src\python_csharp_rpc_bridge\build\cli.py`，低层扫描/生成/打包入口位于 `src\python_csharp_rpc_bridge\build\generator.py`。

- **refresh**：刷新项目 `generated/` 内容，把生成的 Python 文件更新到输出目录，并删除旧的打包 EXE。不重新编译 DLL，也不打包。
- **compile**：在 `refresh` 的基础上，用 .NET Framework 4.8 重新编译项目 DLL。
- **pack**：在 `compile` 的基础上，通过 Nuitka + Zig 生成自包含的单文件后端 EXE 并放入输出目录；需要在 `toolchain/zig-*` 下放置一个 Zig 发行目录。生成服务端使用显式静态导入，以便 Nuitka 发现模块内的第三方依赖；若构建环境中缺少这些依赖，`pack` 会直接失败并提示缺失项。

三种模式都会刷新 `generated/`，并把 `meta.json` 复制到输出目录作为脚本后端热重载信号。`examples/generation/build.json` 使用 `projectList` 配置构建项目：

```json
{
  "useProject": "sample",
  "projectList": [
    {
      "projectName": "sample",
      "useModuleFilesList": [
        "modules/clac.py",
        "modules/*.py"
      ],
      "outputPathList": [
        "%RPC_PROJECT_ROOT%\\examples\\out"
      ]
    }
  ]
}
```

配置规则：

- `useProject`：当前默认构建项目；未配置、为空或找不到对应项目时，编排器列出 `projectList` 并提示输入数字选择。
- `projectList`：至少包含一个项目。
- `projectName`：必须是有效的 Python 标识符且不能重复，同时决定 DLL 名和后端名。
- `useModuleFilesList`：相对于 `examples/generation/` 的 Python 文件路径或 glob 表达式；支持 `*`、`?`、`**`，匹配结果自动去重；自动跳过 `__init__.py`、`_` 开头的文件和目录；`__pycache__`、`generated`、`bak` 也会被跳过。
- `outputPathList`：该项目的输出目录列表；每项支持 `%RPC_PROJECT_ROOT%` 占位符，展开后必须是绝对路径，自动去空白/末尾斜杠并去重。
- 同一个项目内模块文件名必须唯一；包内模块要求完整的 `__init__.py` 链，位于 `examples/generation/` 根目录的顶层 `.py` 文件可以直接选择。
- 只有 `useModuleFilesList` 匹配到的文件才会暴露为 RPC 模块；被它们导入但未匹配的本地 Python 模块只作为依赖复制到后端，不生成 C# 命名空间。

构建编排器会先在同目录的临时暂存目录中扫描并生成，扫描和生成都成功后才替换旧的 `<project>/generated/`；若 VS Code 等 IDE 持有目录句柄导致 Windows 拒绝重命名，则使用备份原地同步文件，避免要求关闭编辑器。扫描或生成失败时保留上一次完整的 `generated/`。扫描错误会输出源文件绝对路径、`行:列`、源码行、`^` 指针和规则说明，预期构建错误不会打印 traceback。

`compile` 和 `pack` 会在执行前把匹配到的所有 Python 源模块备份到 `examples/generation/bak/<project>_<yyyyMMdd_HHmmss>/`，同一秒冲突时追加 `_1`、`_2` 等后缀。每次构建还会把完整控制台输出同步写入 `logs/build/<yyyy-MM-dd>/build_<project>_<HH_mm_ss>.log`（每次构建一个新文件；tee 行为），控制台仍实时显示。`uv run` 返回后、`pause` 前，`build.bat` 会再次回显完整构建日志，避免终端刷新导致内容丢失；设置 `RPC_BUILD_ECHO_LOG=0` 可关闭成功构建的回显；构建失败时仍强制回显完整日志。`refresh` 产出的 Python 脚本后端运行时需要 Python 解释器：优先用 `PYF_PYTHON`；未设置时若 `RPC_PROJECT_ROOT` 已设置且 `%RPC_PROJECT_ROOT%\.venv\Scripts\python.exe` 存在则用它；否则回退到 PATH 中的 `python`。

详细的 Zig 放置要求见[工具链说明](./toolchain/README.md)。

### 构建项目与 RPC 模块

`build.json` 中的每个构建项目生成一个 DLL 和一个 Python 后端。项目通过 `useModuleFilesList` 选择模块文件，每个选中的 `.py` 文件是一个 RPC 模块：

```text
examples/generation/modules/
├── __init__.py
├── sample.py      → MesSample.cs（namespace Py）
└── clac.py        → MesClac.cs（namespace Py）
```

命名规则：

- 每个模块生成一个独立 C# 文件，wrapper class 名称为文件名的 PascalCase 去下划线形式（例如 `mes_fixture.py` → `MesFixture.cs`、`device_api.py` → `DeviceApi.cs`），所有生成模块共用 namespace `Py`。
- 函数生成到 wrapper class 的 `public static` 方法中，方法名保持 Python 原名，不追加 `_pyf` 后缀。模块顶部 docstring 会作为 wrapper class 的 XML `<summary>`；没有模块 docstring 时使用默认说明。C# namespace 本身不附加 XML 注释。
- DTO 和有状态类是 wrapper class 的嵌套 `public sealed` 类型，类名同样使用 PascalCase 去下划线；不再生成顶层 DTO 类或 `<模块名>_Functions` 类，也不保留兼容别名。
- 有状态类的实例方法也保持 Python 原名，例如 `Device.update` 生成 C# `update`。
- 运行引擎类统一放在 `ModulePlatform.PyfRpc`，生成的项目运行入口固定为 `Runtime`。脚本后端检测到输出目录 `meta.json` 内容变化后，会在下一次 RPC 调用前自动 `Runtime.Restart()`；已有有状态类实例会失效。打包后端（`demo_rpc.exe`）不启用热重载，仍需重启宿主程序。

模块公开规则：

- 模块有 `__all__` 时，只扫描其中的顶层函数和类；`__all__` 中的名称必须是当前模块的顶层函数或类；导出函数若使用模块内 DTO，该 DTO 也必须出现在 `__all__` 中。显式 `__all__ = []` 表示辅助模块：不生成 RPC 命名空间，也不执行 RPC 模块顶层规则检查，但会复制到后端供其他模块导入。
- 没有 `__all__` 时，导出所有公开的顶层函数和类，跳过 `_` 开头的名称。
- `__init__.py` 是包标记，不作为 RPC 模块；`_` 开头的目录和文件不作为 RPC 模块，但仍会作为依赖复制到生成后端供 Python 导入。
- 同一个项目内不同目录的模块文件名必须唯一，否则生成的 wrapper class 会冲突。
- 模块内可以使用 `Ref[T]` / `Out[T]` 参数，也可以定义 DTO 和有状态类；DTO 类型目前按模块解析，跨模块 DTO 引用暂不支持。
- 首版支持实例方法和 `__init__`，不支持 `@staticmethod`、`@classmethod`；有状态类构造参数仍只支持标量类型和 `datetime`。

## 构建产物

以项目 `sample` 和 `modules/sample.py`、`modules/clac.py` 为例：

```text
examples/generation/
├── build.bat / build.json     Windows 薄启动器与项目配置
├── modules/
│   ├── __init__.py
│   ├── sample.py
│   └── clac.py
├── bak/
│   └── sample_<yyyyMMdd_HHmmss>/  compile/pack 前的源码备份
└── sample/
    └── generated/
        ├── python/
        │   ├── meta.json
        │   ├── sample_rpc_server.py
        │   └── modules/
        │       ├── __init__.py
        │       ├── sample.py
        │       └── clac.py
        └── csharp/
            ├── Runtime.cs
            ├── Sample.cs
            └── Clac.cs

<outputPath>/                   sample.dll、sample_rpc_server.py、modules/ 及运行依赖
```

`projectName` 决定 DLL 和后端文件名：项目 `sample` 对应 `sample.dll`、`sample_rpc_server.py` 和打包时的 `sample_rpc.exe`。`generated/` 中的文件由工具生成，不要手工编辑。修改 Python 源码后重新构建，并部署同一次构建生成的 DLL 和后端。

## C# 调用

当前 demo 项目的模块分别生成 `Py.MesFixture`、`Py.MesWorkpiece` 等 wrapper class：

```csharp
using System;
using ModulePlatform.PyfRpc;

Runtime.Start();
try
{
    double a = 0;
    Py.Sample.random_num_out(ref a);
    Console.WriteLine(a);
    Console.WriteLine(Py.Sample.random_num());
    Console.WriteLine(Py.MesVariables.get_variables("c.a"));
}
finally
{
    Runtime.Stop();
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
public static void swap(ref int a, ref int b);
public static bool try_parse(string text, out int result);
```

规则：

- 包装内支持当前类型：标量、`datetime`、一维/二维标量或 datetime 数组、DTO、一维 DTO 数组；
- 不支持 `dict`、`None`、嵌套 `Ref[Out[T]]`、二维 DTO 数组；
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

- **编译阶段日志**：`build_<project>_<HH_mm_ss>.log`，每次由 `build.bat` 进入构建编排器（`refresh` / `compile` / `pack`，选择构建项目之后）生成一个新文件，完整记录构建信息并 tee 到控制台；`uv` 返回后、`pause` 前默认再次回显完整日志，设置 `RPC_BUILD_ECHO_LOG=0` 可关闭成功构建的回显；构建失败时仍强制回显完整日志。
- **运行阶段日志**：`runtime_<project>_<HH_mm_ss>.log`，每次 C# `StdioRpcClient.Start()` 启动尝试生成一个新文件（包括 `Restart`、超时自动重启、启动失败或 breaker 阻止启动）；运行期间跨过本地午夜时，会自动在次日目录下创建新的会话文件继续写入，采用 JSON Lines，只记录重要生命周期事件、严重 RPC 错误和业务显式写入的日志。
- 同一秒内如果文件名已存在，追加 `_1`、`_2` 等后缀，不覆盖已有日志；项目选择前的项目根/配置错误只显示控制台。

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

业务记录会自动附带当前 `request_id`、`method` 和 `module`，消息与显式传入的 `fields` 会以 JSON Lines 写出，并由 C# 端捕获进入 `runtime_<project>_<HH_mm_ss>.log`。

## 运行时配置

生成的 `ModulePlatform.PyfRpc.Runtime` 默认按 30 秒超时、超时不自动重启、3 次/60 秒熔断运行。不调用 `Configure` 时按默认值；默认值统一在 `src\csharp\ModulePlatform.PyfRpc\RpcDefaults.cs` 的 `RpcDefaults` 常量里定义（生成 Runtime、`StdioRpcClient`、`BackendLocator` 共用）。需要特殊配置时在 `Start()` 之前（或 `Stop()` 之后）调用一次：

```csharp
Runtime.Configure(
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
- 数组支持一维/二维基础标量或 `datetime`（`list[T]`、`list[list[T]]`），以及一维 DTO 数组（`list[DTO]`）；二维 DTO 数组会报 `RPC-SCAN-DTO-ARRAY`，三维及以上数组会报 `RPC-SCAN-ARRAY-RANK`。
- DTO 是无实例方法、字段全部显式注解且 `__init__` 参数与字段一一对应的普通类。DTO 最多嵌套三层；DTO 数组容器不计入嵌套层数；循环引用（包括通过 `list[DTO]`）和超过三层的嵌套会在构建时报错。
- 有状态代理类通过 `instance_id` 调用实例方法；其构造参数仅支持基础标量，不接受 `list[DTO]`；不支持 `@staticmethod`、`@classmethod`。
- 函数和实例方法参数可使用 `Ref[T]` / `Out[T]` 模拟 C# `ref/out`；内部类型沿用当前受支持类型（包括一维 `list[DTO]`），不能嵌套、不能带默认值，不能用于构造函数或 DTO 字段。
- 模块的 `__all__` 同时控制函数和类；没有 `__all__` 时只导出公开名称；`__all__` 条目必须是顶层函数或类。
- 同一个构建项目内的模块文件名必须唯一；不同模块中的同名类可以因为命名空间不同而共存，但跨模块 DTO 引用暂不支持。
- `dict`、`dict[str, int]`、`list[dict[str, int]]`、`dict[str, list[float]]` 等字典注解已移除，会报 `RPC-SCAN-TYPE-DICT`。需要动态 JSON 时写 `str` 并在 Python 函数内部解析。
- 不支持装饰器、继承、元类、异步函数、仅位置参数、变长参数、模块级赋值（`__all__` 除外）和类变量等结构。

生成期错误使用统一错误码，例如 `RPC-SCAN-TYPE-DICT`、`RPC-SCAN-ARRAY-RANK`、`RPC-SCAN-DTO-DEPTH`、`RPC-SCAN-DTO-CYCLE`、`RPC-SCAN-DTO-ARRAY`、`RPC-SCAN-REF-NESTED`、`RPC-SCAN-REF-DEFAULT`、`RPC-SCAN-REF-LOCATION`、`RPC-SCAN-ALL`、`RPC-SCAN-CS-NAME` 和 `RPC-SCAN-PROJECT`；其中二维 DTO 数组报 `RPC-SCAN-DTO-ARRAY`。

## 目录

```text
src/python_csharp_rpc_bridge/  Python 扫描器与生成器
src/csharp/                   C# RPC 桥接库
setup.ps1                     环境检查与依赖安装脚本
examples/generation/          生成示例：build.json 项目配置、modules/ 业务模块和生成物
examples/csharp/              C# 调用示例源码
examples/python/              Python 手动调用示例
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
- [ADR 0006：一维 DTO 数组](./docs/adr/0006-dto-arrays.md)：一维 `list[DTO]` 的类型映射、嵌套层数和限制。
- [ADR 0007：多模块构建项目与命名空间](./docs/adr/0007-multi-module-projects.md)：项目配置、模块文件选择、命名空间、DTO/类导出和 `Runtime` 入口。
- [ADR 0008：静态导入与自包含打包](./docs/adr/0008-static-imports-for-pack.md)：`pack` 单文件后端、Nuitka 静态依赖发现与缺失依赖前置失败。
- [ADR 0004：按次日志文件](./docs/adr/0004-per-run-log-files.md)：每次构建/每次 runtime 启动独立日志文件、日期分层和业务日志 API。
- [ADR 0003：ref/out 值语义](./docs/adr/0003-ref-out-value-semantics.md)：Ref/Out 包装、outputs 协议和原子回写规则。
- [ADR 0009：辅助模块与单变量类型化封装](./docs/adr/0009-helper-modules-and-typed-variable-wrappers.md)：`__all__ = []` 辅助模块、原始 JSON 更新和单变量强类型封装。
- [ADR 0010：元数据驱动的脚本后端热重载](./docs/adr/0010-metadata-driven-script-reload.md)：输出目录 `meta.json` 指纹与 `Runtime.Restart()`。
- [Zig 工具链](./toolchain/README.md)：`pack` 打包所需的 Zig 配置。
