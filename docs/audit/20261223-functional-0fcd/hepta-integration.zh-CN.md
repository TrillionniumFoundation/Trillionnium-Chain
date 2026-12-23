# Hepta 与 Trillionnium-Chain 集成审计（2026-12-23）

## 结论

Trillionnium-Chain 已有可复用的 Hepta 接收边界、Cell 模型/环境分发、版本选择与读回组件；Hepta 也已有真实的 DecisionCell、学习候选、不可变参数组合、原 owner 发布与局部训练执行代码。两者不是只有设计概念。但在本轮固定的最新开发组合上，尚未证明“普通任务 → 独立训练贡献 → 独立评估 → 链上确认及真实结算 → 原 Hepta CURRENT/FinalUse → 另一项实际任务使用”的完整闭环。因此它可以承担候选的共享排序、内容发现、版本声明与贡献结算基础设施，不能作为所有模型语义、执行授权和改进有效性的最终裁决者。[C01][C02][C03][H01][H02]

“最后一层”应具体限定为共享事实和结算层。账本记录一致、模型字节一致、训练过程符合规则、任务效用提高、节点当前获得执行授权是五种独立事实。共识不能把其中一种自动转为其余几种。

## 1. 来源与实际验证边界

| 对象 | 固定来源 | 本审计用途 |
| --- | --- | --- |
| Chain 开发前沿 | `feature/chain-hia-native@8089632b9307882fdade69e20d951bcdcf6d3d15` | 当前接收 ABI、只读 join、原 fixture 与数据面契约 |
| Chain 默认 main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 区分旧 main 与真实开发分支 |
| Hepta 原源码审阅基线 | `17568f4011b1947a3731dbc764689244b6ef0ac5` | 该固定版本的 DecisionCell、artifact、Agentd 与学习 owner |
| Hepta 独立 HIA 候选 | `rewrite/hia-native@0f3d844e0a8caa475af0a57076681a194d5a02e7` | 只确认候选分支存在及 HIA 顶层清单；未据此推断全产品已迁移 |
| 本轮测试 | Chain 上述 SHA 的 12 个逐字节校验脚本、62 个逐字节校验历史 fixture | 67 个不同原有 Python 功能测试通过；不表示最新 Hepta 原生执行通过 |

本轮通过 GitHub 插件读取真实文件与树，16 个 Hepta Rust/说明文件按该 SHA 的 Git blob 验证。Chain 执行脚本也按固定 tree 验证。二进制 checkpoint 从仓内原始 `checkpoint_base64` 导出恢复，并逐个对照原 .bin 的 Git blob 和大小；未生成或补写正向 checkpoint。

已执行：

- `test_cell_learning_business_economics`：29 个原有测试通过。
- `test_cell_learning_iteration_join`：25 个原有测试通过。
- `test_cell_learning_completion_join`：13 个原有测试通过。
- 分两次执行的日志共 71 次测试执行，其中 4 项 wire-boundary 重复，因此是 **67 个不同测试**。

第一批为 33 次（29+4），第二批为 38 次（25+13）。测试检查原合同身份、付款与成本读回、冻结评估协议、原 actor/operation/predecessor、NoUpdate 路径以及已确认下一次使用的结构关系。通过值仍保留 `DENY_ALL / HOLD_NO_GO`，符合原始边界。[C04][C05][C06]

环境先出现 /workspace 满盘，继而重连到新的挂载；先前本地证据副本消失。之后证据与测试恢复到 `/tmp/chain-audit-0fcd639f67e3/hepta`。在这种 API 提取的部分源码目录执行 `bash scripts/project-preflight.sh` 返回 128：不是 Git 仓库。该失败保留，上述 API 提取子审计不宣称仓库 preflight、Cargo graph、Clippy、全量 CI 或完整双仓原生集成通过。上述 Python 测试是明确限定的、固定源码的独立功能重跑。没有修改外部仓库、推送远端或开启运行权限。

## 2. 已实现的 Hepta 侧能力

### 2.1 Cell 的定义和权重不是一个孤立 tensor

