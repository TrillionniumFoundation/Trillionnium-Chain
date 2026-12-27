# Trillionnium-Chain 系统审计与 Hepta 集成评估

日期：2026-12-27，America/New_York。状态：本次审计工作树，待复核。本报告是[唯一开发计划](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)的审计材料，不另建发展计划，不授予发布或生产资格。

## 1. 结论、版本与证据边界

**Trillionnium-Chain 可以作为 Hepta 分布式智能网络的基础设施候选，但目前不能视为自动进化系统已经完成的最后一层。** 仓库已有真实 Rust 节点组件、确定性执行、持久重组、任务接口和 Cell 传输；仍缺当前 Hepta 普通产品路径的完整接通、真实资源与资金闭合、独立运营及持续有效学习验收。合理方向是保留已实现的基础组件，重构实际执行者之间的连接和资源管理，不能靠增加 profile、文档或测试计数宣布完成。[当前实现清单](../architecture/CURRENT_IMPLEMENTATION.md)与[权威状态](../../config/consensus-mainline.json)支持这一分层判断。

本轮固定版本如下；“main”“候选分支”“已运行的工作树补丁”不能互换。完整远端查询保存在[版本记录](20261227-remote-refs.json)。

| 对象 | 固定提交 | 本报告用途 |
| --- | --- | --- |
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 远端主线身份 |
| Rust 整合 PR #1118 | `66585be5b018df47fcc005ea9cb9ef544dd3e88d` | 独立整合候选 |
| 已发布 V12，PR #1119 | `7036395693dc3d8512d6fe15b41281c0254c8afe` | 本轮主要源码和执行基线 |
| HIA 支线，PR #949 | `e4ac30788ab2a9f9e3d7d42ef3dae6e65a05d2f9` | 独立支线身份，不视为已并入 Rust 主线 |
| hepta-private-ci main | `beab161a409ec0c621d016065c632a7af905cae3` | 当前实际跨仓配对 |

初始本地 V13 `6e783177b8915b060792d0016b2c1d700b6d6bdc` 的远端 commit API 返回 404，本报告不将它列为已发布版本。远端枚举得到 435 个分支，只说明完成了分支身份盘点，不代表逐行验证了全部历史分支。V12 树有 **42,522 个文件，本地材料化 6,113 个**；共享 sparse 规则省略了 `evidence/`。本地缺文件不能推导公开证据被删除，也不能将尚未执行的检查记为产品失败。

审计结合关键路径源码、配置、固定历史记录、原生局部测试和实际云端复现。没有重新执行全部历史 campaign、全部 workspace CI 或每个 profile；没有进行密码算法攻破、密码数学弱点或难度研究。密码部分限于标准实现、权限路径、互操作及工程覆盖边界。详细证据分别见[共识审计](20261227-consensus.md)、[存储与 Hepta 审计](20261227-storage-hepta.md)、[吞吐审计](20261227-throughput.md)。

## 2. 文档是否详细，实际完成到哪里

**有详细技术开发文档。** [唯一计划](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)、[M00–M17 技术规范](../modules/README.md)、[源码责任清单](../../config/portability-inventory-v1.json)、版本化协议、实验合同、失败记录和 CI 读数工具组成了实质开发体系。默认 Cargo 工作区有 26 个包，派生导航登记 39 项过程。当前主要问题是大量历史记录和显式 profile 的适用边界难以一眼辨认；应由源码清单连接合同和精确执行身份，而不是再写一份与现有计划竞争的路线图。

主审计扫描了固定树中589份已物化 Markdown 的3,324个相对链接，未见真实断链；其中488个链接指向 Git 树存在但本地未物化的目标。另有744份 Markdown 未物化。固定V12唯一主计划有15,973行。这些数字界定文档扫描范围，不表示逐行验证了所有设计或执行了其中的全部实验。

