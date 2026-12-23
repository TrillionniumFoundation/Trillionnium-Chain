# Trillionnium-Chain 全系统功能与架构审计

日期：2026-12-23（America/New_York）。主要基线 `8089632b9307882fdade69e20d951bcdcf6d3d15`；跨仓 Hepta 原源码审阅基线 `17568f4011b1947a3731dbc764689244b6ef0ac5`，增量可执行源码核对至 `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`，文档及实时 refs 观察至 `8ff72549f6972c29fa4466e1b77be918ad353b83`。最新三份上游 HEAD 读取位于 15:23:13–15:23:42 UTC（纽约 10:23:13–10:23:42），均与上一轮相同；该轮随后读取 PR #949 时因 API 额度返回 403，整体原作业保留为 FAIL；额度重置后的 15:35:14–15:35:27 UTC 独立读取成功，PR 仍为 open/draft/unmerged/blocked。 本轮新代码另固定为 `384220a665ef27bd830a0e873829c550fefea9b0`，不能与上游开发线混称。 [最新引用读取及原 API 失败](evidence/upstream-ref-observation-c-v2/README.zh-CN.md)。

## 1. 结论与范围

**项目已有实质性的协议、持久化、Cell 存储、模型迭代和 HIA 组件工程，尚未完成可由独立运营者部署的去中心化 Hepta 进化网络。** 它可以继续建设为 Hepta 的共享记录、版本、资源与结算基础设施；当前证据不足以将其称为完整可信执行层、公开 PoN 网络或已经闭环的持续模型进化系统。

详细技术文档确实存在：`8089632` 基线的唯一开发计划约 1.86 MB、21,409 行，另有协议、状态所有权、字节格式、预算、错误和验收规范。固定代码 C 的同一开发计划为 1,865,541 bytes、21,433 行；BEP52 规格为 504 行，包含新命令的实际 argv、JSON schema、输入/预算上限和失败语义。问题是历史记录与最新能力导航不同步、普通产品接线及独立验收未完成。本轮修补 BEP52 导航和 V6 配置索引，仍沿用唯一开发计划。[C 开发计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)、[C BEP52 规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/docs/development/specs/pon/CELL_BEP52_PEER_V1.md)。

本轮完成远端分支与跟踪路径清点，重点读取 Node 持久化、共识状态、Hepta Cell/learning、分布式权重、预算、标准密码库迁移及 CI。这不是全部跟踪路径的逐行审计。范围限于防御工程、功能正确性与标准库使用，不进行密码破解、密码算法数学弱点、困难性或量子攻击研究，因此不出具自定义工作原语的密码学强度结论。

