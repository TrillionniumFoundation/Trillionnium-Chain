# Phase4b：相同字节的重复 SHA-256 消除与匹配实验

## 结论和证据范围

本轮在 `bf8121942397043195a1f82e295786f668668b0b` 上实现了一个有限的安全优化：强内容并行入口可消费仅由原存储验证器构造的 `CheckedStorageBytes`，避免对同一不可变字节、同一 manifest、同一 chunk index 再做一次 legacy SHA-256。公开 `verify_chunk` 仍独立执行强摘要与 legacy 摘要检查；最终实际缓存重读、ordered 全 payload SHA-256 / SHA-512、原 deadline、取消路径、CAS 和预算均保留。

**原生验证通过，局部实验观察到客户端 CPU 减少；整个系统仍为 `HOLD_NO_GO`。** 完整 DA 门禁为 1,078 / 1,078，文档测试 17 / 17，strict Clippy、fmt、locked graph 均通过。唯一一次预定 12 行矩阵完整返回，独立读回保留全部 12 行并通过原有预算、身份、payload 和日志连续性验证。其原始数据见 [26-strong-matched.stdout.jsonl](26-strong-matched.stdout.jsonl)，全部原生测试及构建记录在 [phase4b-native-evidence.tar.gz](phase4b-native-evidence.tar.gz)。

强入口单 peer / 双 peer 完整可用 goodput 的中位数为 **25.316 / 41.125 MiB/s**，原轮为 24.999 / 39.843 MiB/s。相同 repeat 编号的跨轮 goodput 比率中位数为 +1.39% / +3.08%，客户端 fetch 线程 CPU 比率中位数为 −6.54% / −6.97%。这是两次不同时间运行的描述性比较：n = 3，单机合成成员、同机延迟代理，不支持因果效应、WAN、完整模型加载、稳定吞吐、P99 或服务等级结论。一 peer 第三次 strong 的 goodput 略低、整个进程 CPU 略高，这些行均保留。[逐组数据](strong_matched_analysis.json)及[跨轮比较](optimization_comparison.json)给出所有数值与范围。

## 1. 实现和安全论证

完整修改是 [checked_storage_bytes.patch](checked_storage_bytes.patch)，SHA-256 为 `f3e4ac78754f363793d845106d9d56eb3231f970b80a79ed173935bdc21c6dad`。本轮仅修改三个实现文件及各自对应的三个现有测试文件。新旧路径的 wire format、公开 API、content commitment 和 release plan 不变；未触及其他代理负责的 complete strong V3 owner、scanner callback 或 sealed owner。

| 代码位置 | 本轮实现 | 保留的边界 |
|---|---|---|
| `cell/bep52_storage.rs` 的私有 `checked_bytes` 子模块 | witness 的字段位于独立私有子模块；唯一构造函数调用原 `verify_storage_chunk_until(..., Some(deadline))` | 原 index、长度、legacy SHA-256、BEP52 shape / root 与 deadline 检查 |
| 同文件的 `checked_storage_bytes_until` | 返回带生命周期的 binding / index / `&[u8]` 借用 | 不复制 payload，不序列化 token，不保留额外 Merkle levels |
| `cell/version_content.rs` 的 `verify_strong_chunk` | 从原私有双验函数提取强检查；返回已声明 chunk | 原 file / index / length / SHA-512 检查 |
| 同文件 `verify_chunk` | 先调用强检查，再调用原 `store::verify_chunk` | 公开独立双验语义及错误顺序保持 |
| 同文件 `PinnedCellVersionContentV2::verify_checked_storage_chunk` | 先验证完整 manifest 精确匹配，再对 witness 的同一字节执行强检查 | 不能只凭 manifest ID 或过期数据的证明跳过当前字节验证 |
| `cell/bep52_storage/peer.rs::verify_pinned_storage_chunk` | 强路径使用 witness；旧路径保持原调用 | 原最后一次 deadline 检查及周边调度、取消、CAS、预算逻辑保持 |

