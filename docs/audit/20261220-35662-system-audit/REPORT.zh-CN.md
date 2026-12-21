# Trillionnium-Chain：源码、Hepta 集成与分布式模型基础设施审计

日期：2026-12-20（America/New_York）。结论绑定固定提交，其他分支仍可能更新。

## 1. 结论与完成度

Trillionnium-Chain 有详细技术文档、真实 Rust 原生组件和受控执行路径，适合继续作为 Hepta 的版本确认、结算与模型分发基础设施候选。当前证据不足以认定它已经成为完整自动进化系统的最后一层，也不足以认定公开网络、全链抗量子或生产部署已经完成。

最重要的缺口是将同一真实任务、训练操作、完整模型版本和原 Hepta Owner 连成可恢复的普通产品调用链。局部训练、发布、Cell 下载、结算及 Load/Predict ACK 分别成立，不自动组成完整学习闭环。最终应以完整模型独立评价及不同任务实际使用为终点。

| 方面 | 已有证据 | 当前判断 |
| --- | --- | --- |
| 技术文档 | 唯一总体计划、模块规格、预算、状态及恢复契约 | 详细文档确实存在 |
| 原生组件 | 登记有 native component / executable contract，有正常本地运行路径 | 超出概念阶段 |
| 普通产品集成 | 18 模块的 native_product_integrated / independent_accepted 均为 false；39 过程的 ordinary_product_entrypoint 均为 null | 尚未验收 |
| Hepta | 原 Owner 桥接、typed runtime 与局部训练 | 未成为真实大模型普通自动进化入口 |
| P2P 权重 | manifest、CAS、部分 BEP52 / 并行 / 有界只读 DHT / release 组件 | 数据路径存在，完整模型和长期独立可用性未完成 |
| 性能 | 历史正常测试、跨平台相反 goodput 变化、阶段观察 | 无可据以宣布的可移植提升或全网 TPS |
| PQ 接入 | 标准组件依赖与迁移配置 | whole_chain_post_quantum_qualified 仍为 false |

不使用没有定义分母的“完成百分比”。本轮没有开展密码分析、困难问题研究或攻击复现；密码学部分只核对标准角色、组件、接入状态及功能资格，不宣称发现所有漏洞或证明绝对安全。[S1]、[S2]

## 2. 版本、文档与主线状态

### 2.1 固定来源

起始快照读取到 Chain 的 219 个分支。各分支最佳结果不能相加后归给 main。

| 对象 | 固定提交 |
| --- | --- |
| Chain main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 |
| Chain v49 / 成熟度 | 9dfb260cdc75f52349c7735296906bc46f695d33 |
| Chain CAS buffer reuse / 文档基线 | 22221d7b09148d8a1a145f853d28135c086acbc7 |
| Chain phase observer HEAD | aabf93dab25f7d643cf84f297d6a5458418ee67a |
| Chain Owner bridge | 0898a79f4bdb6fe355610ec277b4dc50998fb34e |
| hepta-private-ci main | dd25ea192c1be82044066706d38d894f74865ee6 |
| Hepta Owner bridge / 本轮增量父版本 | 2a6399040da2edc678fb01daa1f8c89708a49b96 |

早期深入核对 15 份普通工程模块规格、3 份 Cell 深层接口文档和成熟度登记，共 19 份来源，当时记录的 Git blob 身份检查通过。原详细审阅矩阵及完整逐项 manifest 随临时目录丢失，未冒充已经恢复。当前恢复记录保留这 19 个原路径、固定提交和两条原 blob 元数据；随后仅读取同一固定提交下每份文件第一行和 Git blob 元数据，重新取得 19 条来源身份，两条保全的旧 blob 也均吻合。新的身份清单不替代遗失的详细审阅矩阵，也不是重新开展的全文审阅。M01、M02、M11 仅核对角色、接入及资格元数据，没有分析密码工作原语及其数学基础。

存储基线完整 checkout 的来源检查覆盖 46,109 个 tracked entries、4,070,018,135 字节，树为 1a56bae5f256623a94e847f8784ff1c9b0304316；这是完整身份核对，不表示逐行审查全部 4 GB。Hepta 的 sparse checkout 有 10,857 个范围内文件经 Git blob 核对、1,780 个排除文件另行登记，不称完整仓库构建。

源码存在、指定版本/环境执行通过、明确假设下理论可行、仍未解决，分别记录。读取历史回执不等于重跑历史实验。

### 2.2 详细开发文档存在

唯一总体计划为 docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md。模块规格给出输入输出、Owner、事务顺序、预算、失败语义、恢复游标和回归选择器。M08 要求每步 delta 与恢复游标原子提交，最后发布 tip/generation/事件；M15 规定恢复先于监听、请求先持久化再发送、核对终态 ACK 后推进 nonce。[S19]、[S20] M09 区分完整 release、原 Owner 安装、下一任务读回和副本修复。[S12]