| 对照 | 固定版本与覆盖 |
|---|---|
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`，2026-11-15 |
| Chain 开发线 | `feature/chain-hia-native`，`8089632b9307882fdade69e20d951bcdcf6d3d15` |
| Hepta 原源码审阅基线 | `17568f4011b1947a3731dbc764689244b6ef0ac5`；Cell、Agentd 与 learning owner 源码审阅 |
| Chain 跨仓 reader 功能重跑 | `8089632b9307882fdade69e20d951bcdcf6d3d15`；67 个不同 Python 测试、71 次执行，使用原历史 fixture |
| Hepta 可执行源码增量 | `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`；9 提交、56 文件，增量审查与旧测试分开登记 |
| Hepta 最新 main 观察 | `8ff72549f6972c29fa4466e1b77be918ad353b83`；比 d7 多 1 次提交，仅 9 份研究文档／JSON 状态变化 |
| 首批修复代码 A | `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`；23 个代码、配置、文档绑定及生成输入，已推送 |
| 首批证据文档 B | `4fc999640173c949c2bacf8e6544b8982c9047bb`；保留 A 的真实结果与原始失败，已推送 |
| 新增 CLI 代码 C | `384220a665ef27bd830a0e873829c550fefea9b0`；相对 B 为 8 份代码/配置/规格变化及 30 份新增证据，累计 28 份变更来源；实际验证与发布分开登记 |
| Hepta HIA 候选 | `0f3d844e0a8caa475af0a57076681a194d5a02e7`；仅顶层 manifest，非全树复验 |
| 分支 | 完整分页得到 235 个；未自动合并或删除 |
| Chain 跟踪路径 | 54,012；其中 evidence 35,236、hia 12,449、formal 2,608、trillionnium 1,881、scripts 856、docs 468 |

来源：[主线状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/consensus-mainline.json)、[唯一计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。

## 2. 实际完成度

| 层次 | 固定源事实 | 解释 |
|---|---|---|
| 文档、原生组件、可执行契约 | M00–M17，18/18 三项均 true | 有实际开发成果 |
| 模块产品集成 | 0/18 登记为 native_product_integrated=true | 不能从组件测试推出产品完成 |
| 模块独立验收 | 0/18 登记为 independent_accepted=true | 未闭合独立运营资格 |
| 运行图 | 29 个 Cargo package、39 个登记职责 | 数量不是完成百分比 |
| 共识状态 | runtime_implemented/work_profile_qualified=false；active implementation=null | 选定协议尚未获运行资格 |
| 发布 | testnet/production candidate/activation/release 均 false | 不能宣布公开上线 |
| 基线 push CI | 6 工作流，2 success、4 failure | 历史绿灯不能覆盖当前提交 |

39 项 ordinary product entry 字段均空，说明注册表没有完整记录产品接线；不能推导为所有普通调用都不存在，当前已有局部真实 Worker/Node 调用。原 26 个待退役包与当前 29 个 workspace 包口径不同。九项系统开放出口涉及 system I/O、持久 Node、密码工程、Node 集成、服务预算、跨目标、模型闭环、共识研究和退役。

不提供任意“总完成百分比”，使用各自可检查的分母。[模块成熟度](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/pon/module-maturity-v1.json)。

## 3. PoN 与 Hepta 最后一层

当前 PoN 是 Nakamoto 式累计已验证工作量分支选择、目标调整和概率确认。历史 PoCO-BFT/QC/TC/三链最终性不是当前主线。另有开发态 release statement/委员会接口，但不会因此获得模型质量、长期可用性或 Hepta 执行权限。

实际 Node 已有 checked 数值、分支历史、延伸/重组、staging slot、持久 reorg intent、detach/attach、冷恢复与确认查询。确认明确保持 finalized=false、execution_authority=false。链重组不能清空本地操作、撤销和已发生外部作用的历史后再次付款或调用设备/API。

PoN 应协调四种分开的事实：任务确实执行、结果符合固定计算契约、更新对独立后续任务有价值、真实资源与保管义务可持续支付。一份计算回执不同时证明四项；训练完成不意味着必须接受更新，完整流程必须支持 NoUpdate。

Hepta 已有 Cell definition/compatibility/三组件 parameter bundle，绑定 encoder、tokenizer、normalizer、calibration、base/adapter/head、composition、数值/输出语义、state/lineage。shared terminal runtime 有实际 fit/artifact/load/predict 路线。Chain 已有 handoff 与 iteration join，但普通 agentd→真实训练→独立评价→资金/版本→P2P→原 CURRENT/FinalUse→下一普通任务仍未由本轮证据闭合。learning bootstrap 默认 None；在本轮精确符号搜索范围内，未找到普通 Agentd 自动安装完整 coordinator 的接线。

不同 run 但相同 principal/agent/Cell 仍是同一 actor；原代码记录独立消费者回执缺失。多 localhost 进程、多个 key 或同操作者设备不能当独立管理域。固定 encoder 的 Q24/i128 统计量组合有实际实现，不代表任意 Transformer 权重可相加。两个 V6 开发 profile 处理已登记 source 聚合/支付，但未知共同控制者发现和一般激励兼容性仍未验证。

详细源码与边界见 [Hepta 集成审计](hepta-integration.zh-CN.md) 和 [Node/经济边界审计](node-consensus.zh-CN.md)。

12 月 23 日增量 main `d7b8b2c` 新增联合经验模型、固定风险参数的 entropic 估值、最多 64 个候选动作的完整估值表和总体结构预算。Agentd、Neuron、learning-artifacts、learning-ledger 的源码树与旧审计基线完全相同；新原语保留 `DENY_ALL`，未接成普通模型采用流程。本轮另运行新版 checker 10/10，仓库所附 Rust 65/65 日志仅列为已有证据。Chain `8089632` 上的 67 项 reader 通过结果不计为新版 Hepta HEAD 的执行。详见 [固定增量审计](hepta-latest-delta/delta-audit.zh-CN.md)。 随后的 `8ff72549` 仅更新研究文档和状态记录，四个 owner 源码树仍相同；没有将旧 67 项或 d7 上的 10 项自测重新标成这一新 HEAD 的执行结果。

### 目标闭环及其所有权

```mermaid
flowchart TD
    A["Hepta 普通任务与原 owner"] --> B["受预算约束的训练或编辑"]
    B --> C["独立评价及 NoUpdate"]
    C -->|接受| D["链上版本、权益与结算"]
    C -->|NoUpdate，保留原部署版本| G["原 Selection 与实际 NextUse"]
    G --> A
    D -->|完整 release 身份| E["P2P 不可变 Cell"]
    E --> F["原 loader、CURRENT 与 FinalUse"]
    D -->|资格与撤销| F
    F --> A
