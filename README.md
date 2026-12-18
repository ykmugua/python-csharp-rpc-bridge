# Python-C# RPC Bridge

将 Python 业务模块接入 C# 应用。构建工具扫描 Python 接口，生成 RPC 服务端、接口元数据和 C# 调用 API；C# 桥接库启动独立 Python 进程，通过长度前缀 JSON 请求调用业务代码。

支持强类型 DTO、Python `datetime`、一维/二维标量数组和有状态的 Python 类实例代理。`dict`、`dict[...]` 和包含 `dict` 的 `list` 已移除；需要弱类型 JSON 时使用 `str`，需要字段语义时使用 DTO。

## 工作流程

1. 在 `modules/` 编写 Python 模块，例如 `sample.py`。
2. 生成器检查函数和类接口，输出 Python RPC 服务端与 C# API。
3. .NET 构建将通用桥接库和生成的 C# API 编译成 DLL。
4. C# Runtime 启动 Python 后端，再转发函数、DTO 参数和类实例调用。

Python 代码不会被翻译成 C#；业务逻辑仍由 Python 进程执行。

## 快速开始

### 环境

- Python 3.14 或更高版本
- [uv](https://docs.astral.sh/uv/)
- .NET SDK 8，用于构建目标为 .NET Framework 4.8 的桥接库
- `pack` 独立打包需要 Nuitka 和 Zig；`refresh`、`compile` 不需要 Zig

### 构建示例

在 Windows PowerShell 仓库根目录运行：

```powershell
uv sync --locked
uv run --locked python -m pytest -q
.\modules\build.bat
```

脚本会列出 `modules/` 下的 Python 文件。选择 `sample.py` 后，再选择构建模式：

- **refresh**：刷新 `generated/` 内容，把生成的 Python 文件更新到输出目录，并删除旧的打包 EXE。不重新编译 DLL，也不打包。
- **compile**：在 `refresh` 的基础上，用 .NET Framework 4.8 重新编译模块 DLL。
- **pack**：在 `compile` 的基础上，通过 Nuitka + Zig 生成独立后端 EXE 并放入输出目录；需要在 `toolchain/zig-*` 下放置一个 Zig 发行目录。

三种模式都会刷新 `generated/`。本地构建输出目录由 `modules/build.json` 的 `outputRoot` 决定，脚本固定追加 `out/net48`。`outputRoot` 必须是绝对路径，例如：

```json
{
  "outputRoot": "D:/rpc-build"
}
```

对应输出目录为：

```text
D:/rpc-build/out/net48
```

`compile` 和 `pack` 会在执行前把当前选中的 Python 入口文件备份到 `modules/bak/`，文件名格式为 `<module>_<yyyyMMdd_HHmmss>.py`。`refresh` 产出的 Python 脚本后端运行时需要 Python 解释器；默认使用 PATH 中的 `python`，也可通过 `PYF_PYTHON` 指定解释器。

详细的 Zig 放置要求见[工具链说明](./toolchain/README.md)。

## 构建产物

以 `sample.py` 为例，构建后目录如下：

```text
modules/
├── sample.py
└── sample/
    ├── generated/
    │   ├── python/             元数据、RPC 服务端和业务源码副本
    │   └── csharp/             Runtime、函数门面、DTO 和类代理
    ├── bak/                   compile/pack 前的 Python 源码备份
└── <outputRoot>/out/net48/  sample.dll、Python 后端及运行依赖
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
modules/                      Python 业务模块、生成文件和构建产物
examples/csharp/              可选 C# 调用示例源码
tests/                        自动化测试
toolchain/                    本地 Zig 工具链目录
doc/                          项目介绍与需求说明
docs/adr/                     架构决策记录
GLOSSARY.md                   项目术语表
```

## 其他文档

- [项目介绍](./doc/项目介绍.md)：架构、模块接入、运行时和手动构建说明。
- [需求说明](./doc/需求说明.md)：功能范围、接口约束和验收标准。
- [AI 生成 Python 代码规范](./doc/AI生成Python代码规范.md)：规范 AI 生成的业务模块结构、注解和限制。
- [Zig 工具链](./toolchain/README.md)：`pack` 打包所需的 Zig 配置。

