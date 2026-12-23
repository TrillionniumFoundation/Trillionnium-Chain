# 文档提交 B：完整本地提交日志

本交付保存一次成功的 **docs-only 本地提交**，实际任务为 `1a2a3042fc8-d253-13324`；运行服务确认退出码 0、状态 `succeeded`、输出完整且持久。此目录位于仓库以外，归档没有再次改动已提交仓库。

- B：`4fc999640173c949c2bacf8e6544b8982c9047bb`。
- 唯一直接父提交 A：`a5c88c2d22a23b5a613ad8369684fb3bd09b8362`。
- 分支：`fix/chain-functional-audit-20261223-0fcd`。
- 唯一变更前缀：`docs/audit/20261223-functional-0fcd/`。
- 443 个变更文件：4 个修改、439 个新增、0 个删除；最终该目录 669 个文件均匹配冻结目标。
- 14 条记录命令全部退出 0；运行了原 `.githooks/pre-commit` 和显式 `--staged` 预检，最终工作区干净，作者配置未修改。
- 本提交流程不运行项目测试、Cargo、研究流程或 push。测试证据仍严格属于 A，不称为在 B 重跑；root 后续发布 B 的证据另行保存。

## 完整原日志与清单

[docs-delta-v1-delivery.tar.gz](docs-delta-v1-delivery.tar.gz) 保存 **65 份原证据文件及 1 份逐文件清单**，共 66 个成员。每个成员的字节数和 SHA256 均已核对；没有删除或缩写原 stdout/stderr。

压缩包为 **1,960,166 字节**，SHA256：

`14e18e847887319c60b708873d88d56749488084ce03a202b8a77586abda7eee`

桌面原件保留在：

`/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/docs-delta-v1-delivery.tar.gz`

原日志目录为同一 evidence 根下的 `docs-delta-v1/`。包内包含完整提交 controller、上传包、冻结目标及 delta、显式 NUL 分隔 stage 名单、四份被更新旧报告的原字节备份、14 条命令的 argv/退出码/stdout/stderr、提交前后 Git 元数据、原预检和完整链接检查。

便于直接复核的小文件另行展开：

- [report.json](report.json)：实际本地提交汇总。
- [delivery-manifest.json](delivery-manifest.json)：65 份原件的完整远端路径、字节数及 SHA256。
- [archive-verification.json](archive-verification.json)：归档成员身份与核心计数核对。
- [final-git-metadata.json](final-git-metadata.json)：最终 B、分支、HEAD/index/config 身份及语义 index 摘要。
- [runtime-status.json](runtime-status.json)、[runtime-output.json](runtime-output.json)：运行服务的原响应。
- [transport-readback.json](transport-readback.json)：固定文件版本的 30 个传输分块及总包身份。
- [delivery-index.json](delivery-index.json)：本目录交付文件清单；不递归计算清单自身身份。

## 源码与链接边界

Native 的 2,254 项来源与 source gates 的 58 项来源合并为 **2,303 项**；原 23 项源码全部在该并集中。controller 直接读原 source maps，并在同步前、同步后、提交前、提交后四次核对实际字节。包内 `protected.before.json`、`protected.after-sync.json`、`protected.before-commit.json`、`protected.after-commit.json` 四份实际观测逐项相等，也与原 map 并集相等。

同步前要求原 230 文件匹配 A，新文件不存在，Git HEAD/index 与 probe 一致。暂存使用明确 443 路径，必要的日志以 `git add -f --pathspec-from-file` 保留；暂存后逐项核对目标 blob/mode，并确认目录前缀外的 index entries 不变。实际提交的单一父节点、提交差异、目标 tree 和最终工作区均再核对。

[markdown-links.json](markdown-links.json) 覆盖本交付目录的 **34 份 Markdown、297 个相对目标，0 缺失**。其中原 58 输入副本中的 125 个链接按原文件路径和 A tree 解释，其他 172 个按目标 B 路径解释。检查跳过代码围栏、行内代码和外部 URL；这里检查目标文件/目录存在，不代表重新访问外部网站或验证全部片段锚点。A 已有的 985 个链接检查仍是独立历史证据，不与本次计数混合。

上述检查确认文档交付与被记录源码的关系，没有增加 Native、Hepta 模型产品、生产运行或密码学资格结论。