规格足以指导工程实现，但不能替代产品完成证据。固定 9dfb260 的 18 模块均登记 documented / native component / executable contract，同时产品集成、独立验收及 production_activation 未完成。既不是“全是空壳”，也不是“生产已完成”。[S1]、[S2]

### 2.3 CI 失败保留

main 精确 SHA 的 required baseline 运行 43729710156 为 failure。protocol-contract 在实际协议检查步骤失败；两个架构的 cross-arch-cost 在实际 from-zero service controls 步骤失败。其他检查通过不能覆盖上述失败。[S3]

9dfb260 与 22221d7 的精确 SHA 查询未返回 Actions runs；这不表示没有本地测试，也不表示 CI 已绿。本轮未重跑涉及攻击场景或工作原语成本的检查；仅保留状态与失败步骤，没有完整因果证据时不猜根因。

## 3. Hepta 自动进化：联合事实仍缺失

### 3.1 目标链路

真实任务与授权输入 → Freeze → 训练候选 → 完整模型独立评价 → release 齐备 → 原 Owner 选择/安装 → 不同任务实际使用 → 原结算与贡献记录。NoUpdate 是合法结果，但应在下一任务读回父模型，不能算作新版本改善。

| 环节 | 已有事实 | 缺少的联合事实 |
| --- | --- | --- |
| accepted_task_observation | 原接受任务、settled 与 remaining=0 | 旧结算不自动授予新训练预算或权限 |
| Agentd | 可绑定 agent/workspace/generation、LearningSink/writer，runtime 消费可选 Owner | 普通部署自动装配和 caller 未验收 |
| Freeze / TrainBound | 原 writer 冻结，读取 Replay source 并重验 currentness | terminal/tabular 不等于大模型训练 |
| Publish | 原 artifact Owner 与持久 ACK | 不替代选择、安装或当前使用资格 |
| 评价 | 迭代状态机约束候选及 profile | coordinator 不运行 evaluator/sandbox，普通调用者仍需接入 |
| 切换 | selection、compatibility、checkpoint、state cutover 对象 | Chain model:current 不等于 Hepta 原 CURRENT |
| NextUse | 不同 run_id、原主体及 checkpoint/selection/committed step/state cutover | 单次 Load/Predict ACK 不足 |
| 恢复 | 局部 ACK、回放与查询 | 训练候选丢回复后按原 operation 恢复的完整入口未定位 |

固定 dd25 的 Rust 搜索中，LearningIterationCoordinatorV1 命中实现、scope、导出和测试，未找到普通 Agentd caller。该结论只限检索范围，不是所有分支/外部部署的不存在证明。[S4]、[S5]

### 3.2 普通 bootstrap 缺口

配置注入和 runtime 启动接点已存在。with_shared_terminal_runtime 要求先有 product intuition host，并共用同一 learning sink；require_learning_sink 使用 Arc::ptr_eq。同路径或相同 trust digest 不能替代同一 Arc。历史构造器的 product=None，不能替代 new_product。

普通部署需要原 LedgerWriter 所在 learning Arc、实际 policy/model/profile/generation 等 pins 与原 verifier、真实 CognitiveStore/consumer/Replay scope 及当前共享授权、原 LearningArtifactOwnerService，以及持有返回 handle 并处理结果/取消/恢复的普通调用者。构造 consumer 身份不等于取得 Replay grant。[S16]

runtime 已能在 Owner 存在时启动 shared-terminal-owner。命中的 bootstrap 创建者仍在单元测试及 integration support；测试支持另行发布源内容并授予 Replay grant。[S17]不能复制临时测试 Owner 宣称生产接线完成。最小接线位置在既有部署装配层调用 run(config, arg0_paths) 之前，但必须先取得上述真实对象。[S13]、[S14]、[S15]

### 3.3 本轮 typed binding 增量

新增 PrepareTrainingBindings { policy_id, dataset } / TrainingBindings，使已配置的同一 runtime Owner 能准备原 DecisionReplayBindingV1；此前测试需持有 fixture 内部 writer。

只返回原有未签名关系元数据，由独立 Generator 签署；不返回完整轨迹、不授予训练/发布/切换权。digest 数量 1–4096；累计 canonical unsigned payload 超过 4 MiB 时完整拒绝、不部分截断。4 MiB 是回复载荷界限，不是 RSS、队列总量或整个工作成本保证。

helper 不新增 durable ledger 或模型写入；不等于整个 runtime 没有原有 Memory I/O 或驻留清理。不跨 await 持有 ledger mutex，完成后重读 source、重验数据集/admission，TrainBound 保留原校验。原训练测试改走接口，由原 Generator 签署后进入 TrainBound→Publish→Load→Predict，并核对关系与 ledger snapshot。