```

图是目标流程，不能当所有边已产品化。NoUpdate 不产生新模型采用事实，但仍须完成原版本的选择与下一任务使用观察；费用和退款按原契约处理。继续训练需要原 owner 允许的后续任务及预算，不是 NoUpdate 的自动续跑。链排序共享状态；实际计算、持有与最终使用分别由原执行/资源 owner 承担。native_budget reservation 是本地负债记录，chain_funds_locked/payment_executed/execution_authority=false；128 条终身记录上限也要求接入原 retention/effect owner，不能删除操作历史后宣布持续运营。

### 防御边界的逐项判断

| 风险或失效场景 | 当前真实控制 | 尚需的证据 |
|---|---|---|
| 节点声明已计算或模型变好 | 固定任务、来源、产物身份及 reader 检查；独立评估与实际后续使用分别登记 | 计算声明、学习效用和共识资格不能互相替代；仍需普通 producer、独立 evaluator/consumer 与完整资源成本 |
| 外来、过期或混合版本进入执行 | 完整 model/environment closure、上下文 pins、previous ticket/revision、原 owner 的权限边界 | 持久 CURRENT、撤销、恢复后的 FinalUse 与下一任务采用 |
| 超量输入、慢节点与反复重试耗尽资源 | 已有消息、连接、字节、截止时间和完整回读的共享预算；新 CLI 拒绝先于缓存打开和拨号 | 公共 WAN、长期 provider、并发普通任务与全系统资源隔离仍须实测 |
| 链重组与重复外部作用 | 持久 reorg intent、本地 operation/资源负债历史及幂等结果查询的所有权分离 | 真锁资、付款/退款、失 ACK 对账与真实跨仓 owner 路由 |
| 内容名仍在但权重已不可取 | 实际内容回读、完整 release 检查、保管与恢复契约 | 独立管理故障域、持续存活与到期前 repair/renewal；内容标识本身不证明存储服务 |
| 不同 key/run 被当作独立参与者 | 原代码区分 actor、run 与独立消费者；权限和资格仍保留拒绝状态 | 共同管理域、独立评价来源与实际运营资格的可审计登记 |

这是对已有防御控制及未完成出口的源代码评估，不是整链安全通过结论。具体源码、复现范围与保留的失败见 [Node/奖励审计](node-consensus.zh-CN.md)、[Hepta owner 审计](hepta-integration.zh-CN.md)和[权重数据平面审计](storage-architecture.zh-CN.md)。

## 4. BT 式去中心化权重

**不可变 Cell 加完整 release 依赖闭包是可行方向，且仓库已有真实 BEP52 实现。** 包括 TCP handshake、完整 infohash、BEP9 metadata、16 KiB 叶子与最高 4 MiB 存储 chunk 映射、64 请求窗口、8 并行 peers、Unix 非阻塞 setup、缓存续传以及全 release 统一预算/完整回读。

DHT 有 opt-in 的最多 8 次迭代查询、32 peer hints 和 IPv4 policy；尚无长期 announce、routing table、自动拨号或 swarm daemon。`8089632` 基线的普通 trnm-cell CLI 只有 TCQ 三种 transport；本轮 C 已新增明确实验性的 `trnm-cell fetch-bep52-release`，使用 `cell-bep52-complete-release-tcp-v2` profile 获取完整 release。它复用原 Plan/Session、独立版本与 mapping pins，在一次调用内让所有成员和重试共用同一 Session 与不续期的 deadline；网络 usage 与最终完整回读 reservation 按各自字段累计。成功后，在调用方控制且稳定的目标目录中，以不覆盖既有文件的方式发布 TCV1 完成标记。该 CLI 顺序处理成员并使用显式端点，不等于既有并行库 API 的吞吐，也不自动发现或长期提供 swarm 服务。process-local 完整版本选择已有 previous ticket、revision、双 closure 校验与单次切换；新标记和缓存重开均不等于持久选择或 Hepta FinalUse 恢复。[当前 CLI 规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/docs/development/specs/pon/CELL_BEP52_PEER_V1.md)。

这个命令的 reservation 范围是单次调用：即使 operation ID 相同，新调用也会建立新的 usage、refusals、readback 和取消状态。CLI 尚未连接可观测的取消 owner；最终回读计数也不涵盖全部 cache/SQLite I/O、RSS 或 GPU 资源。因此它不能独立承担跨调用的持续预算或取消授权。路径发布的目录稳定假设也不等于能防任意并发父目录或私有临时名替换；这些边界在当前源码中明确保留。

全网共同持有模型的必要条件是：对固定版本的每个必需对象，都有当前可访问、获准且可在预算内恢复的持有路径。节点存储集合并集覆盖对象，只证明逻辑覆盖，不证明期限、带宽、可用性或执行权。tokenizer、encoder、adapter、head、ABI 和数值语义必须绑定同一完整 release，不能随意混装版本；跨版本可复用不变对象，delta 必须指向完整 target，不能无界回放历史。

当前 complete-release V2 总上限 16 GiB/4096 chunks，model+environment 一起计入；TMT1 支持 F32/F16/BF16、rank≤8，没有一般量化 codec。

把对象放到更多节点并不改变这一个完整 release profile 的上限。本次 CLI 仍须取得并核对所声明完整版本的全部必要成员。按需加载局部 Cell 要由原模型/loader 契约明确允许相应的完整工作集合，不能把缺件版本标成成功；跨节点执行不同模型层则是另一套执行与中间数据通信问题，需要单独验证。

下表固定未压缩 BF16 表示，按每参数 2 字节、B=10⁹ 个参数计算；假设全部参数均需冷读取，没有缓存、差分、额外压缩或本地重建，并将 1 Gbit/s 全部用于有效 payload，忽略协议、元数据和本地回读成本。

| BF16 假想模型 | 仅参数 GiB | 当前 V2 release | 1 Gbit/s 理想冷传输下界 |
|---|---:|---|---:|
| 7B | 13.04 | 仅参数可容纳，其他另计 | 112 秒 |
| 8B | 14.90 | 剩余空间有限 | 128 秒 |
| 70B | 130.39 | 超限 | 1120 秒 |

表内秒数是该固定表示及链路假设下的传输时间下界，不是任意编码下的通用物理下界，也不是当前客户端的实测吞吐或模型兼容证明。扩大模型需版本化 streaming/分页、aggregate accounting、真实量化 packing/scale/shape 契约及 RAM/GPU 移交，不能只提高常量。BEP52/magnet 提供定位与传输，不选择被授权的版本；IPFS CID 同样不保证永久保存，仍需 pinning 和保管责任。

参考：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[IPFS persistence](https://docs.ipfs.tech/concepts/persistence/)、[Petals, ACL 2023](https://aclanthology.org/2023.acl-demo.54/)、[SWARM, ICML 2023](https://proceedings.mlr.press/v202/ryabinin23a.html)。分布式存储与这些分布式执行/训练工作是不同层次。细节见 [存储架构审计](storage-architecture.zh-CN.md)。

## 5. Throughput 与架构取舍

至少分开报告：满足原确认规则的唯一事务/秒、成功完整读取的独特内容字节/秒、被接受且可回读的候选更新/秒、有原 NextUse 证据的新模型采用/秒，以及真实普通任务和有效 token 完成速率。NoUpdate 的评价结果与保留原版本的 NextUse 单独列示，不计入新模型采用数；拒绝、超时、失败、重试和未完成请求保留在原 cohort。单算子速度、逻辑 block spacing 或论文 TPS 均不能替代。

源码中的具体成本：Legacy/AuthenticatedV1 的确认 batch 虽限于 1–256，仍完整读取 State 并走 active ancestry 至 genesis；普通 confirmation 已分派独立 Growth 路径，不能把所有后端归为全 State 扫描；fork staging 有整状态 INSERT SELECT；预算源校验可能重复历史重建。有限请求预算不等于总历史增长成本消失。应分别测 State/History/热点/RTT/模型大小和冷/热/重组，再优化历史索引、批量读取、冲突集合并行准备和有界提交。

在稳定请求集合下，窗口占用满足 `λ_req × L̄ ≤ w`，故请求 payload 的条件上界为 `wb/L̄`；其中 `L̄` 是实际 slot 平均占用时间，不能直接由平均 ping RTT 代替。若另有证据保证每个 peer 的该均值至少 100 ms，则 16 KiB 叶子、64 窗口对应约 10 MiB/s/peer，8 peers 理想和约 80 MiB/s。还受链路、供应者、磁盘、校验 CPU、共享 session 预算与调度限制。这是带条件的算术上界，不是实测吞吐。优化不能省略最终完整回读来制造高 goodput。

| 研究 | 可借鉴分工 | 约束 |
|---|---|---|
| Bitcoin-NG，NSDI 2016 | 选举与交易排序节奏分离 | 不自动使任意训练成为合格共识资源 |
| Conflux，ATC 2020 | 并发块的 Tree-Graph 处理 | 需重新明确排序、冲突执行和恢复 |
| Narwhal/Tusk，EuroSys 2022 | 传播/存储与 ordering 分离 | 可参考 receipt/reference 数据平面 |
| Mysticeti，NDSS 2025 | DAG commit 与消息路径 | 比较基线，非当前 PoN 兼容替换 |

Bitcoin-NG、Conflux 是这里的 PoW 架构参照；Narwhal/Tusk、Mysticeti 是不同成员与故障假设下的 BFT/DAG 分工参照，不能把四者统称同一种 PoW 方案。逐对象故障域覆盖、P2P 必需总接收字节、版本切换条件及各阶段吞吐上界的详细推导见 [架构条件推导](architecture-derivations.zh-CN.md)。

当前 PROJECT_BOUNDARY 不允许外部/fallback 共识，比较不等于本轮切换引擎。保留内容身份和状态 owner，将大权重分发移出共识关键路径；等相同 workload 证明 ordering 为主要瓶颈，再考虑协议替换。论文数字必须保留原硬件、载荷、网络与故障条件。

来源：[Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Conflux](https://www.usenix.org/conference/atc20/presentation/li-chenxing)、[Narwhal/Tusk](https://discovery.ucl.ac.uk/id/eprint/10172331/)、[Mysticeti](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/)。

### 2026 年服务架构研究补充

本轮另检索并阅读三项 2026 年正式会议的主办方／论文集页面。以下比较针对服务组织、调度和资源分工；没有复现这些论文的实验，也没有将其性能数字移植为本项目的结果。

| 研究 | 官方页面所述机制 | 对 Hepta 的工程启发与适用边界 |
|---|---|---|
| [OpenTela，OSDI 2026](https://www.usenix.org/conference/osdi26/presentation/yao) | 面向跨机构异构 HPC 资源的用户态服务编排；CRDT gossip 发现、统一 API、异构感知调度 | 可比较长期 provider 发现、临时计算分配和服务调度；发现信息仍须由本项目的原任务、版本与资源 owner 验收 |
| [PlanetServe，NSDI 2026](https://www.usenix.org/conference/nsdi26/presentation/fang) | 利用分散贡献节点构建 LLM serving overlay，研究网络组织、转发和服务质量验证 | 可将 provider 路径选择与 overlay 转发列为实验变量；它不提供本项目模型版本、链共识或 CURRENT/FinalUse 的现成资格 |
| [HexGen-3，ICML 2026](https://proceedings.mlr.press/v306/jiang26z.html) | 按不同推理阶段和操作分拆资源，联合调整资源分配、并行配置与异构自动扩缩容 | 可比较同一任务分布下的推理阶段调度及单位成本吞吐；公开互联网的带宽、延迟和模型边界仍须本地证据验证 |

据此提出的架构判断是：Hepta 可以独立建设 provider 发现与服务调度平面，让原版本 owner 决定授权模型，让内容网络交付不可变权重，再由原执行 owner 安排计算。能力、健康和负载的观察允许独立更新；付款、撤销和持久版本选择继续遵守各自原状态机。服务发现的收敛不能代替模型采用事务，链上有序记录也不能代替跨节点推理的实时调度。上述对应关系属于本次工程分析，尚未在 Trillionnium-Chain 中实现或测量。

## 6. 抗量子组件与工程迁移

本节检查标准组件、功能与授权迁移。FIPS 203/204/205 分别规定 ML-KEM、ML-DSA、SLH-DSA；KEM 与签名用途不同，使用一个新组件不自动迁移全部账户、任务、网络、版本与恢复权限。

| 组件 | 真实代码状态 | 不能据此推导 |
|---|---|---|
| 原签名路径 | ed25519-dalek、64-byte wire 仍存在 | 默认链全面 PQ 迁移 |
| ML-DSA-65 | ml-dsa=0.1.1、canonical Rust verifier、严格 SPKI、版本域 | verify 成功等于授予资金/nonce/FinalUse |
| OpenSSL adapter | 可选，仍由 canonical verifier 复核 | 失败后允许传统签名 OR fallback |
| PQ frame | 签名 3309 bytes、pubkey 1952、SPKI 1974；SHA-384 payload、SHA-256 key ID | 旧 2048-byte 交易无需新 profile 即可容纳 |
| TLS 开发 profile | TLS1.3、X25519MLKEM768、ML-DSA-65、AES256-GCM-SHA384 | controlled loopback 已是公共 WAN 验收 |
| 工作/其他哈希 | 多版本并存，资格字段 false | 自定义原语已获密码学强度结论 |

后续应完整登记 authorization inventory、实际默认请求、旧新 profile 升级、密钥轮换/撤销、历史验证、冷恢复与硬件密钥边界。用标准库功能/互操作和普通路径证据闭合；不把单个 verify 当整链验收。本报告不开展量子攻击或密码困难性分析。

来源：[pq_auth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs)、[pq_frame.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-protocol/src/pq_frame.rs)、[FIPS203](https://csrc.nist.gov/pubs/fips/203/final)、[FIPS204](https://csrc.nist.gov/pubs/fips/204/final)、[FIPS205](https://csrc.nist.gov/pubs/fips/205/final)。

## 7. 本轮执行记录

原 CI workflow 为 489,946 bytes；非法 context 样例加 59 bytes 后先触发 490,000-byte 限制，使原 16 个测试出现四个诊断失败。修复保留完整真实 workflow 检查与四阶段/四 context 组合，从原 job bodies 构造有余量样例，并增加 UTF-8 字节 490,000/490,001 边界。修复后 17/17 通过；validator 与原 workflow 字节未改。这没有被当成另外三个失败工作流已修好。

Chain `8089632` 的跨仓解析／关联功能重跑有 67 个不同 Python 测试通过，共 71 次执行，其中 4 项重复；它们在固定源码提取目录中使用原历史 fixture，不是 Hepta 原生测试或完整双仓产品验证。预算参考模型 23/23、纯数值与时间域 10/10 属于另外的受限功能证据，不能相加成为产品、经济或共识安全完成度。

固定代码提交 `a5c88c2` 上的最终源码检查实际执行 98 项并全部通过：CI ingress 17、project boundary 28、选定的来源完整性检查 10、applicability 42、current view 1。执行保留每项原测试名，并核对整份已物化跟踪源码在各阶段前后不变；这不等于执行了仓库全部研究或发布工作流。

上述98项的完整名单、逐项原始输出、58份精确输入及全部tracked-path身份快照，见[最终源码检查归档](evidence/source-gates-a5-v1/README.zh-CN.md)。54,245条路径中14,554条已物化、39,691条明确为absent；没有把缺失文件写成已验证源码。大型身份快照只在紧凑归档保留一份，避免重复展开。

Active State 的新契约基线4项测试为1通过/3失败；三类最后回调变更在Legacy/Auth两后端都被原实现接受。现已应用4行epoch fence防御强化。初步候选已通过15项 account-query、4项原 readback/错误分类、2项 active-state integration，共21项方法；该轮末尾严格 Clippy 因两份原 binary fixture 未物化而中止，不能记录为 lint 通过。按原 Git 对象恢复 fixture 后，重新生成和安装 HIA 来源绑定：两份归档机器码保持不变，来源数分别为498和31。发射与安装成功尚不等于最终 Native 资格通过；最终提交上的验证结果单独登记。它不证明State内容损坏或远端数据库写能力，也不是吞吐优化。Node 初次编译因 sparse checkout 缺原 compiler-binding fixture 中止，未运行测试，按固定 Git blob 补齐后重跑。其他连接的同值 UPDATE 可能不改变 SQLite data_version，因此测试改用真实 generation +1/-1 autocommit 并检查 epoch 已改变；原测试输入和编译失败均保留。

BEP52 默认并发初跑 140/147，7 项 deadline/线程相关失败；现行存储 CI 明确要求串行。保持所有源码、期限和断言不变后，147/147 全部通过，测试名称集合完全相同、ignored=0，内部多 peer 并发仍执行。两次 libtest 时间为28.17/99.40秒；运行条件敏感性不等于运行时协议缺陷，也不等于高负载或 WAN 验收。 随后对原 `8089632`、完整 SHA-256 相同的 DA ELF 补验8项 release-selection，8/8通过、0 ignored、4.48秒；此观察只补齐该版本选择组件的执行证据，不是a5新二进制或持久CURRENT验收。原失败及两次原始收据完整保留。独立工作树 preflight 29 packages PASS；早期仅有提取源码、无 .git 的目录 preflight 失败另存。

### 固定提交的原生资格记录

修复代码已在独立 desktop checkout 提交为 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`；源集合包括23项候选输入，外层验证同时捕获2,254项编译相关来源，其中含原2,220项 embedded inventory。该次 A 运行时的工作副本、stage-0 Git对象和固定提交保持一致。最终远端发布状态另行登记。