安全理由是相同谓词的重复执行。设原 binding 对 `(M, i, b)` 的 legacy 检查已通过，而 token 在 safe Rust 中借用同一个不可变 `M` 和 `b`。强 helper 再验证 pinned manifest 与 `M` 精确相等，并验证 `b` 的 SHA-512。此时再次计算 `SHA256(b)` 与同一声明比较不会增加一个独立的安全条件。这个论证依赖 token 的构造和借用约束，不需要假设能或不能找到哈希碰撞；密码学安全本身仍依赖原摘要算法及威胁模型。

接收模块不能直接构造字段，因为字段属于更内层的私有子模块。token 只证明其借用字节通过过规定的检查，并不表示后来 SQL 中的字节仍正确，也不表示获得了新权限、退款、预算或取消豁免。实际终态校验仍重新读取缓存并逐块校验，然后对有序全 payload 做双摘要。测试专门保留了旧 token，同时直接篡改数据库当前 chunk：旧借用继续有效，最终生产重读仍必须失败。

在本实验成功且无重试的 32 MiB transfer 中，两个 `verify_pinned_storage_chunk` 检查阶段可少输入共 64 MiB 的重复 legacy SHA-256。实际仍有存储 / CAS / BEP52 / strong / ordered payload / 最终独立重读等工作；本实验测量整个 API 的差额，不能解释为纯 SHA-512 或纯 SHA-256 的基准。

## 2. 测试分母与控制

| 原生验证 | 结果 | 证据 |
|---|---:|---|
| 新 `checked_storage` 控制 | 3 / 3 | archive 的 `14-new-checked-byte-controls.*` |
| 公开双验及错误顺序控制 | 1 / 1 | `15-public-dual-hash-control.*` |
| 完整 retained strong 模块 | 14 / 14，包括上述两个新 peer 控制 | `16-retained-strong-controls.*` |
| 全 DA all-targets | 1,078 / 1,078；其中 lib 1,009，其他 targets 69 | `18-da-alltargets.*` |
| DA 文档测试 | 17 / 17 | `19-da-doc.*` |
| Clippy | `--all-targets -- -D warnings` 通过 | `20-strict-da-clippy.*` |
| 格式 | `cargo fmt --all --check` 通过 | `21-fmt-check.*` |
| locked / offline graph | 26 workspace members / 183 resolved nodes | `22-locked-graph.*` |

前面三个 targeted 调用有重叠，合计只有 **16 个唯一 selected tests**，其中新增 4 个；它们已包含在后续 1,078 分母中，不能重复相加。

四个新控制覆盖真正的失败条件及正向恢复：

1. witness 原验证器控制先证明正常完整块与短尾块可以成功，且返回同一字节地址，再拒绝越界、错误长度、错误 legacy digest、canonical 但错误的 BEP52 root 和过期 deadline。
2. 公开 checker 控制为实际修改后的字节构造匹配 strong digest，并保留旧 legacy 声明，确保是在 strong 已通过后由 legacy digest 拒绝；双错场景仍先报告 strong 错误。
3. 内部 strong helper 控制使用有效 token，分别拒绝错误 strong digest 和来自另一份 manifest 的有效 token；正常 token 成功。
4. 终态控制先通过真实 cached 路径和完整验证，再用 SQL 更新当前 row；早先 token 仍有效，生产终态重读拒绝，原 session usage / deadline 保持，恢复实际 row 后重新成功。

所有原生 command receipt 返回码均为 0。原初未格式化补丁和格式化后 exact patch 都保留；没有失败的原生测试或失败矩阵行。只读作图脚本第一次把嵌套 `observation.mode` 当成外层字段而失败，已保留首次脚本及错误文件；修复为复用原严格 reader，未重跑矩阵、改动 raw 或删样本。

## 3. 固定实验设计