执行记录见第 10 节。该候选补丁针对可配置原 Owner 的局部接口缺口；在原生验证完成前，这一项仍未关闭。普通部署、完整评价和分布式训练也仍需独立实现及验收。

## 4. PoN 与防御性边界

链能对符合协议的状态转换、任务、版本引用和结算达成一致。记录一致与真实模型改善要分别验收。格式/字节检查成立，不推出训练来源真实、未来任务有效、多 Cell 组合更好或已被原 Owner 采用。

持续演化需要工作提交、独立评价、保留、使用权、下一任务和奖励在普通产品中关联。CLI、单机多节点与固定评价脚本均不能自动完成该关联。本轮不提供密码保障强度或攻击分析。

| 边界 | 保留机制 | 产品要求 |
| --- | --- | --- |
| 链状态/外部效果 | journal、单写者、恢复游标 | 重组不自动撤销物理效果；Unknown 按原身份协调 |
| 完整性/使用权 | manifest、CAS、原 Owner | 下载不授予切换；使用时重验 generation/scope |
| 提交/有用性 | 候选、评价、NextUse 分开 | 评价组合模型，保留 NoUpdate/失败，不只按提交量结算 |
| 重试/幂等 | 原 request ID、outbox、ACK | 丢回复查原请求，不能换 ID 把未知当未发生 |
| 保留/缓存 | funded duty 与 disposable cache | 清理不能消除有效依赖或未知保留义务 |
| 节点独立性 | 独立管理员/故障域/恢复证据 | 多进程、多 key、同管理员多主机不等于去中心化治理 |

预算、贡献窗口、成熟期、认领和退款是经济机制组成部分，不是激励兼容性实证。应联合评价收益、验证资源、保留费用和下一任务使用。冻结数据分区、基线、调参与评价预算；训练者、评价者、存储者和接纳者的组织独立性要有部署证据。分散持有 Cells 不自动赋予验证者资格。

## 5. BT 式权重分发

### 5.1 实现与 profile

已有 TCM1 manifest、CAS、完整对象取回、受控 serving、release 目录及闭包组件。默认 TCQ1/TCS1 与显式 BEP52、窗口/并行读取、只读有界 DHT 分开记录；该 DHT 不是公开服务、自动 announce 或自动加入 swarm。[S6]

历史 libtorrent 2.0.13 本地互操作与 2.0.12 不兼容均保留，不能泛化为全部客户端兼容。BEP52/BEP5 分别提供 v2 文件/分块组织与 peer 发现，不能替代模型语义、质量或使用授权。[R1]、[R2]

| 路径 | 当前界限 |
| --- | --- |
| 直接 BEP52 | 16 KiB chunk 组合，256 MiB 上限 |
| Storage V2 | 至多 4 MiB piece，16 KiB wire block |
| TCM1 单对象结构 | 可达 64 GiB |
| 完整 release V2 构造器 | 16 GiB 总 payload，4096 个 manifest/chunk inventory 引用 |
| 受控模型 loader | 64 KiB profile |

这些是结构界限，不是上限容量实测。4096 引用不是任意大小的 4096 Cells；单对象 64 GiB 不能替代完整 release 16 GiB 限制；大 Cell 可取回不等于大模型已安装。并行路径至多 8 peers，每 peer 至多 64 requests 和一个至多 4 MiB raw chunk stage；32 MiB 是部分 stage 容量，不是 RSS。[S10]、[S11]、[S12]

### 5.2 完整版本与数据可用性

用不可变 release 绑定基座、tokenizer、router、必要 Cells、形状、量化、runtime/ABI、父版本、依赖对象和接纳范围。不同节点的 Cells 联合构成模型，必须以同一 release 全部必需对象可取回且兼容为准，不能每个 Cell 各取“最新”任意拼接。

一个必要对象不可得就可能阻断整个 release。总上传、总副本数或下载比例不能替代完整可用模型。读取与修复竞争出口，需预留修复预算并跨故障域保留关键对象。懒加载需约束冷启动、缓存、依赖根与 GC；delta 需父链可用及有界重建成本；量化/压缩变更仍需评价组合模型。

PN3：真实所选模型三轮取回、原 Owner 兼容安装、下一任务 loaded-hash 读回，含原点丢失；NoUpdate 读回父模型。p99 至少 100 个完成样本，同时保留全部失败、超时与尝试分母，100 不是精度保证。

PN5：至少 72h 独立网络 campaign，三个独立管理员/故障域完整副本，源与一个供应者不可用后取回，并在原字节、时间、资助预算内修复到三个完整副本。小桥接和局部分发不能关闭上述要求。[S6]、[S7]

## 6. Throughput：证据与不能外推的结论

### 6.1 指标分开

链 TPS 统计固定确认规则下有效交易；data goodput 统计核验可用字节/完整操作时间；模型可用吞吐统计完整 release 安装可用；学习效率比较独立未来任务质量和完整资源；新鲜度以实际使用版本年龄计算。提交数、socket 收包率、chunk 数与训练 steps 均不能替代这些终点。

