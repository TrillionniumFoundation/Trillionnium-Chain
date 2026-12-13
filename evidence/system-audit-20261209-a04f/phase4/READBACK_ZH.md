# bf81219 强内容并行入口：原生匹配吞吐读回

**已完成的结论：新增强内容路径具有可测的接收端 CPU 成本；同一强内容路径的两个供应者仍显著提高本次局部吞吐。** 本实验没有改变生产代码，也不建立 WAN、全模型、服务 SLA、共识吞吐或整体抗量子资格。

## 来源与执行身份

生产源码固定在 `bf8121942397043195a1f82e295786f668668b0b`，独立 ROG worktree 的 HEAD 即此提交。全部 **1,790 个 tracked workspace 文件**与该提交逐字节比较一致；原 Cargo.lock SHA256 为 `a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`。构建与执行前后重复检查，未发现生产源码漂移。

实验是新增的独立 example 源副本，原 `parallel_throughput_observer` 及其默认行为完全未改。格式化后的实际三个输入在 `native-evidence/formatted-observer/`；`observer/` 保留格式化前的最初输入。既有 fixture 副本与原 fixture 字节相同。新 observer 的 SHA256 为 `38698b14990f20659c1f6f2555b22bb30ace5479d6c2ce6eb55549e98c5c33b8`；release ELF 为 `ec40dd407e576a4459c480b7318645c56e6f3fdf2ae0f2b0d3bdd7f087d58904`。

HeptaRuntime ROG 执行身份：

- 构建原生 job：`1a25decce5c-10ced-410`，authoritative `succeeded / 0`。
- 矩阵原生 job：`1a25deeff0a-10ced-45d`，authoritative `succeeded / 0`；实际程序总耗时 **12.184 秒**。没有重复执行矩阵。
- 实际运行开始：2026-12-09 22:11:15 America/New_York（UTC 次日 03:11:15）。
- 硬件：AMD RYZEN AI MAX+ 395；Linux x86_64；Rust 1.95.0。
- 实读 cgroup：`cpu.max = 200000 100000`、`memory.max = 8589934592`、nice=10。此机器仍是共享主机，没有物理隔离声明。
- Cargo 采用 `--locked --offline`，26 个 workspace members、183 个 resolved nodes；完整 workspace fmt 和精确新 example 的严格 Clippy 通过。

## 设计与全分母

原 V1 parallel / 新显式 TCV2 parallel 两个 API，1 / 2 个供应者，各 3 个配对重复，总共 **12 / 12 行**，加执行前 1 条预注册和 2 条最终 source-owner 记录，原始日志共 15 行。每行下载同一有效合成 F32 tensor 的 **32 MiB**，W64，4 MiB 原始 storage chunk；新空 destination SQLite。完整 release fixture 和 tensor 元数据实际验证。

固定 loopback 延迟代理每方向 10 ms，16 KiB segment、64 段有界队列，无配置带宽或丢包。所有 client、proxy、source 位于同一物理主机。source page cache 是 warm/unspecified。完整 fixture 准备 198.074 ms，TCV2 从真实 source bytes 抓取 92.082 ms，另行记录而不混入逐行传输吞吐；这不代表从零开始的完整模型准备时间。

只启用 source-budget-on。新实验 profile 在执行前一次性预留 peer0=12、peer1=6 次连接，关联 read/hash/message cap 由既有公式计算；每个 peer 的 persistent owner 跨全部行保留，最终连接总数正好 **12 / 6**，未重建、补充或退款。旧默认 profile 的 12 / 3 未修改。

原始绝对 campaign deadline=500 s、请求 timeout=5 s、每个 source thread CPU cap=10 s。12 行的累计计数器、原始截止时间和所有 cap 均通过读回。所有行实际供应者数和 peak active peer 数匹配声明，两个 peer 的行不是只有一个 peer 实际供给。

**4 MiB 是每个 peer 的 storage payload staging 上限。** 本次实际峰值为 1 peer 时 4 MiB、2 peers 时 8 MiB；不是所有连接合计只有 4 MiB。此数不包括 socket/frame/metadata/SQLite 缓冲，不能等同 RSS。

## 两个时间口径

旧 observer 的 `complete_transfer` 包括 native fetch、source completion receipt 和 proxy drain。两种 native API 内部均已从缓存按顺序重新读取实际完整 payload 并校验；旧 API 包含原 SHA-256 / BEP52，新 API 再执行 TCV2 的 chunk SHA-512 及完整 payload SHA-512。

观察器自己另做一次 `destination.verify_complete`，该独立 SHA-256 读回发生在旧 `complete_transfer` 计时结束之后。本次保留该口径，同时新增 **从 native fetch 起点直到独立读回结束** 的 `fully_validated` wall/CPU 指标。下表优先使用后者；没有把原旧计时误称为包含这次额外独立验证。

## 实测结果

每格是 3 行的中位数；完整范围和逐行原始值在 JSON 中。

| 入口 / 供应者 | 独立读回后 goodput（MiB/s） | 原 complete-transfer goodput（MiB/s） | 独立读回后全进程 CPU（ms） | native fetch 客户端 thread CPU（ms） | source thread CPU（ms） |
|---|---:|---:|---:|---:|---:|
| 原 API，1 peer | 27.353 | 28.127 | 359.122 | 148.349 | 147.359 |
| 新强内容 API，1 peer | 24.999 | 25.664 | 478.454 | 263.708 | 148.200 |
| 原 API，2 peers | 46.061 | 48.292 | 426.234 | 144.512 | 215.352 |
| 新强内容 API，2 peers | 39.843 | 41.548 | 551.733 | 263.278 | 217.859 |