本轮是 phase4 之后的一次独立、有界 campaign。源 owner 在本次 12 行之间持续存在，且原预算单调使用；上一次已经完成的 campaign 不被当成仍可退款或续费的 owner。此前 source1 的 6 连接预算属于 phase4 的显式新 profile，本轮没有调整；原默认 observer 的 3 连接设置仍未修改。

| 项目 | 固定值 |
|---|---|
| 数据 | 同一合法合成 F32 tensor member，32 MiB；4 MiB storage chunks |
| 矩阵 | legacy / strong × 1 / 2 peer × 3 repeats；原交错顺序 |
| Pipeline | W64；每 peer 原 4 MiB staging，因此双 peer 上界和观察值为 8 MiB |
| 传输 | 同机 loopback TCP，每方向 10 ms timestamped proxy；16 KiB segments，64 queue |
| 限制 | 每次 request 5 s；同一次 campaign 的绝对 deadline 500 s；每个 source owner CPU 10 s |
| Owner 网络预算 | peer0 12 连接，peer1 6 连接；不能中途重建、退费或补充 |
| Runtime | Rust 1.95.0；release；200% CPU quota、8 GiB RAM、nice 10 |
| Observer | phase4 的三个独立实验源文件逐字节相同；原默认生产 example 不修改 |
| 数据缓存 | 每行新 destination；source page cache warm / 未受控 |

原 legacy API 已含完整 ordered payload 验证；原 strong API 也已包含强内容全 payload 验证。因此本报告没有把旧入口解释为“只下载不验证”。

`complete_transfer` 从 native fetch 开始，至 source completion 和 proxy drain 完成；observer 的额外 `destination.verify_complete` 在该 timer 之后执行。`fully_validated` 则从同一个 native fetch 起点一直计到此额外完整重读结束。主表使用后者，同时保留前者以便核对 timer 定义。整进程 CPU 覆盖 client、source 和 proxy 及额外验证；client thread CPU 只计 native fetch 所在线程。两个维度不能相加或相互替代。

源服务逻辑读预算为每 payload 的 4× / 6×，hash credit 为 9.007810593× / 14.011730194×；同一 peer 数下 legacy 和 strong 一致，跨轮逐 tuple 也完全一致。计费没有因优化降低，既有保守上界保留。物理磁盘 I/O、全进程 RSS 峰值、独立主机和真实带宽限制未测量。[执行前计划](25-execution-plan.json)记录实际 cgroup 值及 CPU affinity。

## 4. 全部结果

每行下表都是三个观察值的中位数。这里的中位数之比与逐 repeat 比率的中位数是不同统计量，后续比率表采用后者。

| API / peer 数 | 基线完整 goodput MiB/s | 本轮完整 goodput MiB/s | 本轮原 transfer timer MiB/s | 基线完整进程 CPU ms | 本轮完整进程 CPU ms | 基线 client CPU ms | 本轮 client CPU ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| legacy / 1 | 27.353 | 27.230 | 28.026 | 359.122 | 369.746 | 148.349 | 152.501 |
| strong / 1 | 24.999 | 25.316 | 26.021 | 478.454 | 464.021 | 263.708 | 246.976 |
| legacy / 2 | 46.061 | 45.655 | 47.888 | 426.234 | 446.102 | 144.512 | 147.743 |
| strong / 2 | 39.843 | 41.125 | 42.957 | 551.733 | 540.459 | 263.278 | 243.076 |

| 相同 repeat 的跨轮比率中位数 | 完整 goodput | 完整进程 CPU | client CPU |
|---|---:|---:|---:|
| legacy / 1 | −0.45% | +2.42% | +2.62% |
| strong / 1 | +1.39% | −3.28% | −6.54% |
| legacy / 2 | −0.88% | +3.90% | +3.04% |
| strong / 2 | +3.08% | −1.52% | −6.97% |

