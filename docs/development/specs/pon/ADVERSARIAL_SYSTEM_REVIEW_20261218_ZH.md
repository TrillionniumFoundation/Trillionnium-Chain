# Trillionnium-Chain 全系统审计与实施判定：2026-12-18

## 结论

**项目已经具备相当完整的候选原生组件，但还不能作为无许可、抗量子、生产可用的 Hepta 自动进化最终层。** 可以保留其作为账本、模型发布、结算与局部使用授权之间的集成基础继续开发；不能把一个工作证明、一份模型内容哈希、一次本地训练或一次签名通过合并称为完整智能系统已经完成。

本报告从属于[唯一开发计划](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)，并与三个专项记录共同阅读：

- [联合共识当前源码 V2 审阅](JOINT_CURRENT_SOURCE_REVIEW_20261218.md)。
- [Hepta 与 Cell 当前组合审阅](HEPTA_CELL_CURRENT_REVIEW_20261218.md)。
- [RISC Zero 公告与声明清单复核](../../../security/RISC0_ADVISORY_REVIEW_20261218.md)。

这四份记录不是新的开发主计划。源码标识、失败记录、已有资格 owner 和历史证据继续保留；所有 production activation、whole-chain PQ、full learning iteration 与 release-ready 资格都没有提升。

## 1. 基线、覆盖与证据解释

### 1.1 最新主分支与实际开发前沿不同

| 对象 | 本次冻结的基线 | 解释 |
| --- | --- | --- |
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 2026-11-15 的整合版本，不代表全部最新开发 |
| Chain 本轮原生执行基线 | `523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b` | `feature/chain-hia-native`；现有集成 PR #949；后续并发增量见 1.3 |
| Hepta main | `1c9bba2f4add855f5f47bde99d340bad3b7ab731` | 本次集成审查所读的最新 Hepta；旧 `215ae819...` 结果不转授此组合 |

本次 GitHub API 观察共 212 个 branch、153 个 open PR。不要把包含 issue 的 `open_issues_count=173` 写成 PR 数量。冻结前沿的 59 个 Actions run 在所读快照中为 51 queued、8 pending，没有完成结论；这些状态不能记为通过，也不能仅凭排队推断账户、计费或 runner 的具体故障。

Git 全树枚举到 52,068 个条目，主要包括 evidence 34,660、hia 11,472、formal 2,593、trillionnium 1,802、scripts 704、docs 379。原生 workspace 有 29 个 package、1,698 个 Rust 文件，约 727,246 行。这是规模和路径覆盖，不是逐行证明所有源码正确。审查集中在真实共识入口、完整验证和提交、恢复、PQ 授权、Cell 分发与加载、Hepta 最终消费、资格门禁及证据归属；本轮没有把全部历史构建和跨平台 suite 重新执行一遍。

工作区在首次 native build 时发生 `ENOSPC`，随后执行器工作目录被重建。第一次 build 没有执行测试，原临时日志丢失；其失败作为会话观察保留。恢复同一 SHA 后重新取得源码、重做补丁和有选择的验证，以下“本次通过”均以恢复后的新日志为据。不能把丢失日志描述为仍在本地，也不能把失败尝试算作已验证。

### 1.2 四种状态必须分开

| 状态 | 本报告中的含义 |
| --- | --- |
| 已实现 | 真实生产候选源码或显式研究组件存在，消费者和调用边界可定位 |
| 本次已验证 | 在本文基线及明确工作树增量上实际运行，保留命令、返回码、输入摘要和原始输出 |
| 条件可行 | 数学或设计在列出的假设成立时可行，尚未完成系统实例化 |
| OPEN / HOLD | 还缺证明、参数、当前组合实验、运维或独立验收，不能用前述状态替代 |

不提供“完成 90%”之类没有分母和验收权重的数字。`config/pon/module-maturity-v1.json` 的 18 个模块记录已有文档、组件和可执行契约，同时全部仍有 `native_product_integrated=false`、`independent_accepted=false`。这些是项目自己的成熟度声明，需要与源码及实际测试一起看；既不意味着没有实现，也不意味着产品只差发布。

### 1.3 交付期间的并发开发、恢复与验证归属

前两笔审计增量 `686280f0a8192d657eeb6c7d3b29471f2b0cc665`、`427c6f17805d72400f48baff87752f987c125086` 已正常推送。第三笔本地审计修复 `9accfe7a989f23aa47ed1a9cb490037da01920c8` 与随后实读的远端 `f8b26a32b3767600c15be1167bf76b5dc7eb4a04` 同以 `427c6f17` 为父，不能覆盖其一。

`f8b26a32` 带入 V40 HIA dispatch、V41 payment 组件、显式非默认 carrier、V40 当前消费者路线及 joint-current-source V3。随后实读的后继 `5e5fe2404fe344e21b30c90c4477924b62e5d4a3` 又增加非默认 V41 payment 的 M12/Node 接线、独立 V42 settlement producer 和显式 current-source V4。其计划记录了 selected payment M12、原始方法比较及较早 exact-a40 默认 Node 完整 suite 的观察；本轮只审阅这些来源记录，没有把它们算入本轮实际执行。较早默认源码的通过不等于新增 payment、settlement 或全部 15 个当前 feature contexts 已通过；完整当前消费者、跨目标和全局迁移资格仍独立开放。587 的原失败及其诊断缺件也没有被这些不同输入的记录抹去。

本地 V3 合并曾完成 2,791 个固定源码字节检查及 68 项控制；随后 V4 控制实际通过 78/78，`--check` 返回 0/HOLD、`--require-qualified` 返回 3，CI 精确命令控制通过。执行器随后离线，临时源码目录丢失；工作区证据、原始日志及三个 Git bundle 仍保留。最后一次 V4 corpus 刷新没有得到执行确认，未被重标为通过。恢复使用校验过的 `9accfe7a` bundle，在 `5e5fe240` 上重放相同审计补丁，并重新检查最终 current corpus 和提交边界；原有失败和未确认记录均保留。

V1/V2/V3 历史选择器继续保留；当前 V4 的源码一致性通过仍只意味着 HOLD，不会关闭联合安全义务。本轮 `523f1bf1` 原生性能数字也不能直接授予改变了 runtime/features 的新提交。下文各观察以原命令的源码 SHA 和记录时间为准；本节没有追加新的原生性能测量，所有模块成熟度、共识激活与整体抗量子资格继续由各自原 owner 判断。

### 1.4 dca41bf0 发布点的历史状态