`CellDefinitionV1` 与 `semantic_digest` 绑定 bundle/state schema、模型 manifest、encoder/head/weights、tokenizer/preprocessor/quantization/runtime/device/normalization/config/calibration 等上下文。当前执行过程通过 state owner 的 admission/commit 和 receipt 维持作用域与状态版本，而不是任意把下载来的数组接到现有 cell 上。[H03]

`CellCompatibilityBundleV1` 已有共享 base、可选 organ adapter 与 cell adapter、heads、组合规则、encoder、tokenizer、normalizer、calibration、数值 profile、输出/状态 schema、状态语义、training lineage 和 rollback predecessor。组件清单同时需要组合顺序与 shape/rank/scale 的实际定义；只有内容引用不能自动证明数值兼容。cutover 还区分 Preserve、Reset、Migrate，并由原 state owner 执行。[H04]

`CellParameterBundleV1` 是另一个专门的 artifact-owner 契约：shared base、adapter、head 必须对应确切三项 CAS 引用，绑定 child identity、scope、generation、lineage、optimizer lineage 与前继。owner 有 compare-and-swap journal、幂等重放与回滚后继，但明确不授予 selection/activation/runtime mutation 权限。[H05]

**工程含义：** Chain 应通过显式版本映射桥接这些契约，不应把 `bundle_digest`、TCV/TMR/TCM root、payload digest 和模型质量分数混为同一种 ID。

### 2.2 原生候选和真正训练执行都存在

`propose_cell_update` 检查原 bundle、dataset、credit profile、trainable mask、预算与前后 owner 状态，返回不可变候选；其接口明确不直接修改 live weights。[H06]

`LearningIterationCoordinatorV1` 有 Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse 七阶段；评估 profile 在初始请求中固定，训练和评估要匹配。NoUpdate 仍须经过原 selection 与下一任务真实使用观察，不能把“训练完成”算作演化完成。[H07]

与此同时，`AgentdSharedReplayHostV1` 相关的 `shared_terminal_runtime.rs` 实际调用 `fit_from_source` / `fit_bound_from_source`，并连接原 ledger、artifact owner、加载和预测。这证明有局部学习执行组件。其 `AgentdConfig` bootstrap 默认是 `None`，显式安装时要匹配 agent identity/generation 与原 intuition policy host；`shared_terminal_publication.rs` 仍把最终 selection/FinalUse 留给原产品调用方。[H02]

GitHub 默认分支代码搜索中，`LearningIterationCoordinatorV1` 的匹配限于本 crate 的实现、scope wrapper、导出与测试；本次检索未发现普通 Agentd 启动直接安装它的调用。对 `pon-native-exact-packet-observation-v3`、`trillionnium-pon-local-v1`、`HeptaArtifactAdmissionV1`、`HEPLCP04` 的默认分支搜索未得到匹配。**这些是特定符号的检索结果，不能证明所有名字的历史集成都不存在**；与 Chain 当前 owner-binding 文档所保留的 HOLD 边界一致。[C02]

### 2.3 可利用的窄分布式学习原语

`HeadStatisticsV1` 允许在冻结 encoder、schema、normalization、target unit、objective、prior、action 语义和 generation 的前提下合并 Q24/i128 Gram/RHS 统计量；代码检查 sample ID 重叠和整数溢出。它适合先做可重放的分片 head 学习，而不是直接宣称实现了通用 Transformer、任意 Cell 或不同 base 之间的权重融合。统计量正确合并也不证明样本真实、独立或者有效。[H08]

`PftParameterShardV1` 已有 logical owner、参数数量、F32/F64 编码、layout digest、bytes digest，支持完整覆盖检查和受限的本地持久化。当前约束是 2–16 logical owners、每 shard 最多 64 MiB。源码明确区分读取时字节完整、未来可用性、tensor 语义和模型加载授权；因此它是可复用的 shard 绑定基础，不是公网去中心化存储已经完成的证据。[H09]

## 3. Chain 接口与 Hepta 的映射