### 6.2 历史跨环境矛盾

以下来自本轮读取的历史回执，未在本轮重跑：

- 桌面机 36 个预定操作，基线 33/36、候选 34/36，均 HOLD_NO_GO。双方完成的九组中位 goodput 改善 6.37%–14.80%、CPU 降 17.86%–26.84%；每格仅三次，失败分母不能删除。
- 另一平台双方 36/36、来源检查 4/4；CPU 降 12.15%–22.12%，goodput 却降 20.39%–74.57%。32 MiB metered 单 peer 为 27.3598→17.5096 MiB/s，双 peer 为 47.1734→19.9791 MiB/s。
- 既有 phase observer 完成 36/36，约 99.5119% 墙钟、95.7211% CPU 窗口被覆盖。长尾落在 CAS publish，但不能直接归因于磁盘、fsync 或内核。
- 原 Hepta Owner 桥接为 410 字节 HEPTTB01、一个 chunk、一个 supplier、loopback；完成冷取回、sealed fd 原 Load/Predict、热读零网络。不是 WAN、多 Cell 或完整大模型资格。

它们支持继续定位环境差异，不支持宣布可移植吞吐改善。

### 6.3 完整路径成本

M06 的规范顺序重执行、完整 State/root、非账户扫描，M07 持久化/读回，M13/M15 祖先遍历，以及真实模型安装均在完整路径内。64 行 SQL 批次或 16 个候选 hash 限制部分活跃内存，不会把随历史 H 增长的总检查变成恒时确认。

配对比较应固定源码、负载、资源、确认规则、缓存与先后顺序；包含失败、超时、恢复、持久化和原 Owner 接纳。CPU 与墙钟方向相反时应同时报告。

### 6.4 本轮 CAS 子窗口与单次正常追踪

独立重算保存的 36 次取回、180 次 CAS 发布。原来源是 aabf93d 加六个冻结未提交文件，不能只用 commit 表示实测源码。原 raw SHA256 为 9773fada2c7e9975c117c3eccee32a73d2be27ab6b912bb5efca38d9af253c82；冻结补丁为 36894ebff1c0b1f658ae97171cd918c4aa19ff84e8aa0447214e4b8bebf2bb06。

| 窗口 | wall 合计（s） | thread CPU 合计（s） | 差额（s） |
| --- | ---: | ---: | ---: |
| CAS 父窗口 | 11.103325083 | 2.345109830 | 8.758215253 |
| checkpoint wrapper | 5.797858503 | 1.260764281 | 4.537094222 |
| commit | 4.842532157 | 0.622464296 | 4.220067861 |

两个 SQLite 窗口差额合计 8.757162083 s，占父差额 8.758215253 s 的 99.987975%。分母不是总 wall，不是磁盘等待占比。九窗口依次不重叠，每个名称含 180 个实测 scope；CPU 来自各 scope 起止线程时钟。父 gap 减全部子 gap 的 −0.511001 ms 残差原样保留、不归零。原 raw 已有逐次完整 transfer 的进程 I/O 和 cgroup CPU 前后采样，仍缺 CAS 子窗口的 syscall/I/O/调度归属。

另对现成正向 4 MiB+251 B、两个块 fixture 执行一次追踪：1 passed、999 filtered out、exit 0、0 重试，原 30 s deadline、5 s request timeout、5 s writer budget 及全部原断言保持。strace 6.19 记录 40 次 fsync，其中接收端 SQLite 文件 18 次。它们包含初始化和关闭，未与九窗口对齐、未扣除追踪开销。

当前 libtest 字节前后固定，但原编译回执只记录路径，没有当时哈希；不能追认历史二进制。该观察不是 matched benchmark，不能解释历史跨主机回退。下一最小缺口是带稳定 publication/phase ID 的单正常案例入口，使九窗口与同线程 syscall/调度事件对齐。本轮未修改原 runner，也未重跑 36 矩阵。后续环境故障恢复仅离线重算，新增原生执行为 0。

## 7. 新增容量与版本调度研究

### 7.1 有位置约束的完整模型供给

对象 j 尚缺 d_j MiB，只能由实际持有者 P_j 提供；供应者 p 上传率 u_p、共享出口组 g 预算 b_g、接收预算 R。分配 x_jp 与完成时间 τ 满足：

\[
\sum_{p\in P_j}x_{jp}=d_j,\quad
\sum_jx_{jp}\le u_p\tau,\quad
\sum_{p\in g,j}x_{jp}\le b_g\tau,\quad
\sum_jd_j\le R\tau,\quad x_{jp}\ge0.
\]

出口组互不重叠、对象可任意细分、速率和供应集合固定；不含 RTT、磁盘、校验、解码、动态权限、训练及安装，因此是条件化流体规划，非网络成绩。

