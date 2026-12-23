# 固定 a5c88c2 的最终 98 项功能 / source gates 归档

本目录保存桌面端已经完成的一次固定提交复验，原任务 ID 为 `1a2a2dca8fa-d253-12ed9`。原执行从 **2026-12-23 12:25:00.713077 UTC** 至 **12:28:56.656549 UTC**（纽约 07:25 至 07:28），代码 HEAD 为 **`a5c88c2d22a23b5a613ad8369684fb3bd09b8362`**，Git tree 为 `ba0f33cb15bb347fa19d8e2b4cefe8409589153f`。

**实际执行 98 项，98 项通过，0 跳过、0 失败、0 非零退出阶段、0 未执行阶段。** 这是实际完成的固定提交检查；原 `summary.json` 的 `plan_only=false`、`fixed_commit_validation_performed=true`。归档工作没有重新执行这些测试，也没有将之前只验证 runner 计划的记录算入 98 项。[原始汇总](original/summary.json)、[独立归档核对结果](archive-verification.json)。

## 实际测试范围

| 阶段 | 原始实际数 | 通过 | 跳过 | 原始日志 |
|---|---:|---:|---:|---|
| CI ingress 固定单文件 | 17 | 17 | 0 | [ci-ingress.stderr](original/ci-ingress.stderr) |
| Project boundary 固定单文件 | 28 | 28 | 0 | [project-boundary.stderr](original/project-boundary.stderr) |
| 明确筛选的 source-negative 方法 | 10 | 10 | 0 | [source-negative.stderr](original/source-negative.stderr) |
| Applicability | 42 | 42 | 0 | [applicability.stderr](original/applicability.stderr) |
| Current view 单个方法 | 1 | 1 | 0 | [current-view.stderr](original/current-view.stderr) |
| **合计** | **98** | **98** | **0** | [完整实际 roster](actual-roster.tsv) |

预检另外实际执行并通过，计数为 0，不增加上述测试分母。[预检输出](original/preflight.stdout)。

[actual-roster.json](actual-roster.json) 保存全部 98 个实际方法、原始显示名称、阶段与 `ok` 状态；[actual-roster.tsv](actual-roster.tsv) 是相同名单的逐行表。归档核对器独立解析原始 stdout/stderr，逐项比较原计划中的**有序方法名单**、原阶段 JSON 与原汇总，确认 98 个名称互不重复、各阶段实际 `Ran N tests` 计数一致，并且均以 `OK` 结束。原始命令、环境、退出码及每个阶段的输出身份保留在 [原计划](original/plan.json) 与各阶段 JSON 中。

这里的 10 项 source-negative 只包括 runner 中明确列出的来源绑定、JSON / 路径 / symlink 拒绝及默认启用边界检查。它们的模块名包含 `pq_research`，但本次没有发现或运行该模块全部研究测试，也没有执行密码攻击、密码学困难性或弱点评估。

## 原始文件与精确输入

本目录保存：

- [original-transfer.tar.gz](original-transfer.tar.gz)：完整传回的 83 个文件成员，包含 23 份原始结果文件、58 份精确输入、原 runner 和传输清单。**14.5 MB 的 `original/source-inputs.json` 只保存在这个压缩包中，不再同时展开。**
- `original/`：除大快照以外的 22 份原始结果文件，保留原字节，包括所有空 stdout / stderr、各阶段收据、原始汇总、计划、初始空 Git status 输出及 58 输入身份清单。
- `inputs/`：全部 **58 份**已审阅输入的实际文件字节，总计 **2,781,807 字节**。这些文件在归档时从原执行工作区复制，逐项匹配原运行记录的大小、SHA256、Git blob ID 以及源码快照中的 committed blob。它们是经原记录确认一致的复制品，不是第二次执行所得的测试结果。
- `runner/`：原执行 runner 的完整字节。
- `runtime/`：原任务的外层 stdout / stderr 原字节。对应 h 工具响应完整保留在 `transport/`。
- `archive-tools/`：只读打包、严格解包和原日志核对脚本。它们只处理归档，不启动项目测试或编译。
- [remote-transfer-manifest.json](remote-transfer-manifest.json)：所有传回原件与精确输入的大小、SHA256、原路径和未传回项说明。该清单描述压缩包成员，故其 `original/source-inputs.json` 路径是包内成员路径。
- [archive-manifest.json](archive-manifest.json)：最终本目录文件身份清单；该清单不递归计算自身身份。
- [remote-reuse-map.json](remote-reuse-map.json)：可由桌面现有原件复用的目标文件、原路径、字节数和摘要，供最终文档同步使用。

