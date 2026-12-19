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

脚本会写入用户级环境变量 `RPC_PROJECT_ROOT`，缺失时下载安装 uv，并由 uv 安装/同步 Python 依赖；.NET SDK 和 Zig 缺失时会先询问是否安装或下载，拒绝时给出官方下载链接。只检查当前环境、不做任何修改时加 `-CheckOnly`：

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

`build.bat` 通过环境变量 `RPC_PROJECT_ROOT` 定位项目根（未设置时回退到相对自身位置的 `..\..`），模块与备份目录相对自身位置，产物目录直接取 `build.json` 的 `outputRoot`；设置 `RPC_PROJECT_ROOT` 后可在任意目录用 `%RPC_PROJECT_ROOT%\examples\generation\build.bat` 调用。脚本会列出 `examples/generation/` 顶层的 Python 文件。选择 `sample.py` 后，再选择构建模式：

- **refresh**：刷新 `generated/` 内容，把生成的 Python 文件更新到输出目录，并删除旧的打包 EXE。不重新编译 DLL，也不打包。
- **compile**：在 `refresh` 的基础上，用 .NET Framework 4.8 重新编译模块 DLL。
- **pack**：在 `compile` 的基础上，通过 Nuitka + Zig 生成独立后端 EXE 并放入输出目录；需要在 `toolchain/zig-*` 下放置一个 Zig 发行目录。

三种模式都会刷新 `generated/`。本地构建输出目录由 `examples/generation/build.json` 的 `outputRoot` 直接决定（不再追加子目录）。`outputRoot` 必须是绝对路径；当前仓库配置为 `E:/personal/xqk/rpc-build`，换机器时改成本机目录即可。例如：

```json
{
  "outputRoot": "E:/personal/xqk/rpc-build"
}
```

对应输出目录为：

```text
E:/personal/xqk/rpc-build
```

`compile` 和 `pack` 会在执行前把当前选中的 Python 入口文件备份到 `examples/generation/bak/`，文件名格式为 `<module>_<yyyyMMdd_HHmmss>.py`。`refresh` 产出的 Python 脚本后端运行时需要 Python 解释器：优先用 `PYF_PYTHON`；未设置时若 `RPC_PROJECT_ROOT` 已设置且 `%RPC_PROJECT_ROOT%\.venv\Scripts\python.exe` 存在则用它；否则回退到 PATH 中的 `python`。

详细的 Zig 放置要求见[工具链说明](./toolchain/README.md)。

## 构建产物

以 `sample.py` 为例，构建后目录如下：

```text
examples/generation/
├── build.bat / build.json     交互式构建入口与输出根配置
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
- `dict`、`dict[str, int]`、`list[dict[str, int]]`、`dict[str, list[float]]` 等字典注解已移除，会报 `RPC-SCAN-TYPE-DICT`。需要动态 JSON 时写 `str` 并在 Python 函数内部解析。
- 不支持装饰器、继承、元类、异步函数、仅位置参数、变长参数、模块级赋值和类变量等结构。

生成期错误使用统一错误码，例如 `RPC-SCAN-TYPE-DICT`、`RPC-SCAN-ARRAY-RANK`、`RPC-SCAN-DTO-DEPTH`、`RPC-SCAN-DTO-CYCLE` 和 `RPC-SCAN-DTO-ARRAY`。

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
```

## 其他文档

- [项目介绍](./docs/项目介绍.md)：架构、模块接入、运行时和手动构建说明。
- [需求说明](./docs/需求说明.md)：功能范围、接口约束和验收标准。
- [AI 生成 Python 代码规范](./docs/AI生成Python代码规范.md)：规范 AI 生成的业务模块结构、注解和限制。
- [ADR 0001：DTO 与有状态代理](./docs/adr/0001-dto-by-value-vs-stateful-proxy.md)：DTO、datetime、二维数组与移除 dict 的决策记录。
- [Zig 工具链](./toolchain/README.md)：`pack` 打包所需的 Zig 配置。