1000 MiB 总量与 200 MiB/s 总上传不保证 5 s：必要 50 MiB 若只由 2 MiB/s 提供，至少 25 s。两个必要的 200 MiB 对象共用 20 MiB/s 供应者，联合至少 20 s；分别看 10 s 会漏掉共享约束。

临时环境中断前，曾观察到 9 个手工与 96 个生成拓扑共 105 例的有限流模型与独立 LP 核对结果。恢复时，幸存的 capacity_cases.json 为零字节，原 105 例完整输入、独立 crosscheck 和结果回执均不可回读；幸存源码也缺少旧最终冻结哈希。因此，这一记录只保留为此前观察，不能作为本次交付中可重新核验的 105 例证据，更不能计入仓库原生测试。下面的 12 例使用另一组完整保全的云端原输入、源码和结果。

### 7.2 HeptaRuntime / Colab 实际计算

当时 Kaggle 候选未通过认证就绪检查，Colab 有 CPU 资源。通过 HeptaRuntime 提交一次独立任务：128/1024/4096 个合成对象、64 供应者、8 共享出口、四情景，共 12 例。任务 COLLECTED，资源释放 confirmed / released。

| 合成对象数 | 待取 MiB | 均衡 τ（s） | 必要对象集中于慢供应者 | 共享出口及集中布局 | 预留修复带宽 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 128 | 2784 | 1.5536 | 118 | 21.5 | 2.7188 |
| 1024 | 22320 | 12.4554 | 1040 | 175.75 | 21.7969 |
| 4096 | 89360 | 49.8661 | 4180 | 698.75 | 87.2656 |

τ 是理想流体时间，不是实际传输时间。均衡出口合计 1792 MiB/s；修复情景每组从 224 MiB/s 留出 96，读取剩 1024 MiB/s。shared_uplink 同时改变布局与速率，还影响后续 RNG 序列，不能当单变量消融。

1024 与 4096 对象两档的待取量分别为 22320 与 89360 MiB，均已超过完整 release V2 的 16 GiB profile；这些合成规划不能当成实现的容量资格。12 例分配通过声明容差内的供给/容量/非负性检查；root 按精确输入独立计算必要割下界，12/12 等于可行 τ。以分配可行性检查成立为前提，这是这 12 例的条件化最优性核对，不能推广到一般拓扑。

主段 wall 约 1.569 s 包括构造、计算和 I/O；累计进程 CPU 约 1.967 s 包含更早初始化，计时边界不同。最大例 11169 个分配变量，独立 linprog 调用约 0.202 s。没有人为延长计算。

| 原物件 | 大小 / SHA256 |
| --- | --- |
| 冻结源码 | 058fb75fb5f1895cc95c919b5e0cdf6e53b49c987dea8f0cfd0ead225eb974fa |
| 原输入 | 1,061,094 bytes；10401fcd8ddbdd8fcb22b6b623f5337cd114ef56b25381f2a303d1233f3fdd81 |
| 原结果 | 12,966 bytes；79ac19c80f3724aa5b3d7db4b4c201a8924a676eb0ca9da2f2190cba8efd7426 |

v1 的额外 sizes=1 全缓存边界出现 0/0，默认云矩阵不受影响。环境中断前，独立 v2 将零需求 duration 保留 0、goodput 记 null，曾观察到 sizes 1/2 的 8 例通过；其完整源码与执行回执当前未恢复，不作为本次交付中可重新核验的边界测试证据。保全的 v1 原源码和结果没有改写，也没有重跑云任务。另一个历史未知请求仍保留原状态，新任务成功不证明旧任务已执行或释放。

### 7.3 版本发布速度与完成率

精确有理数事件模型假定每 T 秒发布一版，各版新增对象互不重用，公共基座已缓存，单版需连续服务 d 秒，下载中的版本持续合法。当 d>T：

- FIFO 第 n 版在 (n+1)d 完成，完成年龄 d+n(d−T) 随 n 增长。
- 每次新根发布就取消重开，持续更新期间没有版本完成。
- 固定当前下载，只合并待下载候选，完成率 1/d，完成年龄位于 [d,d+T)，待处理候选至多一个。

例：每 5 s 新增 2 GiB，服务率 100 MiB/s，d=20.48 s。300 s 内 FIFO 与固定当前均完成 14 次；FIFO 完成年龄 20.48–221.72 s，固定当前 20.48–25.28 s；每次重开完成 0 次，取消 30000 MiB 已服务字节。

事件模型与闭式核对 1088 组参数×3 策略，共 3264 检查、48320 完成记录、15840 取消记录。root 复跑同矩阵不增加独立样本。这不是已观测仓库 bug 或实网提升；合并只用于允许跳过的候选下载，不跳过必需账本转换，撤销仍由原 Owner 拒绝使用。