| 目标边界 | Chain 已有具体实现 | 对应 Hepta owner/信息 | 尚缺的集成事实 |
| --- | --- | --- | --- |
| 学习产物进入链 | `HeptaArtifactAdmissionV1`、`SignedHeptaAdmissionV1::verify_for_context`；另有 V2 接收路线 | learning.artifacts、withdrawal registry、operations | 普通任务 owner 产生、发送并保留当前可信 expected context；不是接收报文自行提供 expected 值 |
| 提交与失 ACK | Node `submit` / `packet-status`、exact packet observation | kernel.operations 的 intent/outbox、operation/attempt | 真实 durable dispatch、查询原 operation、结算与终态一致读回 |
| 候选评估 | 原 public evaluation lifecycle 与 Node current observation | learning.eval 的冻结 profile、candidate/parent/control/data、独立评估 | 实际独立评估与 actor 到现实控制者的绑定，不只是多个 actor ID |
| 模型与环境字节 | Cell complete-version/release、CAS、sealed loader、host handoff | CellCompatibilityBundle / runtime tuple / artifact owner | 明确跨仓 schema 映射、真实设备加载、内存/资源 admission 与完整执行 ABI |
| 节点本地采用 | CellAdoptionStore、CellExecutionBoundary、selected guard | 原 selection、generation、CURRENT、revocation、FinalUse | 当前授权在真正 effect boundary 再检查；Chain 本地 selected 不等于 Hepta 当前可用 |
| 学习完成读回 | iteration/completion/business join | 原 HEPLCP02/03 checkpoint、原 owner readback、原 economic export | source execution provenance、独立消费、完整费用、真实结算和最终使用认证 |

来源：[C01][C02][C04][C05][C06][C07][H04][H07]。

`CellExecutionBoundaryV1` 把 network、consensus、fees、root authority、node software、protocol configuration 绑定为执行边界；模型改动应留在被允许的 model-update scope 中，不能顺带更换这六项。这是应保留的控制面与模型面隔离。[C07]

`CellHostHandoffV1` 已连接 CPV4 current authority 与实际 sealed model/environment data，提供借用生命周期内文件 reader。它本身不启动 worker、不消费 nonce、不承担资源 admission，也不颁发下一任务 FinalUse。接收到完整字节与获准执行是连续但不同的步骤。[C08]

## 4. 对“闭环已经完成”的反证边界

### 4.1 Reader 是读回校验组件，不是生产 owner

当前 `cell_learning_iteration_join.py` 与 `cell_learning_completion_join.py` 会重放原 checkpoint，检查 frozen request、owners、receipt prefix、最后一个 NextUse 与原 actor readback 一致。它们明确返回以下 false：native-origin authentication、learning signatures、independent control、real model training verification、physical installation、settlement、Hepta FinalUse 与 production activation。[C04][C05]

这些 false 是按真实职责划分输出的状态，**不能通过把常量改为 true 关闭 blocker**。如果要建立生产验证，应在原 owner 的认证边界产生新的可验证结果，让只读 reader 读取这些结果。

### 4.2 “另一个 run”仍可能是同一个 actor

`cell_learning_business_join.py` 已专门标出 `SAME_ORIGINAL_ACTOR_DISTINCT_RUN_ONLY`：principal/agent/cell 相同、run ID 不同，只证明原 actor 的下一次运行关系。它还保留 `MISSING_ORIGINAL_INDEPENDENT_CONSUMER_RECEIPT` 和 `independent_consumer_verified=false`。把字段命名为 consumer 或换一个 run ID 不会使其成为独立消费。[C06]

用户目标中的“不同节点、不同参与者、持续迭代”因此至少需要独立 consumer 的原始任务授权、精确版本、实际输入/输出与 task outcome；再结合运营者/故障域证据。现有记录不应承担其未观察到的现实独立性结论。

### 4.3 最新 SHA 不能继承旧组合的全部通过结论

Chain 仓内有历史原生导出与真实小模型实验；本轮的两个 fixture 套件来自 2026-11-08 的原始工程记录。当前 Python reader 仍能重放它们，证明当前 reader 对这些格式和语义兼容。它不证明本轮 Hepta `17568f4` 已在多个独立主机上训练、发布、安装并成功下一次使用。

同样，Hepta STATUS 中的 L0/N0/SI0 是保守的全局发布基线，不能抹掉本轮确认的局部源码实现。正确表述是“有真实局部实现，统一跨仓闭环及能力升级尚未验证”，而不是“全部完成”或“完全没有实现”。[H01][C03]

## 5. 应保留与应重构的部分