第一轮固定提交验证保留为 **FAIL**：preflight、workspace fmt、29包 locked/offline no-deps metadata通过；standalone原生8项、当前来源14项、历史来源2项均通过。随后default/selected两个完整offline metadata命令均因缓存缺少`clap_lex 1.1.0`返回101，六份Node ELF构建尚未开始。前后2,254项来源、Git、工具及外部输入身份相同，不能把这次中止计为Node资格通过。

随后按现有锁文件补齐16个`.crate`包，全部匹配锁定checksum；原2,049个registry source-package trees未变。23候选源、29包manifest、workspace/lock及3个冻结环境/记录器源共57项身份和Git HEAD／语义index均未变。两个模式原始offline metadata随后通过，各29个workspace members、138个resolved packages。该准备没有执行build/test/research。

第二轮在同一代码提交、相同锁文件和原offline／profile条件下执行。运行时最终登记 `cancelled=true`、退出 `-15`、`timed_out=false`；已完成的前四阶段和 Node 内部已结束命令保留原结果，但缺少外层完整终态，不能登记整轮通过。原件表明运行时收到匹配 job／nonce 的取消请求；配置超时为14400秒，本次未超时，原件没有原因或操作者字段，归因未知。确认没有残留后代后，第三轮继续使用同一源码、同一控制器和设置，保留独立输出目录。

