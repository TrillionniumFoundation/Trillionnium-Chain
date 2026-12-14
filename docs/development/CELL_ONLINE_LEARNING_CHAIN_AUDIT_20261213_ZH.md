# 去中心化在线学习、Cell 连接与有用功：Chain 源码审计

日期：2026-12-13。本文记录分支清单与相关源码的定向审计，不是每个历史分支的逐行审计或整个系统的运行资格。它不替代[唯一开发计划](TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)，也不改变协议、生产状态、权限或原失败记录。

## 结论

可以在现有项目上继续构建授权轨迹接入、局部学习、Cell 组合和独立贡献评价。仓库已经有真实的有限计算验证、模型证据与开发结算组件，不能说只有文档。但当前证据不能推出用户越多就必然形成更强的基础模型，也不能把可重复计算、正效用和共识安全视为一个资格。

本次检查了 GitHub 返回的 192 个分支条目，以及下列关键链路的实现和既有研究。没有新执行训练、公开网络、真实用户消费或奖励结算；下文的历史数字均属于明确标出的原源码和原实验。

## 源码状态必须分开

| 范围 | 观察到的固定提交 | 含义 |
| --- | --- | --- |
| protected main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 2026-11-15 整合基线，不能代表所有后来候选 |
| HIA 候选 | `d0b9e9954893150f142757b56b3cba202a57e09c` | `feature/chain-hia-native`，现有 Draft [PR 949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/949) 指向 main |
| 有用性研究候选 | `432b52fad4a1bfe62ea6240ee73312a57db88be6` | `fix/chain-usefulness-mixture-current-20261209-0910`，Draft [PR 1089](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1089) |
| Hepta R15 | `791783001fdc277486e13fbbafed48560306b1fc` | 原实验、条件推导与 57 项义务表；16 项仅在各自局部范围通过 |

分支与 PR 会继续变化；这些是本次观察，不是永久“最新”。并行 PR 1098 的 `7abd83da…` 与观察到的有用性候选已经分叉，不能用整棵旧树覆盖新候选。HIA 数量也不等于整个包替代或模型能力完成率。

## 已有能力及其边界

| 能力 | 实际源码 | 当前能证明什么 |
| --- | --- | --- |
| 有限原生 Cell | [cell_native_v1.rs](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)、[execution.rs](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1/execution.rs)、[work.rs](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1/work.rs) | UTF-8 特征、五个完整 W1 tile、路由、状态、采样与可选更新可重放；不是共识 Packet、checkpoint commit 或 FinalUse |
| 有限多模态 | [useful_cell_multimodal_execution_v3.py](../../formal/pon-nakamoto-v1/useful_cell_multimodal_execution_v3.py) | 特定文字／图像／音频编码、8 维隐藏状态、3 个低秩专家与显式整数更新；不是任意图或完整多模态大模型 |
| 有用性统计 | [dev_clustered_usefulness.py](../../scripts/dev_clustered_usefulness.py) | 完整用户组、保守成本区间、长期错误预算、V1/V2 精确资本及局部原子持久化 |
| 实际 panel 接口 | [dev_retained_panel_ledger.py](../../scripts/dev_retained_panel_ledger.py) | 显式 V2 profile 与本地风险 namespace；真实 ELF 运行及输出绑定，不认证全局风险唯一性 |
| Circuit 配对评价 | [dev_circuit_evaluation.py](../../scripts/dev_circuit_evaluation.py) | 冻结模型、源码、两臂输入、生成上限和 relay；记录真实子进程成本，未把它当全部成本 |
| 跨仓 admission | [hepta_handoff.rs](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs) | 绑定现有 Hepta owner 的模型、版本、撤回、评价、许可和 payload；不建立第二个 owner |
| 开发支付读回 | [CELL_LEARNING_BUSINESS_READBACK_V1.md](CELL_LEARNING_BUSINESS_READBACK_V1.md) | 已有隔离开发账本服务费重放；无独立消费者、改善奖励或共识信用资格 |

表内 Chain 路径以有用性候选 `432b52fa…` 为审计来源。后继纳入这些文档不会把原执行资格自动转授给后继源码。

## 三种证据不能互相替代

第一种证据是声明的计算确实正确执行。第二种是候选在适用目标分布上比父模型带来净收益。第三种是该工作满足共识的新鲜性、成本、抗重用、交付及公开网络要求。完整算术关系不会认证任务需求或标签真实性；模型提高正确率也不会自动提供所有合法实现的物理成本下界。