真实瓶颈还需联合更新、读取和修复。若初始积压为零或计入 σ，已建立到达包络 σ+ρt、服务保证 R(t−τ_0)^+ 且 ρ≤R，已有网络演算给出 backlog≤σ+ρτ_0、虚拟延迟≤τ_0+σ/R。解释为逐项完成延迟还需 FIFO 等语义；没有真实服务保证就不能承诺此界。[R7]

## 8. 抗量子：组件与实际接入

仅核对角色、依赖和激活状态，不评估原语强度或量子攻击。

固定 9df 的 trnm-crypto-primitives 可见 sha2 0.10、ed25519-dalek 3、无条件 ML-DSA 0.1.1、zeroize 1.9.1。default features 为空不表示未依赖 ML-DSA。可选 pq-native-openssl 的 0.10.81 是 Rust binding 版本，不是底层 provider 版本；production_activation / consensus_authority 为 false。[S8]

迁移配置为 research-only-no-activation，performance-six-axis-v1.json 中的 whole_chain_post_quantum_qualified=false。传输角色声明不证明普通产品机密连接已完成 PQ 接入。准确状态是有组件和迁移工作，尚无全链实际启用及端到端验收资格。[S9]、[S18]

NIST FIPS 203 的 ML-KEM 用于共享密钥建立；FIPS 204 ML-DSA、FIPS 205 SLH-DSA 是签名标准。应按角色分别接入，不能以一个依赖替代全部路径。官方页面列有勘误/更新，本轮没有核查所有依赖是否落实全部勘误。[R8]、[R9]、[R10]

后续应列出账户/交易、节点认证、模型发布、升级授权、跨 Owner 回执和机密连接实际路径，记录算法标识、库、编码、密钥生命周期、迁移状态、回执和原 Owner，以成熟实现的标准已知答案/互操作测试验证功能。内容身份检查不替代发布授权或模型使用权。

## 9. 总体架构及结构性借鉴

保留有限元数据、版本和结算账本；大权重使用 P2P；训练和完整评价独立调度；原 Hepta Owner 保留安装、执行及下一任务使用的决定权。

```mermaid
flowchart TD
  T[训练候选] --> E[完整模型评价]
  T --> D[Cell 数据网络]
  E --> L[版本与结算账本]
  D --> O[原 Hepta Owner]
  L --> O
  O -->|下一任务实际使用| L
```

这是建议关系，非已完成拓扑。各边需由同一 operation/release 及合法 Owner 关联，保留 Unknown、拒绝、取消和 NoUpdate。

| 保留并加强 | 重构或补齐 |
| --- | --- |
| CAS、不可变 manifest、显式预算 | 真实完整 release closure、普通 caller |
| 单写者、事务、恢复游标、outbox | task/operation→候选/评价/NextUse/结算的持久关联 |
| 原 Owner / generation 接纳 | 多 Cell 兼容及完整评价 |
| 固定来源、原始失败 | 当前来源对应和受保护主线合并 |
| 显式 transport profiles | 稀缺对象、共享出口及修复预算调度 |
| NoUpdate、可恢复拒绝 | 独立运营者、完整副本与长期验收 |

不宜只为 TPS 立即替换账本；排序更快可能仅使待下载版本积压更快。

| 来源 | 可借鉴结构 | 限制 |
| --- | --- | --- |
| Bitcoin-NG，NSDI 2016 | 分离领导者选举和交易序列化 | 不解决 Hepta 评价、保留、权限 |
| Conflux，ATC 2020 | Tree-Graph 组织并发区块 | 需核对依赖、重组、外部效果；论文 TPS 不是项目成绩 |
| Narwhal/Tusk，EuroSys 2022 | 分离数据传播和排序，扩展 data workers | 属 BFT，不是 PoW，成员假设必须明确 |
| Factored Gossip DiLoCo，ICML 2026 | 分解训练通信与参数协调 | 不替代账本或模型接纳 |
| Streaming DiLoCo / MaxText | 跨地域通信与训练重叠 | 需用真实模型、数据和预算复现 |

仅作架构借鉴，不涉及破解密码保障或保证同等收益。优先在保留账本语义下比较大对象传播、训练调度与确认关键路径的分离。[R3]、[R4]、[R5]、[R6]、[R11]

## 10. 实际工程交付与验证

### 10.1 Chain 文档修正已发布

提交 [4922a13bfd0573c6a0a817d0c0124453d052e2e5](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/4922a13bfd0573c6a0a817d0c0124453d052e2e5)，父 22221d7，tree c91f3d61c0de3c31f54b08f28dfea604534f79f0，topic 为 docs/chain-storage-current-profiles-20261220-35662。root 通过独立 GitHub 通道核对 ref、commit、parent、tree 和三个完整 blob，全部匹配，未改 main。

修正实际 SQLite 3.54.1 pin / 锁定依赖描述，保留旧版本失败；区分默认 TCQ 与显式 BEP52/并行/只读 DHT；将 M12 当前 TCL3 修正为 TCL4/schema4；唯一计划登记范围。未改 Rust、锁文件、DDL、预算或资格。