第三轮取得完整 **PASS**：18/18 阶段完成，包括29包 locked/offline metadata、workspace fmt、standalone原生8项、当前来源14项、历史来源2项；default/selected各构建ordinary、unit、integration三份ELF，共六份。原Node初始化每模式五个方法、八次实际CLI调用及两模式严格Clippy完成；随后在捕获的同六份ELF上执行每模式21项相关方法，共42次执行，0失败、0忽略；末尾较广范围的default `--lib --tests -D warnings` Clippy也通过。在该次 A 运行及归档观察期间，前后2,254项相关来源、Git HEAD／语义index、工具和外部输入相同，六份ELF身份保持不变；后续物理可用性缺口另见本节 C 的记录。运行时终态succeeded、exit0、输出完整持久，无超时或取消。该结果限定于本次功能与来源资格，`whole_node_qualified`和`whole_chain_qualified`仍为false；全部早期失败与取消记录保留。[V1失败原件](native-final-v1/README.md)、[V2取消原件](native-final-v2/README.md)、[V3最终原件与ELF身份复核](native-final-v3/README.md)。

代码提交 `a5c88c2` 已经由ProfHepta经HeptaRuntime本地GitHub通道正常推送，远端ref及GitHub API读回一致。推送前后2,303个相关输入和语义index未变；直接读取固定commit的23份变化Markdown，985个相对文件链接均找到目标。该分支没有匹配的既有push workflow，随后观察到该commit的Actions计数为0；不将其当作完整hosted CI通过。原记录与发布脚本见[实际发布证据](evidence/publication-a5-v1/README.zh-CN.md)。

