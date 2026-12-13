# Hepta 主线 45d60cb 增量审阅

## 来源与审阅边界

重新读取 GitHub 后，Trillionnium-Chain 主线仍为
59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88；hepta-runtime 主线仍为
4cecfc3a5d3e1ab227b663751a3057ee30cdd10a。hepta-private-ci 主线已到
45d60cb5b12d2e95ac6e6b115906014cb7372bd3，树
72588029a98c4f8d70e83d48d9fb9e919ef92d5c，提交时间 2026-12-10 18:22:26 UTC。

相对先前实际审阅的 adf2b4fa67d9c8e4a1856ad390d94772cad5403c，
GitHub compare 返回 ahead 31 / behind 0，共 49 个变动路径。
其中包含保留历史分支的合并，不能把 31 个提交计为 31 项新能力。
根逐项取得 49 个真实 blob，总计 2,713,217 字节；全部重算
Git blob 身份相符。SOURCE_MANIFEST.json 记录每个对象及 SHA-256。
本轮没有构建、运行或重演 Hepta 的测试及安全场景。

重点全文审阅了新 head contract、仿射编辑器、实际研究 consumer、
FinalUse 包装、独立研究 issuer、输入 reader、构建入口和范围文件；
旧大文件按真实累计 diff 确认变动位置。完整字节身份检查不冒充
对所有历史源文件重新进行逐行语义审计。

## 新增的实际能力

| 组件 | 当前源码实际提供 | 仍不构成 |
|---|---|---|
| HeadLearningContractV1 | 固定 encoder、feature schema、normalization、target units、objective、prior、generation、action 顺序 | 数据来源、目标真实性、语义声明的独立认证 |
| HeadStatisticsV1 | Q24 输入、i128 Q48 Gram/RHS；显式 action 重排；去重 sample ID；精确矩合并 | 不可信节点的正确训练证明、全模型参数合并或效用证明 |
| compile_affine_weight_edit_v1 | 固定特征的仿射约束；两次重正交；有限性、数值秩、残差和实际表示参数变化检查 | 全模型训练、精确实数最小范数证明、自动授权或 NDU 提升 |
| 研究 candidate consumer | 原 artifact owner 的签名发布及冷加载；调用方独立预期语义绑定 | 默认 daemon 已装配的多节点训练/执行产品 |
| FinalUse 前向保护 | 原 claim_final_use 与 with_verified_effect 包住真实 Cell forward、完整输出验证及两次 registry 当前性检查 | 独立生产信任根、跨 owner 原子撤销、外部 rollback frontier |
| Matrix/SQLite 变动 | outbox fragment 长度覆盖索引、已绑定类型的 SQL CAST、Linux 数据同步选择 | 多管理员分布式所有权或链共识 |

head statistics 的当前范围为 feature_width 1..64、action 数 1..16、
最多 65,536 行。每行 feature/target 的绝对值上界 8*2^24；
单项累加绝对值上界 2^16*(8*2^24)^2=2^70，小于 i128 上限。
样本 ID 去重只针对相同标识；源码明确不认证调用方给出的样本来源。

在最大形状下，Gram 与 RHS 的裸 i128 数据共
16*(65^2+16*65)=84,240 字节；65,536 个 32 字节 sample ID 另需
2,097,152 字节，尚未计 BTreeSet 和分配器开销。
这是基于源码边界的容量算式，不是序列化带宽或实测内存。
可加和的充分统计量有利于固定特征线性头的通信，但不能外推为
Transformer 或任意 Hepta Cell 权重的无损、免验证合并。

仿射编辑器上限为 256 个 feature、16 个 output、512 个约束，
使用 separate binary64 product 与从左到右累加；当前 norm 为
hypot fold，且 delta 为零时保留原参数字。其最小范数解释首先是
实数线性代数结论；返回值仍受数值秩和容差约束。
最终 owner 若要求精确参数字或保守舍入的预算，需要另外执行对应规则。

## FinalUse 边界需要更新，不能沿用“完全没有 consumer”的表述

native_owner_probe.rs 的 resume 确实冷加载签名 candidate，
并调用原 FinalUseAuthority 的活动 effect guard；回调内部含
registry 前后复核、SharedEncoderOwnerV1/CellHeadV1 forward、
action logits/value/uncertainty/abstention 完整比较。
绑定覆盖独立 contract、numeric head、payload、registry head/file/storage
和完整请求输入。应承认这一实际研究组合已经存在。