**保留：**

1. 原 Hepta artifact、state、selection、withdrawal、operations owners；保持一个事实的唯一 authoritative writer。
2. Cell 版本/完整依赖/环境绑定，原始 checkpoint 和实际加载字节之间的关系。
3. 存储完整性、可用性、模型评估、排序/结算和执行权限分离。
4. NoUpdate 为合法结果；不把无效改动强制升级，不把服务费等同于模型提升奖励或共识权重。
5. 原 operation 的 durable outbox、失 ACK 查询、reorg 后保留终态历史及显式 rollback successor。
6. exact-source 测试、可重放正常与拒绝路径、原始失败证据。

**重构或补齐：**

- 通过一个有界版本化 adapter 将现有 owner 接到既有 Node API，复用 owner 状态，不再建立第二个 artifact registry、训练系统或付款账本。
- 统一跨仓“版本身份”映射文件与 golden wire vectors。明确 source digest profile、Cell bundle、完整 release/environment、tensor layout、device/runtime ABI 与 model/task schema；相同长度的 digest 不应默认同义。
- 将普通产品 caller 安装做成明确的配置/启动路径，接入现有 identity/generation/resource fence；把“库导出了接口”和“产品调用了接口”分别记录。
- 为独立 evaluator / consumer 增加原始认证证据接收，不把格式可读、actor ID 不同或同机多进程冒充现实独立性。
- 验证 costs 全链覆盖：训练、验证、重算、存储、上传下载、idle/重试/失败、冷加载、推理与 rollback。明确未知费用，不把缺测归零。

这些是现有架构的接线与契约统一工作，不需要先推倒 Cell、内容寻址存储、现有 Node 或原 Hepta 权限内核。

## 6. 优先实施顺序及可验收出口

| 优先级 | 实施内容 | 明确完成条件 |
| --- | --- | --- |
| P0-1 | 双仓固定 source pair、contract/ABI 映射与普通 caller inventory | 从真实启动入口追踪至原 owner/Node，每条边有实际调用或明确未接入标记；原格式双向向量通过 |
| P0-2 | kernel.operations 原 outbox 到 submit/status 的 adapter | 崩溃前后同 operation 只产生同一次业务终态；失 ACK 用原 exact bytes 查询；本地 absent 不盲重发 |
| P0-3 | 原 artifact/withdrawal/selection/FinalUse 与 Cell load 绑定 | 旧 generation、scope、withdrawal frontier、不同 release/环境均由原 owner 拒绝；新任务读到实际安装字节 |
| P0-4 | 真实独立 evaluator 和 consumer | 预先冻结 profile/control/data；原始结果认证；消费为独立授权任务；两类 NoUpdate/Selection 都完整贯通 |
| P1-1 | 从固定 encoder 的分片 head 学习开始 | 2/4/8 独立 worker 的充分统计量合并与单机同任务对照一致；样本去重、重试与费用实测 |
| P1-2 | 多节点 Cell 供给与恢复 | 完整模型+环境图、不同提供者互补持有、冷缓存恢复、提供者退出、版本切换与回滚均有真实测量 |
| P1-3 | 单一 epoch 的业务/经济读回 | chain inclusion/current view、训练 output、原支付、next use 同一 operation/source pair；reorg 不回滚本地已执行事实 |
| P2 | 连续长期演化与模型效用研究 | 源隔离/时间隔离 holdout、强基线、完整成本、遗忘与负迁移、长期保留、多个 epoch，报告每种失败 |

首个可封闭目标应是一次真实的、有独立评估和独立消费的窄 Cell 学习交易，随后放大节点数与模型容量。把公开网络发布、无限版本和通用大模型能力同时设为“本轮全闭合”会丢失清晰的验收对象。

## 7. 本审计交付物

- 本报告：`hepta-integration.zh-CN.md`。
- 实际执行日志：`evidence/python_functional_tests.log`、`evidence/python_native_fixture_tests.log`。
- 源码身份：`evidence/test_source_manifest.json`、`evidence/hepta_source_manifest.json`。
- 原 fixture 清单：`evidence/fixture_inventory.json`。
- 源码复核：引用节中的固定 SHA 链接和上述字节身份清单。临时提取工作目录为 `/tmp/chain-audit-0fcd639f67e3/hepta/chain` 与 `/tmp/chain-audit-0fcd639f67e3/hepta/hepta_main`。

