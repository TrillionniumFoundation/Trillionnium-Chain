# Trillionnium-Chain 全系统审计与 Hepta 集成评估

审计日期：2026 年 12 月 18 日（America/New_York）。本报告审阅固定源码、开发文档、实际 CI 日志、已保存实验记录，并把本轮新增实现与历史证据分开。

固定基线：Chain 候选 `a5ddf8550c82248b027ba2ab20128adf86131e28`（`feature/chain-hia-native`，PR #949）；Chain `main` 为 `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`；Hepta `main` 为 `14454b96147fb56f24b9ac83fc61c0b08a2cc6d7`。本轮修改的原生验证与发布状态见第 11 节。后续远端 V47 `5be21c02d969765a145caaab166ee73652d455fa` 已完成增量审查并保留合并，范围与证据继承限制见第11.5节。

配套文件：[存储可行性条件推导](cell-storage-feasibility-derivation.zh-CN.md)、[资格矩阵](consensus-qualification-matrix.zh-CN.md)、[Cell 接口草案](cell-abi-contract-draft.zh-CN.md)、[证据 Schema 草案](cell-normal-path-evidence-schema-draft.json)、[本轮原生验证](../../../../../evidence/cell-loader-cache-20261218-3cf44/README.md)。本报告为固定来源审计记录，唯一开发计划仍为 [TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。

## 1. 总体判断

**Trillionnium-Chain 可以继续建设为 Hepta 网络的共识、版本承诺、模型公共资源与结算基础设施；当前还不能作为已经完成并验证的自动进化系统最后一层。** 已有代码远超过概念原型，但完整公共网络资格、PoN 的有效资源安全模型、当前标准 Hepta 进程的模型消费路径和长期数据可用性尚未闭合。

1. **有详细技术文档。** 唯一开发总计划有 21,172 行、1,833,678 字节，另有共识、经济、模型、恢复、网络、Cell、密码学和来源验证规格。主要问题是大量按时间累积的局部记录，使当前源码、普通使用入口和未通过验收难以定位，不能用文档篇幅代表完成度。[S1] [S2]
2. **PoN 是累计合格工作量的 Nakamoto 型设计。** 它不是神经元质量投票型 BFT；评价者 quorum 与密码学根 quorum 也不是出块共识。链选择、难度计算、持久化和恢复已有原生实现，工作成本、量子资源、动态参与与完整交付的联合安全仍开放。[S3] [S4] [S5]
3. **BT 风格权重分发已有真实基础。** 内容寻址、完整版本依赖闭包、BEP52、多源并行、分片恢复、保留责任及进程内原子选择均有实现。公开 provider 发现、真实多故障域长期持有、一般大模型运行时接收与跨任务实际消费仍需完成。[S8] [S9]
4. **抗量子组件存在，端到端抗量子资格不存在。** Chain 有 ML-DSA、SLH-DSA 联合根、混合 ML-KEM TLS 和全内容承诺；Hepta 当前 selection、FinalUse 与 trust/time 链仍有 Ed25519，PoN 工作和递归证明的量子安全、根托管及终身组合界未资格化。[S10] [S11] [S12]
5. **应保留核心不变量并重构边界。** 把学习计算、评价、内容分发、链上排序/结算、运行时授权分开；链处理小型承诺和状态转换，训练和权重传输走独立数据通道。

不建议报“完成 80%”。代码规模、通过测试数、模块声明、历史实验和生产资格没有同一个分母。

## 2. 审计范围、证据等级与完成度

### 2.1 全量目录盘点与关键路径深审

固定 Chain 候选有 52,768 个 tracked 文件：`evidence` 35,037、`hia` 11,584、`formal` 2,608、`trillionnium` 1,831、`scripts` 821、`docs` 385，其余为配置、工作流、测试等。工作区有 29 个 package，其中 26 个是保留的原始 Rust package，另 3 个为辅助 package。

本轮做了全量 Git 目录盘点，并深入检查共识/确认/恢复、工作验证边界、Cell 完整版本/并行下载、PQ 认证/网络、Hepta 标准入口、来源约束与选定 CI 原始日志。**这不等于逐行证明全部 52,768 个文件，也不等于重新执行全部历史实验、所有功能组合和部署平台。** 应按来源身份与被当前消费者实际引用的关系审计，避免把归档文件数当代码覆盖率。

| 证据等级 | 含义 | 不能由此推出 |
| --- | --- | --- |
| 当前源码实现 | 固定 commit 有真实函数、数据类型和调用关系 | 自动编译通过、正在运行或公开安全 |
| 本轮实际验证 | 命令、工具链、退出码、准确输入身份与原始输出齐全 | 未测平台/组合、长期 WAN、模型收益 |
| 历史实际证据 | 旧 source pin 的执行、产物和日志 | 当前源码重新执行通过 |
| 条件数学结论 | 在明确模型和前提下推导 | 现实前提已满足 |
| 待完成 | 参数、集成、运行或独立验收缺失 | 相邻组件成功可以替代 |

### 2.2 当前资格状态

`config/consensus-mainline.json` 的阶段是 `invariant-driven-native-application-candidate`；`public_testnet_ready`、`release_ready`、`production_candidate`、`production_consensus_activation` 均为 false。`runtime_implemented=false` 是全系统资格状态，不能读成仓库没有节点/执行器代码。[S2]

M00–M17 的 18 个模块都有 documented/native-component/executable-contract 声明，但 `native_product_integrated` 与 `independent_accepted` 全部为 false，普通产品入口记录仍未完成。这表示组件与产品集成之间的距离，不表示模块全无实现。39 条 responsibility 的 ordinary_product_entrypoint 全为 null；详细 18 模块矩阵见证据包 `consensus_qualification_matrix.md` 第二节。[S6]

| 领域 | 当前实现与证据 | 当前整体结论 |
| --- | --- | --- |
| 链选择、DAA、确认、SQLite 恢复 | 原生实现、组件与历史整库测试 | 未获公开网络共识资格 |
| W1 完整关系 | 整型关系、真实 verifier、跨实现向量 | 成本与有效工作安全未资格化 |
| RISC0 current-v3 | 2026-12-18 新证明与独立验证 | 当前 funded 消费者闭环仍开放 |
| 模型评价与预算 | V3/V4 状态机、有界整数模型实验 | 控制人独立性与收益归因开放 |
| Cell/BT/分片 | 真实传输/恢复、历史多源 TCP observer | 长期公共 DA 与当前 Hepta 消费未闭合 |
| PQ 认证/网络 | 原生组件与新域、历史组合证据 | 终身、托管、跨仓资格开放 |
| Hepta 自动进化 | 真实学习/选择/授权模块 | 当前两仓标准入口存在 ABI 缺口 |
| HIA 迁移 | 多个真实 carrier、Direct/Selfhost 证据 | 当前整库、Node、31 context 等仍开放 |

### 2.3 最新 CI 与来源失败

2026-12-18 19:52:33 EST 查询固定候选全部事件：39 条工作流运行记录（37 个不同名称）为 **20 success、18 failure、1 cancelled**。这是运行快照，不是测试数量或完成度；完整结果见证据包 `ci_refresh_20261218.json`。此前未结束的 `trnm-required-baseline` 已失败。[C1]

`PoN PQ network and rollback witness` 原始日志显示：`refresh_distributed_source_inventory.py --check` 因 Worker task-lock 来源身份与当前 `config/portability-inventory-v1.json` 不同而终止，尚未进入目标原生测试。CPQ1 同一 inventory 步骤退出 1，但日志无相同 traceback；静态来源差异与共同原因一致，仍应标为推断。[C2] [C3]

六份历史冻结清单分别有 6/4/4/1/6/6 项不匹配，集中于 6 个 workspace/包/组件清单文件。历史来源 roster 有 2,220 行；当前发现器找到的 1,873 条路径中，67 条未被历史 roster 收录。因此来源字节漂移之外，还有当前消费者来源覆盖不完整。六份冻结 manifest 没有缺失文件，拒绝不同来源是正确行为。冻结检查应在真实 donor 上按原命令执行，当前 native gate 仍须在准确当前源码与原 feature/context 上执行；两者来源、产物与区间分开绑定。本轮已实施两份workflow的来源接线修复，详见第11.6节；最终新提交的CI执行资格仍须实测，旧hash与原native gate保持不变。

## 3. PoN：正确性、计算成本、有用学习分别证明

### 3.1 已实现的共识骨架

当前选择最大**已完整验证的累计 required work**，不将 stake、评价分数、参数量或评价签名乘入 chainwork。`consensus.rs` 用 checked 512-bit 累加；work 来自应满足的 target，不来自 lucky digest。DAA 从候选分支祖先推导，包含中位时间和 future-skew 控制；同 work 保留当前有效 tip。[S3] [S4]

节点已在锁外验证 W1，产生私有 immutable checked-work 对象；不应再把“移出全局锁”当作尚未实现的新优化。持久层随后重新绑定 parent/time/epoch，经 `BEGIN IMMEDIATE`、M06、COW/readback/commit 后激活更重分支。冷启动重放保留分支。[S4]

确认对象要求 inclusion block 之后至少 6 个 successor，且 tip chainwork 减 inclusion chainwork 至少为 inclusion block required work 的 6 倍；两项都不计 inclusion block 自身。该开发策略仍返回 `finalized=false`、`execution_authority=false`；概率确认不等于确定终局，也不直接授予 Hepta 本地模型安装、付款等外部动作权限。

### 3.2 W1 与 current-v3 的准确地位

W1 固定实验关系为 n=64、rank=8、q=4,294,967,291，原完整 wire proof 49,188 字节。关系可执行、结果一致、有父块/任务/输出绑定，是必要基础。它不能单独证明每次结果必须付出预定成本、所有算法/硬件成本相同、每次产物都有新训练增益，或验证开销不会妨碍诚实进展。[S3]

最新 current-v3 已有一次真实 RISC0 3.2.0 succinct/Poseidon2 证明，不能沿用“只编译、未证明”的旧结论：receipt 256,990 字节；prove 4,753.89 秒；独立 verifier 的 decode/public/crypto 10.714414 ms、进程总计 11.795325 ms；120 个输入文件稳定，实际 Rust/Cargo 1.95.0。最终 CPU/RSS 因 transient unit 被收集不可得。这是**一次固定输入的历史执行**；当前 funded generation、intent-once、恢复、结算、全部消费者 feature context 与量子 soundness 分开开放。[S16]

这次执行闭包是 `9677fd9…` 加独立 current-v3 候选（后来发布为 `8eafe632…`），使用 retained guest 与冻结 120 文件，并非 a5ddf855 整仓重建。guest 从当前源码重建、任意输入上的源/二进制关系和当前消费者资格仍开放。记录另有独立 native 完整关系 0.381827 ms；succinct decode/public/crypto 10.714414 ms 的计时边界不同，不能称普遍慢 28 倍。receipt 256,990 字节与原 witness 49,188 字节也不是完整线上包的同一边界。当前观察尚未证明 succinct 比原生完整关系验证更快或传输材料更小。

证明程序关系，不会自动证明目标模型有用。对相同预备任务重复产生合格工作，也不能自动记为新的 foundation-model 训练贡献。

### 3.3 条件算术与未解决前提

若一次尝试的 ticket 在固定上下文下均匀分布于 256-bit 空间：

\[
p(T)=\frac{T+1}{2^{256}},\qquad w(T)=\left\lfloor\frac{2^{256}}{T+1}\right\rfloor,
\]

则期望 credited work 为 `p(T)w(T) ≤ 1`。适应性任务选择时，若每一步在完整历史条件下仍满足这个条件概率约束，可用条件期望求和得到预算界。

这是尝试次数与信用的条件关系。资源安全还需对 setup、重复使用、未成功/未发布尝试、辅助设备、CPU/GPU/ASIC/量子资源给出同一成本域下的下界，并联系时间、网络交付与诚实进展。有限机器平均计时不能证明所有合法算法下界；正确验证整数关系也不提供该下界。

联合资格仍有 13/13 开放义务、18/18 未实例化环境参数，保持 `HOLD_NO_GO`。current-source-v5 的 23 个列明来源 pin 匹配，仅闭合该映射的当前字节一致性；其范围是 `listed-files-only-not-build-or-runtime-closure`，不覆盖全仓、构建闭包、运行或独立资格。[S5] [S17]

当前 13 项义务的关闭标准如下；状态全部 OPEN，完整来源与逐模块证据见附带资格矩阵。

| 义务 | 需要的可验收结果 |
| --- | --- |
| native-to-model | 当前完整有效性、恢复、链选择与真实观察到同一模型的精化 |
| time-target-credit | 分支时间、target、累计 credit 与实际调度时间的联合证明 |
| all-legal-resource-cost | 含 setup/reuse/失败/未发布工作的所有合法算法成本包络 |
| joint-initial-state | 经典/量子预处理、初始库存与重启残余状态的统一界 |
| adversarial-credit-tail | 同一资源模型中累计 required-credit 的上尾 |
| honest-progress-tail | 实际处理容量、参与、停机条件下的诚实进度下尾 |
| complete-delivery | body/DA/队列/验证/M06/持久化到可用视图的统一条件 |
| dynamic-participation | bootstrap/currentness、加入退出窗口与历史债务 |
| mixed-resource-calibration | 统一物理单位下经典/量子成本换算 |
| common-prefix | 实际 prefix 失败到同一 tail 事件的归约 |
| chain-growth | 扣除 outage/交付缺口后的有效 required-credit 增长 |
| chain-quality | 稳定区段的诚实 required-credit 份额 |
| lifetime-composition | 适应选择、重启/重组、环境/密码失败的联合终身界 |

chain-growth 不等于业务交易及时纳入；chain-quality 当前目标是诚实 required-credit 份额，不能自动换成诚实区块数量占比。诚实进展、对手 credit、网络/验证容量、初始库存、重启残余状态必须在同一环境模型中分析；前提不兼容的局部定理不能拼接成整体保证。

## 4. 系统安全与激励兼容性

缺少安全证明不等于发现了一条可执行入侵路径，但足以阻止生产安全声明。

| 风险域 | 当前有效边界 | 未闭合条件 | 优先级 |
| --- | --- | --- | --- |
| 工作/共识进展 | 完整关系、checked work、分支 DAA | 资源/彩票模型、动态参与、传播/验证服务、lifetime 组合 | P0 |
| 当前两仓连接 | handoff、owner pin、真实学习模块 | 标准 executable 消费当前模型并完成下一任务 | P0 |
| 评价与模型质量 | roster、确定性、有限预算、V4 组合消融 | 未来任务、隐藏控制人、数据污染、因果归因 | P0 |
| 资源可用性 | 单次预算、deadline、取消、Invalid/Unavailable 分离 | 全路径诚实交付、共同 CPU/内存/磁盘预算 | P0 |
| 权重 DA | chunk/full hash、纠删恢复、保留责任 | 真实故障域、租期、维修、恢复时限和尾部 | P0 |
| 重组/外部动作 | durable operation/revocation 与链分离 | 真正消费者的对账、恢复、非回卷授权 | P0 |
| PQ 全链条 | ML-DSA、SLH-DSA、CPV4/混合 TLS | Hepta 迁移、终身界、托管、实现映射 | P0 |
| 来源/发布 | current/historical manifest 与 gates | 当前消费者、全部组合、实际 ARM 支持 | P0/P1 |
| 公共发现 | 有界 query-only DHT | provider 发布、bootstrap、routing 与真实运营 | P1 |

PoN 中新身份不是新投票；Sybil 分析应针对真实有效工作与资源集中。签名/quorum 证明配置身份作出了声明，不能证明运营者独立或质量客观。部署应清晰标明哪些参与开放，哪些评价、根、运营者集合受准入或管理控制。

历史 revision3 有到达顺序影响报酬的保留行为；当前已有 complete-roster V3 和有界组合/leave-one-out V4 successor，不能忽略进展。V4 仍保留“同一最终 bundle 的贡献重分解可以改变份额”的现象：这是归因缺乏分解不变性，不是已证明资金上限绕过或未授权转账。本轮没有运行该现象复现。[S7]

下一版应先定义 source-level/root-work 预算和同源聚合，再定义授权的内部份额；同时保留前瞻任务、分布外任务、退化监测和下一次实际使用。把复杂评分放上链，不会自动消除评价误差和集中化。

链上发行单位不等于 GPU 供给或购买力；守恒奖励公式不等于长期训练/存储有利可图。应分别报告训练、proof、评价、下载、维修和失败工作成本，衡量“被采用的有效改善 / 总资源”，并披露供应者集中度。当前有限预算与去重原则应保留。[S7]

## 5. Throughput：四类吞吐分别测量

| 指标 | 分母/输出 | 当前证据 |
| --- | --- | --- |
| 账本吞吐 | 执行并达到声明确认策略的有效 tx/s | 未见本轮可确认的公共网络持续 TPS |
| 计算与验证吞吐 | 固定关系完整有效结果/s、全部尝试资源与验证服务 | 组件/固定输入证据，不等于学习收益 |
| 权重吞吐 | 完整版本已验证 goodput、首次正确载入、尾延迟 | 历史 TCP observer；本轮局部优化另列 |
| 学习吞吐 | 下一真实任务采用后的净改善 / 总墙钟/资源 | 当前两仓完整因果链尚未给出 |

开发参数 256 tx/block、目标 10 秒产生 `256/10 = 25.6 tx/s`，只是配置算术，不是实测值，也不是项目固有性能上限。[S3]

### 5.1 源码中的实际瓶颈

- 确认查询每批扫描活动祖先，成本随链高增长；256 个请求的数量上限不使历史扫描成本变成常数。
- 冷启动重放全部保留分支，恢复时间及磁盘/内存增长需要单独约束。
- SQLite/M06/COW commit 有有意串行的状态提交边界；并行预检可以优化，但最终有序提交须保留确定性与恢复不变量。
- 完整 proof 生成与快速验证成本差距大；一次证明速度不能推算多矿工网络产能。
- 完整版本 continuation 原本反复校验/编码/哈希不可变元数据；本轮针对它实施局部优化，见第 11 节。
- 网络窗口、RTT、hash、磁盘与签名/元数据共同限制完整模型获取。

p 个 peer、每 peer w 个并行请求、块大小 L、RTT 为 r 时，在途窗口给出的理想饱和吞吐尺度为 `p w L / r`，实际还受链路、验证、磁盘、调度限制。当前 8 peers × 64 requests × 16 KiB 为约 8 MiB 在途 payload；100 ms RTT 的理想窗口尺度约 80 MiB/s，**不是可承诺的 WAN goodput**。[S9]

历史 `523f1bf…` 六组完整版本 observer 中，cold 和 warm 两组各验证 75,499,704 字节：cold 时间之和 3.810721854 秒、约 18.8946 MiB/s；warm 3.101305244 秒、约 23.2167 MiB/s，warm 无新增网络连接/下载。必须保留其固定来源与局部网络范围，不能标成本轮 a5ddf855 的测量。[S18]

### 5.2 可借鉴架构

| 一手研究 | 可借鉴设计 | 本项目仍需解决 |
| --- | --- | --- |
| Bitcoin-NG，NSDI 2016 | 分离 PoW 选主与交易序列，降低工作竞争与大 payload 的耦合 | leader 窗口语义、PoN 成本与版本迁移 |
| Prism，CCS 2019 | 分离交易传播、提议与工作投票，使安全确认和数据吞吐分别扩展 | 原论文合格工作/网络假设不能自动继承给神经计算；新角色和证明关系需重做 |
| PHANTOM/GHOSTDAG，AFT 2021 | 并发区块/DAG，减少网络延迟造成的工作浪费 | DAG 排序/状态冲突、资源安全与新证明义务 |
| Narwhal/Tusk，EuroSys 2022 | 传播与排序分离、多 worker 数据通道 | 成员/终局模型与当前 PoN 不同，TPS 不可移植 |
| Mysticeti，NDSS 2025 | DAG 消息轮数、证明材料与提交规则的开销优化 | 已知 Byzantine 集合假设不同，PQ 成本要实测 |
| Petals，NeurIPS 2023 | 异构模型切分、断连容错、动态负载均衡 | 当前 Hepta ABI、隐私及恶意计算验证 |
| Streaming DiLoCo，COLM 2025；MuLoCo，ICML 2026 | 同步峰值降低、通信重叠、内层优化器与 worker 扩展 | Hepta 的质量/收益实测、开放参与学习共识 |

这些是设计依据，不是本项目的性能证据。[R14] [R1] [R2] [R3] [R4] [R5] [R6a] [R6b] 当前仓库禁止静默引入外部共识引擎或 fallback；BFT/DAG 可以作为独立研究对照，协议替换须明确决策、新域/参数与迁移。

### 5.3 共识选型的明确决策点

当前最适合先实施的改进，是在保留已审阅共识不变量的同时，把完整权重、训练和评价的高负载搬到独立的有界数据/计算服务，再按完整交付能力限制排序入口。仅增加区块大小或缩短间隔，可能同时增加传播、验证、恢复压力；任何吞吐目标都要在同一网络和处理模型下验证。

若 W1 最终不能建立足够强的资源成本、重用和诚实推进模型，应把“排序共识安全”和“有用学习奖励”明确分开选型。可作为独立研究对照的是：成熟哈希工作量的排序核心、链外可核验学习与数据服务、独立质量采用与预算结算。此方案能减少共识安全对神经学习收益的依赖，但不保证训练有效，也不自动解决量子工作优势。它需要显式的新共识 profile 与迁移决策，不是恢复已退役代码、静默 fallback 或本轮已完成的改动。

Prism/Bitcoin-NG 提供工作竞争与高频数据排序分离的设计参照；DAG 方案则需要证明并发数据下的排序、确认与状态规则。固定验证人 BFT 可以另作终局延迟对照，但其成员与故障假设必须单独公开，不能把该结果直接称为现有开放 PoN 的性能或安全提升。[R14] [R1] [R2] [R3] [R4]

## 6. BT 风格 Cell 存储与完整模型

### 6.1 对象模型与版本一致性

一个可加载模型版本应为不可变、有认证根的依赖图：base/parent、Cell/adapter、tokenizer、encoder/router、张量布局、执行代码、数值 profile、环境及使用上下文。每个 Cell 有内容 hash 和 chunk 索引，可分布于不同 provider。位置查询仅给候选地址；下载每一层都对独立预期内容身份验证。每项任务在准入时固定兼容的完整 model/environment 版本。新版本验证完成后，由实际 owner 原子切换后续任务选择；已进入执行的任务继续持有原完整版本，按既定授权和取消语义结束。

**全网 Cell 并集只有在依赖覆盖、语义兼容、实际可取回、当前授权同时成立时，才构成完整可执行模型。** shape 相同、hash 正确，不表示 Cell 训练于相同基座或 router；任意拼接不保证模型有效。

BEP52 适合分片和缓存；BEP5 DHT 帮助找 peer。它们不提供模型质量、租期、故障域独立性或下一任务授权。[R7] [R8]

### 6.2 当前实现及分层上限

| 层 | 当前实现/上限 | 解释 |
| --- | --- | --- |
| TCM1 | 单 Cell 64 GiB；16,384 chunks；chunk 16 KiB–4 MiB 的2次幂 | 单格式边界，不是所有 release 容量 |
| TCV1 | 512 manifests、8 MiB metadata | 绑定完整 model/environment 依赖 |
| BEP52 complete release V2 | 单 operation 16 GiB、4,096 chunks | admission/预算边界，不是全网 16 GiB |
| CRR2 paged retained root | canonical union 4,096 chunks、256 pages | 页数不能把总体上限乘大 |
| TCA3 | 128 历史版本身份、16 protected versions | 显式退役仍保留重放历史 |
| TCR1 | 64 GiB arena、4,096 历史责任 | 物理保留责任独立于可丢 cache |
| 张量 | F32/F16/BF16 safetensors 布局验证 | 不等于任意量化/所有模型执行支持 |
| 网络 | 多源并行、rarest-chunk、Unix 交错非阻塞 setup | 非 Unix setup 仍串行 |
| 发现 | IPv4 query-only，8 queries、32 hints | 无 provider announce 和公开持久 DHT 节点 |
| 选择 | 进程内完整版本原子 CAS | 不是持久 CURRENT，不授予 FinalUse |

表中格式、保留和实现边界依据当前 Cell 源码；TCA3/TCR1 的直接来源为 version_retention.rs 和 retention.rs。[S8] [S20] [S21]

P 个参数、每参数 b bit 的原始权重约 `P b / 8` 字节，未含 scale、环境与 metadata。70B BF16 原始量级为 140 GB，明显超过现有 complete-release operation profile；4-bit 原始量级仍约 35 GB，且当前 tensor 路径没有因此自动获得 4-bit 支持。扩展应新增 streaming/paged 完整版本 profile、全局预算、持久 owner 与有界 working set，不能只改一个常量。

### 6.3 精确 DA 判据及现实前提

对正确认证的 MDS(n,k) stripe，令分片编号 i 的支持域集合为 A_i。允许故障集合 F 下完全丢失的编号数：

\[
\ell(F)=\#\{i:A_i\subseteq F\}.
\]

容忍全部允许的至多 f 个域故障，当且仅当每个 stripe、每个允许 F 满足 `ell(F) ≤ n−k`。这是仓库已有精确组合判据，不需要域独立假设，但依赖真实正确 shard、真实共同故障模型和期限内可读取。[S19]

不同 IP、公钥或账号不等于独立故障域。多个 stripe 共享运营者/机房时恢复事件相关；其他 Cell 的多余 shard 不能补某个必需 Cell 缺失。应记录租期、保留责任、恢复 readback、维修时延和冗余带宽。新版本可复用未变内容；delta 依赖要限制深度并定期物化 checkpoint，新版本真正可取回之前须保留旧版本；此后仍遵守旧保留合同、Pending/Active 责任及运行中引用。过期但未显式退役的责任继续保护依赖，不能因新版本发布或可取回而自动回收。[S20] [S21]

### 6.4 从可恢复到能在期限内实际加载

TCV1 验证的是声明的 model/environment union；owner 若在声明和 expected view 中同时遗漏一个真正的执行依赖，格式验证不能发现这个缺口。完整模型还需要实际 driver/runtime inventory 对照，证明声明闭包确实覆盖任务所需内容。[S8]

必须分别计量 manifest 引用字节、去重内容字节、分片/复制的物理存储、实际 wire bytes、物理 I/O 与峰值驻留内存。当前 complete-release admission 使用声明成员的 payload 求和，完整 readback 仍保留逐文件语义；不能把去重后的体积当成全部验证工作，也不能将 32 MiB staging 上限当作 RSS。[S9]

设原 operation 剩余时间为 \(\Delta=D_{\rm original}-t\)。对于一个具体合法取回计划，资源 \(r\) 必须完成工作量 \(W_r\)，在所建模型中最大服务速率为 \(R_r^{\max}\)，则必要下界为：

\[
T\ge\max_r\frac{W_r}{R_r^{\max}}.
\]

必需内容必须经过网络割 \(K\) 时，还有 \(T\ge B_K/C_K^{\max}\)。共享 CPU、磁盘和链路的工作应合并计算；实际串行阶段还增加关键路径约束。全网其他位置的空闲带宽，不能发送该位置并不持有的必需 Cell。这些是给定资源模型下的守恒推导，不是从本轮均值推出的现实容量界。

可用混合整数模型选择每个 stripe 的足够不同编码行、完整 chunk 及实际 provider，并加上每次合法 member call、最多8个 endpoint、窗口、wire/CPU/I/O/内存和原预算约束。放松为 LP 后，不可行可排除该资源模型中的计划；可行不保证整数恢复、先后依赖和 deadline 可行。当前源码不支持把同一未完成原始 chunk 任意分给多个 peer 后，按连续流量解宣告完成。[S9]

有限完成时间上界还需要可依赖的连接/响应/主机调度上界和正的保底服务率。若这些假设成立，可将合法请求批次、解码、hash、写入、完整 readback、handoff 与实际加载的保守成本相加，并检验总量不超过 \(\Delta\) 及全部原预算。当前公共 provider 和完整模型入口尚未建立这套统一服务保证；loopback 样本不能替代它。维修也须从同一资源池的剩余服务量中扣款，尚未完成的 repair 不计为现有副本。

[同交付的完整条件推导](cell-storage-feasibility-derivation.zh-CN.md)给出了完整变量口径、有限窗口界、恢复子集模型、条件完成上界和区间维修必要条件。该附件为 THEORETICAL_DERIVATION_NOT_IMPLEMENTED；仓库已有恢复定理与本轮条件推导分别标注，没有新增调度器或生产保证。

## 7. 当前 Hepta 集成与标准入口

Chain `llm_cell_host_handoff.py::exec_owner()` 传入 `--host-format cell-v2 --host-config PATH --host-config-sha256 HASH`。当前 Hepta `hepta-agentd/main.rs` 和 `hepta-infer-worker-host/native_cli.rs` 都不接受这些 flags；后者选择 `native-app-server` profile。这是两个当前 pin 下直接核对的 ABI 缺口。[S13] [S14] [S15]

Agentd 的 ordinary plasticity bootstrap **已存在**：接受 descriptor/digest 并调用 `with_plasticity_runtime_bootstrap`。不能称 Hepta 没有学习 runtime。`shared_terminal_runtime` 也有真实组合，但标准 main 尚未安装该专用 bootstrap；已审阅范围内的 coordinator 实现/导出/测试不等于标准进程实际调用。

接口设计还需处理：

- Python host-v2 是固定 11-file、SmolLM2 135M F32 rank-4 single-adapter 的受控 profile，不是任意 TCV1+CPV4 完整环境 receiver。
- `native_app_server` 是 hosted-provider 执行，不声明本地权重/训练；`--model` 字符串不是 Cell root。现有 FinalUse 端口 operation 绑定 App Server turn/session，需独立 Cell-use operation 与真正 issuer 支持。[S22] [S23]
- host owner generation、Agentd spawn generation、worker generation、model generation、environment generation、selection revision、authority epoch 是不同量；应验证关联，不应强制全部相等。现有 CHB1 已分开 owner/model/environment，可复用其准确语义。[S24]
- 当前 `LearningArtifactManifestV2` 的 `encoded_size_bytes` 上限 64 MiB，不能直接声称接纳约 269 MB 完整 SmolLM 权重；有界 descriptor 与其外部 payload 应有明确新 profile 和完整闭包验证，不能以 descriptor 大小冒充权重大小。[S25]

最小验收是同一迭代的因果链：源任务真实终态 → experience/dataset → 实际训练或权重编辑与候选内容承诺 → 独立评价/提案 → 正式 publication 与 selection → 分布式获取/保留/恢复 → activation → 当前 owner FinalUse → 下一正常任务使用 → 结算与恢复 readback。iteration、各原生 operation/request 以及 source/next task 的身份通过可验证关系相连，不要求字符串全相同。NoUpdate 可合法保留旧模型，但仍需下一任务实际使用记录，不能虚构 successor 凑闭环。

本轮另已形成可直接工程拆分的接口契约与 15 阶段正常路径证据 JSON Schema。旧 Cell-v2 receiver 和新完整版本 receiver 分开定义，复用 CHB1/TCV1/TCV2/CTS1/CPV4，保留原 CURRENT/activation owner，明确真实 driver 和新 authority operation。JSON Schema 自身通过 Draft 2020-12 语法检查；这属于 **DRAFT_NOT_IMPLEMENTED 的设计交付**，不表示原生接收器、签名验证或学习闭环已经运行。详见同交付接口草案和 schema，以及证据包的 33 个固定来源身份。

## 8. 抗量子安全

### 8.1 已实现的强项

- `pq_auth.rs` 有进程内 RustCrypto ML-DSA-65、严格 SPKI/key pin、canonical 接受边界。
- `pq_root_v3.rs` 要求 ML-DSA-87 2-of-3 **且** SLH-DSA-SHA2-256s 2-of-3，六把 key、共同 attempt budget；是双家族联合根，不是标准聚合签名。
- TLS1.3 profile 有 X25519MLKEM768、mldsa65、AES-256-GCM，禁用 tickets/cache/0-RTT，保留 CA/SPKI pin；当前 selected-group 记录来自单一配置推断，独立协商观察仍需证据。
- CPV4/CCH1/TCM2 等路径有全内容 SHA-512 与 PQ 封装；不能把整个 Cell 系统称为只使用 SHA-256。[S10] [S11]

FIPS 203 是 ML-KEM 密钥建立；204 是 ML-DSA 签名；205 是 SLH-DSA 签名。标准算法存在不等于实现或系统获相同保证。[R9] [R10] [R11]

### 8.2 端到端 PQ 的缺口

**跨仓授权。** Hepta `final_use_claim`、`final_use_control`、`selection`、`owner_service`、`authbus/trust` 有活跃 Ed25519 路径。Chain PQ 网络不能推出整个自动进化授权链 PQ 安全。[S12] [S26] [S27] [S28]

**不同哈希游戏。** 固定目标原像、固定对象替换、提交者选择对象的碰撞、Merkle binding、PoN 阈值搜索、Fiat–Shamir/QROM soundness 各不相同。把旧 SHA-256 digest 包入更长 hash，不能恢复没有重读原始内容的绑定强度。现有 `hash-use-contract` 正确区分用途，应逐路径迁移，不能统一贴“SHA-256 等于 128-bit PQ”标签。

**证明版本与参数。** current-v3 是 succinct/Poseidon2，不是 Groth16。RISC0 3.0 官方文档的 bit 数不能赋给本仓 3.2.0 参数/recursion/代码。EUROCRYPT 2026 的 succinct non-interactive reductions 量子安全研究提供条件工具，仍需完整定理到实现映射。[R12] [R13]

**组合与根托管。** 当前 lifetime composition 的 `actual_lifetime_failure_bound=null`，覆盖证明未完成，根托管没有部署级独立 custodian/恢复前沿证据。若成功需要同时破坏 A、B，则共同事件模型下 `P(A∩B) ≤ min(P(A),P(B))`；无独立性不能乘概率，不能忽略共同管理员、随机数、实现、解析器和授权错误。

两个 ML-DSA-87 与两个 SLH-DSA-SHA2-256s 签名本身约 68,838 字节（不含 key/metadata）。联合根适合低频 root/recovery；热路径可签完整版本/批次承诺并在严格上下文中复用验证结果，开销需实测。PQ 化也不会自动消除量子资源对工作竞争的影响。

## 9. 推荐架构：保留核心并分离责任

```mermaid
flowchart TD
    A[任务与预算契约] --> B[链外训练或权重编辑]
    B --> C[不可变 Cell 与完整版本存储]
    B --> D[独立质量评价]
    C --> D
    C --> E[PoN 排序与版本承诺]
    D --> E
    E --> F[本地当前版本与 FinalUse]
    C --> F
    F --> G[下一真实任务与结果]
    G --> A
    G --> H[可核验结算与恢复]
    E --> H
```

链记录身份、内容承诺、评价/预算状态、版本选择事实与结算；数据层承担权重、分片、cache 和维修；计算层承担真实训练/推理；评价层定义指标和采用条件；本地 owner 决定当前进程可执行的动作。链确认风险、质量不确定性、DA 和本地授权需要明确接口。

**保留**：规范编码/域绑定、私有 verified-work、checked arithmetic、Invalid/Unavailable 区分、完整 payload readback、单次预算/绝对期限、durable recovery/nonrewinding history、原始失败证据、current/historical 来源区分。

**重点重构**：当前 executable receiver ABI；完整 model/environment 加载与 selection 持久边界；公共 provider/保留服务；评价与根托管的现实运营；确认/冷恢复的有界数据结构；CI source generation 与普通消费者映射；开发文档当前状态导航。

HIA 有助于在受控语义下实现/优化底层路径，但迁移语言本身不证明 PoN 成本、长期 DA 或模型质量。应在相同算法、质量与总预算下比较，而不是以重写比例代替产品进度。

## 10. 按可复核出口安排后续实施

| 顺序 | 具体交付 | 退出条件 |
| --- | --- | --- |
| P0-1 当前来源与构建 | current/frozen source carrier、消费者 roster、lockfile/context | 冻结命令在真实 donor 执行；当前 native gate 在当前 source/原 context 执行；分别绑定，保留失败与平台 gate |
| P0-2 Hepta receiver | 精确小模型标准入口、Cell-use authority、真实 driver | 启动/加载/当前授权/下一任务都有实际进程和内容身份 |
| P0-3 完整进化链 | 小模型固定任务/数据/评价、adopt 与 NoUpdate | 同一因果链，真实下一次使用、结算/恢复对应 |
| P0-4 PoN 安全 | 13 义务的前提/参数/定理到源码映射与独立审阅 | 未知保持未知；有限计时不冒充下界；决定 W1 或新 profile |
| P0-5 全链 PQ | Hepta authorization/selection/trust 迁移、新域、托管、lifetime 表 | 无未声明经典安全依赖；联合界对应实际实现 |
| P1-1 长期 DA | 真实多管理/机房域、租期、恢复/维修记录 | 每版本/stripe 在故障集合及时限内恢复，维修可负担 |
| P1-2 性能 | 四类吞吐、p50/p95/p99、CPU/RSS/disk/network、相同质量 | 当前源码/相同预算/完整来源，不只报成功均值 |
| P1-3 大模型 | streaming/paged 版本、量化/执行 ABI、bounded working set | 大于旧 operation bound 的真实模型加载/推理及恢复 |
| P2 分布式学习 | Cell/adapter 任务图、低通信训练、评价/聚合调度 | 对独立/集中训练基线有质量、成本与扩展性证据 |

### 10.1 预先定义的性能与集成实验

以下是后续实验设计，尚未在本轮执行；每项须先固定输入、source/binary、预算与成功标准，完整保留失败和尾部样本。

| 实验 | 受控变量 | 必须输出 |
| --- | --- | --- |
| 账本/恢复 | 历史长度、保留分支数、交易类型/大小、确认 batch、验证队列占用 | 执行且确认的 tx/s、确认/恢复分布、CPU/RSS/disk、源状态一致性 |
| Cell 获取/加载 | 1/2/4/8 peers、合法请求窗口、完整版本大小、cold/warm CAS、RTT/带宽、normal churn | 原始网络 bytes 与已验证 goodput 分开；每阶段墙钟/CPU、尾延迟、总预算与失败 |
| DA/维修 | 已核实的不同管理/机房域、原租期、逐stripe共同故障集合、修复时限 | 实际恢复字节/完整root、损失分片计数、repair traffic、责任不提前释放 |
| 学习因果链 | 当前受支持小模型、固定训练/评价与保留任务、训练/编辑预算、adopt/NoUpdate | 全部15阶段原生记录、下一不同任务实际模型句柄/输出、净改善与全部成本 |
| PQ/升级 | 每种签名/内容/网络用途、合法并发、key/profile迁移、恢复与旧权限存续 | 原始签名/握手大小、完整验证时间、当前授权与root关系、终身风险未实例化项 |

普通 loopback 是联调入口；公共网络声明要在独立运营、实际传播/处理负载和共同资源假设下取得证据。目标不是让每个组件各自通过一套无关联 fixture，而是让同一系统假设下的质量、服务、恢复与安全界同时成立。

用户指定计算优先 HeptaRuntime Colab/Kaggle。本会话暴露的 runtime host 没有 Colab/Kaggle 入口；本轮需要 CPU 组件验证，使用隔离本地 Rust 1.95.0。没有把不存在的远程执行/GPU 训练计入证据。

## 11. 本轮实际推进：完整版本元数据复用

session 构造先执行原完整 `verify_for_loader`，保存不可变 version 借用与已接受 model/environment owner 输入。每次 continuation 仍先检查原 deadline、取消 latch 和 plan pin；仅全部输入相同才复用 metadata 成功；任何输入不同仍调用原 verifier。payload/full hash/readback、资源预算和 FinalUse 不由 cache 替代。

等价性条件：原 verifier 为纯函数 F(V,E)，构造已得到 `F(V,E0)=Ok`；V 没有 interior mutability。快路径仅在完整结构 `E=E0` 时返回 Ok，其余返回 F(V,E)，所以保持 metadata 结果。实时检查在前，payload 检查位置不变。owner 采用不含 `..` 的穷尽解构，新增字段须编译审阅。

新增回归使用改动前 `current()` 主体作 oracle，覆盖两个真实 typed fixture、不同正常预算/role policy、model/environment 各字段、version/plan pin、取消 latch。另有 4 轮×128 次交错先后顺序的 metadata-only 计时，无时间阈值；不能代表 WAN/模型/TPS。

### 11.1 本轮原生结果

实际为 Linux x86_64、官方 Rust/Cargo 1.95.0、仓库默认 test/dev（unoptimized + debuginfo），没有改断言、overflow/profile 或原 case deadline。构建只用 CARGO_BUILD_JOBS=2 调度，依赖采用 --locked。原生窗口为 2026-12-18 19:54:23 至 20:03:44 EST。

| 检查 | 本轮实际结果 |
| --- | --- |
| 全 workspace cargo fmt | PASS；首轮新测试排版失败保留，rustfmt 后 PASS |
| 新缓存回归 filter | 2/2 PASS |
| 完整 release 测试模块 | 15/15 PASS，包含新2项，即13项原有+2项新增 |
| trnm-data-availability 全 target strict Clippy | PASS，默认 features，-D warnings |
| 既有完整 release observer | 6 cases / 12 cold-warm phases 全 PASS |

该 package 的其余 988 项测试、完整 workspace、所有 feature/platform 未在本轮执行，不从局部通过推断全面通过。四个改动源码与 Cargo manifests/lockfile 在执行前后 hash 一致。

九成员、4,110-byte metadata fixture 的八个描述性样本（两次测试调用各4轮，每轮128次）：cache 命中每次 197.95–909.74 ns，中位 240.33 ns；原 verifier 每次 291.51–1,078.72 µs，中位 554.59 µs。这证明重复 metadata 工作下降，不是整个系统快了同一倍率，也不是统计置信界。

### 11.2 全部普通路径样本

两份互补 source CAS 通过同进程不同 TCP socket/SQLite store 提供完整四成员 release。传输前 fixture 的完整源 CAS 与原始 payload 已删除；恢复后逐元素核对 typed tensor 的独立仿射计算参考。这是正常组件样例，不是完整 LLM 训练或 Hepta CURRENT/FinalUse。原单 case 120 秒 deadline 全部保留，warm 无新增网络连接/字节，source/consumer 计数一致。

| Cohort | 张量 payload bytes | Cold 秒 | Warm 秒 | Cold 综合 MiB/s | Warm 综合 MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 8,388,860 | 7.286040 | 5.849706 | 1.098039 | 1.367651 |
| 0 | 16,777,468 | 12.313076 | 12.397335 | 1.299460 | 1.290629 |
| 1 | 16,777,468 | 10.144498 | 14.278734 | 1.577245 | 1.120572 |
| 1 | 8,388,860 | 8.526683 | 7.173215 | 0.938273 | 1.115309 |
| 2 | 8,388,860 | 8.641741 | 5.874234 | 0.925780 | 1.361940 |
| 2 | 16,777,468 | 48.001017 | 68.218408 | 0.333334 | 0.234546 |

完整 release 的 bytes 分别为 8,388,980 与 16,777,588；上表 goodput 分母包含获取、完整 readback、resident admission 和 typed computation，不能当独立 socket 带宽。最后一组显著慢于前五组，样本完整保留；共享环境和小样本不足以确定原因。旧523f1bf证据与本轮环境/执行并不构成配对端到端基线，因此不能归因出端到端加速或减速倍率，更不能挑旧快样本替代本轮慢样本。

### 11.3 准确源码身份与发布

四文件相对 `trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/`：

| 文件 | 原生验证后的 SHA-256 |
| --- | --- |
| release.rs | b9057ad6ab1b05c8866b963940738c142cf7c166c5885f2002a26d149e901d61 |
| release/loader_inputs.rs | 5dec94429e77d4ec68b394eec35af91d96986bcd611a62e835f53b58117d7c28 |
| release/tests.rs | 4deab1b78f606b220a7b2a8a030df815e17c7c89f42ca0127512ebbdac48ac73 |
| release/tests/loader_inputs.rs | 8d00291ad532d78cc4c3758b8a55f4db623d02dcad7acddda25087f49ceb75d2 |

原生证据原包 `cell-loader-native-validation-a5ddf855.tar.gz`，SHA-256 `75fa51aed77144c91d8281a1509d5ca605d9d10d737559e4a0c34da6a404b9bd`，保留50个文件，包括首次格式失败、原始日志、执行环境、source/ELF身份。本源码快照的提交/推送身份由 Git 历史与独立发布回执记录，不能由本报告预先宣告成功。此补丁仅关闭指定局部 build/test/lint/普通路径门槛；其他系统 blocker 仍开放。


### 11.4 来源范围控制的实际结果

本轮另给四个 Rust 文件、sole plan、审计/ABI 文档及已完成的原始证据增加了29路径的独立必需集合；新增两项控制的测试 roster 不从 checker 的集合自动生成。既有全部控制保持原样，保护遗漏 required、遗漏 pin、同时遗漏以及字节变化后的拒绝行为，接受状态仍为 HOLD_NO_GO。

原项目边界套件28/28 PASS。原 PQ 来源套件117/117 PASS；加入两项后，完整119项于20:27:54–20:44:38 EST执行，119/119 PASS、0 skipped、exit 0，unittest 1003.209秒。7个 Python 输入与基线HEAD在执行前后相同。先前240秒外层timeout和119首跑空间保护中止（42项完成、exit -15）全部保留。完整重跑保留原命令、cwd、全部测试和3600秒外层上限，仅将日志/容量监护放在实际承载fixtures的tmpfs。

证据包 `pq-source-integrity-candidate-119-a5ddf855.tar.gz` 的SHA-256为 `390bf112069f99c9c8d675173beb49089949a671c62d4346518b929c67e8b369`，共37文件。实际发布树的完整corpus读取与Git来源身份单独核验；单元套件通过不推出密码学、学习闭环或节点激活资格。

### 11.5 远端 V47 增量与证据继承边界

审计期间，候选远端新增两次提交，前进至 `5be21c02d969765a145caaab166ee73652d455fa`。本轮先将已验证的局部改动记录为 `8bd3eef13c46b445f0239469fbb78d677da29881`，再正常合并 V47；没有改写远端历史。唯一总计划的双方新增段落均保留，当前 corpus 合并双方新增范围；六份历史冻结 manifest 不重新绑定。

对实际原生测试涉及的 DA 依赖进行了增量审查：四个保守 workspace package 路径闭包的380个原有 Git blob 全部相同；32个 Cargo manifest/lock/toolchain文件相同，固定 lock 中148个可达 package记录不变。15个额外静态 include/path 输入的 Git身份不变；其中13个本地文件实际读回，另2个未物化历史示例输入没有冒称本轮执行。加入本轮两个新文件后，候选382文件的身份与基线加相同四文件补丁相符。V47改变的15个 Rust/build文件处于该 DA 闭包之外。M09说明只修复一个锚点链接，未改变相应功能结论。

因此，原先运行在 `a5ddf855 + 相同补丁` 上的15项测试、strict Clippy及observer，保留其原执行身份；可以证明 `5be21c02 + 相同补丁` 在列明 DA 输入上的字节等价，不能改称已经在新提交重新执行。这个闭包是本轮事后按固定 Git身份重建，原测试当时只捕获了四文件和三个 Cargo输入；没有伪造较早的采集记录。第三方安装源码、系统库和新M12上下文也不被该比较重新验证。全 workspace fmt 已使用原 Rust 1.95.0 对合入工作树单独重跑：exit 0、35.046737秒，stdout/stderr为空；1,907个现存Rust/format输入前后字节相同，运行时index tree为 `af1fc0794df64589c3540698cec8cb0d1a31d775`。另798个未物化历史/非当前workspace条目列出未覆盖，本次命令没有排除package，也没有把它们宣称全部检查。准确命令、工具与前后身份见 `merged-workspace-fmt-summary.json` 和配套原始包；格式通过不代表V47新增Rust已经编译或测试。

逐文件身份、manifest记录与限制见 `concurrent-da-dependency-identity-5be21c02.json`，SHA-256 `aff9e1f19e314ec277ceaea602ee03e3144f1de30e9c75435ef1c973c23782ec`。

### 11.6 两条 CI 来源接线的实际修复

深入读取 job 结果发现：a5ddf855 上 `PoN four-axis throughput evidence controls` 整体失败，但 `evidence-controls` job `155299297532` 已实际输出 `NATIVE_SOURCE_CARRIER_V3_ROUNDTRIP_PASS`，在 current 与 genuine donor 两域独立读回10,910文件、205,800,741字节，并保持来源不变、原 donor检查未删。其 Worker/Node qualification 和 production activation仍为false；同一workflow另一native job失败也保留。不能用整个workflow颜色抹掉局部真实结果。[C4]

两份workflow的错误是把冻结generator直接运行在current根。修复已接入现有未修改carrier：原donor的原检查在其真实历史根执行，当前Git树另行收取并逐字节/mode读回。PQ的native矩阵增加head与prospective-merge两个source gate依赖；CPQ1的两个平台依赖准确head gate。原x64/ARM、feature/source矩阵、native命令、90/40分钟上限及内部deadline全部保留，新增来源job独立20分钟。没有修改冻结hash、放松拒绝或将ARM失败隐藏。

候选9项接线控制、原12项SourceBindingTests及新增7项YAML/事件控制通过；原52+11系统source contract与55项release source contract保留。这些pure-source结果不能替代新整合commit的119项、完整corpus、真实carrier/native Actions。PQ的needs依赖整个双来源矩阵，其他三个原PQ jobs不变；触发事件没有扩张，合入现有PR后仍须观察实际新run。

在V47，carrier当前路径从8,713增至8,732；旧2,220行FILES漏掉的当前路径由67增至70。嵌入旧FILES的消费者、其他旧inventory调用点和ARM HIA host限制仍开放，未由这两文件接线修复解决。详细根因、完整事件矩阵及日志见[来源路由审查](source-inventory-ci-routing.zh-CN.md)和 `inventory-source-gate-evidence.tar.gz`（40文件、131,518字节，SHA-256 `794d75c8b8ce983aebe44b88f44f3ea677f99fd4d22010abe2285a539f4f6bb6`）。

## 12. 可复核来源

### 固定源码与 CI

[S1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md
[S2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/consensus-mainline.json
[S3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/protocol/pon-nakamoto-v1
[S4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-pon-node/src/store/growth
[S5]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/joint-consensus-qualification-v1.json
[S6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/module-maturity-v1.json
[S7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/protocol/pon-nakamoto-v1/ECONOMICS.md
[S8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell
[S9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs
[S10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-crypto-primitives/src
[S11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-contracts/src
[S13]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/llm_cell_host_handoff.py
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/main.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/native_cli.rs
[S16]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-w1-risc0-current-v3-20261218/fresh-proof-c1/README.md
[S17]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/joint-consensus-current-source-v5.json
[S18]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/system-audit-20261218/README.md
[S19]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md
[S20]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs
[S21]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/retention.rs
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/native_app_server.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs
[S24]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/closure_v2.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/selection.rs
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-authbus/src/trust.rs
[C1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032839
[C2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032681
[C3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032974
[C4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032579/job/155299297532

Hepta 标准入口、source hashes、原始 CI 日志、冻结清单差异与本轮执行日志见同交付证据包。所有源码链接固定 commit；当前分支名称没有被当作不可变身份。

### 外部一手研究与标准

[R1]: https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal
[R2]: https://www.avivz.net/pubs/2021/phantom_ghostdag.pdf
[R3]: https://sonnino.com/papers/narwhal-and-tusk.pdf
[R4]: https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/
[R5]: https://proceedings.neurips.cc/paper_files/paper/2023/hash/28bf1419b9a1f908c15f6195f58cb865-Abstract.html
[R6a]: https://proceedings.colm.cc/paper_files/paper/2025/hash/ee208bfc04b1bf6125a6a34baa1c28d3-Abstract-Conference.html
[R6b]: https://proceedings.mlr.press/v306/therien26a.html
[R7]: https://www.bittorrent.org/beps/bep_0052.html
[R8]: https://www.bittorrent.org/beps/bep_0005.html
[R9]: https://csrc.nist.gov/pubs/fips/203/final
[R10]: https://csrc.nist.gov/pubs/fips/204/final
[R11]: https://csrc.nist.gov/pubs/fips/205/final
[R12]: https://dev.risczero.com/api/3.0/security-model
[R13]: https://link.springer.com/chapter/10.1007/978-3-032-25336-1_14
[R14]: https://doi.org/10.1145/3319535.3363213

- [R1] Bitcoin-NG，NSDI 2016；[R14] Prism，CCS 2019。
- [R2] PHANTOM/GHOSTDAG，AFT 2021，作者论文。
- [R3] Narwhal and Tusk，EuroSys 2022，作者论文。
- [R4] Mysticeti，NDSS 2025。
- [R5] Distributed Inference and Fine-tuning of Large Language Models Over The Internet（Petals），NeurIPS 2023。
- [R6a] Streaming DiLoCo，COLM 2025；[R6b] MuLoCo，ICML 2026。
- [R7] BEP52；[R8] BEP5。
- [R9] FIPS 203；[R10] FIPS 204；[R11] FIPS 205。
- [R12] RISC0 3.0 security model，版本限定。
- [R13] How to Prove Post-quantum Security for Succinct Non-interactive Reductions，EUROCRYPT 2026。

R13 已于 2026-05-09 正式发表；本轮查证出版社摘要，全文访问仍受限。可以纠正旧记录的发表元数据，没有据此声称完成全文核验或本仓定理/参数映射。