### 当前代码 C 的独立验证与证据缺口

当前代码 C 与已通过的 A 分开验证。C 相对 B 的八份实际来源变化只增加普通实验性 BEP52 CLI、三个相应源码拒绝控制、原 source pins 及同一开发计划/规格导航；没有修改项目密码研究门槛、旧成功/失败、默认发布权限或 HIA 归档机器码。

| 验证 | 实际结果与范围 |
|---|---|
| 候选 B 工作树加 CLI 补丁 | V4 共 14/14 阶段，7 个 CLI 方法通过，严格 scoped Clippy 和 workspace fmt 通过；这属于候选源码，不冒充 C 的提交级验证 |
| C 固定提交源码控制 | 102 个唯一测试全通过：17 CI、28 project-boundary、14 选定来源控制、42 applicability、1 current view；原 98 个名字全部保留，新增 4 个；每阶段核对已物化跟踪源码不变 |
| C 源码交付 carrier | 原 7/7 阶段与 24 个方法通过；current 9,035 加 frozen donor 2,197，共 11,232 文件、211,647,619 bytes 的实际 native carrier 回读逐字与 mode 一致 |
| C 原生与真实 CLI | V4 完整 23/23 阶段通过；2,394 项来源区间不变，重新构建 6 份 Node ELF 与 2 份 CLI ELF；两个 Node 配置各 5 个原始方法、8 次 Node CLI 调用及 42 次附加执行，新增 CLI 7 个方法全通过，0 失败/忽略/过滤；workspace fmt、原两配置及补充严格 Clippy 均通过 |