截至本节的发布点，已正常发布 `4b6af388`、`b84fd5dd`、`8eafe632`、`dca41bf0` 四笔后继；前述冻结基线仍描述其各自观察，不能改名成为后继源码的运行结果。当前新 Release V5 在同一 V7/V41 图上保留完整原 Release gate，七份新源码和十项实际源控制见[专门证据](../../../../evidence/release-current-graph-v5-20261218/README.md)。原 V41 文档/输入域 65 项在 `8eafe632` 通过，但原生 Release、Worker、Witness 和 M12/Node 全 contexts 都有各自完整执行义务。四个旧 V4 控制的完整源码已和真实 `61e9e731` 生产者核对，本轮尚未运行其历史 suite。

GR43 的独立 HIA producer 和原方法比较已经存在；当前 Cargo feature 与完整消费者 CI 尚未接通。31 contexts 是待实现、待执行的验收范围，不能把它写成现有测试全绿。较早 V41 的 15 contexts 即使通过，也不能替代历史 full libraries、verify59、payment40 及后继源码的独立消费者 owner。

RISC0 当前候选已迁移到 3.2.0，并实际通过四项 profile、十项原关系、locked 309 节点、严格 Clippy、fmt 和 release 构建；[当前迁移记录](../../../security/RISC0_MIGRATION_CURRENT_V3_20261218.md)与[原始构建输出](../../../../evidence/pon-w1-risc0-current-v3-20261218/README.md)保留成功和此前失败。在该构建记录首次发布时，完整新 proof 与独立 verifier 尚待执行；它们的后续结果见 1.5。guest 构建谱系及原迁移 owner 仍独立开放，不能用构建成功替代。

最新 Hepta 读取固定为 `009f20254945e6a3b7220c9f43a22a0522d35940`。标准 worker 仍是 native-app-server 入口；SharedTerminal runtime、同一 learning writer 和模型提供者尚未由标准启动装配贯通。Chain 的旧 cell-v2 调用不能因改标签成为当前集成。真实 SmolLM 权重在 ai395 已恢复完整 269,060,552 字节及 SHA；ROG 的当前依赖和权重准备是另一份观察，尚未完成 forward。模型文件恢复、同一 task/version 的后续消费及学习收益分别验收。

新增 delivered-pacer 映射和 clipped 资源包络给出了明确的条件概率界、buffer 优化与 deficit 反解，并保留精确有限检查及独立数学审阅。原十三项联合义务和十八个未知环境参数未由这些条件结果关闭，见[交付 pacer 证据](../../../../evidence/pon-delivered-pacer-20261218/README.md)。所有生产、全链 PQ、完整学习迭代与独立接受标识仍为 false/HOLD。

### 1.5 完整新证明与独立验证已经取得正向证据

原 RISC0 3.2.0 正常 proof job 已成功生成 256,990 字节的新 succinct/Poseidon2 receipt，随后独立进程对完整 journal、外部 header/artifact commitments、work ID、原 image 与当前 control root/parameters 共同验证并退出 0。两份权威终态、实际 receipt、全部原始输出及 120 文件前后身份见[新证明证据](../../../../evidence/pon-w1-risc0-current-v3-20261218/fresh-proof-c1/README.md)。这关闭了此前“只有新配置和构建、没有新完整证明及独立正向验证”的缺口。

| RISC0 迁移依赖 | 本次状态 |
| --- | --- |
| 3.2.0 编译配置、完整新 proof、独立正向验证 | 本次实际通过，固定原完整输入与新参数 |
| 实际 Node／M12 当前版本消费者 | 新版本化单元正在独立编译、验证；本证据未授予其资格 |
| 原 funded generation、intent-once、deadline、恢复、结算与支付 | OPEN；该独立 proof 不能追认成尚未开始的新 owner generation |
| guest 源码重建、任意输入上的源／二进制关系、不可替换执行 | OPEN；保留已核对的历史谱系与当前路径观察 |
| 全部成本、联合安全、全链 PQ、独立生产接受 | OPEN；没有修改准入标识 |

本次 prove 调用耗时约 4,753.89 秒，独立进程内部 decode/public/crypto 验证为 10.714414 毫秒、该子进程墙钟为 11.795325 毫秒。只有一次 proof 和一次独立正向验证，不能据此倒算共识 TPS、p99 或持续诚实进展下界。原程序未保存新 segment/cycle 统计；最终 systemd 单元已回收，CPU／peak 总量不可用，实际资源边界不能当作用量。下一次必要的原 owner generation 应同时保留这些分项。

复核原始构建 stdout 还纠正了一处版本归属错误：该 release binary 实际由 **Rust/Cargo 1.95.0** 构建，旧文档的 1.100.0 是机器另一已安装工具链的错误归属。原日志保持不变，迁移文档、构建说明及唯一计划已同步纠正。

### 1.6 合并远端当前消费者进展，保留两条执行身份

新证明准备推送时，正常 parent 检查观察到远端已推进为 `52d661b8b79ccd3757976da19b8760100460d9a0`，因而拒绝覆盖。该后继保留 `dca41bf0`，并有 238 条路径差分，包括 GR42/43/44 消费接线、四个 feature 轴的 31-context 当前路线、Witness V3、Worker V12 与独立 Release V6。上述增量与本次完整新证明现已在同一候选源码中合并；corpus 和唯一计划保留两边内容，没有重命名历史执行结果。

远端提交的[集成记录](../../../../evidence/current-release-worker-routes-20261218/README.md)报告 119 项源控制、原 CI 合同及 600 文件执行区间；[V44 记录](../../../../evidence/generation-readback-v44-20261218/README.md)区分 selected carrier 执行、完整历史库与待执行的当前全库。它们都明确保留当前 M12／Node 全库、全部 31 contexts 及 Worker／Release 原生执行义务。本审阅不能将源控制通过写成完整 native qualification，也不能继续把 1.4 的“尚未接线”当作当前实现状态。

本次 RISC0 证据仍绑定其原冻结 120 文件与实际编译 binary。后继消费者已变化，因此新版本消费者必须在最新对应源码上另行建立完整执行、feature、依赖和时间区间证据。当前测试与独立历史测试按各自真实 owner 继续验收；所有 production、whole-chain PQ 和完整学习接受标识保持不变。

## 2. 技术开发文档是否足够

答案是：**存在详细技术文档，问题主要是当前证据与版本管理，而不是没有架构说明。** 唯一计划超过两万行，另有 protocol/details、formal、development/specs、security、portability inventory、current source corpus 和大量 executable contracts。内容已经覆盖工作原语、fork choice、状态执行、恢复、PQ、模型发布、保留、加载、资源预算和跨仓装配。

但长期附录积累产生三种维护成本：同一问题分布在多个日期；历史通过与最新源码容易混淆；声明范围、固定源码清单和新的 feature/dependency closure 会漂移。本次修复的 joint-current-source V1 正是可复验例子：23 个 pin 中两个已过期，使原 CI 命令在当前 lockfile 上拒绝。

