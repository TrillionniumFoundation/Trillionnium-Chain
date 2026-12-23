# 锁定依赖缓存准备与旧 ELF 版本切换补证

本目录分别保留两项已完成工作：固定 a5 源码的 Cargo 缓存准备，以及旧 `8089632` DA ELF 的 8 项完整版本切换测试。两项作业的来源和用途分别记录，未将缓存准备或旧二进制测试提升为最新 Node、全链或生产资格。

## 归档范围与原件位置

本次从独立交付目录复制 **45 个文件，全部与来源逐字一致**，其中包含远端压缩传输的 **29 个原始证据文件**。原 stdout、stderr、命令 JSON、receipt、job status 和启动记录均保留原内容；原收据中的 desktop 绝对路径保持不变。

- [archive-scope.json](archive-scope.json)：逐文件来源映射、长度、摘要，以及明确的未复制清单。
- [remote-manifest.json](remote-manifest.json)：原远端清单；29 个 included 文件全部在本目录。
- [retrieval-receipt.json](retrieval-receipt.json)：原下载与逐文件校验收据，未修改。
- [source-delivery-manifest.json](source-delivery-manifest.json)：原完整交付 manifest，未修改；文件名仍使用原交付命名，包括明确未复制的传输文件。
- [ORIGINAL_DELIVERY_README.md](ORIGINAL_DELIVERY_README.md)：原交付说明的逐字副本，描述原交付目录。
- [archive-validation.json](archive-validation.json)：本次合并时的身份与相对引用检查。

没有复制重复的 `storage-followup-evidence.tar.gz`、包含该包 base64 的 `transport-capture.json`，以及已经由逐 job 启动记录完整覆盖的聚合 `job-launch-capture.json`。原六份完整 Git semantic-index 字节转储和两份 registry source 全量清单也未复制；它们仍保存在 desktop，精确路径和身份列于两个 scope/remote manifest 中。本目录不声称包含这些排除项。

## 一、a5 固定源码的 Cargo 缓存准备

作业 `1a2a2beb114-d253-12c14` 已成功结束，exit 0；固定 HEAD 为 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`。

实际顺序为 preflight、绝对 Rust 1.95 Cargo 版本核对、`cargo fetch --locked --manifest-path .../trillionnium/Cargo.toml`，然后执行原冻结 qualifier 的 default 与 selected 完整 metadata argv。仅 fetch 环境允许联网；原 qualifier 的 offline 设置和 registry 配置保持不变。这项作业没有执行 build、test 或 research。

| Offline metadata 模式 | Workspace members | Resolved packages | Node / boundary features | 结果 |
| --- | ---: | ---: | --- | --- |
| default | 29 | 138 | `default` | PASS |
| selected | 29 | 138 | `default, hia-node-init-io-native` | PASS |

前后核对的 **57 项来源身份全部不变**，包括 23 个候选源、29 个 package manifests、workspace manifest、lockfile，以及 3 个冻结 recorder/environment 源。HEAD、语义 index、Cargo 配置、settings/source receipts、Cargo/Rust 可执行文件身份也未变。

实际新增 **16 个锁定版本的缓存 archive**，全部匹配当前 `Cargo.lock` checksum：

| 包 | 版本 |
| --- | --- |
| clap_lex | 1.1.0 |
| id-arena | 2.3.0 |
| leb128fmt | 0.1.0 |
| rsqlite-vfs | 0.1.1 |
| shell-escape | 0.1.5 |
| socket2 | 0.6.1 |
| sqlite-wasm-rs | 0.5.5 |
| wasip3 | 0.4.0+wasi-0.3.0-rc-2026-01-06 |
| wasm-encoder | 0.244.0 |
| wasm-metadata | 0.244.0 |
| wasmparser | 0.244.0 |
| wit-bindgen-core | 0.51.0 |
| wit-bindgen-rust | 0.51.0 |
| wit-bindgen-rust-macro | 0.51.0 |
| wit-component | 0.244.0 |
| wit-parser | 0.244.0 |

观测区间内没有已有 archive 的修改或删除；原有 **2,049 个 registry source-package trees** 也没有新增、删除或内容变化。逐包长度、SHA-256 和 lockfile checksum 对应关系见[cache-changes.json](dependency-cache-restore-v1/cache-changes.json)，实际下载文本见[fetch stderr](dependency-cache-restore-v1/commands/002-cargo-fetch-locked/stderr.raw)。[原 summary](dependency-cache-restore-v1/summary.json)、[来源之前](dependency-cache-restore-v1/source.before.json)、[来源之后](dependency-cache-restore-v1/source.after.json)与[权威终态](jobs/1a2a2beb114-d253-12c14/status.json)共同保留完整边界。

先前 Native V1 因缺缓存终止的原失败记录继续保留。本作业只确认缓存和原 offline metadata 已就绪，后续六份 ELF 与完整资格结果由独立 Native V2 记录负责。

## 二、旧 `8089632` ELF 的 8 项完整版本切换测试

作业 `1a2a2c56fa3-d253-12c93` 成功结束，exit 0。先从旧 ELF 列出精确 8 方法，再直接运行 `cell::residency::release_selection::tests:: --nocapture --test-threads=1`：

```text
8 passed; 0 failed; 0 ignored; 0 measured; 995 filtered out
finished in 4.48s
```

其来源为 `8089632b9307882fdade69e20d951bcdcf6d3d15`，完整 SHA-256 与原 147 项串行执行收据相同，执行前后均为：

```text
bytes  = 162619568
sha256 = 7aee7e1778fe2b525b77d121a16d8afff214ac166dfbf1f435a4285bad34cfc0
```

原历史收据只记录完整 SHA-256，没有单独记录 ELF 长度。因此新收据保留 `historical_elf_size_recorded=false`：历史产物身份依据是相同的全文件 SHA-256，162,619,568 bytes 是本次前后新增的实测。没有补造历史大小，也没有调用 Cargo、重新编译或替换旧 ELF。

实际宿主 checkout 当时为 a5c88c2；本结果仍明确标记为旧 808 二进制测试，不代表 a5 新编译产物通过。这 8 项覆盖完整双 closure、共享内容复用、ABA/foreign tickets、缺成员和 tensor mismatch、预算与取消、显式升级、完整上下文、task 取消及重启行为。重启测试确认“字节缓存恢复不会恢复 selection 权限”；持久 Hepta CURRENT 和普通下一任务消费仍是独立产品出口。

原件入口：[精确名单](release-selection-original-808-v1/commands/000-original-elf-roster/stdout.raw)、[执行输出](release-selection-original-808-v1/commands/001-original-elf-execute/stdout.raw)、[本次 receipt](release-selection-original-808-v1/receipt.json)、[先前 147 项 receipt](release-selection-original-808-v1/prior-bep52-receipt.json)、[权威终态](jobs/1a2a2c56fa3-d253-12c93/status.json)。

## 控制器与审计用途

[缓存准备脚本](controllers/restore_locked_cargo_cache_v1.py)和[旧 ELF 8 项脚本](controllers/run_release_selection_original_808_v1.py)均与实际 shell-launch 命令文本逐字核对；原启动记录保留于各 job 的 `launch.json`。这些脚本含原宿主绝对路径和 create-only 输出约束，作为复现来源保存，本次合并没有重新运行它们。

合并前 cloud checkout 的项目 preflight 已通过。合并仅写入当前审计目录，并更新[存储架构报告](../storage-architecture.zh-CN.md)中的实际测试状态；主审计、23 个源码／publication 输入、开发计划、远端文件和所有原始 receipts 均未修改。