完成度应采用以下四类：**已实现**表示存在实际代码；**已验证**必须注明源码、依赖、输入和测试范围；**理论可行**表示结构或算术成立但尚未完成真实系统验收；**未解决**表示关键行为、证据或实际 owner 尚缺。不能以代码量或测试总数换算“完成百分比”。

| 范围 | 已实现或已观察 | 仍未解决 |
| --- | --- | --- |
| 节点状态与恢复 | 原生准入、确定性执行、分支状态、单写者持久化、重组和恢复 | 公共网络资格、原压力合同与长期运行 |
| 学习与版本 | 冻结任务窗、评估/候选事实、本地保留或采用选择、来源归集 | 真实 worker、实际成本、下一任务收益与完整资金路径 |
| 当前 Hepta 桥 | 当前配对 23 项指定 source/transport 控制通过 | 原 24 项整组因 durable revocation 接口缺失无法编译 |
| Cell 数据层 | CAS、完整版本闭包、BT 传输、并行窗口、保留与恢复组件 | 普通服务 owner、独立故障域、长期续租和付费修复 |
| 资金组件 | 局部预算义务、账户/结算组件 | 真实 debit/lock、跨副本去重和支付效果核对 |
| PQ 组件 | 显式标准签名及 TLS 候选入口 | 全路径覆盖、实际协商及当前功能验收 |
| 公共产品 | 开发 CLI、受控入口、集成候选 | 18 个模块的 product integrated / independent accepted 均为 false |

`runtime_implemented=false`、`active_consensus_implementation=null`、`public_testnet_ready=false`、`release_ready=false` 是完整产品的资格状态，不能解释为“完全没有节点代码”；反过来，局部 Node 能运行也不能把这些状态自动改成 true。[模块成熟度](../../config/pon/module-maturity-v1.json)明确区分了可复用组件和普通产品入口。

## 3. PoN、去中心化学习与系统安全

### 3.1 共识解决不了全部学习问题

PoN 若要承接 Hepta 演化，必须把多个独立事实串联起来：任务由谁提出，输入和父版本是什么，谁实际计算，如何冻结评估，候选是否改善，谁选择安装，下一任务是否真的使用，以及谁承担费用。账本对版本和结果达成一致，不自动说明结果有用、资源真实消耗或模型长期变好。

已有[本地决策契约](../development/specs/pon/CELL_LOCAL_DECISION_COMPLETED_USE_V1.md)保留 `NoUpdate`、`AdoptCandidate`、`DeferCandidate`、`RetainParent`，这是合理设计。训练产生变化、本地采用变化和未来任务收益应分别验证；强制每轮升级会污染质量判断。不同节点可以基于任务和资源选择不同已验证版本，完整网络不必始终装载同一个模型。

当前 [Cell/Task computation observation](../../trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/cell_task_computation.rs)已绑定 request、模型/输入、Task、checkpoint 和 Node epoch，但仍明确实际 worker 执行、物理成本、消费者使用、付款与 FinalUse 未被验证或授予。不能将一次可复现回读改名为“去中心化训练闭环完成”。

### 3.2 应保留的防御工程

[Node store](../../trillionnium/crates/trnm-pon-node/src/store.rs)在更高累积 work 时才激活新分支，相等时保留当前 tip；重组通过持久 intent、staging、detach/attach 和最终发布推进。取消只能终止尚未发布的工作，不能改写已经生效的状态或本地撤销事实。确认读数绑定交易成员关系、完整 ancestry、epoch/generation、当前 tip 与观察时间，且仍返回 `finalized=false`、`execution_authority=false`。应保留这些明确边界。