应在唯一计划维护一张简短的当前矩阵：目标、唯一实现 owner、当前输入 SHA、最新实际执行、未闭合条件、下一条闭合证据。详细历史仍保留，旧资格不原地重标。根 README 的空文件是现有仓库规则并受 checker 约束，本次没有擅自改成第二入口或删除该约束。

## 3. 实际完成度与 Hepta 最终层

| 能力 | 当前真实状态 | 产品验收缺口 |
| --- | --- | --- |
| 原生 PoN 工作关系 | N64/R8 的完整工作验证、私有 VerifiedWork 和确定性关系存在 | 所有合法策略成本、量子资源比较及效用映射未证明 |
| fork choice 与持久状态 | 原生 chainwork、祖先 DAA/MTP、M06、SQLite commit/recovery 存在 | 当前组合的长期多节点安全、活性和恢复能力未资格化 |
| Cell 内容分发 | CAS、BEP52、整版 manifest、并行 fetch、typed load 存在；本次两源正向测试通过 | 公共发现、独立故障域的长期持有与修复、超大模型组合未闭合 |
| 学习/演化 | Hepta 有真实 freeze/train/publish/load/predict 与有界统计合并组件 | 最新 Chain→Hepta 全闭环、普通下一任务采用和有效收益未证明 |
| PQ 组件 | 原生 ML-DSA、双家族 root、显式 hybrid TLS 候选存在 | 全部授权消费者、具体实现、生命周期、proof 与 quantum work 未共同闭合 |
| HIA | 已有实质 HIA 原生组件和 feature 路径 | 默认 Rust 及受保护历史 HIA closure 仍存在，不能称全量原生替换完毕 |
| 发布 | 已有集成候选与门禁 | public testnet / release / production activation 仍为 false |

`config/consensus-mainline.json` 保留 `work_profile_qualified=false`、`active_consensus_implementation=null`、`production_candidate=false` 等标识。实际 development node 代码存在；这些 false 标记描述完整被接纳的运行资格，不应被误读为不存在任何运行代码。

### 3.1 共识可以负责哪些事实

合理的最终层负责对任务、模型版本、内容根、验证政策、采用/拒绝事件、结算和撤销做一致记录。它可以约束“某个授权主体在某个 epoch 对某个精确内容作出了什么决定”。它不能仅凭排序证明模型更聪明、训练数据合法、某个指标不会被过拟合，或任意合法 Cell 的组合仍然有用。

目前 `scripts/cell_learning_iteration_join.py` 明确保留 `full_learning_iteration_completed=false`、`learning_signatures_verified=false`、`real_model_training_verified=false`、`physical_installation_accepted=false`、`settlement_verified=false`、`hepta_final_use_accepted=false`。join 的结构绑定通过不等于这些事件实际发生。

完整最小闭环应让同一任务身份贯穿：冻结训练与评估合同 → 真实训练/编辑 → 产物内容身份 → 独立评估与采用/NoUpdate 决定 → 持久版本选择 → 全版可用与加载 → 原 owner 的 FinalUse → 普通下一任务真实消费 → 结算与恢复。旧 owner、旧 generation、重放结果、单独生成的一份成功 DTO，均不能替代最新组合的这条因果链。

### 3.2 去中心化训练的研究边界

确定性计算正确、统计泛化收益、全局效用、抗 Sybil 成本和共识权重是不同命题。一个矩阵关系的正确性验证并不能验证一项开放式训练结果更好；多个签名只能证明签名者同意某个声明。devnet 的 2-of-3 evaluation signer profile 明确是 attested development profile，不能称无许可效用裁决。

对异构 Cell，先固定模型状态、tokenizer/encoder/router、任务分布、评估预算、采用规则和费用承担者，再研究可组合的更新。Hepta 的冻结语义下充分统计量合并是有界具体结果，不等同于任意 Transformer、MoE 权重的交换律或持续更新正确性。独立 holdout、重复产物去重、评估者相关性、失败成本与有害更新回退必须进入同一政策。

### 3.3 已定位到具体入口和版本错配

继续沿普通调用入口追踪后，HC-01 已从笼统的“缺闭环证据”落实到可检查的实现边界。Chain 完整 Cell handoff 调用原固定 ELF 的 `--host-format cell-v2 --host-config ... --host-config-sha256 ...`；Hepta main `1c9bba2f` 的标准 Agentd/worker parser 不接受这组参数，标准启动也没有安装已经存在的 SharedTerminal learning bootstrap/caller。真实 tabular 训练接口、LoRA 训练产物、独立选择、signed CURRENT 和 FinalUse 各有实现，但尚未由同次任务的普通入口贯通。

沿 Chain 原文档又找到了真实历史接收端：Hepta `b93b7c3fc58d088baad281389547264894e864ef`，以及仍保留它的 `fix/hepta-pn-cell-closure-20261031`，实读 head 为 `4c93a641945044f904a656cbf1d23e358a074d52`。这条开发线与当前 main 是 diverged，不是已经合入后被删除。该分支的 nested owner decoder 接受 `hepta-smollm-cognitive-host-v1`，当前 Chain loader 要求 `host-v2`，所以直接替换旧 binary 仍不构成当前兼容。下一项工程工作应明确归并哪个 source/binary/schema，并在原 owner 上验证完整调用链，不能仅改版本字符串或把旧资格转给新组合。