原 pre-commit、提交/push preflight、完整 tracked source guard、locked/offline metadata、fmt、三个来源检查及 repository/local-links 通过。metadata 为 26 workspace / 183 resolved packages；链接检查含 1692 Rust 文件、9211 条本地链接。

既有 PQ 证据 current-source 元数据对应 REFUSE exit 2，未改动的 22221 基线已同样失败。首个漂移项为唯一开发计划：旧预期 ed5c34aa1e2ceec6b6c26967560e8b9132e7683d，干净基线实际 11e65b05bcfaa989e26abe3d83820da196da80b4，本轮为 9b09f6d30561362e8cc5ed4a54e2e0beed7e8cea。未改旧预期/回执，qualification_passed=false。它与完整 source guard 通过是不同检查。

首次 bundle 命令失败与只读发布核对超时均保留。该文档提交没有新的原生吞吐实测；§6.4 fixture 是后来的独立观察。

### 10.2 计算与观察不能混计

12 例 Colab 规划、3264 个调度检查、一个正常 storage fixture 分属不同集合，不相加成仓库原生测试数。此前观察的 105 例容量一致性和 8 例 v2 边界因原材料未完整恢复，单独标为历史观察，不计入当前可复核交付。复跑相同样本不增加独立样本。

冻结容量源码、合成输入、原云结果和独立核对器放在本报告同目录的 capacity/，复现说明见 [README.zh-CN.md](capacity/README.zh-CN.md)。核对器只检查原字节、输入结构、必要割下界及原报告残差字段；原结果没有保存完整分配向量，不能称为独立 primal 分配验证。它对同一 12 例复算，不新增独立样本或云执行。

### 10.3 Hepta typed 接口：候选补丁与执行结果

候选基于 2a6399040da2edc678fb01daa1f8c89708a49b96，仅修改 shared_terminal_runtime.rs、shared_terminal_runtime_bindings.rs、shared_terminal_runtime_protocol.rs 和 shared_terminal_runtime_training_tests.rs 四个文件。实际执行候选归档中的 Git 补丁为 13,279 bytes，SHA256 为 546d2230286961dd366b5cb803de8db841241b22cc9adbc057593cf6c1b947dd。早期本地审阅的统一差异补丁为 12,109 bytes，SHA256 为 0504da3748a96a8b711c0ded6e68aa1c0be3f064dffafe6817095242a505b667。核对时，从精确父版本与冻结候选重建统一差异副本，所得大小和哈希与已保存的审阅原件一致；该副本和原 Git 补丁分别在同一固定父版本的独立临时树进行 check 和 apply，四次命令均退出 0，生成的四个文件逐字相同，也逐字等于两轮实际编译所绑定的候选。差异属于 Git 头部、hunk 上下文与对齐方式；两份身份分别保留，不相互替换。候选保留原训练测试的十项断言，并增加关系元数据一致性、ledger 未新增写入和源授权撤销后拒绝三个核对点。

第一次 scoped just fix 因两个缺失的 pretty_assertions 引用及一个私有字段访问而退出 101；改用已有断言及访问器，未新增依赖或删除原断言。第二次 scoped just fix 退出 0，fmt 退出 0。第二次 scoped fix 发生在还原无关样式变更之前；无关自动修改后来已还原。这些记录不构成最终整树的 strict Clippy 或产品验收。

原生测试命令固定为：

```text
just test -p codex-hepta-agentd --lib --locked --cargo-profile ci-test -E 'test(shared_terminal_runtime_tests)' --nocapture --retries 0
```

原计划运行八项指定测试。两次调用的实际结果均为编译期间取消：

| 调用 | 运行服务终态 | 实际测试执行 | 发布结果 |
| --- | --- | --- | --- |
| 首次 | cancelled=true，exit_code=-15，timed_out=false，automatic_retry=false | 未进入测试，无运行时 PASS/FAIL | 未提交或推送候选 |
| 独立恢复调用 | cancelled=true，exit_code=-15，timed_out=false，automatic_retry=false | 仍停在依赖编译，无运行时 PASS/FAIL | 未提交或推送候选 |

两次输出均已标为 complete。没有把编译日志或 configured --retries 0 解释为八项通过，也没有把第二次调用隐藏成首次执行的一部分。当前取消记录未给出可确认的发起者及原因；没有根据缺失字段推断为超时、用户取消或环境自动取消。第二次还发生了依赖重新编译，不能声称完整复用热缓存，缓存失效原因未确定。

本轮没有启动第三次编译，没有改变预算或测试选择器，也没有用旧二进制替代当前源码验证。候选补丁及失败、取消、修正和来源记录保留在私有证据包；其原生验证与发布资格为未完成。普通部署 bootstrap、真实模型训练评价及 Chain/Hepta 联合执行均未因此关闭。