| 系统问题 | 当前可保留机制 | 下一步必须验证 |
| --- | --- | --- |
| 无效请求耗尽资源 | 有界解析、累计字节/请求预算、便宜检查优先、取消与绝对截止时间 | 原生 CPU/RSS/队列的过载隔离和完整失败分母 |
| 重放、重组、进程中断 | operation 身份、单写者、持久重组、不可回退的本地撤销语义 | 跨副本外部效果去重、未知结果恢复和完整重启路径 |
| 伪造计算与虚报成本 | 绑定输入/输出/任务的观察类型，拒绝用布尔字段提升权限 | 真实 worker 轨迹、独立复算、物理成本与消费者回执 |
| 多密钥共控、评估串通 | 已知 author→source 映射下归集完整 delta | 独立管理者、独立评估来源、关联任务与争议处理 |
| 模型误用或陈旧授权 | 完整版本 pin、CURRENT 检查、generation 与撤销绑定 | 最终执行者在效果发生处核对权限，恢复后不重复执行 |

这张表是防御与验收清单，不是已经证明的公网攻击结果。链上重组不能撤回已经发送的工具操作或已经发生的现实效果；最后一次 CURRENT 检查与实际执行之间仍有时序边界。必须由最终消费者实现持久操作身份、当前 generation、撤销 frontier 和结果核对，不能让桥接 JSON 自己授予权限。

### 3.3 激励仍缺真实资金与真实效用闭合

[五类预算](../development/specs/pon/REWARD_BUDGETS_V1.md)区分 mining、contribution、evaluation、storage、serving，但局部 obligation 不等于链上锁款，观察仍为 `chain_funds_locked=false`、`payment_executed=false`。mining reward 成熟时原行已被移除并记入矿工账户，后续预算必须经过真实 monetary owner 的 debit/lock，不能再次引用消失的 source 行作为未支出资金。

[来源组合](../../trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs)可以在已知来源下防止拆分申报改变归集结果，却不发现隐藏共控关系，也不证明长期激励兼容。需要把训练、评价、保留和服务的成本及收益分别入账，预留失败、延期、NoUpdate 和争议状态；支付依赖真实验收与可追溯资金，不依赖“参与了训练”这一自报事实。收益实验应使用前瞻任务、强基线、保留任务表现和多代追踪，不能用同一评估集反复调参后的分数代表网络进化。

### 3.4 当前 Hepta 配对的真实结果

历史桥接 24 项通过绑定的是旧 Chain `fbd3125...` 与 Hepta `1bce98a...`。本轮固定 V12 与当前 Hepta，核对 638 个输入、原 lock 和 90 个 registry archive 后，metadata 解析通过；指定 `source_root_current` 22 项与 `current_source` 1 项原生测试通过，覆盖 TCP、sealed descriptor、CURRENT 变化、预算及重开。

原 24 项整组仍在 `durable_revocation` 因三处 E0599 失败：当前 `LearningArtifactOwnerService` 没有桥要求的 `prepare_dataset_revocation` / `publish_dataset_revocation`。这是缺少真实持久撤销 owner 路径；纯预览函数或 drain 操作不能替代它。本轮没有改测试删除这项要求，也没有把 23 项局部通过写成完整互操作通过。[存储审计](20261227-storage-hepta.md)保留编译失败和后续有限成功的不同原始日志。

## 4. 吞吐量：实际证据与瓶颈

吞吐必须分成唯一确认交易、独立接受的有用任务、完整版本获取和真实下一任务使用四类。每类分别报告相同观察窗及 drain 的 wall time、尾延迟、失败和未知槽。ACK、区块增长、下载字节、模型打分 forwards 都不能自动替代这些分子。[计量合同](../../formal/throughput-v1/README.md)和[本轮吞吐审计](20261227-throughput.md)已给出具体口径。

| 独立历史来源 | 原始观察 | 可以推断什么 |
| --- | --- | --- |
| `64cb26b...` 原资源 profile | Legacy / Authenticated 约 2.66 / 2.62 CPU-s，均触发原 mutation CPU budget，native exit101 | 原资源条件下失败 |
| `5606a971` 三次 campaign | 及时确认合计 3/27 | 不能剔除超时或未执行 round |
| `594536f...`、run 39538607709 | 27/27 honest round 及时，但六个 hostile phase 均未达原压力条件 | 这组负载下服务及时，原压力资格仍未成立 |
| SmolLM 独立 cohort | 完整版本传输成功；两臂评分均16/32、NoUpdate | 字节可用与模型改善是不同结果 |
| R9 idle-wait | 功能读回存在；24进程/864观测原性能 cohort 未开始 | 没有可宣布的性能提升 |