本轮内仍可看到强验证成本：strong / legacy 完整 goodput 的配对比率中位数为 0.9191 / 0.8998，即单 / 双 peer 分别低 8.09% / 10.02%；完整进程 CPU 比率为 1.2746 / 1.2115。删除这一处冗余检查并未消除强内容验证的其他工作。

双 peer strong 对单 peer strong 的本轮 goodput 配对中位比为 1.6245，整进程 CPU 为 1.1647；源逻辑读取和 hash credit 也更高。这反映局部延迟重叠的收益及服务成本，不是网络规模扩展结论。

跨轮还计算了 `(本轮 strong / 本轮 legacy) / (基线 strong / 基线 legacy)`，完整 goodput 的中位数为 1.0031 / 1.0399，client CPU 为 0.8869 / 0.9063。这个控制归一化仍不能消除不同时间段的调度、cache、功耗等变化；n = 3 下不应给出显著性或稳态百分比承诺。逐条值和极差都在 comparison JSON 中，没有仅保留有利点。

![全部 24 个观察值](checked_storage_optimization.png)

## 5. 可复核身份和归档

| 对象 | SHA-256 |
|---|---|
| exact patch | `f3e4ac78754f363793d845106d9d56eb3231f970b80a79ed173935bdc21c6dad` |
| 本轮 release executable | `6622a641a32980641fee0349c8fa9b72a3d90e507b4d3df78ffadbb99b455dda` |
| 基线 executable | `ec40dd407e576a4459c480b7318645c56e6f3fdf2ae0f2b0d3bdd7f087d58904` |
| 本轮 raw | `2ca34e5ff66261e954f53bb25f8883acac8969a9bc83988cfeb0bf8ffb6bee2b` |
| 基线 raw | `24f2b6219da1fa913ff581237c1834e1150e06a968edb40a47692fc7da1bcef9` |
| 原生 archive | `7d2ec5b47dcddebe81f1a01ea0d2da9fb4d94375b6c9f408d973a9ab2087de1e` |
| Cargo.lock | `a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e` |

在每个验证阶段及性能前后都比较了 1,790 个 production workspace 文件，仅允许六个审阅文件改变；三份 observer 文件逐字节保持，Cargo.lock 不变。最终归档共 96 个普通文件，其中 manifest 对 95 项逐项列出 size 和 SHA-256；本地下载后全部复算通过。归档不复制旧大证据树或可重建 ELF；基线 executable 的远端保留路径及 hash 已记录。

Targeted、完整门禁、性能作业分别为 `1a25e046cc4-10ced-736`、`1a25e06db16-10ced-793`、`1a25e0c6a3a-10ced-871`，终态均为 authoritative `succeeded / 0`。性能从美国东部时间 2026-12-09 22:43:23 开始，执行 12.132 s；并非长时压力实验。完整原生命令、argv、输出 hash、构建身份和终态见 [native-terminal-receipts.json](native-terminal-receipts.json)、[24-build-identity.json](24-build-identity.json)及 [27-execution-receipt.json](27-execution-receipt.json)。

## 6. 已完成与仍未闭合

本轮已完成的是重复 legacy hash 的具体代码优化、对应的失败控制、原生 retained 回归和同一实验 profile 的一次匹配观察。它不完成 distributed availability、恶意 provider Sybil 抵抗、独立故障域、权重全模型加载、长期持久化、PoN 安全证明、模型训练质量认证或完整抗量子资格。尤其 SHA-512 内容 commitment 并不使现有网络身份、所有证明组件或共识协议自动抗量子。

下一步由主集成流程合并 exact patch、与 complete strong owner 修改做冲突审阅并更新 current source maps；这些动作未包含在本独立补丁内。后续性能研究应先选择能区分真实瓶颈的多主机 / 冷缓存 / 有限带宽 profile，再另行登记分母和预算。本轮没有授权或执行额外 sweep、延长压力或反复挑选更有利样本。