## 11. 剩余 blocker 和关闭条件

| 优先级 | blocker | 关闭所需结果 | 当前判断 |
| --- | --- | --- | --- |
| P0 | 统一来源 | 核对必要独有增量、固定候选树、满足受保护主线检查 | main/功能分支分离，baseline 失败 |
| P0 | 当前源码与历史证据对应 | 根据实际变更建立新对应及必要运行，不改旧 expected 过关 | 干净基线已有漂移，REFUSE 保留 |
| P0 | 普通学习 caller | 原部署装配同一 Owner，串联 task/operation 的训练、评价、选择、安装、不同任务使用和结算 | bootstrap/iteration caller 未验收 |
| P0 | 完整真实模型 PN3 | 冻结多 Cell profile/预算，三轮含源丢失、原 Owner 安装及下一任务读回 | 410-byte 桥接不足 |
| P0 | 未知效果恢复 | 原 operation 查询候选、丢回复恢复、旧未知计算请求协调 | 仍有未闭合项 |
| P1 | PN5 | 三个独立完整副本、72h、源及一个 provider 丢失后取回/预算内修复 | 无完整独立网络资格 |
| P1 | 可移植性能 | 同源同负载两平台、全部失败/成本、尾延迟样本 | 差额已定位到 checkpoint wrapper 与 commit 两个窗口，因果与收益未解 |
| P1 | 学习与经济 | 独立未来任务、完整组合强基线、同预算、NoUpdate/实际使用成本 | tabular/固定评价不足 |
| P1 | 全链 PQ 功能接入 | 实际信任路径的标准实现、迁移与互操作回执 | 整体资格 false |
| P2 | 结构性吞吐 | 固定来源/语义后比较传播分离、缓存、布局/调度 | 可实验方向，非已测收益 |

依赖顺序：统一来源/普通 caller → 真实模型 PN3 → 独立长期 PN5 → 同负载性能和经济比较。每项应交付源码、原命令、预算、失败分母及回执。独立管理员、真实模型和 72h 存续不能由 fixture 或合成模型替代。

## 12. 工作和交付边界

本轮没有创建每小时自动续研，没有用空转长实验凑时长，没有提升生产激活或资格。已实际完成源码/文档审阅、正常增量开发、容量/调度推导、Colab 运行及存储观察。

不声称已经持续工作 20 小时，不声称全部 blocker 闭合。临时执行环境离线时，第一次独立文件上传返回连接错误，未产生 Library 保存回执；环境恢复后，重新整理的证据检查点已成功保存到 Library，并核对了保存版本和本地文件哈希。已保全可取得的原云端源码/输入/输出及存储原记录；恢复包与此前暂存包分别记录身份，没有冒充原包字节。未恢复的旧材料按 §7.1、§7.2 明确保留证据缺口。

本报告由已核验来源和执行事实重新整理，不冒充失联工作区旧报告的相同字节版本。仓库仅保存脱敏审计文字和来源引用，不嵌入私有 trace、主机路径、账号、云任务回执或私有源码摘录。历史私有运行材料仍按原来源保留。

## 来源

[S1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/config/pon/module-maturity-v1.json
[S2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/modules/README.md
[S3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[S6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md
[S7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/development/specs/pon/CELL_RETENTION_V1.md
[S8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/trillionnium/crates/trnm-crypto-primitives/Cargo.toml
[S9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/config/pon/post-quantum-transition-v1.json
[S10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/22221d7b09148d8a1a145f853d28135c086acbc7/docs/development/specs/pon/CELL_STORAGE_CAPACITY_V2.md
[S11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/22221d7b09148d8a1a145f853d28135c086acbc7/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs
[S12]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/modules/M09_DATA_AVAILABILITY_TECHNICAL_SPEC_V1.md
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/config.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/intuition_policy.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/runtime.rs
[R1]: https://www.bittorrent.org/beps/bep_0052.html
[R2]: https://www.bittorrent.org/beps/bep_0005.html
[R3]: https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal
[R4]: https://www.usenix.org/conference/atc20/presentation/li-chenxing
[R5]: https://discovery.ucl.ac.uk/id/eprint/10172331/
[R6]: https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html
[R7]: https://leboudec.github.io/netcal/
[R8]: https://csrc.nist.gov/pubs/fips/203/final
[R9]: https://csrc.nist.gov/pubs/fips/204/final
[R10]: https://csrc.nist.gov/pubs/fips/205/final
[R11]: https://developers.googleblog.com/en/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/

[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/shared_terminal_cell.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs
[S18]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/config/pon/performance-six-axis-v1.json
[S19]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/modules/M08_FINALITY_RECOVERY_TECHNICAL_SPEC_V1.md
[S20]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9dfb260cdc75f52349c7735296906bc46f695d33/docs/modules/M15_NODE_RELEASE_TECHNICAL_SPEC_V1.md