这些来源不能混成一个“最新版 TPS”。四秒、三十秒、不同状态大小或不同编译 profile 的结果不相互替代。完整 State、非账户线性扫描、承诺计算、SQLite 单写者和追至 genesis 的 History 确认仍是实际成本；认证账户路径优化没有使整个系统变成 touched-key 成本。嵌套 CPU 区间不能相加，局部组件时间不能外推端到端吞吐。

对 1,028 字节 Cell 的已保留观察，直接已知 peer 响应 1,312 字节，一个目录为 8,250，四目录为 29,064。发现元数据可能大于内容本身。优先测量批量发现、连接复用、Cell 粒度、缓存及完整版本读回；只比较 payload 会遗漏主要成本。原生独立主机/WAN、长历史恢复和完整模型加载仍需实际实验。

本轮在本地与 Colab 都通过 **85 项读数控制**。Colab 使用固定 V12 的 29 个文件、既有 CPU profile，四个原测试进程均 exit0，完整任务内部 wall 为 6.961337156 秒，全部产物已收集核对且释放自有 runtime。[执行回执](20261227-throughput-cloud/cloud_receipt.json)与[原始结果](20261227-throughput-cloud/cloud_85_result.json)支持的是功能复现，不能将 85 除以耗时作为 TPS。

## 5. BT 式权重存储：可行，且已有真实组件

