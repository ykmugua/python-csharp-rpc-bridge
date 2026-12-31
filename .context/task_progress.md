# Python-C# RPC Bridge — 当前进度

## 已完成

- `ref/out` 值语义实现：`Ref[T]`/`Out[T]`、`OutputNotAssigned`、扫描器 direction、Python `outputs` 响应、C# `ref/out` 生成和 `RpcInvocationResult`；临时 C# 端到端调用验证成功。
- 日志机制已按用户最新要求改为按次文件：`logs/build/<yyyy-MM-dd>/build_<module>_<HH_mm_ss>.log`（每次 `build.bat` 的 refresh/compile/pack）和 `logs/runtime/<yyyy-MM-dd>/runtime_<module>_<HH_mm_ss>.log`（每次 `StdioRpcClient.Start()` 尝试）；同秒冲突自动追加 `_1`、`_2`。
- `examples/generation/build.bat` 的 build log 路径已改造；`RuntimeLogWriter.BeginSession()` 已改造并接入 `StdioRpcClient.Start()`。
- 删除旧 `docs/adr/0002-runtime-logging.md`，新增 `docs/adr/0004-per-run-log-files.md`，同步 README、GLOSSARY、需求说明、项目介绍、AI 规范。
- 验证：`uv run python -m pytest -q` 57 passed；`dotnet build src/csharp/ModulePlatform.csproj -c Release --no-restore` 0 warnings/errors。
- 实测 build.bat 生成 `logs/build/2026-12-22/build_sample_00_36_27.log`；两次 runtime 启动生成 `runtime_sample_00_37_18.log` 和 `runtime_sample_00_37_45.log`。

## 待办

- 无。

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

## build.bat 跨机器诊断修复

- `UV_CMD` 优先 `uv`（PATH），找不到时回退 `%USERPROFILE%\.local\bin\uv.exe`（uv 官方安装脚本默认位置）；生成/打包调用统一用 `%UV_CMD% run`。
- 读取 build.json：`uv run ... > "%TEMP%\rpc_output_root_*.txt"` 后立即保存 `%errorlevel%`；在 chcp 65001 下用 `type` + `for /f` 读回；再恢复代码页。修复了原来 for/f + chcp 把真实失败退出码吞掉、只显示 “outputRoot was not resolved” 的问题。
- 失败时现在显示 `[RPC-BUILD-CONFIG] Failed to read outputRoot from build.json; exit code N` + `run setup.ps1 first` 提示。
- 验证：移除 PATH 中的 uv 但保留 `%USERPROFILE%\.local\bin\uv.exe` → 正常读取配置；两者都没有 → 报 exit code 9009 与 setup.ps1 提示；正常 refresh 通过。

## build.json 多输出路径 + build.bat 选择输出根（本轮）
- `examples\generation\build.json`：`outputRoot` 改为数组（保留 I:\WoLei\python-csharp-rpc-bridge\examples\out、E:\personal\xqk\python-csharp-rpc-bridge\examples\out），同时兼容旧的单个字符串格式。
- 新增 `src\python_csharp_rpc_bridge\build_tools\config.py`：`read_output_roots()` 校验字符串/数组、非空绝对路径（PureWindowsPath，支持非 Windows 上测试）、去空白/末尾斜杠、规范分隔符、按序去重；缺失/空数组报 `[RPC-BUILD-CONFIG] outputRoot requires at least one absolute path.`；作为 `python -m ...config` CLI 每行输出一个根。
- `examples\generation\build.bat`：配置读取改用 `python -m ...config`；收集 OUTPUT_ROOT_1..N；选定源文件与构建模式后：1 条自动选中，多条列出编号提示选择，非法输入 `Invalid output root selection.` 并失败；随后才进入日志包装与构建；`OUTPUT_DIR` 取选中项。顺带把 tee_log 调用改为 `%UV_CMD% run`。
- 新增 `tests\test_build_config.py`（12 个测试：数组/旧字符串/规范化去重/非法形状/CLI）。
- 更新 README、docs/需求说明、docs/项目介绍、docs/AI生成Python代码规范、GLOSSARY。
- 验证：`uv run python -m pytest -q` → 69 passed；build.bat 数组菜单选 2 → compile 成功写入 `examples\out`（0 warnings/0 errors，日志记录 output_dir）；非法输入 9 → `Invalid output root selection.`；旧单字符串配置无误自动选中并 refresh 成功。