[原始 reviewed-inputs.json](original/reviewed-inputs.json) 是 58 项输入的原运行身份记录。压缩包中的 `original/source-inputs.json` 为完整的 **54,245 条 tracked-path 身份快照**，展开大小 **14,545,051 字节**。其中 **14,554** 条为已落盘文件，**39,691** 条明确记录为 `absent`。这是一份覆盖所有 tracked paths 的身份快照，**不是所有仓库文件内容的完整打包**；实际内容另对全部 58 项审阅输入保存。未落盘条目没有被当作已测试源码。

原 runner 在每个阶段前后核对固定 HEAD、工作区状态和整份 tracked-path 身份快照。原汇总所记录的六个阶段结束摘要均与初始摘要一致；全部已落盘条目记录的实际 Git blob 与 committed blob 一致。归档核对器复核了这些记录及 58 份复制品。没有将这次 source gates 扩大解释为完整仓库落盘、全部项目测试或 Native 资格。[源码稳定性及归档边界](archive-verification.json)。

## 关键原字节身份

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| `summary.json` | 61,392 | `ba1367b9f3d2cd470d8c669646aa1675f978feb5750b705294c10a282517d095` |
| 包内 `source-inputs.json` | 14,545,051 | `d805193f219548099c3cbaf15e9c886b2f936f047d170e4fa7633d8e79ebe679` |
| `run_final_source_gates.py` | 30,722 | `1cc5a1e1a52d816873000e9da4733e4445cf2c3243d87d701e3e07ca47f95221` |
| `original-transfer.tar.gz` | 2,942,301 | `cd366306595d653b4bea7a763e320e946f51ebd852c153e509b9b6ccbb00398a` |

完整 runner 在 [run_final_source_gates.py](runner/run_final_source_gates.py)。传输使用固定文件版本的 45 个分块，每块摘要及总包摘要均核对通过，再按逐文件清单核对全部载荷；没有改写原收据。[分块读取元数据](transport/chunks.json)。

## 保留桌面原件与未作出的声明

原结果目录：

`/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/final-source-gates-a5-v1`

本目录压缩包可直接复用桌面原件：

`/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/final-source-gates-a5-v1-transfer-hepta-v1.tar.gz`

大型原件 `committed-tree.raw` 保持在原结果目录，未删除、未重写。它为 **7,934,557 字节**，SHA256 为 **`7faa22a19287d00f4cebaed92db88d7abc0ca3cde3c01387d76b88aca58539c1`**。其完整路径和原字节身份已记录在传输清单的 `excluded_original_files`；所含全量路径 / blob 身份也保存在压缩包的原始 `source-inputs.json`。原结果中的空 `tmp/` 目录未复制。

原执行没有产生独立的物理 `.git/index` 文件快照，不能把初始空 `git status` 输出或 tracked-path 身份清单说成物理 index 原件。归档程序只读取桌面仓库；所读 HEAD / index 字节身份在归档核对前后相同，详见传输清单。它只在仓库和原结果目录以外新增一个传输包，没有改写桌面 HEAD、index、源码、原收据或历史清单。

本目录的 **98 项属于功能 / source gates**。Native / HIA ELF、Clippy、Hepta 项目原生测试、hosted CI、训练价值、去中心化生产运行或密码学资格均须各自独立证据，不计入本目录。原汇总中的 `native_qualification_claimed`、`hosted_ci_claimed`、`cryptographic_acceptance_claimed`、`production_acceptance_claimed` 都保持 `false`。