C 源码检查保存 54,716 条 tracked-path 身份，其中 15,025 份已物化、39,691 条明确缺失；受审查输入为 66 份。没有把缺失路径计为已检查内容。原来的 105 个测试方法 AST 保留，新增来源控制不等于全文件测试全部执行。源码交付 carrier 只是来源传输和原 donor 控制的验证，`legacy_files_consumers_migrated`、当前 Worker/Node/whole-chain 和生产资格继续为 false。[C 源码检查原件](evidence/source-gates-384220a-v1/README.zh-CN.md)、[C carrier 原件](evidence/carrier-final-c-v2/README.zh-CN.md)。

此外发现一个必须单独披露的历史证据保留缺口：A 最终运行原 receipt 指向的六份捕获 ELF 和六份原 Cargo artifact，现在 12 个路径均返回 ENOENT；没有取得这些路径的当前完整内容，移动或删除原因未知。A 原始 PASS、当时的前后身份与归档 receipt 均保留，仍是当时实际运行的记录；不能据此声称原大二进制现在仍可读或持续保有。C 的新二进制必须独立构建与执行，不能改名替代 A。C Native V1 因外层 include-closure 重复扫描停止，V2 在发现该历史缺失后停止，两次均为零测试阶段；原失败继续保留。后续 V3 外层将历史路径的精确缺失观察与当前 C 资格分开记录，原项目 qualifier、实际测试、预算及执行权限不变。[C Native 记录及历史缺失观察](native-cli-final-c/README.zh-CN.md)。 V3 随后在 10/23 阶段通过后被取消，权威状态为 `cancelled / exit -15`，未超时、未自动重试，取消来源尚未确定；部分通过不计为整轮资格通过。

