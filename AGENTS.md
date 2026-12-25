# 项目长期约定

## `examples/` 目录与文档边界

- `examples/` 下内容是使用端示例，不属于项目核心文档。
- 修改 `examples/` 内的示例、业务模块、构建配置或生成物时，默认不要更新项目文档，包括 README、`docs/`、GLOSSARY、ADR、任务进度或 `.context/` 记录；只有用户明确要求更新文档时才更新。
- 仅涉及 `examples/` 的修改，`sync-save` 也不能把这次修改写入 `.context/` 摘要、进度或同步记录，除非用户明确要求记录。
- 只有修改核心实现（如 `src/`、`tests/`、构建工具或工具链）时，才按项目规则同步更新文档与 `.context/`。

## 测试目录边界

- 项目核心测试统一放在根目录 `tests/`。
- `examples/` 相关测试统一放在 `examples/tests/`，不要混入项目 `tests/`。
- pytest 默认只收集 `tests/`；示例测试通过显式路径运行：`uv run python -m pytest examples/tests -q`。
- 当前 CI 只运行项目测试；示例测试单独按需运行，不混入核心测试流程。