[pon-nakamoto-v1.json](../../config/pon-nakamoto-v1.json)明确保持 `quality_weighted_chainwork=false`、`quality_is_work=false`、`historical_training_is_fresh_work=false`，工作硬度、独立 verifier 与公共模型闭环未合格。[consensus-mainline.json](../../config/consensus-mainline.json)的 `runtime_implemented`、`work_profile_qualified`、`production_candidate`、`public_testnet_ready`、`release_ready` 均为 false，active implementation 为 null。这些状态表示整体资格没有完成，不能据此否认已存在的有限 native 实现。

## 用户规模、Neural Circuit 与 Foundation Model

下面是从源码和实验边界得出的设计判断，而非已实现功能。增加用户只有在引入有效新信息、覆盖新任务或提供可靠资源时才可能改善系统。重复相同记录、重复节点或增加签名不能凭空创造信息；同一用户的很多相关轨迹也不能当成等量独立观测。

有效的 Cell 连接至少需要可版本化的输入／输出语义、兼容表示、状态和不确定性、可计量成本、有限的请求预算，以及保留域和终局目标上的成组消融。链适合承诺、排序和结算有界证据；每个细粒度神经消息都等待全网确认会把通信和共识延迟引入模型路径。实际图应在受限数据面执行，版本与贡献证据再进入原有控制面。

当前 [ILM3 模型族](../../config/pon/model-family-evolution-v3.json)的图是三个专家的非空 mask，`arbitrary_topology=false`；[模型演化配置](../../config/pon/model-evolution-v5.json)只允许受限 base/router/expert 更新。这与自动发现任意神经组织不同。文本 relay Circuit 能检验协作工作流，但不能单独证明统一 latent space 或独立基础模型已经形成。

还必须区分调用外部老师的组合系统和独立学生模型。要支持后者，需要在关闭老师访问后评价新任务、长期能力保留和完整服务成本。黑盒外部轨迹没有提供老师全部内部状态、训练分布或知识，不能推出“继承所有长处”。

## 解析编辑与 HIA

[R15 接口复核](CELL_R15_INTEGRATION_REVIEW_20261213_ZH.md)保留实际得失：解析初始化加少量 BP 在小网络上节约 CPU，但更多误发可改变净收益排序；相同公开面板反复选方法不能充当新盲测。条件线性部分可以直接求解，非线性表征、路由选择、离散工具效果和长期任务信用分配仍需单独处理。

HIA 可用于有界参数更新、签名／承诺、数值 kernel、路由和状态机的明确实现。语言选择本身不会给出统计泛化、表征兼容或无需训练的证明。原 HIA 仲裁实测慢于相应手写 C++，因此收益必须按实际模块比较。残差证书若保证近似解保持参考解决策，资格也仅限数值等价，不保证这些决策对真实任务正确。

## 仍然缺少的整体验收

| 义务 | 为什么现有局部证据不足 |
| --- | --- |
| 授权轨迹与真实撤回 | 可读内容不自动取得训练、导出与再分发许可；本地读取协议不证明跨来源撤回已经完成 |
| 独立未来用户与标签 | 哈希、版本与多数签名不产生独立采样或真实终局 |
| 可用的新鲜 panel | R15 的旧订单 panel 即使理想完美也达不到假设门槛；必须另行冻结有区分力的前瞻实验 |
| 全成本净收益 | 训练、失败候选、通信、存储、验证和服务开销不能被省略或默认为零 |
| 全局风险与身份 | 局部 SQLite 或多个公钥不认证独立参与者、唯一预算和防整机回退 |
| 真实采用与下一次消费 | 历史 admission 或链上记录不是当前 FinalUse；需要现有 owner 和真实消费者联调 |
| PoN 公共资格 | 最便宜合法工作、完整交付、时钟与故障条件、独立安全及经济证据仍单独验收 |
| Foundation model 迁移 | 需要关闭老师后的跨任务、跨模态、长程及保留能力测量 |

仓库已有 [系统会计与采用条件研究](../../formal/system-accounting-research-v1/README_ZH.md)、[新鲜评价推导](../../formal/system-accounting-research-v1/fresh_evaluation_adoption_model_v1/DERIVATION_ZH.md)及 [V2 混合证据](CLUSTERED_NET_USEFULNESS_V2.md)。新工作应补真实连接与判别实验，不重复把已有数学组件当成缺失功能。本文不下调任何顶层 OPEN 义务，不把整理与发布文档写成完成部署。

2026-12-14 的后继证据见 [R17 原生数值接入与统计边界复核](CELL_R17_NUMERICAL_CIRCUIT_REVIEW_20261214_ZH.md)。该增量保留本文原始审阅范围、失败观察和各来源身份。
