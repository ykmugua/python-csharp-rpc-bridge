# Python-C# RPC Bridge — 当前进度

## 已完成
- 与用户通过 grilling 达成共识：路线 a（强类型 DTO），datetime 映射 System.DateTime，DTO 最多三层，二维标量/datetime 数组，删除 dict/JsonObject 细分类型，统一错误码，保留旧 sample 并新增 DTO 示例，先写 ADR/术语。
- 创建/更新 `GLOSSARY.md` 与 `docs/adr/0001-dto-by-value-vs-stateful-proxy.md`。
- 修改 scanner 支持 datetime、DTO、二维标量数组；拒绝 dict、dict[...]、三维数组、DTO 数组、循环 DTO、超三层 DTO。
- 修改 meta_gen 输出 dtos；cs_gen 生成 DTO 类、DateTime、int[][] 等；rpc_gen/template 支持 DTO/datetime 编解码。
- 恢复并更新 `modules/sample.py`：旧函数 + `Class_a` / `Class_b` DTO 示例 + 二维数组示例 + `TextProcessor`。
- 更新 tests：scanner/generator/rpc/business 测试。
- `uv run python -m pytest -q`：41 passed。
- 重新生成 `modules/sample/generated/*` 并 `dotnet build examples/csharp/SampleExample.csproj -c Release --no-restore`：0 warnings, 0 errors。

## 注意事项
- 删除 dict / dict[...] 是破坏性改动，文档仍有部分旧描述未完全替换，README 和需求说明的中文文本编码/内容未精确匹配，需人工复核。
- DTO 字段 C# 属性名保持 PascalCase + 下划线，如 `Data_1`；JSON 字段名仍为 Python 字段名 `data_1`，由配置对象/文本映射，未生成 `[JsonPropertyName]`。
- DTO 数组、datetime 数组在函数参数编码中依赖 System.Linq，`SampleFunctions.cs` 已 `using System.Linq`；proxy `CLASS_TEMPLATE` 尚未 using System.Linq，但当前 TextProcessor 无 datetime 数组字段/参数。

- 用户更新需求：输出配置为“任意路径下 /out/net48”；取消 git 自动 add/commit，改为 compile/pack 前把编译的 Python 原文件备份到 bak 文件夹，命名为 文件名_备份时间.py。
- 已向 GLOSSARY.md 增加 Build output root 与 Pre-build source backup 术语。尚未修改 build.bat 或新增 JSON。