## build_tools -> build 重构、日志回显与构建诊断（本轮）
- `src\python_csharp_rpc_bridge\build_tools\` 整体重命名为 `src\python_csharp_rpc_bridge\build\`：`build.py` -> `generator.py`，`build_cli.py` -> `cli.py`；同步更新 console script、全部导入、测试、README、GLOSSARY、需求/项目/AI 规范、ADR 0005，并将 `.gitignore` 的 `build/` 改为 `/build/` 且补充 `*.onefile-build/`。
- `examples\generation\build.bat` 保持薄启动器：读取 `RPC_PROJECT_ROOT`、查找 `uv`、不再传 `--quiet`、调用 `python -m python_csharp_rpc_bridge.build.cli`，并通过临时 log pointer 在 `uv` 返回后、`pause` 前回显完整构建日志；失败构建强制回显，成功构建可用 `RPC_BUILD_ECHO_LOG=0` 关闭。
- `BuildLogger` 统一终端文本输出和日志 CRLF 换行，避免 Windows 控制台/`type` 回显时出现行覆盖或内容显示不全；构建失败日志即使设置了 `RPC_BUILD_ECHO_LOG=0` 仍会完整回显。
- 构建编排保留多输出根选择、零填充备份名与同秒 `_1`/`_2` 后缀、暂存目录成功后替换 `generated/`、扫描错误绝对路径 + `行:列` + 源码行 + `^` 指针 + 规则说明且预期错误不打印 traceback；修复 Nuitka `.build`/`.dist`/`.onefile-build` 文件被复制到输出目录的问题。
- 补齐测试：`tests\test_build_cli.py` 覆盖备份命名、日志命名、输出根/模式/模块选择、暂存替换、日志 pointer、CRLF 输出与跳过 Nuitka 构建产物；`tests\test_build_config.py` 覆盖多输出根配置；sample 相关测试改用临时合法模块，避免受工作区 `sample.py` 状态影响。
- 用户侧：`examples\generation\sample.py` 为 requests 版本并包含 `random_num_out` / `Ref` 改动；`sample_demo.py` 的手动演示代码修正为 `data: Ref[float] = Ref(1.0)`，直接运行成功；`sample_demo.py` 仍在 `examples\generation` 下，build.bat 会把它列为可选模块。
- 验证：`uv run --locked --project . python -m pytest -q` -> 87 passed；`build.bat` 在 `%TEMP%` + `RPC_PROJECT_ROOT` 下 compile 冒烟通过；失败路径 `RPC_BUILD_ECHO_LOG=0` 验证仍回显完整 `WinError 3` 日志且日志无裸 LF；`uv build --wheel` 成功且 wheel 包含完整 `python_csharp_rpc_bridge.build` 包。

## %RPC_PROJECT_ROOT% 占位符支持与 build.json 更新（本轮）
- `src\python_csharp_rpc_bridge\build\config.py`：`read_output_roots(config_file, project_root=None)` 新增项目根参数；支持大小写不敏感的 `%RPC_PROJECT_ROOT%` 占位符，在绝对路径校验/规范化/去重前展开；未传项目根时回退读取 `RPC_PROJECT_ROOT` 环境变量；无法解析时明确报 `[RPC-BUILD-CONFIG] %RPC_PROJECT_ROOT% cannot be resolved...`；`--project-root` 加入配置 CLI。
- `src\python_csharp_rpc_bridge\build\cli.py`：将 `build.bat` 传入的 `project_root` 传给 `read_output_roots()`，使无环境变量时也能展开占位符。
- `examples\generation\build.json`：第二个输出根改为 `%RPC_PROJECT_ROOT%\examples\out`（保留第一个 I: 路径）。
- 同步 README、GLOSSARY、需求说明、项目介绍、AI 生成规范，并补充 `tests\test_build_config.py` 与 `tests\test_build_cli.py` 的占位符/环境变量/CLI 集成测试；sample 的生成 Python 源文件与 meta.json 同步更新。
- 验证：`uv run --locked --project . python -m pytest -q` -> 92 passed；`python -m python_csharp_rpc_bridge.build.config --project-root E:\personal\xqk\python-csharp-rpc-bridge examples\generation\build.json` 输出 I:\... 与 E:\... 两个根；不传项目根且无环境变量时返回明确错误。

## 多模块项目配置与命名空间重构（2026-12-23）

- `build.json` 切换为 `useProject` + `projectList`，每项包含 `projectName`、`useModuleFilesList`、`outputPathList`；模块文件支持精确路径与 glob（`*`/`?`/`**`），自动去重并跳过 `__init__.py`、`_` 开头文件和目录、`__pycache__`/`generated`/`bak`。
- `useProject` 为空或找不到对应项目时，列出 `projectList` 并输入数字选择；有效 `useProject` 直接构建。
- 一个项目生成一个 DLL 和一个 Python RPC 后端；匹配到的每个 `.py` 文件映射为 `Py.<首字符大写文件名>` 命名空间，函数类命名为 `<首字符大写文件名>_Functions`，函数名保持 Python 原名且无 `_pyf`；DTO/有状态类位于模块命名空间，类名首字符大写。
- 运行引擎入口统一为 `ModulePlatform.PyfRpc.Runtime`，不再生成 `<模块名>Runtime`。
- 模块支持 `__all__` 控制函数和 DTO/有状态类；`Ref/Out`、DTO、数组、实例方法等规则按模块作用域解析，跨模块 DTO 引用暂不支持。
- 删除旧 `wrapperSources` 自动包装注入与 `tee_log.py`；`sample.py`、`mes_api.py`、`clac.py` 位于 `examples/generation/modules/`，`sample_demo.py` 位于 `examples/python/`。
- 同步更新 CI、README、需求说明、项目介绍、AI 规范、GLOSSARY、ADR 0007 和自动化测试；重新生成 `examples/generation/sample/generated` 与 `examples/generation/demo/generated`。
- 验证：`pytest -q` 115 passed；按 CI 命令生成 artifact 后 `git status --porcelain` 无变更；C# 桥接库与示例编译通过（0 warnings/errors）。

## 修复示例调用与运行时 Python 诊断（2026-12-23）

- `examples/csharp/Program.cs` 中的 MES 示例调用改为 `Py.Mes_api.Mes_api_Functions.*`，与当前 `build.json` 中 `useProject: demo` 和 `modules/mes_api.py` 命名一致。
- 诊断 `The Python backend is not running`：最新 runtime 日志显示 `executable: python`，系统 Python 缺少 `python_csharp_rpc_bridge` 模块导致后端启动后立即 EOF；设置 `RPC_PROJECT_ROOT` 或 `PYF_PYTHON` 指向项目 `.venv\Scripts\python.exe` 后正常。
- 验证：`pytest -q` 115 passed；`dotnet build examples/csharp/SampleExample.csproj -c Release` 0 warnings/errors。

## 修复 Zig/Nuitka 单文件后端崩溃（2026-12-24）

- 诊断 `The Python backend closed its output stream`：打包 exe 启动时 `importlib.import_module` 动态导入 `modules.mes_api`，Nuitka 无法静态发现 `requests`，导致 `ModuleNotFoundError: No module named 'requests'`。
- 生成的 RPC 服务端改为显式静态导入 `import modules.<name> as __rpc_module_<index>` 和静态 `MODULES` 映射，让 Nuitka 静态发现第三方依赖并打包。
- `pack` 前扫描选中模块的第三方 import，缺失时直接失败并提示 `[RPC-BUILD-PACK] Missing third-party imports required by selected modules`。
- 新增 ADR 0008，更新 README、需求说明、项目介绍、GLOSSARY；新增静态导入与缺失依赖前置失败测试。
- 验证：`pytest -q` 117 passed；`pack` 成功生成新的 `demo_rpc.exe`；直接 JSON 帧调用 `demo_rpc.exe` 正常；清空 `RPC_PROJECT_ROOT`/`PYF_PYTHON`/`PYF_BACKEND_DIR` 后运行 C# 示例 exit 0，runtime 日志确认启动的是 `demo_rpc.exe`。

## 辅助模块、MES 变量封装与元数据热重载（2026-12-24）

- `__all__ = []` 表示辅助模块：复制到后端供导入，不生成 RPC 命名空间、不做 RPC 顶层规则检查；包内导入统一使用 `from modules.mes_contstant import ...`。
- `mes_variables.py`：保留 `update_variables(payload_json: str) -> str` 原始 JSON PATCH 逃生口；新增 `set_*_value`、`set_*_arr`、`delete_variable` 单变量强类型封装，成功返回 `bool`，HTTP/业务错误抛异常。
- 为 `mes_variables.py` 所有公开函数补齐 Python docstring，并同步生成到 C# XML `<summary>`；模块顶部 docstring 作为 `Functions` 类 XML `<summary>`，namespace 不直接附加 XML 注释。
- `refresh`/`compile` 将 `meta.json` 复制到输出目录；脚本后端 `Runtime` 在下一次 RPC 调用前只比较输出目录 `meta.json` 的 SHA-256，变化时自动 `Runtime.Restart()`；打包后端不启用热重载。
- 新增 ADR 0009、0010；更新 README、需求说明、项目介绍、AI 规范、GLOSSARY、生成产物与测试。
- 验证：`pytest -q` 119 passed；`dotnet build examples/csharp/SampleExample.csproj -c Release` 0 warnings/errors；实际 `refresh` 后 `examples/out/meta.json` 存在且 `SampleExample.exe` 运行成功。

## examples 使用端与文档边界（2026-12-25）

- 新增项目级 `AGENTS.md` 长期约定：`examples/` 是使用端内容，不属于核心项目文档。
- 修改 `examples/` 内的示例、业务模块、构建配置或生成物时，默认不更新 README、`docs/`、GLOSSARY、ADR、任务进度和 `.context/`；只有用户明确要求时才更新文档。
- 仅涉及 `examples/` 的修改，`sync-save` 也不记录到 `.context/` 摘要、进度或同步记录，除非用户明确要求记录。

## MES 示例扩展、测试报告解析上传与测试边界（2026-12-25）

- 测试边界：`pyproject.toml` 增加 `[tool.pytest.ini_options] testpaths = ["tests"]`；`examples/` 测试统一放到 `examples/tests/`；`examples/generation/test_api_demo.py` 重命名为手工脚本 `api_demo.py`；`AGENTS.md` 记录核心测试与示例测试分离、CI 默认只运行核心测试。
- MES 设备 API 示例：`mes_contstant.py` 增加统一响应信封校验、`application/json; charset=UTF-8`、30 秒超时、`%RPC_PROJECT_ROOT%` 路径解析及无环境变量时自动推断项目根；`mes_dashboard.py` / `mes_variables.py` 适配新信封与 0 基工位；心跳读取 `data.enabled`，变量查询支持空路径，测试开始/结束空条码归一化为 `/`；`examples/csharp/Program.cs` 更新为 0 基整数参数。
- 测试报告解析与上传：新增 `examples/doc/read-report` 原始数据与模板、`examples/doc/MES上传接口文档.md`、`examples/doc/report-csv` 参考文档；`mes_test_report.py` 实现模板驱动的 `parse_test_report_details`（默认值、读取方向 `bool:`、`date:` 毫秒、MES 3.3 字段顺序），`TestReportUploadRequest` DTO（`details` 为 JSON 字符串，`result` / `isfinalreport` / `TestResult` 为整数 1/0），`upload_test_report` 校验并上传 `/api/v1/test-results`、记录请求与结果日志，`set_test_report_info` / `set_test_report_result_info` 分批设置并返回新 DTO，支持 `None` 起始请求。
- 生成器与产物：`cs_gen.py` 为 C# DTO 引用类型属性生成 `= null!;`，消除 `CS8618`；补充生成器测试；重新生成 `examples/generation/demo/generated`；删除过期 `examples/generation/sample/generated`，CI 只生成并校验 demo 产物。
- 验证：`uv run python -m pytest -q` -> 120 passed；`uv run python -m pytest examples/tests -q` -> 46 passed；`dotnet build examples/csharp/SampleExample.csproj -c Release` 0 warnings/errors；`build.bat` compile 到 `examples/out` 0 warnings/errors。

## MES 上传接口 V1.4 程序字段适配（2026-12-28，examples）

- 接口文档 V1.4 更新：`programname` 拆分为 `programcode`、`programversion`、`programplanname`；旧字段废弃，服务端 `extra="forbid"`。
- `examples/generation/modules/mes_test_report.py`：DTO、`_empty_request`、`set_test_report_info`、`set_test_report_result_info` 与上传 payload 同步更新为 `programcode / programversion / programplanname`。
- 上传前校验：空白归一为 `/`；`programcode == "/"` 时要求版本和计划名均为 `/`；`programcode != "/"` 时要求版本非 `/`，计划名可为 `/`；存在性仍由服务端校验。
- 重新生成 `examples/generation/demo/generated` 并 compile 到 `examples/out`。
- 验证：MES 专项测试 38 passed；`examples/tests` 50 passed；`SampleExample.csproj -c Release` 0 warnings / 0 errors。

## 运行日志跨天滚动（2026-12-29，核心）

- `RuntimeLogWriter` 记录当前会话本地日期，`WriteLine` 写入前按日志时间戳判断本地日期；跨过午夜时在 `logs/runtime/<次日日期>/` 下创建新的 `runtime_<project>_<HH_mm_ss>.log` 继续写入，同一天复用当前会话文件。
- `BeginSession()` 仍按每次启动创建会话文件；同步更新 README、需求说明、项目介绍、AI 规范、GLOSSARY 与 ADR 0004。
- 验证：桥接库 `ModulePlatform.csproj -c Release` 0 warnings / 0 errors；临时 C# 验证程序确认 23:59:59 与次日 00:00:01 分落两个日期目录且同日后续日志追加到次日文件（验证程序已删除）。

## 2026-12-31 C# wrapper class 重构（task_2e96ce83eec4）
- C# 生成器改为每个 Python 模块生成一个独立 wrapper class 文件（如 `mes_fixture.py` → `MesFixture.cs`），共用 namespace `Py`；DTO 与有状态类为嵌套 `public sealed` 类型，函数为 wrapper class 的 `public static` 方法，不再生成 `<模块>_Functions` 或顶层 DTO/代理类。
- `discovery.module_namespace` 固定返回 `Py`，并移除逐模块 namespace 冲突检查（模块文件名唯一性已覆盖 wrapper class 冲突）。
- 校验规则覆盖：函数方法名与 wrapper class/嵌套类型冲突；嵌套类内部成员冲突规则保留。
- 文档同步：README、GLOSSARY、docs/项目介绍、需求说明、AI 规范；未新增 ADR。示例 `examples/csharp/Program.cs` 改用新 API（`Py.MesTestReport.upload_test_report(out string, request)`）。
- 验证：`uv run pytest tests` 120 passed，`examples/tests` 93 passed；demo refresh 与 compile（输出根 2 = D:\WoLei\TestSys\workspace\personal）均成功，dotnet 0 warnings / 0 errors；SampleExample 编译 0 warnings / 0 errors。
- **关联**：[task_2e96ce83eec4]
