# Per-run build and runtime log files

The bridge previously appended build logs to `logs/<yyyy-MM-dd>/build_<project>.log` and runtime logs to `logs/<yyyy-MM-dd>/runtime_<project>.log`. That daily-append layout has been replaced by separate `logs/build/` and `logs/runtime/` partitions. Each build and each runtime start now gets its own file:

- `logs/build/<yyyy-MM-dd>/build_<project>_<HH_mm_ss>.log`
- `logs/runtime/<yyyy-MM-dd>/runtime_<project>_<HH_mm_ss>.log`

The timestamps use local `HH_mm_ss`; if the same name already exists in the same second, `_1`, `_2`, and so on are appended rather than overwriting. Every build mode after project selection (`refresh`, `compile`, `pack`) creates a build log; pre-selection root/config failures remain console-only because no project name is known. Every `StdioRpcClient.Start()` attempt, including breaker-blocked or failed starts and automatic restarts, creates a runtime log file. If a running backend crosses local midnight, the runtime log rolls over to a new session file under the next day's directory instead of continuing to append to the startup-day file.

Runtime logging retains the existing design: C# records significant lifecycle/protocol events, Python business code calls `log_debug` / `log_info` / `log_warn` / `log_error`, structured stderr JSON Lines are captured by the C# client, and each runtime session writes to its own file. Normal successful requests and complete parameter/result values are not automatically logged. `PYF_LOG_LEVEL` defaults to `INFO`, and `PYF_LOG_DIR` can override the log root.