C V3 的后续原件观察与 A 分开记录：六份 capture 的完整内容双读与原 receipt 一致，六份 Cargo 原路径缺失，其他错误 0；这些事实及取消归档首轮的严格拒绝均保留。完整 C V4 已由新的独立 target 重新构建并完成上述 23 阶段，原 V3 的 CANCELLED 和两组历史缺失记录均未改写。

C 已通过 ProfHepta 的 HeptaRuntime 本地 GitHub 通道正常推送，实际发布 job `1a2a3974348-d253-14047` 为 **succeeded / exit 0**；原 preflight、pre-push gate 和 `.githooks/pre-push` 均实际执行。原三个资格域分别是 Native 的 2,394 项、Source102 的 66 份 reviewed inputs、Carrier 的 9,035 份 current 输入；严格去重并集为 **9,097 项**，发布前后 bytes/SHA/Git blob 与 index 未变。远端 Git ref 读回一致，另一个只读 API 作业 `1a2a3989907-d253-14065` 也独立确认准确的 C 提交。没有创建 PR、dispatch workflow 或激活生产；原 77 份 workflow 检查确认该分支无匹配 push 项，不能据此声称完整 hosted CI 通过。[实际发布原件](evidence/publication-c-v1/README.zh-CN.md)、[资格与来源并集核验](evidence/contract-sealing-c-v1/README.zh-CN.md)。后续审计文档提交只归档这些结果，代码验证始终归属于 C。

## 8. 保留、重构与闭合顺序

保留不可变内容身份、typed manifest、显式版本、跨重试原预算、完整回读、单一状态 owner、持久重组意图、本地效果历史和失败记录。重构重点是普通入口、持久 CURRENT/FinalUse、历史访问成本、权重数据平面、持续 provider 资源/资金闭环。

| 次序 | 工作 | 完成出口 |
|---|---|---|
| P0 | 已复现功能/CI 修复与能力导航 | exact-source 回归、fmt/Clippy、来源/链接检查，保留失败 |
| P1 | 一条普通 Hepta 闭环 | 接受更新：原 agentd/worker→训练/编辑→独立评价→版本/资金→需要时的 P2P→原 CURRENT/FinalUse→下一任务；NoUpdate：保留原 bundle，仍完成 Selection 与实际 NextUse |
| P1 | 资金、资源、撤销与重组 | 真锁资/退款/回执，不重复外部作用 |
| P2 | 分离负载曲线 | 完整 cohort、状态/历史/热点/RTT/大小/冷暖/故障分母 |
| P2 | 在已新增 CLI 上接通原长期 owner | 显式获取与完整回读已有窄验证；继续完成原 CURRENT/FinalUse、跨进程恢复、长期提供者与实际取消生命周期 |
| P3 | streaming/量化大模型 profile | aggregate 限额、codec、RAM/GPU 与完整 target |
| P3 | 独立长期保管 | 至少三个独立管理故障域、72 小时，cold/warm/churn/repair/renewal/restart |
| P3 | 标准 PQ 全授权迁移 | 默认实际请求、轮换/撤销、恢复与互操作 |

72 小时和独立管理域来自现行仓库契约，不能由 20 小时计算、多 localhost 进程或同操作者设备代替。Colab/Kaggle 适合其生命周期内的计算对照；持续 provider 需真实部署验收。本轮查过 HeptaRuntime cloud launcher 已知路径后，使用已授权独立 desktop checkout 做数据库/网络回归；不把未找到这些路径泛化为全部云资源不可用。

本轮改动留在 `fix/chain-functional-audit-20261223-0fcd` 审计修复分支。仓库既有 `feature/chain-hia-native` → main 的草稿集成 PR #949 保持原状；本轮不合并或激活公开链。当前 PR 工作流含本轮范围外的密码困难性研究，因此不由本轮新建或触发该类 PR；这也意味着不能宣称已获得完整远端 CI 或合并资格。未完成项继续标未完成，也不把尚未实际经过的持续时间写成已完成。[存储验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)、[性能验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md)。