NoUpdate 可以保留原 bundle，但仍须真实 selection/currentness 与不同 run 的 `RetainedModelNextUse`，不需要虚构 successor。原 issuer、writer lease、撤销状态与部署配置是否存在未在本次现场检查；输入尚未取得和源码未接入是两种不同缺口。39 条精确源码及历史分支证据、三个原 harness 的限定范围见 [Hepta 专项第 8 节](HEPTA_CELL_CURRENT_REVIEW_20261218.md#8-最新固定-pair-的最早可执行阻断)。三个不同 task 的组件 PASS 不能相加为一次完整闭环。

## 4. PoN 共识的正确性、安全条件与激励

### 4.1 值得保留的真实实现

`trnm-pon-node/src/consensus.rs` 使用 512-bit 累计 work，按 `floor(2^256/(T+1))` 计算 required work，拒绝零 target，并从选定 parent 的真实祖先导出 DAA 和 MTP。`store/growth/recovery.rs` 在完整 W1、M06 和状态核对后提交，只接受严格更高的累计工作；相同累计工作保留 incumbent。不能仅信任远端自报的 chainwork。

确认条件同时要求 tip 与 inclusion 的 successor depth 至少 6，及两者 chainwork 差至少为 inclusion 所需 work 的 6 倍；两个差值均排除 inclusion 自身。实际接口仍返回 `finalized=false`、`execution_authority=false`。因此“六确认”在这里是明确政策条件，尚不是已校准的永久最终性概率。

### 4.2 固定工作并不自动成为有效学习

`trnm-crypto-primitives/src/pon_work.rs` 固定 `N=64`、`R=8`、`q=4294967291`，wire proof 为 49,188 B。R 是分块/低秩维度，不是八轮训练。完整成功的 scalar reference 核验包含：

\[
N^3+6N^2R=458\,752
\]

个矩阵操作数乘积项。这是静态实现计数，未计全部哈希、内存、模运算和运行开销，也不是最优对手成本下界。

同一个 `PreparedTask` 可在不同 challenge 中复用固定的 AB。对 M 个完整 challenge，现有参考 producer 的矩阵乘积项计数是：

\[
N^3+M(N^3+2N^2R),
\]

而不同的固定 AB 结果仍只有一个。因而应分别计量 nonce/work 产出、不同任务的有效结果和被独立评估接受的模型收益；重复工作不能按 M 次新训练效果记账。此前的固定任务计数与证明已在仓库存在，本次重新核对，不将其记为新发现。

### 4.3 全局安全仍为 OPEN

联合合同保留 13 项 open obligations：native-to-model、所有合法策略成本、相关初态、time/target/credit、混合资源标定、动态参与、完整交付、诚实进展尾界、对手 credit 尾界、common prefix、chain growth、chain quality、lifetime composition。18 个环境/安全参数未定，固定成本合同的 16 个点仍 unknown。

这不是补几条单元测试就能诚实关闭的列表。必须证明代码语义与数学模型的一致性，给出统一资源模型与完整输入分布，然后把可用性、队列、完整验证和状态准备计入有效交付。链增长不直接推出某个普通业务会及时被包含；credit 比例也不等于区块数或训练收益比例。

原有限噪声研究已经区分了小 tile 与全矩阵。64×8 乘 8×64 的全矩阵噪声输出最多有 q^1024 个，而均匀 64×64 矩阵有 q^4096 个；由支持集直接得总变差距离至少 `1-q^-3072`。这不构成具体攻击，也不推翻明确允许相关低秩噪声的假设；它说明不能用约 2.33e-10 的固定 tile 边缘距离冒充联合、适应性、全 transcript 的安全损失。

本轮随后完成了[矩形乘积噪声的精确推导](FINITE_WORK_PROFILE_RECTANGULAR_NOISE_V1.md)。设 q≥2 为素数幂、m,n≥1、0≤r≤min(m,n)；对于独立均匀的 `m×r` 与 `r×n` 有限域矩阵，支持集内最小点概率来自秩 r，精确因子数为 `|GL_r|`。因此总变差等于均匀分布落在支持集外的概率，当且仅当 `q^((m-r)(n-r))*product(j=1..r)(1-q^-j)>=1`。当前 N64/R8 抽象分布满足此条件，`1-TV` 的精确支持比例为 `q^-4096*sum(k=0..8)N_64,64(k)`，主阶为 `q^-3136`，约 `1.09113054559×10^-30209`；原有较松下界继续成立。

分层精确计数实际检查 2,680 个参数组；另一方法显式枚举 13 组、619,265 对因子，构造输出直方图，公共结果全部精确一致。独立读回与证明审查又核对 175 项，未重跑实验。两种构造仍共享部分闭式断言，不能宣称所有假设或执行主体独立。完整结果和原始收据见[数学证据](../../../../evidence/rectangular-noise-20261218/README.md)。这个定理要求完整因子独立均匀；它不覆盖被挑选的 winning nonce、确定性 SHA 展开、适应性观察、成本下界、量子安全或完整 PoN 安全，未关闭联合共识资格。

### 4.4 防御审阅边界

| 风险类别 | 已有边界 | 需要的剩余证据 |
| --- | --- | --- |
| 虚假计算与错误内容 | 完整工作 replay、规范编码、内容哈希与 typed contract | 准确输入来源、任务价值、完整效用评估和真实消费者绑定 |
| 身份与共识权重集中 | 明确 development signer 与工作条件 | 无许可参与、资源有效份额、动态进入退出及评估者独立性 |
| 验证与通信成本 | 有界输入、累计预算、deadline、admission 及并发上限 | 真实正常业务的服务保障、全进程隔离、完整成本和恢复放大 |
| 模型污染与选择过拟合 | 精确版本/模型合同、授权和部分评估 owner | 独立数据、跨任务检验、可解释采用/NoUpdate、后继任务收益 |
| 重放、回滚、撤销 | 原 owner、epoch、持久消费/撤销语义存在 | 最新组合的 restart/reorg 和跨服务闭环，不回退本地已消费历史 |
| 长期持有与奖励 | 内容、retention、结算组件及拒绝条件存在 | 独立故障域、持续保管、修复责任、去重计费与激励兼容性 |

本次只进行防御性的源码、版本、性质审阅与正常本地测试，没有提供漏洞利用方法，也未对在线节点实施攻击。此前 default16 ingress 实验被自动安全审查拒绝的历史记录继续保留；本次没有换一个入口重试。其端到端成本/服务保障仍为 `OPEN_REVIEW_BLOCKED`。

## 5. 吞吐量：现有证据与具体瓶颈

### 5.1 四个指标不能互相替代

1. **账本吞吐**：完整验证并持久成为 canonical 状态的交易/秒，以及确认延迟。
2. **计算吞吐**：完整验证的 proof/秒、去重后的有用任务结果/秒。
3. **模型数据吞吐**：整版已验证 goodput、冷启动到首个正确输出、缓存命中和增量更新字节。
4. **有效学习吞吐**：经过完整采用政策后单位时间的独立收益及全部成本，包括失败、NoUpdate、重传、回滚和评估。

devnet 的 256 tx/block 与 10 秒 target spacing 给出 25.6 tx/s 的名义节拍算术。这不是实测 sustained TPS，也不是所有未来配置的硬上限。`trnm-bench` 中调度分组的速度不是链确认吞吐；不能用一次本地 hash、签名或 grouping 基准代表系统性能。

### 5.2 当前可定位的瓶颈

**确认查询。** `store/growth/confirmation.rs` 已经在一批中共享一次祖先遍历，并对不同 requested block 去重；仍须沿 selected tip 到 genesis，且为每个不同请求 body 重做完整 W1/M06。单批复杂度约为 `O(H+B(C_W1+C_M06))`。可以研究绑定 storage epoch、active generation 和父状态的认证增量索引与快照缓存，但必须保留冷审计、当前时钟、重组和并发 writer 检查。

**写事务。** recovery 路径在 `BEGIN IMMEDIATE` 内执行 M06，写锁占用限制并发。可研究固定父快照上的不可变执行计划，再在短事务中做 generation/parent/state 比较和提交。这个改变需要重新证明并发和 crash recovery，不是简单移走校验。

**权重网络窗口。** 默认串行路径一次 16 KiB request 的理想上界约为 `16 KiB/RTT`；已有 parallel 路径可扩大窗口。以 p 个有效 peer、每 peer w 个请求为例，未受其他瓶颈约束的窗口上界为 `p*w*16 KiB/RTT`。这只说明 RTT 与 outstanding bytes 的关系，不是 WAN 实测；带宽、CPU、校验、CAS 写入和受限预算会进一步降低结果。已有 release parallel wrapper 位于子模块，初步“缺 wrapper”的判断经审查已撤回。

**PQ 成本。** 低频 root quorum 原始四签名共 68,838 B，轮换加六份 successor possession 签名合计 172,095 B，尚不含 framing。不能在每个 Cell chunk 重做 root quorum；应在授权版本边界验证后，对块做原始内容验证，复用受绑定的授权状态。现有设计已有这种分层方向。

**整体上限。** 对同一种明确完成操作，持续吞吐受网络字节预算/完整传播字节、验证产能/单操作成本、持久化产能/写放大和计算/评估产能中的最小者约束。并行化只有在不增大其他瓶颈或丢失 currentness、预算与恢复边界时才提高真实完成吞吐。

### 5.3 本次真实正常路径验证

恢复后的当前 workspace 执行原有 `complementary_partial_sources_complete_release_and_all_typed_outputs`，1 个 test 通过，test body 2.79 秒；含首次编译 wall time 121.074481 秒。输入为原有 8 MiB+252 B tensor fixture，两个互补 CAS、真实 loopback TCP、整版 readback、同一个 owner 的 cold/warm 累计预算、双端 wire 对账和全部 F32 输出验证。1,802 个 workspace 文件的执行前后 SHA-256 不变。

随后执行仓库原有固定六组 `partial_release_observer`，使用未修改的 release profile，build jobs=2、incremental disabled。两个 tensor payload 为 8 MiB+252 B 和 16 MiB+252 B，每种大小观察三次，按原先规定交替顺序执行。**6 cases、12 phases 全部 PASS**；每一 cold/warm phase 都完成整版 readback、typed admission/compute、全部输出核对，且两端 wire 计数相符。下面的 goodput 分母是对应 phase 的完整 wall time，包含获取、整版读取验证、admission 和 typed compute，绝不是裸 TCP 速率，也不是从上面的 2.79 秒 correctness test 倒算所得。

| 当前 release 观测 | Cold：空 consumer CAS | Warm：同一 CAS、owner 和 deadline |
| --- | ---: | ---: |
| 完成 phase 数 | 6 | 6 |
| 核验完整 release 字节合计 | 75,499,704 B | 75,499,704 B |
| phase wall time 合计 | 3.810721854 s | 3.101305244 s |
| 总字节 / 总时间 goodput | **18.89461665 MiB/s** | **23.21671778 MiB/s** |
| 核对的输出元素合计 | 18,868,590 | 18,868,590 |
| 新增接收网络字节 | 75,569,856 B | 0 B |
| 新增发送网络字节 | 82,764 B | 0 B |
| 新建连接数 | 30 | 0 |

包含编译与六组观测的整个命令耗时 **324.422079831 s**，返回 0；这不是 phase 时延。执行收据再次记录 1,802 个 workspace 输入文件前后不变。原始 JSONL 的 SHA-256 为 `c479360a93bed0ef381fa26028d6f11552add6bc07086e8238a695d66ce8b937`；对应文件为 `partial-release-observer.jsonl`、`partial-release-observer-result.json`、`partial-release-observer-summary.json` 和 `partial-release-observer-phases.csv`。独立读回 CSV 后按 phase 重加字节、时间、输出数和 wire 计数，再重算 pooled goodput，与摘要全部一致；原始 JSONL 摘要与执行收据也一致。这是对已有观测的核对，没有再运行一次实验。

本次使用真实 loopback TCP、分开的 SQLite CAS 和两个互补数据源；同一机器、同一进程中执行，source 页面因 fixture 创建而已暖，所谓 cold 仅表示 consumer CAS 为空。warm 使用新的 resident pool，并在 source 线程退出后执行，无新增网络流量，但仍进行完整读取与输出验证。这是合成 affine-F32 模型的正常数据路径，未验证独立运营者、WAN、长期可用性、模型效用、CURRENT 或 FinalUse。每种 payload 仅三个观测，没有 p99 或尾界置信度结论。

历史 `53b8a443...` 加 32-path patch 的 cold 34.790529 MiB/s、warm 89.682988 MiB/s 仍属于那个历史输入。本次值较低的观察完整保留；环境、版本和执行负载未做配对控制，不能据此认定代码性能回退，也不能将任一组数字作为公网性能承诺。

## 6. BT 式分布式模型存储

### 6.1 方向可行，且已有实质实现

BEP52 的文件树、SHA-256 Merkle 内容身份，与项目已有 CAS、TCM1、TCV1、release plan、tensor contract 和 typed loader 相适配。整版模型应由不可变版本 manifest 承诺所有 Cell、依赖和运行合同；磁力链接/DHT 用于发现提供者，完整内容验证决定是否接纳字节，发布签名和当前授权决定是否允许使用。

节点只保存部分 Cell 也能共同构成一个完整版本，但“所有节点文件并集包含模型”弱于“任意请求者在 deadline 内能获取并正确运行该版本”。后者还需要可达性、足够独立副本/纠删码、修复、版本保护、容量、带宽、明确运行依赖和授权。

当前 DHT 是受限 BEP5 `get_peers`/BEP43 read-only 客户端，不 announce，不是完整公共 DHT 节点。最多 8 次查询和 32 个 peer hints；20-byte routing key 仅用于定位，完整 32-byte infohash 仍需最终验证。地址提示不授予发布者身份或保留资格。

### 6.2 当前容量必须按 profile 报告

| profile | 当前限制 | 含义 |
| --- | --- | --- |
| 单 TCM1 Cell | 最大 64 GiB、16,384 chunks；chunk 最大 4 MiB | 单个内容单元的格式预算 |
| TCV1 | metadata 最大 8 MiB、最多 512 manifests | 格式本身无统一的 16 GiB payload 常量 |
| 单 BEP52 complete release V2 | payload 总量 16 GiB、4,096 原始 chunks | 一次完整 release 操作预算 |
| 单 CRR2 paged retained plan | whole-plan canonical union 最多 4,096 chunks | 分页降低工作集，没有扩大总预算；4 MiB/chunk 对应至多 16 GiB |
| Node grouped_v3 | 全 plan 最多 128 chunks、128 manifests | 更窄的当前 profile |
| 单 TCR1 arena | 最大 64 GiB、4,096 历史义务身份 | arena 容量与持久义务边界 |
| TCA3 多版本 | 128 个历史版本身份、16 个受保护版本 | 退休不会恢复历史身份容量 |

因此不能概括为“整个项目最大模型只能 16 GiB”，也不能说“有分页，所以已经支持任意大小模型”。多根、多 arena、量化格式、MoE/expert ABI 和跨版本联合装配仍需要具体实现及整版使用验证。当前 dense typed profile 主要支持 F32/F16/BF16，rank 不超过 8，不等于通用 INT4 大模型加载器。

### 6.3 更新和版本一致性

推荐不可变内容发布、独立版本 manifest、原子选择一个可用 generation；下载和验证全部必需对象后才改变采用状态。旧版本继续受本地使用、rollback、retention 与结算义务保护。增量更新只传输实际新增的内容，但必须计入块边界变化、tensor 重排、量化和压缩的影响；不能直接假设一次权重编辑只产生很小网络差分。

随机合法 Cell 的 shape 相同仍不保证语义可组合。tokenizer、encoder、router、normalization、ABI、dtype、tensor layout、训练基线和评估政策必须属于同一合同。需要明确跨 Cell 更新是原子采用还是有受证明的混合版本窗口。

### 6.4 可用性和激励

内容哈希证明取到的字节一致，不证明明天仍有人保存。抽样可用性结论必须说明缺失集合和抽样选择的独立关系；单缺块、短窗口和适应性选择下，少量抽样可能非常弱。纠删码的恢复阈值也必须按真实共同故障域验证，不能把同一运营者的不同进程算成独立存储方。

现有 RS/MDS 条件研究和 replicated-domain 研究值得保留。RS(6,4) 在三个独立域按 2/2/2 放置可承受一个域损失，不能承受两个域；改变复制布局必须重算任意允许故障集合后的 survivor union。跨 Cell 整版恢复必须在同一个域宇宙中同时量化，不能分别挑对自己有利的故障集合。

实际产品还缺持有期、正常恢复演练、修复 deadline、独立观察、托管成本、重复副本计费和退出责任的共同验收。具体协议可逐步增加，但不能用创建更多逻辑节点或清空历史来伪装长期演化已经可持续。

## 7. 抗量子审计

### 7.1 已实现的候选组件

- `pq_auth.rs` 已使用固定 RustCrypto `ml-dsa 0.1.1` 完成进程内 Pure ML-DSA-65；不能继续声称默认验证完全依赖外部 OpenSSL。
- `pq_root_v3.rs` 要求 ML-DSA-87 的 2-of-3 **AND** SLH-DSA-SHA2-256s 的 2-of-3，并绑定完整 statement、key roster 与命名域。SLH 实现具有明确 provider/feature 条件。
- development Node 已有明确的 PQ TLS 入口，使用 TLS 1.3、`X25519MLKEM768` 和 ML-DSA 身份校验。RFC 10024 已于 2026-08 正式发布，不能把这组 hybrid 协商继续写成尚未标准化的草案。
- 独立 Wycheproof ML-DSA-65 向量已纳入源码，固定 210 条，79 valid、131 invalid。本次静态读到，不冒充本轮已重跑全部向量。

FIPS 203/204/205 标准分别针对 ML-KEM、ML-DSA、SLH-DSA。算法成为标准不等于某个实现经过独立审计；实际固定的 RustCrypto `ml-dsa 0.1.1` 官方文档明确提示尚未独立审计。

### 7.2 端到端仍存在传统授权

最新 Hepta 的 FinalUse grant、审批/撤销 key ring、artifact selection、signed CURRENT registry 和 trusted-time attestation 仍有实际 Ed25519 `verify_strict` 路径，专项审查已经定位实际消费者。Chain 的 PQ 发布者不能自动替换下游这些权威边界。Chain 自身也必须逐一核对 legacy account、明确 PQ account、development task attestation 和结算消费者，避免把测试依赖误报为生产路径或把 PQ 新路径误报为全局迁移。

真正迁移需要新的签名域/版本、明确启用 epoch、旧授权退休、撤销与恢复规则，以及每个真实消费者的拒绝测试。只替换库依赖或声明“支持 ML-DSA”不够。

### 7.3 哈希、证明与工作量是三类独立问题

哈希需按预映像、碰撞、Merkle commitment、Fiat–Shamir、长期多目标用途审查。Grover 的平方查询改进不等于所有 SHA-256 用途都可统一标为 128-bit 系统安全；域隔离也不会让攻击者跨 epoch 的计算预算归零。双算法 root 的失效概率不能在没有独立性证明时相乘，共同的解析、currentness、密钥托管与恢复失效必须单列。

RISC Zero 的已有 upstream owner 已拒绝旧 W1 profile 的当前使用。本次扩展声明清单发现 7 份研究锁文件中的 35 个受影响修复家族记录，包含重复；21 个直接对应三个 GHSA 包范围、14 个为 release 配套两个包，不是 35 个独立漏洞。主 workspace lock 没有这五个受检包，不能据此宣称已完成所有运行时可达性审计。未复现公告漏洞，未证明部署节点受损。

后续已补齐并实际读取 Git 清单中的全部 **119/119** 个 Cargo 路径，逐个核对当前 Git blob。活动研究目录的 35 条记录逐项不变；补读的历史快照另有 35 条，因此不限目录范围的总记录数为 **70 条重复声明记录**。首次 69/119、50 个未展开路径的观察继续保留，没有事后重标。完整清单不等于当前 proof owner 的全部非 Cargo 输入均已重放，也不改变 `current_proof_use_eligible=false`、`migration_approved=false` 或整体 PQ 资格。

上轮核查的上游 3.1.0 修复记录已成为历史版本边界。**本轮继续核查发现，2026-12-15 发布的 [RISC Zero 3.2.0](https://github.com/risc0/risc0/releases/tag/v3.2.0) 及 [新官方公告](https://github.com/risc0/risc0/security/advisories/GHSA-2hwm-f3w3-mqh4) 将 3.1.0 及此前版本也列为受影响范围，并要求重新生成所依赖的所有 receipt。** 不能将 3.1.0 当作本次迁移完成目标，也不能将上面的固定历史清单冒充覆盖了新公告。

新的研究候选必须同时绑定 `risc0-zkvm`/`r0vm` 3.2.0、rv32im/recursion 4.2.0、新 control root 和实际新 proof/verifier 参数；若选择 Groth16，还涉及 3.0.7 与新的 setup。当前选定的 succinct/Poseidon2 路线也需重做真实 proof。迁移使用新命名空间并保留原完整 W1 关系、原 guest 身份和历史证据；升级 SDK 字符串、正常执行 guest 或仅生成新 lock 均不等于实际证明和独立验证完成。当前 RISC0 迁移、具体 QROM 实例化、量子工作成本及其共识资源份额仍须各自满足原验收条件。

一个仅作解释的资源模型是：原有效攻击份额 q，攻击方相对加速 a，则其他条件不变时有效份额为 `aq/(1-q+aq)`。这不是当前 PoN 的实测或复杂度定理；它说明签名升级不会自动保持原来的资源多数假设，提高全网难度也不会消除不对称加速。

## 8. 总体架构取舍

### 8.1 保留与重构

**应保留**：规范内容身份、typed manifest、原生验证 owner、累计预算、版本化签名域、持久 replay/revocation、完整提交与恢复、明确 HOLD 资格、原始失败记录及 HIA 的已验证边界。

**应重构职责与集成**：把排序/结算、训练/效用裁决、权重分发/可用性、本地安装/FinalUse 分开，使用同一精确任务与版本身份连接。链上主要记录小型承诺和状态转换；大权重走内容网络；每个消费者保留自己的完整输入、授权和 currentness 校验。分层不是跳过验证，也不是另起一个可以绕过原 owner 的成功路径。

```mermaid
flowchart TD
    A["训练与独立效用评估"] --> B["采用或 NoUpdate 决定"]
    B --> C["共识排序与结算记录"]
    A --> D["Cell 内容网络与持有修复"]
    C --> E["精确版本安装与本地授权"]
    D --> E
    E --> F["普通下一任务与收益观察"]
    F --> A
```

任何从 C 直接推出“允许任意执行”的捷径都需要额外权威；当前确认接口明确没有这种授权。D 的内容正确和可用也不能替代 B 的效用决定。

### 8.2 可以借鉴的其他共识架构

| 架构 | 借鉴内容 | 对本项目仍需解决的条件 |
| --- | --- | --- |
| Bitcoin-NG，NSDI 2016 | 低频 PoW 选举与高频交易传播分离 | 领导者行为、分叉和激励；不提供训练有效性或确定最终性 |
| Prism，CCS 2019 | 交易、提案和投票职责分离，按带宽/传播条件组织 PoW | 真实资源分配、安全模型和更复杂恢复；主观学习分数不能直接替换工作量 |
| Conflux，ATC 2020 | 利用并行产生的区块及其排序结构 | 数据可用、冲突排序、参数与资源门限；权重更新合并仍需模型语义 |
| Narwhal/Tusk，EuroSys 2022 | bulk dissemination/availability 与排序解耦 | BFT 成员与故障权重、签名/存储开销；这是 BFT 研究，不能称 PoW |
| Mysticeti，NDSS 2025 | 减少 DAG 显式认证和消息轮次 | 重新测 PQ 字节和真实 workload；论文 TPS 不是本项目 TPS |

优先研究数据面与控制面的职责分离，因为对当前有效吞吐和权重访问都直接有用。是否替换共识由当前 profile 的测量、资源模型和 proof obligation 决定。仓库边界不允许静默接入外部 consensus fallback，本次没有安装或启用上述协议。

MatMul PoUW 的最新正式研究也需要保留其安全猜想和相关低秩噪声前提。渐近低额外开销的研究方向值得追踪，不能转译为当前 N64 有限参数的已证明最优成本、抗量子安全或有效神经训练。

## 9. 本次具体改动与验证

### 9.1 已关闭的维护问题

**联合共识 source-map 漂移。** 比较原 23 文件发现仅 Cargo.lock 与 node Cargo.toml 改变。锁文件从 190 增至 191 个 package entry，增加一个本地 prepare-boundary crate/edge；162 个 registry entry（含 source/checksum/dependencies）完全相同。node 新增四组默认关闭的 HIA feature，默认与原依赖不变。

新增显式 V2 选择器及独立摘要，保留旧 manifest、旧选择器和原拒绝行为；CI 精确选择 V2，未开放 qualification。40 个原测试方法 AST 保持，增加 14 个控制，恢复树上 54/54 PASS；CI 精确命令控制 1/1 PASS。V2 `--check` 返回 0 且 HOLD，`--require-qualified` 返回 3；旧 selector/default 仍返回 2 拒绝当前 lockfile。

**RISC Zero 声明覆盖。** 新增静态 Cargo 清单，复用已有 upstream owner，不新增迁移批准列表。18/18 控制 PASS；默认诊断成功仍报告 affected 与 false eligibility，要求无已知受影响声明的模式返回 2。首次完整 roster 为 119 个路径、69 个实际读取、50 个未展开历史/fixture；缺失部分没有记为已审阅。之后为集成取回的原文件须另记执行与覆盖，不反写首次观察。

该后续覆盖观察已在 `427c6f17` 上实际完成：2 个路径从本地 Git、48 个路径从 31 个 GitHub blob 恢复，119 个路径全部匹配真实对象；已有文件与 reader/security owner 字节保持不变。新观察返回 0/2/2，分别是诊断、要求无受影响声明、要求当前 proof use；第三种在该次观察仍因缺失非 Cargo 的原 proof-result 输入而拒绝，不能记为完整 owner 重放通过。研究目录 35 条不变，历史声明补读增加 35 条；没有编译或执行 RISC0 后端。

随后只补回原 owner 缺少的两个固定历史输入，共 267,346 B；25/25 个输入均符合原 pin 后，仅运行一次原 `w1_upstream_security.py --require-current` 静态命令。实际仍退出 2，但此时已到达原 eligibility 决策：`KNOWN_AFFECTED_SELECTED_PROFILE`，理由为 `selected proof profile is not eligible for current use`。这关闭了源码缺件造成的诊断不确定性，保留了真正的迁移 blocker；没有重新生成或验证 proof。完整读取及原 owner 输出见[后续证据](../../../../evidence/system-audit-followup-20261218/README.md)。

**当前 Cell 正常全版路径。** 重新执行原真实两源 example test 通过，并保留执行前后完整 workspace 摘要。没有为不存在的 wrapper 缺口新增 API，也没有用历史性能代替当前测试。

### 9.2 不由这些改动关闭的事项

本审计自身的三个增量未改变 Rust runtime、共识参数、密码参数、已有 Cargo.lock、历史 HIA 输入、生产开关或已部署状态。第 1.3 节单列的并发 HIA 实现确有 runtime/feature 改动，其执行和资格另行归属。整合这些改动没有关闭 13 项联合安全证明、18 个未知环境参数、16 个未知成本点、最新 Hepta 全闭环、RISC0 迁移、WAN/独立域可用性或完整 PQ 生命周期。

### 9.3 同一输入上的构建质量检查

本轮原有 `cargo metadata --locked`、全 workspace `cargo fmt --all -- --check`，以及 `trnm-data-availability --all-targets` 默认 feature 的 `cargo clippy -- -D warnings` 均实际返回 0。默认选择下的解析图为 29 个 workspace package、186 个 resolved package，其中 157 个 registry package；保留的 Cargo.lock 则有 191 个 entry、162 个 registry entry。锁文件清单和当前选择的依赖图是不同范围，不能混用计数。这不是 all-features 或所有 runtime suite 的通过声明。原始命令、时间、返回码和摘要见 [本轮证据](../../../../evidence/system-audit-20261218/README.md)。

### 9.4 原 CI 失败事实和最小诊断修复

已实际读取历史 `587d00b7a926e843288eb5c8b966b72f3d06a3bc` 的 [V37 job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50048797479/job/154289581111) 与 [V25 job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50048797343/job/154289580216) 完整日志。前者在实际 required Rust Node suite 返回失败，`source_unchanged=true`；它不是单纯的历史 pin 拒绝。后者实际 PASS，`ordinary_owned_transport_qualified=true`、`unix_error_domain_qualified=true`。V25 的完整签名与继承 deadline 性能要求仍独立未闭合，不能把它解释成该次 V25 失败，更不能推定为 V37 的已证实原因。

V37 公共日志只有 `Actual required Rust suite failed: node`。541,849,219 B artifact 的专用读取返回 UNKNOWN，已确认 ProfHepta 身份的只读 ZIP API 返回 HTTP 403；未取得具体测试断言或失败 context，也未验证 archive 实际字节摘要。因此原 runtime failure 继续保留，不能在不知道失败点时修改业务行为或延长 250 ms 预算。

本轮修复 `run_generation_checked_bulk_consumer_v37.py` 的失败报告：仅在原执行已返回非零时，在既有异常文本中加入 context、source root、package/selector、returncode、原 command/raw-log 路径与已有日志摘要。失败测试名只取真实 registry 中匹配规范 libtest 状态行的名称，最多 32 个、每个 256 字符；缺少证据明确为 unknown。不会输出任意 raw 片段、argv 或环境字段。原 `run.returncode == 0` 条件、全部实际命令、schema、feature、profile、ignored roster、时限及历史 source authority 保持原状。

最终源上的 V37 Python 控制 **24/24 PASS**（原 18 项与新增 6 项），V39 input/domain 控制 **12/12 PASS**；删除唯一诊断增量后的 runner AST 与原版完整一致。一个本地 Python 控制进程退出 7 只用于产生真实结构的 command metadata，没有执行 Node/M12/HIA runtime suite。此改动关闭的是诊断缺口，尚未关闭历史 Node 失败；验证、原日志身份和获取失败记录见[后续证据](../../../../evidence/system-audit-followup-20261218/README.md)。

## 10. 下一步按依赖关闭 blocker

| 顺序 | 工作 | 可复验的闭合条件 |
| --- | --- | --- |
| P0 当前来源与 CI | 收敛当前集成候选、按真实源更新 current pins，保留历史 qualification | 精确提交的原 source/CI gates 和受影响组件通过；远端状态有真实结论 |
| P0 研究证明依赖 | 完成被撤回 RISC0 profile 的独立版本迁移 | 新 toolchain/circuit/receipt 身份、原关系/消费者验证、旧 profile 拒绝；安全 owner 明确审阅 |
| P1 最小 Hepta 闭环 | 固定两仓 SHA、原 owner/任务/版本，真实训练或编辑至普通下一任务 | Adopt 与 NoUpdate、持久选择、完整加载、FinalUse、结算和 restart 证据一致 |
| P1 性能基线 | 同一输入记录四类吞吐、资源和完整终态 | 全部样本/失败保留；验证与状态不被跳过；当前 SHA 可重放 |
| P2 共识实例化 | 把 native target/time/recovery/credit 映射到统一模型 | 13 项义务逐项有正式推导或明确反例/设计修订；未知参数获得有依据的界 |
| P2 独立存储域 | 整版版本、真实持有/故障/修复与选择一致 | 在共同域模型下所有必需 Cell 于 deadline 内恢复并实际使用 |
| P2 大模型与长期演化 | 多根/多 arena、量化 ABI、历史分段接续 | 超出当前 bounded profile 的真实模型及持续升级验收，不清空旧义务 |
| P3 全链 PQ | 每个真实权威消费者、密钥生命周期、proof 和 work 统一审查 | 无未迁移的有效传统权威路径；组合安全前提、实现审计、撤销/恢复证据齐全 |
| P3 产品发布 | 独立验收、长期运行和外部验证 | 只有前置证据成立才由原治理流程改变 release/public-testnet/activation 状态 |

P0/P1 工程可以并行；不依赖未知理论即可得到更清楚的性能和集成证据。P2/P3 的数学与独立运维证据不能由延长运行时间自动产生。使用 HeptaRuntime 的 Colab/Kaggle 应优先承担真实计算或独立重放；接口不可用时要记录真实失败和本地替代范围。本轮没有用定时续研任务或空转长实验冒充持续研究，也没有声称已经运行满 20 小时或已关闭全部 blocker。

## 11. 源码与一手研究索引

以下 Chain 链接均固定本次审查基线；新增维护文件的最终提交身份另由交付记录给出。

- [开发边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/AGENTS.md)、[唯一计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)、[当前资格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/config/consensus-mainline.json)。
- [共识](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/trillionnium/crates/trnm-pon-node/src/consensus.rs)、[确认](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs)、[工作原语](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs)。
- [两源完整 release observer](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs)、[release parallel](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/parallel.rs)。
- [Hepta FinalUse](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-contracts/src/final_use_claim.rs)、[Cell 与 Hepta 专项源码索引](HEPTA_CELL_CURRENT_REVIEW_20261218.md)。
- [BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[BEP5](https://www.bittorrent.org/beps/bep_0005.html)、[BEP43](https://www.bittorrent.org/beps/bep_0043.html)。
- [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)、[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)、[FIPS 205](https://csrc.nist.gov/pubs/fips/205/final)、[RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html)、[ml-dsa 0.1.1 文档](https://docs.rs/ml-dsa/0.1.1/ml_dsa/)。
- [RISC Zero 3.1.0 修复 release](https://github.com/risc0/risc0/releases/tag/v3.1.0)、[GHSA-g6qg-9j8p-7j87](https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87)、[zirgen 公告](https://github.com/risc0/zirgen/security/advisories/GHSA-qvmf-qrrq-p2w4)。
- [Bitcoin-NG / NSDI 2016](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism / CCS 2019](https://doi.org/10.1145/3319535.3363213)、[Conflux / ATC 2020](https://www.usenix.org/conference/atc20/presentation/li-chenxing)。
- [Narwhal/Tusk / EuroSys 2022](https://discovery.ucl.ac.uk/id/eprint/10172331/)、[Mysticeti / NDSS 2025](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/)、[MatMul PoUW / ESA 2026](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESA.2026.2)。
