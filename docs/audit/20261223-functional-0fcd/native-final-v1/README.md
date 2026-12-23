# 固定提交原生资格 V1：失败原件与紧凑归档

本目录保存提交 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362` 的第一次最终原生资格执行原件。**V1 原始结果为 FAIL；归档校验通过仅证明证据传输完整。**

## 实际阶段结果

原 controller job `1a2a2b8aeda-d253-12b5d` 终态为 `failed`、exit 1。计划 18 阶段，实际记录 5 阶段：preflight、workspace fmt、带 `--no-deps` 的 workspace metadata（29 packages）以及 standalone qualifier 通过，随后 Node initialization qualifier 失败。

Standalone 实际通过 **8 项 Rust、14 项当前 source controls、2 项历史 source tests**。default 与 selected 的完整离线 metadata 均返回 101：本地缺少 `clap_lex v1.1.0`，而 `--offline` 禁止下载。两种 mode 各只执行了 metadata；六个 Node ELF 阶段与后续 controller 阶段未开始。原摘要保留 `complete=false`、`all_passed=false`、`whole_chain_qualified=false`。

来源：[原始 controller 摘要](raw/final-native-qualification-v1/summary.json)、[default 原 stderr](raw/final-native-qualification-v1/node-initialization/default-commands/commands/000-default-metadata/stderr.raw)、[selected 原 stderr](raw/final-native-qualification-v1/node-initialization/selected-commands/commands/000-selected-metadata/stderr.raw)、[standalone 原报告](raw/final-native-qualification-v1/standalone/report.json)。

## 完整归档与排除范围

[final-native-v1.tar.gz](final-native-v1.tar.gz) 是逐字复制的完整紧凑归档：**2,310,024 字节**，SHA-256 `2b8314902e1dc65e5e4509678144e95e968f500809e2b7cc4bcdb0a13d16ba11`。其中保留 138 个原始文件，合计 10,261,100 字节；另有一份传输 manifest。原 `code-commit-v1` 树包含 62 个保留文件，原 `final-native-qualification-v1` 树包含 76 个保留文件。

[transfer-manifest.json](raw/transfer-manifest.json) 完整保留所有包含项及 **14 项排除项**的原路径、字节数、SHA-256、mode 与排除原因。排除项共 23,437,375 字节：两个原始 Git index、一份以 ELF magic 确认的 7,383,008 字节 standalone ELF，以及历史来源物化树中的 11 个文件；这些原件仍在 desktop 原目录。封包时对所有包含项和排除项重新读取，确认字节与身份未变。

本目录只展开原摘要、关键 stderr、测试计数原件和少量来源凭据，避免再次提交完整 10 MB 展开树。完整的其他 stdout/stderr、命令、source before/after 和失败报告都在归档中。原件不因后续修复或重跑而重标。

## 完整性与来源凭据

- [transport-receipt.json](transport-receipt.json)：原 controller 与封包 job 的权威状态和完整日志读取记录，及 36 个固定版本传输分块。
- [extraction-verification.json](extraction-verification.json)：138 个原始文件和 manifest 的安全解包、大小、SHA-256、mode 复核；记录 `retrieval_verification=PASS` 与 `original_qualification_status=FAIL`。
- [observed-outcome.json](observed-outcome.json)：从取回原始输出独立核对的阶段事实。
- [original-job.status.json](original-job.status.json)、[original-job.stdout.log](original-job.stdout.log)、[original-job.stderr.log](original-job.stderr.log)：原 job 的完整终态及原始流；stdout 838 字节，stderr 0 字节，无截断，complete/durable/terminal publication confirmed。
- [delivery-receipt.json](delivery-receipt.json)：本目录 27 个精确复制文件的身份与本轮 preflight；完整 tar 保留，未重复展开大树。
- [code-commit 原摘要](raw/code-commit-v1/summary.json)：`COMMITTED_NOT_NATIVE_QUALIFIED`，23 个源码文件与 230 个审计文件，合计 253 个 staged files，提交阶段 `pushed=false`。

源快照的结构有差别：before 的 `files` 与 after 的 `sources` 才是对应映射。两者 2,254 项身份完全相等，Git、工具和外部输入共享字段也完全相等。源码、索引和编译输入没有因取回归档发生变化。

## 后续环境修复与 V2

锁定依赖的缓存缺口随后已精确补齐：新增 16 个 crate archives，全部匹配原锁文件；无既有 archive 改写或删除，源码、Git、Cargo 配置和 lockfile 不变，default/selected 完整 offline metadata 均通过。该环境准备没有运行构建或测试，见[缓存修复原摘要](../cache-and-selection-v1/dependency-cache-restore-v1/summary.json)。

V2 的一次[实时只读观察](../native-final-v2-live/README.md)单独保存。2026-12-23 12:09:39 UTC，job `1a2a2c5fd37-d253-12c9f` 仍为 running，两种 mode 均位于 unit-build，尚无该命令完成记录。该快照不是 V2 正式结果；终态需另行取回。

后续 V2 的正式终态为 CANCELLED，原请求、部分完成步骤和六个 ELF 身份见 [V2 归档](../native-final-v2/README.md)；前述实时观察保留其原始时刻含义。

## 后续 V3 终态

同一固定提交的 V3 随后完成 18/18 阶段 PASS；原 summary、来源前后和六份 ELF 身份已独立核对，见 [V3 最终归档](../native-final-v3/README.md)。这一增量不改写本目录保留的原运行或实时快照状态，也不代表整链验收。
