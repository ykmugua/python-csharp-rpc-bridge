# Python-C# RPC Bridge — 当前进度

## 已完成（目录整理 + DTO 修复 + 环境/构建脚本）
- 目录结构：生成示例在 `examples/generation/`（`build.bat`、`build.json`、`sample.py`、`modules/_arithmetic.py`、`sample/generated/`）；调用示例在 `examples/csharp/`；`src/csharp/ModulePlatform.PyfRpc/` 已去掉多余 `src`。
- DTO：`cs_gen.py` 生成 `[JsonPropertyName("<python_field>")]`，已重新生成 `Class_a.cs` / `Class_b.cs`，测试与需求说明已同步。
- `setup.ps1`（根目录，Windows PowerShell 5.1 兼容，UTF-8 BOM）：
  - 写入用户级 `RPC_PROJECT_ROOT`；
  - 先检查/下载 uv（官方 install.ps1），再 `uv python find/install 3.14` + `uv sync --locked` 安装 Python 依赖；
  - .NET SDK 8+ 缺失时先询问是否 winget 安装，拒绝/失败给官方链接；
  - Zig 仅 pack 需要，缺失时先询问是否下载 0.17.0（校验 SHA256 解压到 `toolchain/`），拒绝给链接；
  - `-CheckOnly` 只检查不改环境；实测默认与 `-CheckOnly` 均 exit 0。
- 修复 `build.bat` 在含 `()` 的路径（如 `新建文件夹 (3)`）下崩溃：块内路径变量改用延迟展开 `!VAR!`；读取 `build.json` 时用 `chcp 65001` + `PYTHONIOENCODING=utf-8` 避免中文 `outputRoot` 乱码，读完恢复代码页。
- `examples/generation/build.bat`：
  - `PROJECT_ROOT` 读取 `RPC_PROJECT_ROOT` 环境变量（未设置时回退到 `%~dp0..\..`），`BAT_DIR` 取 `%~dp0`，不硬编码示例路径；
  - `OUTPUT_DIR=%OUTPUT_ROOT%`，产物直接写入 outputRoot（不再拼 `out\net48`）；
  - build.json 解析改用 `uv run --quiet --project "%PROJECT_ROOT%" python -c ...`，不依赖系统 python。
- 同步更新：`SampleExample.csproj` 默认 `PyfOutputDir=E:\personal\xqk\rpc-build`、CI（`${{ runner.temp }}/rpc-build`）、README、docs、toolchain README、GLOSSARY（Build output root 直出；新增 Project root variable）。