独立读回后 goodput 的实测范围：原 1 peer **27.253–27.762**；新 1 peer **24.970–25.411**；原 2 peers **45.275–46.891**；新 2 peers **39.607–40.246 MiB/s**。额外独立读回本身每行约 32–34 ms。

按同一 repeat 内的比值配对，再对三轮取中位数：

- 新强内容 / 原 API：1 peer goodput 比值 **0.9173**（−8.27%），全进程 CPU **1.3323**（+33.23%）；2 peers goodput **0.8738**（−12.62%），全进程 CPU **1.2822**（+28.22%）。客户端 thread CPU 比值分别 **1.7813 / 1.8013**。
- 新强内容下，2 peers / 1 peer：goodput **1.5862 倍**，全进程 CPU **1.1431 倍**。原入口对应 **1.6840 倍**和 **1.1869 倍**。

上述百分比来自配对比值中位数，并非表中两个中位数直接相除。n=3 只能给局部观察，不能产生总体 p99、统计保证或服务 SLA。

每完成一个 payload，source 的保守 logical-read credits 在 1 peer / 2 peers 分别为 **4.0 / 6.0 × payload bytes**；hash credits 为 **9.0078106 / 14.0117302 × payload bytes**。新旧入口对应行完全相同。这些是原有逻辑预约额度，不是物理磁盘字节、真实哈希指令计数或额外 CPU 能与全进程 CPU 再次相加。

![Actual local throughput and CPU observations](strong_content_throughput.png)

## 怎样解释、怎样使用

测得差额是**整个显式强内容入口**的成本。当前实现先在 `binding.verify_storage_chunk_until` 执行 legacy SHA-256 / BEP52，再在 `content.verify_chunk` 执行 SHA-512 和重复的 legacy SHA-256；最终 ordered readback 也走这条共同助手。因此不能把差额写为单独 SHA-512 成本，不能把旧历史 `1461` 的速度移植到这个新入口。

结果支持一个具体工程方向：在保持同一 immutable byte borrow、原元数据精确匹配及全部最终重读的前提下，研究删除接收端对同一个 byte slice 的重复 legacy hash。仅凭这个数据还不能给出优化后速度；[只读方案](DUPLICATE_HASH_OPTIMIZATION_PROPOSAL.md)列明应保留的验证。继续增加 peer 数也会增加 source read/hash credit 和 CPU；不能直接外推线性扩展。

本实验没有修改任何生产传输函数、预算 owner、签名或授权规则，也不验证模型能力、完整版本加载、全球 DA、独立供应商、PoN chainwork/finality 或端到端 PQ。全部 qualification 保持 `HOLD_NO_GO`、activation=false。

## 证据检验与保留失败

`analyze_strong_matched.py` 独立重算完整分母、固定次序、同一内容 commitment、每行完整字节/缓存计数、实际供应者数、source/proxy/client 两向 wire、persistent owner before→after、各项 cap 和最终连续性。其 6 个有意义的读回否定控制分别拒绝重复 tuple、wire 更改、owner reset、未验证 payload、改变 expected pin 和最终状态断裂。这是证据读取器控制，不是新增 6 项协议安全证明。

矩阵本身没有失败行，前置材料化失败完整保留：

1. `worktree add --no-checkout` 后只有 sparse pattern，index 仍为空；clean-status 前置拒绝。随后在同一独立 worktree 执行 `read-tree -mu HEAD`，全部 1,790 个实际文件匹配。
2. workspace fmt 初次因 sparse checkout 漏掉外部 `tests/fuzz/.../work_certificate.rs` 而失败；补齐同一提交的测试支持文件后通过。
3. 一次 `git sparse-checkout add --no-cone` 因该子命令不支持选项而失败；使用当前已是 non-cone 的 `add /tests/` 正确材料化。
4. 初次 Clippy 因 sparse checkout 漏掉 `config/pon/work-profile-v1.json` 而无法编译依赖；补齐同一提交的 config/scripts 后严格 Clippy 和 release 构建通过。没有为通过编译放宽检查或改写 production source。

原始程序 stdout SHA256：`24f2b6219da1fa913ff581237c1834e1150e06a968edb40a47692fc7da1bcef9`，59,265 bytes；stderr 空。原生证据包 `phase4-native-evidence.tar.gz`：632,729 bytes，SHA256 `ab91d0e78944a7cd9b65a394cfcd7cc5f1a15d621721c2af8575c6aa1a1071f9`。解包 **136** 个普通文件，清单的 **135** 条 size/SHA256 全部独立重算一致。所有 7 个实际准备/构建/执行 job 的 authoritative terminal receipt 均在包内。

主要入口：`strong_matched_analysis.json`、`17-strong-matched.stdout.jsonl`、`native-evidence/16-execution-plan.json`、`native-evidence/18-execution-receipt.json`、`native-terminal-receipts.json`、`archive-local-verification.json`。本地 plot 已人工查看，未使用生成图像模拟数据。