这一方向无需从概念零起步。仓库已有[TCM1/CAS](../../trillionnium/crates/trnm-data-availability/src/cell/manifest.rs)、固定 base/target 的 delta、完整 model/environment closure、BEP52/TCP 传输、窗口并发、版本保留和受限加载。BEP52 的文件树及内容检查、BEP9 的 metadata 交换、BEP10 的扩展协商可用于内容发现与传输；它们不提供模型当前授权、可执行兼容性或长期存储保证。标准入口见 [BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[BEP9](https://www.bittorrent.org/beps/bep_0009.html)、[BEP10](https://www.bittorrent.org/beps/bep_0010.html)。

| 当前显式入口 | 已实现上限或边界 |
| --- | --- |
| BEP52 V1 | 16 KiB chunk，单对象最多 256 MiB |
| storage V2 / 并行窗口 | 传输叶子映射到 TCM storage chunk；每 peer 窗口≤64，peers≤8 |
| payload staging | 最多32 MiB；其他 buffers、SQLite、设备空间另计 |
| complete release V2 | 所有 model/environment 合计≤16 GiB、4096 storage chunks、1024 connections、8.5M messages |
| DHT | IPv4 只读，≤8 queries、≤32 peer hints；无 announce、持久路由或自动拨号 |
| 普通 CLI | 显式 experimental fetch；不自动选择 content V3 或 member scheduler |
| 保留与恢复 | TCA3 职责、共享对象保护、RS(6,4) 组件；真实付费修复另行验收 |

具体源码与预算见[存储审计](20261227-storage-hepta.md)。后来的 profile 上限和检查不能追溯赋给旧入口。700 亿参数按 4 bit 存放，仅名义权重约 35 GB，已经超过当前完整 release 的 16 GiB；总网络磁盘很多不自动改变单 release、metadata、读回和设备预算。

设版本完整依赖闭包为 `C(v)`，节点当前验证可读集合为 `P(i)`，恢复至少要求 `C(v) ⊆ union P(i)`；纠删编码还要求每个所需对象有足够正确且当次可读的 shares。多个 endpoint 不等于独立故障域。模型闭包必须包括架构、tensor shape、dtype、量化格式、路由、tokenizer、位置编码和 loader ABI；任意 Cell 集合不能直接拼成有效模型。

版本发布应固定完整闭包和父版本，内容对象不可变，CURRENT 与撤销由实际 owner 管理。节点按任务提前获取所需工作集，完整校验后进入 RAM/设备；冷启动与热推理分开测量，不能假设每个 token 都可低成本跨 WAN 找 Cell。缓存命中仍要检查实际可读与当前权限，旧版本、回滚、pending 职责引用的对象不能被 GC 提前删除。

剩余重点是公开 seed 服务生命周期、续租、quota、独立保留方、故障后修复与支付。目前 18 项 storage window 测试只是合成模型，**零 live operators、零 operator hours**；PN5 要求至少三个独立管理员故障域、至少72小时并覆盖丢失、churn、修复、续期、重启等条件。一次同机 TCP 测试或延长单进程运行不能替代这一合同。

## 6. 抗量子问题：已有标准实现，未取得全系统资格

本轮能够确认“哪些标准组件和严格入口存在”，不能确认“整条链已经具备完整抗量子安全”。[FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)定义 ML-KEM 密钥封装，[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)定义 ML-DSA 签名，[FIPS 205](https://csrc.nist.gov/pubs/fips/205/final)定义 SLH-DSA 签名。使用这些组件和完成整个权限体系迁移是两项不同工作；本报告不评估原语的攻击难度或给出密码学强度证明。

| 源码检查 | 当前事实及限定 |
| --- | --- |
| [开发签名入口](../../trillionnium/crates/trnm-crypto-primitives/src/lib.rs) | 仍有 Ed25519 开发路径，不能称所有身份/交易入口均已迁移 |
| [canonical PQ auth](../../trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs) | RustCrypto ML-DSA-65、精确消息/SPKI/pin；可选 OpenSSL 签名结果仍由同一 canonical verifier 接受，无第二后端 OR 接受路径 |
| [root V3](../../trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3.rs) | 固定 ML-DSA-87 2-of-3 与 SLH-DSA-SHA2-256s 2-of-3 同时满足；依赖显式 feature、实际 OpenSSL build/provider |
| [TLS context](../../trillionnium/crates/trnm-pon-node/src/ingress/pq_network/tls/context.rs) | TLS1.3、mldsa65、X25519MLKEM768、固定 pin；CLI 对组的证据标记是单配置推断，不是独立实际协商证明 |
| 摘要与消息域 | 通用 SHA-256 长度前缀域、root 等处 SHA-512 与版本化完整消息；摘要匹配只证明所定义的字节关系 |
| [Hepta handoff V2](../security/HEPTA_PQ_HANDOFF_V2_20261031.md) | 候选认证入口不授予 role、资金或 FinalUse，当前 generation/撤销仍由真实 owner 提供 |

root 使用六个键不证明六个独立托管设备，签名验证不证明 nonce 已持久消费。库声明也明确不证明 linked provider 的来源、设备独立性或侧信道性质。测试源码、历史收据与本轮有限执行分别计量。本轮两次有限原生 PQ 尝试均在编译阶段受本任务空间保留阈值终止，未运行测试；不能记录为通过或密码断言失败，详见第8节。即使后续单项功能通过，也不覆盖 root、TLS、迁移和实际部署。

工程验收应覆盖账户、genesis/root、交易、checkpoint、网络、Cell、模型发布、CURRENT、恢复与外部效果全部权限入口；固定依赖和 provider，执行标准向量、跨实现互操作、错误格式/算法拒绝、轮换撤销、重启与迁移控制。现存经典开发入口须保持显式命名，不能在 PQ-only 路径静默回退。共识证明、存储可用性与学习收益各有自己的验收条件，不能继承一项签名测试的结论。

## 7. 应保留什么，重构什么，借鉴哪些架构

建议的职责分工如下，箭头表示需要由真实 owner 接通的目标路径，不表示本轮已经实现全部组合：

```mermaid
flowchart TB
    T["链外任务与训练 worker"] --> E["冻结评估与候选结果"]
    T --> S["Cell 内容与保留服务"]
    E --> L["版本、任务和资金账本"]
    L --> A["本地选择与当前授权 owner"]
    S --> A
    A --> U["实际加载与下一任务"]
    U --> L
```

应保留确定性执行、单持久 writer、恢复日志、完整版本闭包、内容校验、typed owner 和严格输入预算。重点重构真实 worker/评估/资金/消费者连接、缺失的持久撤销事务、长期记录保留和跨副本效果核对。权重与训练轨迹放在有可用性合同的数据层；共识处理有界版本引用、任务结果和资金状态。把大 payload 与每个验证者必须重复的重工作移出排序关键路径，需要同时证明数据可读及验证合同没有丢失，不能只减少检查。

吞吐优化先处理已有事实：避免同一不可变 parent 内重复完整读取，验证增量状态与完整状态等价，量化 durable batch 的收益，复用已经验证的 History 前缀；数据层比较批量发现、窗口、连接复用和 member 调度。每一项必须量失败/恢复、CPU/RSS、总网络字节、磁盘与完整业务延迟，不能仅优化内存中的成功路径。

可借鉴的研究是职责分离，而非移植论文的 TPS：

| 研究 | 值得比较的设计 | 本项目实施前提 |
| --- | --- | --- |
| [Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal) | 分离 leader 选择和交易序列化/传播 | 明确 leader 服务、交接、持久恢复及原资源合同 |
| [Prism，CCS 2019](https://doi.org/10.1145/3319535.3363213) | 分解交易传播、提议和排序相关职责，分别扩展 | 新协议合同和来源身份；多路径开销、队列与数据可用性真实对照 |
| [Narwhal/Tusk，EuroSys 2022](https://research-explorer.ista.ac.at/record/11331)，[作者论文](https://sonnino.com/papers/narwhal-and-tusk.pdf) | 可靠数据传播与小引用排序分开，数据工作可并行 | BFT 成员与信任模型需显式定义，不能当作开放 PoW 的直接替换 |

这里没有把 Narwhal 归为 PoW，也没有从这些论文推出 PoN 已安全。仓库[三臂架构比较](../protocol/pon-nakamoto-v1/details/ARCHITECTURE_COMPARISON_V1.md)仍共用 PoN owner 和单 durable writer，signed reference DAG 是传播/队列候选，不是已完成另一套共识。当前证据不足以支持立即推翻全部底层；先闭合产品连接并测出瓶颈，再决定是否采用独立版本的新排序协议。

## 8. 本轮修复、验证与尚未完成的门槛

三项工程缺陷已经有修复代码和针对性证据，范围限于本次公开 V12 基线加工作树补丁：

| 修复 | 原问题 | 本轮结果及限定 |
| --- | --- | --- |
| Observer 容量 | 模块数有界而 workload 记录无界增长 | 全模块共享4096条上限；新键拒绝、原重放保留、无静默驱逐；control-plane 7项通过 |
| Oracle 偏差 | 饱和乘法将大整数偏差低估，10000 bps 可被误算为2 | 精确整数阈值及边界回归；正常语义和封顶不变 |
| Oracle 计数 | u32 汇总在 debug panic、release 环绕并可形成伪守恒 | 内部精确u64核对、公开u32饱和展示；同一异常 JSON 修复后两模式均拒绝 |

Oracle 合计129项通过，相关 strict Clippy/格式检查成功。[独立复核](20261227-repairs/review.md)的 **831,198** 组差分零差异，包含 **367,572** 个乘法溢出回退，最多14次比较；它比较的是源码算法的 Python 转写与大整数参考，并非编译运行 Rust，不能替代原生证据。[差分参数与结果](20261227-repairs/result.json)和[原生 Oracle 记录](20261227-repairs/native-logs/oracle-complete-after-metrics-fix.json)分别保留。

新增错误枚举对外部 exhaustive match 有源码兼容影响；4096条容量不是永久归档方案，满额后的生命周期仍需设计。[共识审计](20261227-consensus.md)及[修复身份](20261227-repairs/repair-identity.json)记录修复前失败、补丁摘要和测试范围，不能描述为已经改变了线上共识。

其他本轮通过项包括 Colab85、当前桥接指定23、存储有限模型18、存储 CI contract27，以及展开固定 fixture 后 adoption reader26。不同套件不能相加形成系统完成率。初始 reader/applicability 的 sparse 缺件日志保留为环境观察；完整 applicability 未执行。展开公开原件后，completion reader 仍拒绝历史 stdout 摘要和 capture offsets：配置已明确公开日志做过隐私路径清理，原不可变断言未重标。这是已知历史拒绝，不是新发现的未知损坏，也不能改旧 digest 使之通过。[存储审计](20261227-storage-hepta.md)保留这一证据链。

默认 workspace 的 `cargo metadata --locked --offline` 已通过，26 个 workspace 包、182 个 resolved packages；锁文件 SHA256 `b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc` 前后不变，见[metadata 回执](20261227-validation/audit-workspace-cargo-metadata-observation.json)。[43 项来源验证器独立 Git 负向控制](20261227-validation/audit-source-integrity-controls.json)通过，验证的是拒绝逻辑，不等于整个本工作树已经取得来源资格。两者也不能替代全 workspace 测试。

已审阅的6项 PQ 签名功能/互操作测试进行过两次构建尝试。[attempt01](20261227-validation/pq-auth-functional-attempt01-observation.json)因本任务128 MiB空余空间保留阈值在编译阶段主动终止，exit -15、0 tests。仅清理本任务已完成构建的 incremental cache 后，[attempt02](20261227-validation/pq-auth-functional-attempt02-observation.json)沿用相同源码、锁文件与 flags，100.65秒后仍触发同一保留阈值，exit -15、0 tests。两次均为环境/预算下未执行测试，不是密码断言失败；原始日志分别保留，未继续扩大构建预算，也没有覆盖第一次观察。

本报告内容检查点的 `project-preflight.sh --audit` 已通过；`--staged` 曾被 V12 固定 source 与 metadata 规则拒绝，来源绑定门槛尚未完成。本报告不声称已 commit、push、merge 或完成受保护 CI。后续精确源码资格及发布状态应以独立执行回执记录，不能由本报告自我认证。

下一步验收应写回唯一计划并按以下明确结果推进：

| 优先级 | 工作 | 可关闭该项的材料 |
| --- | --- | --- |
| P0 | 当前源码与发布门槛 | 固定 source/lock/metadata、独立复核、精确来源检查与真实发布回执 |
| P0 | 当前 Hepta 持久撤销 owner | prepare/commit/ack、writer-drop reopen、撤销推进与失败恢复；原24项完整重跑 |
| P0 | 普通学习与消费路径 | 真实 task→worker→评估→选择→获取→加载→下一任务，保留 NoUpdate、撤销与未知结果 |
| P0 | 资金和资源 | 真实 debit/lock、实际成本、完整结算及跨副本 reconciliation |
| P1 | 原吞吐与压力合同 | 固定资源/输入/全部槽，包含独立确认、压力达到条件、长历史和恢复 |
| P1 | Cell 公共可用性 | PN5独立故障域与72小时、付费repair/续租/GC；大模型另选显式预算 |
| P1 | PQ 工程覆盖 | 当前依赖下标准互操作、真实协商、所有权限入口与密钥生命周期记录 |

HeptaRuntime 的 Colab 固定 CPU 通道已实际完成执行、收集和释放；Kaggle 本轮返回 HTTP_ERROR，未提供细分状态码。可继续优先用已授权的固定云端通道做明确范围的实验，不新建定时续研任务，也不以长时间空转代替证据。持续运行多久与关闭了什么验收项必须分别记录；目前仍有真实系统门槛，不能写成“全部 blocker 已闭合”。
