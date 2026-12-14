# Cell 在线训练 R15 与 Chain 接口复核

日期：2026-12-13。本文是固定源码的研究接口复核，不替代[唯一开发计划](TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。没有运行训练、提交任务、支付、采纳模型或更改共识规则。

## 固定来源

Hepta R15 的真实来源为 [791783001fdc277486e13fbbafed48560306b1fc](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213)，不是把不同实验拼接成一次端到端运行。下表复核该提交的原记录；本次文档变更没有重跑或扩大其资格。

本次 Chain 审阅基线为 [432b52fad4a1bfe62ea6240ee73312a57db88be6](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/432b52fad4a1bfe62ea6240ee73312a57db88be6)。R15 原始实验使用的 Chain 来源是 `c8cdaf300e5d690c890e6811e90ad783f03c8763`；不能把其原运行归给本次基线或未来提交。

## 结果及工程含义

| 研究 | 固定记录 | 能支持的决定 |
| --- | --- | --- |
| 本地影子学习 | R15 概览记录 15,607 个消息块、2,624 个终局；先预测后写入，撤去 244 条后重建 15,363 条 | 已有可运行的有限本地接入口；仍需双授权、真实来源撤回及正式消费方联调 |
| 增加来源与连接 | 相同记录分到 1、4、32 个节点，640 组权重相同；自动选择 24 条边后留出少中 115 次 | 复制节点不创造新增信息；连边必须做代价、终局和成组消融 |
| 解析编辑与 BP | 同设置比较中，门控编辑加 4 轮 BP 为 68.44%，冷启动 16 轮为 68.27%；CPU 少 41.48%，差值描述区间跨零，平均多误发 61.33 次 | 可以研究解析初始化与少量 BP 的折中；没有预注册等效界，不能宣布等效或替代全模型 BP |
| 有用功主比较 | 单源与四源均为 84/123；44 组净差全零；原 Chain V2 资本为 1、门槛 40，终态 exhausted | 账本执行成功不等于正效用；没有由该比较取得收益或共识信用 |
| 订单面板的功效 | 固定 42 户下，完美答案、零成本、任意排序的资本精确上界约 9.68379617，低于假设门槛 20 | 在相同面板继续调参不能关闭该统计缺口；需要另行冻结的前瞻数据和有区分力的对照 |
| HIA | 有限仲裁穷举与原生动作核对；原仲裁测量 HIA 约 29.52 ns、手写 C++ 约 7.90 ns | 用实际等价性与成本评估 HIA；不预设性能收益 |
| 共识 | R15 的延迟交付模型保留 13 项 OPEN_PROTOCOL；原 source contract 有一项 Cargo.lock 不匹配 | 数学归约仍依赖真实服务、成本及历史条件；不能转为 PoN 激活资格 |

来源：[R15 概览](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/README.md)、[权重编辑对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/refit/README.zh-CN.md)、[44 组账本记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/chain/README.zh-CN.md)、[在线资本上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/online/use.zh-CN.md)、[共识条件与原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/consensus/README.zh-CN.md)。

## 接口归属与后继数值研究

Chain 已有 [V2 条件性混合证据账本](../../scripts/dev_clustered_usefulness.py)及[原生 retained-panel 接口](../../scripts/dev_retained_panel_ledger.py)。后者显式支持 `trnm-local-native-panel-cluster-join-v2`，绑定独立声明的错误预算与 create-only namespace；它不认证全局预算唯一性、样本独立性或完整物理成本。修正文档中旧的“仅接 V1”描述，不扩大其权限。

[Hepta admission 边界](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)保留现有 owner 的模型、generation、撤回、评价计划、导出许可与 payload 承诺。新实验应由原 Hepta owner 产生回执，Chain 消费有界承诺；不能另建训练 owner，也不能让链重组撤销本地撤回或重放真实效果。

后继若对固定特征的线性求解增加残差和决策裕量证书，所能证明的是：在声明的算术、正则化和输入界内，近似权重是否保持该参考解的离散决定。它不证明参考解正确、不产生新样本，也不认证模型效用。只有独立冻结的终局评价、完整成本、授权来源和原使用 owner 同时满足原条件，才可讨论采纳；数值证书本身没有支付、FinalUse 或 chainwork 权限。

[R17 后继复核](CELL_R17_NUMERICAL_CIRCUIT_REVIEW_20261214_ZH.md)记录实际原生分块、严格岭联合证书及新增统计边界；原 R15 数据、运行和失败仍按本文的原始身份保留。
