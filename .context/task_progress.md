# Python-C# RPC Bridge — 当前进度

## 已完成
- `ref/out` 值语义实现：`Ref[T]`/`Out[T]`、`OutputNotAssigned`、扫描器 direction、Python `outputs` 响应、C# `ref/out` 生成和 `RpcInvocationResult`；临时 C# 端到端调用验证成功。
- 日志机制已按用户最新要求改为按次文件：`logs/build/<yyyy-MM-dd>/build_<module>_<HH_mm_ss>.log`（每次 `build.bat` 的 refresh/compile/pack）和 `logs/runtime/<yyyy-MM-dd>/runtime_<module>_<HH_mm_ss>.log`（每次 `StdioRpcClient.Start()` 尝试）；同秒冲突自动追加 `_1`、`_2`。
- `examples/generation/build.bat` 的 build log 路径已改造；`RuntimeLogWriter.BeginSession()` 已改造并接入 `StdioRpcClient.Start()`。
- 删除旧 `docs/adr/0002-runtime-logging.md`，新增 `docs/adr/0004-per-run-log-files.md`，同步 README、GLOSSARY、需求说明、项目介绍、AI 规范。
- 验证：`uv run python -m pytest -q` 57 passed；`dotnet build src/csharp/ModulePlatform.csproj -c Release --no-restore` 0 warnings/errors。
- 实测 build.bat 生成 `logs/build/2026-12-22/build_sample_00_36_27.log`；两次 runtime 启动生成 `runtime_sample_00_37_18.log` 和 `runtime_sample_00_37_45.log`。

## 待办
- 当前改动尚未 commit/push。

- `setup.ps1` 已重写为环境总览 + 固定索引缺失菜单：1=uv、2=Python 3.14、3=Python 依赖、4=.NET SDK 8+、5=Zig 0.17.0（可选）；支持 `1`、`1,3`、`all`、`0`，安装后自动复查。`-CheckOnly` 为纯检查模式。国内源优先：清华/阿里 PyPI、npmmirror Python、liujiacai Zig，失败回退官方源；.NET 优先 winget/官方链接。
- 已同步更新 README、docs/需求说明、docs/项目介绍、docs/AI生成Python代码规范；已通过 PowerShell 语法检查及 `setup.ps1 -CheckOnly` 验证。