本报告不包含密码分析或攻击算法研究；仅涉及原接口使用、业务语义、功能正确性、标准组件集成边界和工程验证。

## 引用

- [C01 — HEPTA_HANDOFF](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md)
- [C02 — NEXT_HEPTA_OWNER_BINDINGS_V1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/NEXT_HEPTA_OWNER_BINDINGS_V1.md)
- [C03 — HEPTA_CELL_CURRENT_REVIEW_20261218](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/HEPTA_CELL_CURRENT_REVIEW_20261218.md)
- [C04 — cell_learning_iteration_join.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/scripts/cell_learning_iteration_join.py)
- [C05 — cell_learning_completion_join.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/scripts/cell_learning_completion_join.py)
- [C06 — cell_learning_business_join.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/scripts/cell_learning_business_join.py)
- [C07 — Cell adoption boundary](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs)
- [C08 — Cell host handoff](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs)
- [C09 — Hepta admission source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)
- [H01 — DEVELOPMENT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/docs/DEVELOPMENT.md)；[STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/docs/STATUS.md)
- [H02 — shared_terminal_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)；[Agentd config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-agentd/src/config.rs)；[shared_terminal_publication.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-agentd/src/shared_terminal_publication.rs)
- [H03 — Cell types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-neuron/src/cell_types.rs)；[Cell binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-neuron/src/cell_binding.rs)
- [H04 — Compatibility bundle and cutover](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs)
- [H05 — Parameter bundle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs)；[Bundle owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)
- [H06 — Cell update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-neuron/src/cell_update.rs)
- [H07 — Learning iteration core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)；[Learning iteration types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs)
- [H08 — Head learning contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-neuron/src/head_learning_contract.rs)
- [H09 — PFT parameter shards](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs)；[Shard storage](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/pft_parameter_shard_storage.rs)

## Hepta 最新 main 增量补充（2026-12-23）

原 Hepta 审计基线 `17568f4011b1947a3731dbc764689244b6ef0ac5` 之后，main 已前进至本次固定复核的 `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`（提交时间 11:25:33 UTC）。两者相差 9 个提交、56 个变化文件，全部集中于 Bellman 联合估值模块和 `native_joint_20261223` 合成实验；Agentd、Neuron、learning-artifacts、learning-ledger 四个 `src` Git tree 身份前后相同。故原 Cell、学习协调器、普通 Agentd 接线、来源独立性与 CURRENT/FinalUse 的边界结论保留；源码身份相同也不应写成新依赖组合下的完整产品二进制已重新验证。[固定增量](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/17568f4011b1947a3731dbc764689244b6ef0ac5...d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3)。