同时，ProvidedFeatures 仍直接返回调用方特征；artifact 时钟 NOW=20；
研究 issuer 使用临时 Ed25519 key；FinalUse 使用 compatibility constructor、
系统时钟和本地状态目录，没有外部 anti-rollback oracle。
Candidate 发布仍是 DENY_ALL，FinalUse 只授权给定 arithmetic 调用，
不赋予 Evaluation、选择或 controller dispatch 权限。
前后复核不等于所有 registry/withdrawal/FinalUse owner 共用一个原子锁。

新增模块没有修改先前审阅的 neuron_runtime.rs、Agentd config.rs、
learning-artifacts/owner_host.rs 或 contracts/final_use.rs。
这里的“不修改”依据完整累计 49 路径 diff，不是重新执行旧桥接测试。
旧 7b19 上 22 项桥接控制仍保持原执行身份，不能转移到本次主线。

## 已有执行证据的精确范围

affine compiler 的历史 test_v3.stderr 原件记录 205/205、0 skipped，
TEST_FIX_FMT_V3.json 记录 test/fix/fmt 的原命令及 exit 0。
根复算所保存 test/fix stderr 的 SHA-256，均与记录相同；
保存的 TEST_V3_STATUS.json 记录原任务 1a2551b66b1-e37d-1b9e3
succeeded、完整且未截断。

当前 weight_edit.rs 与 weight_edit_tests.rs 分别逐字节匹配历史最终
manifest 的 12,185 / 10,386 字节源码；当前 lib.rs 已变为 14,162 字节，
与历史 manifest 的 13,724 字节不同。因此只确认两份模块原件对应，
不把历史 205 项标为最新 45d60cb 整体重新执行通过。

当前 README/范围文件中的 199、166、35、4、27 等结果分别属于原
分阶段实验，且 scope.json 明确 historical_source_commit=a439f85...。
其“旧阶段没有 forward fence”描述不能拿来否认后继 final_use_scope
和真实 caller 的新增保护；反过来也不能抹去旧阶段局限。
本轮未取得这些全部阶段的新独立运行结果，不按最新主线累加测试数。

四个历史 log/status 的末尾空行规范化已单独保留原 blob、
原 SHA/字节数及规范化 SHA/字节数；原执行计数仍对应原件。
本轮另外取回这四个原始 Git blob，复算原 SHA/大小，并逐字节确认
当前版本恰好只少一个末尾 LF；原执行计数没有改写。消费原记录时
必须选择正确版本。

## 对 Trillionnium-Chain 集成的含义

应保留、复用这套语义 contract、原 artifact owner 和原 FinalUse owner，
在 Chain 侧定义新的版本化桥接绑定与真实调用方验证。
不能仅把新 digest 放到链上，就推导 teacher truth、样本权利、
模型改进、训练成本或去中心化授权已经解决。

文档同时纠正了既有 product 路径：durable operations writer 已有源码；
配置后的 objective ingress 已有路由；Rust/WASM UI 已有 HTTP transport。
默认 provider/production writer 仍为 None，实际 backend、部署和
跨 owner 恢复验收仍有缺口。这里应区分“源码存在”和“默认产品已装配”。
上述配置和 caller 没有在本次累计 diff 中改变；本轮记录文档修正，
不据此宣称完成新的产品执行验证。

跨 owner 撤销、受保护时间、独立持久 frontier、持久 provenance 索引、
真实多节点新数据学习及独立保留集验收仍未闭合。
撤销可约束未来授权选择，不能令不可信节点遗忘已取得的明文权重，
也不能自动撤回已经发生的外部不可逆 effect；协议语义必须正面写明。

## 固定源链接

- https://github.com/TrillionniumFoundation/hepta-private-ci/commit/45d60cb5b12d2e95ac6e6b115906014cb7372bd3
- https://github.com/TrillionniumFoundation/hepta-private-ci/compare/adf2b4fa67d9c8e4a1856ad390d94772cad5403c...45d60cb5b12d2e95ac6e6b115906014cb7372bd3
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45d60cb5b12d2e95ac6e6b115906014cb7372bd3/codex-rs/hepta-neuron/src/head_learning_contract.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45d60cb5b12d2e95ac6e6b115906014cb7372bd3/codex-rs/hepta-neuron/src/weight_edit.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45d60cb5b12d2e95ac6e6b115906014cb7372bd3/qualification/head_learning_contract_20261208/README.md

本审阅不修改 hepta-private-ci，不变更任何生产或共识资格。