## 验证
- `setup.ps1` 默认与 `-CheckOnly`：exit 0；用户级 `RPC_PROJECT_ROOT=E:\personal\xqk\python-csharp-rpc-bridge`。
- `uv run python -m pytest -q`：41 passed。
- 从 `C:\` 带 `RPC_PROJECT_ROOT` 运行 `examples\generation\build.bat`：成功；不设环境变量时的相对路径回退也成功；compile 输出到 `E:\personal\xqk\rpc-build\sample.dll`。
- `dotnet build examples\csharp\SampleExample.csproj -c Release`：0 warnings / 0 errors；`SampleExample.exe` exit 0（DTO、嵌套 DTO、数组、TextProcessor 正常）。

## 运行时 Python 解释器选择（BackendLocator）
- 解析顺序：`PYF_PYTHON`（显式覆盖）→ `%RPC_PROJECT_ROOT%\.venv\Scripts\python.exe`（存在时）→ PATH 中的 `python`；`pack` 的 `<module>_rpc.exe` 优先于脚本。
- 验证：清空 PATH 中的 Python 并设置 `RPC_PROJECT_ROOT` 后运行 `SampleExample.exe`：exit 0；两者都没有时运行失败；`pytest` 41 passed。

## 备注
- 旧输出目录 `E:\personal\xqk\rpc-build\out\net48` 仍在（策略限制未能自动删除），可手动删除；示例构建的 `**/*.py` 可能把其中旧文件一并复制。
- `build.bat` 备份文件名用 `%DATE%`，中文区域带“周六/周X”（既有行为，未改）。
- 所有改动留在工作区，尚未 commit。

## 超时 / 超时后重启 / 熔断配置（本轮）
- `SampleRuntime.Configure(timeoutMs = 30_000, restartOnTimeout = false, breakerThreshold = 3, breakerWindowMs = 60_000)`：可选；不调用按默认值；`Start()` 前或 `Stop()` 后调用；运行中调用抛 `InvalidOperationException`；`breakerThreshold = 0` 禁用熔断。
- `StdioRpcClient`：新增 `restartOnTimeout` 构造参数；超时 `FailBackend` 返回是否由本调用触发失败（防并发双杀/双重启）；`restartOnTimeout=true` 时同步 `TryAutoRestart()`；`breakerThreshold=0` 时 `RecordCrash`/`IsBreakerOpen` 直接放行。
- `BackendLocator.CreateClient` 新增可选 `defaultTimeoutMs / breakerThreshold / breakerWindow / restartOnTimeout` 并传递到 `StdioRpcClient`。
- 生成的 Runtime 模板（`cs_gen.py`）：新增 `Configure`；`StartCore` 复用同一个 `StdioRpcClient`（崩溃计数跨 `Restart()` 保留）；`StopCore` 仅 `Stop()` 不销毁 client；`Configure` 会销毁旧 client 以应用新配置；`Client` 属性检查 `_started`。
- 验证（临时模块 `slowmod` + C# harness）：不调用 Configure 的默认值 30_000/false/3/60_000；400ms 超时触发；默认超时后 `NotRunning`；运行中 Configure 抛 `InvalidOperationException`；3 次超时后手动 Restart 被熔断（`Restart circuit breaker is open.`）；`restartOnTimeout=true` + `breakerThreshold=0` 连续 3 次自动重启成功且旧 `Counter` 代理报 `NotInitialized`；`breakerThreshold=2` 时第 2 次自动重启被熔断；`Configure(timeoutMs: 0)` 抛 `ArgumentOutOfRangeException`。全部通过。

## 待确认（用户工作区并发改动）
- 用户在 `examples/generation/sample.py` 换成了自己的 HTTP 模块（`send_hearbeats` / `send_test_start` / `send_test_end` / `random_num`，依赖 `requests`），`pyproject.toml`/`uv.lock` 加了 `requests`，出现 `.vscode/`；未回退这些改动。
- 因示例接口变化：`tests/test_business.py` 收集失败（KeyError: TextProcessor）、`tests/test_generators.py::test_generated_rpc_and_facade_cover_the_sample` 失败（找不到 `modules/_arithmetic.py`）；其余 35 个测试通过。
- `examples/csharp/Program.cs` 仍调用旧示例 API（Add/Echo/Fun_b/TextProcessor），与新 sample.py 不匹配。

## 默认值单点配置（RpcDefaults）
- 新增 `src\csharp\ModulePlatform.PyfRpc\RpcDefaults.cs`：`TimeoutMs = 30_000`、`RestartOnTimeout = false`、`BreakerThreshold = 3`、`BreakerWindowMs = 60_000`（唯一字面量定义）。
- `StdioRpcClient`、`BackendLocator.CreateClient` 的默认参数改用 `RpcDefaults.*`（`breakerWindow` 默认 `TimeSpan.FromMilliseconds(RpcDefaults.BreakerWindowMs)`）；`cs_gen.py` 生成 Runtime 的字段与 `Configure` 参数默认值也引用 `RpcDefaults.*`。
- 重新生成并验证：`dotnet build` 0 warnings / 0 errors；slowmod + harness 全部检查通过。

## 生成门面移除 jsonArgs 重载（本轮）
- `cs_gen.py::_gen_methods`：只生成强类型参数入口；不再生成 `(string jsonArgs)` 重载，也不再为单 `str` 参数函数生成 `_json` 入口；删除不再使用的 `_all_base`。
- `StdioRpcClient` 上的 `jsonArgs` 重载保留（库级逃生口，不属于生成门面）。
- 同步更新 `docs\需求说明.md` 5.4 #7 与 `tests\test_generators.py`（断言生成门面不含 `jsonArgs`）；重新生成 `examples\generation\sample\generated\csharp\SampleFunctions.cs`（只剩 `Send_hearbeats_pyf(device_id, stationunit)` 等强类型方法）。
- 验证：`dotnet build` 0 warnings / 0 errors；slowmod + harness `ALL CHECKS PASSED`；自包含 pytest 34 passed（完整 pytest 仍受用户替换 sample.py 导致的 2 个旧断言失败影响）。

## 修复 CI（测试与 C# 示例匹配新 sample）
- `tests\test_business.py`：改为只测 `tests\fixtures\business.py`（add / summarize / TextProcessor），不再直接运行可编辑的 `examples\generation\sample.py`。
- `tests\test_generators.py`：`test_generated_rpc_and_facade_cover_the_sample` 改为通用断言（生成成功、SampleFunctions 存在、无 jsonArgs、Runtime.Configure 使用 RpcDefaults）；新增 `test_generated_facade_covers_dto_and_local_dependency` 保留 DTO JsonPropertyName + 本地依赖复制 + 强类型签名覆盖。
- `examples\csharp\Program.cs`：更新为当前 sample API（`Random_num_pyf()`、`Send_hearbeats_pyf`、`Send_test_start_pyf`、`Send_test_end_pyf`）。
- 重新生成 sample 产物（含用户将 random_num 改为 float 的改动）。
- 验证：`uv run python -m pytest -q` → 40 passed；bridge DLL + 示例构建 0 warnings / 0 errors；`SampleExample.exe` exit 0（HTTP 接口在无本地服务时返回 False）。