需要补入已实现清单的是：有界的 outcome/next-state 联合经验模型、固定正风险系数和 continuation 的 entropic 估值，以及最多 64 个候选动作的完整估值表和整表结构预算。它们保留 `DENY_ALL`，数值与总体误差界字段仍为空；结构工作量也不包含全部 clone、provenance、hash 和真实延迟。新文档中的 MP1/普通 Agentd owner 适配仍未实现。整表预算原语的完成不能代替实际选择、执行确认、模型安装或 FinalUse 接线。[当前映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md)；[接线边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

验证必须分层：仓库新增限定 Rust 测试日志报告 65/65，本轮未重跑；本轮在固定 `d7b8b2c…` 的 checker 源码上实际运行 10 项功能自测，10/10 通过，未执行 producer、未读取完整实验包，也未作 Cargo 或全仓 CI 验证。原 67 项测试继续归属于旧审计来源，绝不计为新 HEAD 执行。合成完整结果来自本地 fallback，两个完整本地执行使用同一组种子，不能叠加为独立重复；checker 冻结也明确是非盲检查。Colab 保留回执仅确认创建/绑定/派发，之后观察为 unknown，科学完成和产物未确认。这些材料没有形成独立现实 evaluator/consumer 或完整跨仓学习交易的验收证据。[实验范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md)；[checker 冻结记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/independent/checker_freeze.json)。

对固定 `d7b8b2c…` 的该次 GitHub Actions 只读检查显示两条主要 CI 为 cancelled，另一个 dynamic 任务 queued；没有新 HEAD 全 CI 成功结论。本补充没有触发 workflow，也没有更改已冻结源码或原测试证据。[blocking-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51320471480)；[postmerge-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51320471486)。

## 远端引用收尾观察（2026-12-23 12:00:47 UTC）

本时点（纽约时间 07:00:47）只读确认：Chain `main` 仍为 `59bd6ae…`，`feature/chain-hia-native` 与 PR 949 的 head 仍为 `8089632…`；PR 保持 open/draft、未合并，`mergeable_state=blocked`。这些远端状态不代表本地候选提交已推送或 hosted checks 已通过。[引用观察与证据清单](hepta-final-ref/final-ref-observation.json)。

Hepta main 已到 `8ff72549f6972c29fa4466e1b77be918ad353b83`（提交时间 11:30:08 UTC），相对前述 `d7b8b2c…` 新增 1 个提交，9 个变化文件、+625/−1，全部是 `native_joint_20261223` 下的研究文档与 JSON 范围／状态记录，没有可执行源码变化。Agentd、Neuron、learning-artifacts、learning-ledger 四个 `src` Git tree 与 d7 及原 17568 基线相同；新增文档继续明确实际生成 owner 接线、普通 Agentd 装配和独立消费验收尚未完成。因此，原 Cell、学习协调器、来源独立性、CURRENT/FinalUse 与 Chain 跨仓闭环的边界结论保持不变。[变化文件清单](hepta-final-ref/final-ref-observation-evidence/hepta-compare.json)；[源码目录身份](hepta-final-ref/final-ref-observation-evidence/hepta-owner-trees.json)；[接线文档原件](hepta-final-ref/final-ref-observation-evidence/source-8ff/INTEGRATION_ZH.md)。

**本次收尾观察未运行测试。** 原 67 项仍属于原审计来源，前一节的 checker 10/10 仍属于固定 d7 源码，仓库记录的 Rust 65/65 仍属于其原执行快照；三者均不能改称在 8ff 上重新执行，更不能提升为完整产品、native/HIA 或 hosted CI 验收。新范围记录另披露 Colab 科学子进程启动前的 `public_resource_contract_mismatch`，保留后续 `FileNotFoundError`，停止／释放仍未确认；这是仓库新增诊断，本轮未独立复验云端状态。[范围记录原件](hepta-final-ref/final-ref-observation-evidence/source-8ff/SCOPE.json)；[未闭合出口原件](hepta-final-ref/final-ref-observation-evidence/source-8ff/BLOCKERS_ZH.md)。

归档保持已取回原件及其字节身份，不扩充为全部研究文档镜像；原件中未归档的相对引用仍以观察 JSON 所列固定 SHA 上游 URL 为准。这是上述时间点的引用观察，后续移动的 ref 需要新的记录。

## 后续引用复核与本轮 CLI 接线的实际范围

2026-12-23 14:07:54–14:08:20 UTC（纽约 09:07:54–09:08:20），再次只读查询确认 Chain main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`、HIA 开发线 `8089632b9307882fdade69e20d951bcdcf6d3d15`、Hepta main `8ff72549f6972c29fa4466e1b77be918ad353b83` 均未变化；PR 949 仍 open/draft、未合并、blocked。此次仅核对引用，没有重新运行旧测试，也没有改变两仓 owner 状态。[原 API 输出及观察记录](evidence/upstream-ref-observation-c-v1/report.json)。

本轮 C `384220a665ef27bd830a0e873829c550fefea9b0` 新增普通实验性 BEP52 complete-release CLI，闭合从显式独立 pins/端点到缓存获取、完整回读与不覆盖既有文件的完成标记这一段。TCV1 标记是内容交付结果；它不代替原 Hepta coordinator 的 Selection、持久 CURRENT/FinalUse、资金和实际 NextUse。跨仓学习闭环仍须由原 Hepta owner 负责后续采用，NoUpdate 仍须实际使用保留版本。C 的来源与原生结果在[综合审计](audit.zh-CN.md)分别登记，不能计作 Hepta 8ff 的原生执行或独立消费者验收。
