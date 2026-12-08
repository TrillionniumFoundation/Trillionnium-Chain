# Trillionnium–Hepta 集成对抗性审计证据稿

审计范围：主线真实调用路径、学习成果到运行时使用的权限与版本边界、近期 Hepta Head 分支、HIA 重写的整体验收状态，以及一个已完成红绿回归的结构性诊断缺陷。这里不是第二份开发计划；后续工作应回填原唯一计划。本稿不声称已运行整个 Rust 工作区或形成独立未来任务收益证据。

## 1. 固定源码范围

| 对象 | 本次读取的不可变提交 | 含义 |
| --- | --- | --- |
| Trillionnium-Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 2026-11-15 合并后的默认分支 |
| hepta-private-ci main | `494689d10dde0883f9140b9ed6c42f1c97833fac` | 2026-12-03 01:32 UTC，即纽约 12 月 2 日；与历史训练实验源码不同 |
| 最新检查的 HIA 分支 | `66b8702b492fcc531df32f48cb316931c4a4cdf9` | 父审计员核对 PR949 后提供的对象；替代早先 `1d950c66` 的“最新”统计 |
| Head replay 分支 | `3db98d56c31e74bdd893ec78cf84ef8da7c1233b` | 历史 dense head 的原生重放 |
| Prospective intake 分支 | `e3dced9803e91d8a3f98c0f573fe3d276d3a864d` | 暴露/重复输入拒绝的结构性检查 |
| Live owned target 分支 | `b1b0bf48c0b37cd2c115c8c8fadb3a444013794d` | 真实本地固定进程、一次执行栅栏与崩溃恢复证据 |
| 本次修改基线 | `dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236` | 父审计员分配的隔离集成分支；仅修改两个 Python 文件，无提交、推送、激活 |

读取同时覆盖链唯一计划、`CURRENT_IMPLEMENTATION.md`、`CURRENT_SNAPSHOT_V1.json`、`HEPTA_HANDOFF.md`、`NEXT_HEPTA_OWNER_BINDINGS_V1.md`、Hepta `docs/DEVELOPMENT.md`、学习/Neuron 的模块契约、实际 Rust 调用文件与保留原始日志。源码定位与文件 SHA-256 在 `SOURCE_REFERENCES.json`。旧的 `/workspace/scratch/ae7f2136a7e9` 三个参考工作树未修改。

## 2. 结论：可以作为目标架构的公共记录与协调层，尚未成为最后一层

仓库有详细开发文档、可复用的原生实现和大量负控，而不是只有概念文字。但是“已有组成件”与“当前两条主线已连成分布式自动进化系统”之间仍存在实质缺口。

Chain main 的 `docs/architecture/CURRENT_IMPLEMENTATION.md:20–37` 为 M00–M17 各模块登记的产品入口均为 0，集成与独立接受均为 false；`docs/development/CURRENT_SNAPSHOT_V1.json:7` 的 `runtime_implemented=false`。这应按其登记语义理解：它不是说所有 Rust 代码不存在，而是没有被登记为完整产品调用链。原生 Node、确定性状态迁移、交易/观察接口、任务与账本、模型闭包等组件确实存在。

Hepta 本身同样明确区分实现、调用、验证、接受与发布。`docs/DEVELOPMENT.md:30` 没有把文档或代码合并当成 `closedLoopLearning`、`longitudinalEfficacy`、`selfIteration`。`docs/modules/neuron.runtime/TECHNICAL.md:166` 指向真实 `NeuronRuntime`、Agentd 长生命周期边界和调用者，同时说明该源码存在性不等于 daemon 激活或产品运行证据。

因此可以保留“Chain 为 Hepta 提供异步的工作记录、可审计结算、版本承诺与公共发布”的方向；目前不能声称“每个去中心化 Neuron 已可独立训练、独立验证、全网安全升级并获得真实收益”。

## 3. 最高优先级集成阻断点

### 3.1 历史适配器叙述不能替代当前主线调用

Chain main `HEPTA_HANDOFF.md:201–228` 记述历史 Hepta PR1432/1433 在编译后的 `AgentdAutomationEffectHost` 中加入 `trillionnium-pon-local-v1`，保留 TaskFlow 一次操作账本和 FinalUse，向固定 Chain 二进制提交同一原始包并按同一身份查询。

但本次读取的 Hepta main `codex-rs/hepta-agentd/src/automation_effect_host.rs` 实际是：

- 第 43–45 行导入 `HttpProviderEffectAdapter`、对应配置和契约证明；
- 第 66–76 行的 host 字段是 `adapter: HttpProviderEffectAdapter`；
- 第 94–111 行配置含 `dispatch_url`、`lookup_url_template`，不是本地 PoN 二进制参数；
- 第 178 行实际实例化 HTTP adapter。

对固定提交的 agentd、learning-artifacts、taskflow、automation、neuron、infer-worker-host 目录执行 `git grep -n -i -E 'trillionnium|proof.of.neuron|pon-local|PonProvider'`，退出 1（这批目录未匹配），进一步支持“当前这些模块未直接接入该命名适配器”，但不据此声称整个仓库不存在任何其他协议接入。HTTP provider 理论上也可能指向外部服务；本次没有这样的部署配置、运行记录或闭环证据。

**关闭条件：** 固定当前 Chain/Hepta 源码对；在已有 Agentd/TaskFlow owner 下完成一条真正产品调用路径；提供提交、丢失 ACK 查询、冲突、旧观察、重组、撤销、冷启动及未授权副作用为零的证据。不能仅复制历史源文件、把旧 PR 号改为新号或新增第二套 operation ledger。

### 3.2 packet observation 的版本契约尚未冻结

Chain main `trillionnium/crates/trnm-pon-node/src/store.rs:7209` 真实发出 `pon-native-exact-packet-observation-v3`。`accepted_task` 可选对象的嵌套 schema 为 1；`HEPTA_HANDOFF.md:293,335` 却要求 schema-4 exact task settlement，且明确 legacy 3 不能满足 accepted-task 绑定。

`NEXT_HEPTA_OWNER_BINDINGS_V1.md:51–66` 已将此标为未解决的文档/实现与跨仓兼容性边界。这不是简单改字符串可关闭的问题：包、任务、owner、provider、输出、接受交易、链上下文、tip/generation、确认策略和未知/缺字段语义必须一起冻结。消费者不能凭“有 accepted_task 对象”推断已满足另一版本契约。

**关闭条件：** 原 M14 与 Hepta 协调器共同选择明确版本，发布正负 canonical vectors，验证当前生产者/消费者完整 JSON，覆盖缺 task、错 provider/output、相同 tx 下另一包、旧 tip、深度不满足、重组后失去 entitlement。原本完成的本地副作用事实不得随重组删除或触发重新派发。

### 3.3 签名与链观察不能替代当前源权限、选择和 FinalUse

`NEXT_HEPTA_OWNER_BINDINGS_V1.md:24–40` 将真实接收边界列得很清楚：`SignedHeptaAdmissionV1/V2`、`public_evaluation`、task/evaluation observation、闭包验证与本地 residency 都存在，但文档源码检查没有发现 production Node 调用 `SignedHeptaAdmissionV1/V2`；本仓也不实现外部 Hepta 的 `LearningArtifactOwnerService`、`EvaluationOwner`、`VerifiedArtifactSelectionV1` 或 `FinalUseAuthority`。

接收者必须从原 owner 独立取得当前、完整的预期上下文，不能让收到的 envelope 同时给出其自身的可信预期。PQ 签名正确不证明角色独立、来源权限仍有效、评价科学可靠或当前模型允许使用。闭包哈希正确不授权执行；current chain membership 与累计工作差不是 Runtime FinalUse 能力。

**关闭条件：** 当前 owner 生成 source/evaluation-purpose grant；每次关键使用前重新检查撤销、artifact head、generation、scope、资源预留和实际模型读回；保留 `DENY_ALL` 出版物的权限边界，不能为了贯通演示把 publication receipt 直接转换成授权。

## 4. 学习与收益证据：真实执行进展必须与未来效用分开

### 4.1 历史 adopt / NoUpdate 已有真实记录，但不证明学习更好

`CELL_LEARNING_BUSINESS_READBACK_V1.md:160–197` 锁定历史 Hepta `edf03ecb...` 与 Chain reader `9129e65b...`：`adopt-v1` 有 7 个原始 receipts，`no-update-v9` 有 6 个；后者合法省去拒绝后的 proposal。不能为格式对称补第 7 个虚构 receipt。

同文第 171–172 行明确：该实验的 evaluation 已暴露、非独立控制，选中 candidate 在下一任务答错。这组证据证明若干原生训练/选择/读回边界曾执行，不证明独立消费、未见任务改进、永久模型进化或当前两主线兼容。本轮重跑 reader 也不是重新训练、支付或验证现实效果。

相同文档后来的 development payment 扩展保留 `native-development-ledger-unit` 与原生开发支付观测；它不是外部客户资金。必须区分合同服务费、改进奖励与 fork weight：合格 NoUpdate 可以完成服务合同，不能因此领取虚构模型改进奖励；评价票数也不应直接成为工作量。

### 4.2 最新 live owned target 是真实本地执行闭环的一部分

本次独立读取 `b1b0bf48` 保存的原始日志并重算哈希，而非只转述 README：

| 原始证据 | 本次读取结果 | 可以支持的结论 |
| --- | --- | --- |
| `native-attempt-03/native-tests.log` | 13,959 bytes；SHA-256 `64f2e66887e52f4dccb31916892b313b84dca0845635ac63af9b3125dcd280fd`；三个 example 套件分别 40 pass/1 ignored、28 pass、40 pass/1 ignored | 对固定历史源构建的聚焦原生回归；套件复用测试，不应报成 108 个独立系统验证 |
| `strict-clippy.log` | 181 bytes；SHA-256 `5b314164c34a2496c60a53c96998a9b44145c8e3ae2e8fac5c4325cae67e0690` | 该原始 scoped Clippy 通过，不是全工作区或最新 head 的验证 |
| `02-normal-fresh.stdout` | `FRESH_UNQUALIFIED_COMPUTATION`，`m12_unsettled=true`，wait4 CPU 85,840,000 ns、wall 134,659,677 ns | 真实固定程序启动与本地成本观测；没有结算、完整成本或独立模型效用 |
| 三个真实 crash cuts | running/computed/complete 的实际 owned invocations 为 0/1/1；冷恢复为 running_unresolved/running_unresolved/complete | 崩溃不重新派发；不确定性保留，不伪造成功 |
| `16-rollback-owned-reentry.stdout` | 保留独立 target 后 `HISTORICAL_ONLY`、complete；未再执行 | Node/M12 回滚不使保留的 target 一次栅栏遗忘已有副作用 |
| `17-rollback-original-owner-control.stdout` | 原恢复 Node 的真实 begin 为 `New`，`fresh_prediction=false` | 负控确实走到可重开的原 owner；额外 target fence 有实际作用 |

保留的 SUMMARY 记录 24 个外部命令、5 次实际 worker 调用；ELF 13,038,592 bytes、SHA-256 `5c72647b6d9f69a84d6c867ca06faa98be552021bcb575cc8693467cde66f916`。真实被测源码是 `1a51f678f476e42da9dfd2628f9bb45bef0d79a5`、tree `85d7c36eb21a69b5a88733b89eaccdd346336eca`，不能把证据整理分支 b1b0 当作重新运行的源码。具体逐文件哈希与有界摘要见 `live-owned-retained-verification.json`。

这些进展值得保留：固定 ELF/解释器/桥接文件、真实 process owner、真实 Node/M12 begin、durable once fence、postcheck、拒绝任意 worker 程序与冷恢复观察。但是整个 host 与 target 同时回滚、同 UID 管理员篡改、内核/动态加载器/标准库依赖仍在信任边界；`KERNEL_PREEXEC.json` 不是远程硬件证明。

正常路径的 grade `+1` 来自 synthetic declared labels：一个 future 配对行 candidate-only 成功，另一个 retention 配对行双方成功。其因果/统计含义远不足以证明未来效用。成本没有写入 M12 的 record_costs / complete / bind_delivery / payment 闭环。原文 `HEPTA_HEAD_LIVE_OWNED_TARGET_V1.md:106–140` 保留这些资格为 false。

### 4.3 隐藏标签和防重放的边界

`HEPTA_DENSE_EVALUATION_BOUNDARY_V1.md:40–94` 将 predict 与 grade 分离，两个非空 panel 总计最多 64 行，并对 context + 完整 Q24 特征作域分离哈希、跨 panel 去重、对已知训练输入拒绝。真实 gen3 训练行被作为 future 输入时拒绝，是有价值负控。

但不同文件、不同 key、相同管理者开的不同进程或 API 不接收 label 都不证明独立控制。哈希去重仅覆盖声明过的精确有效特征，不自动覆盖语义重复、编码器变化后的重用、未披露历史暴露、选择过程窥视标签或重复试验择优。未声明训练全集的“known inputs”表不能证明自身完备。

Hepta main `docs/readiness/LEARNING_EVALUATION_EXECUTION.md:14–42` 已要求预先冻结评价计划、控制、预算、样本数、停止/多重比较规则，进行 confidence/retention/safety 检查，并要求至少三个分别固定身份的快照跨至少两个未来日历窗口。快照身份互不相同不代表操作者或评价信任域独立；独立评价、未来 holdout 与权限仍须各自成立。连续运行 20 小时不能把历史重放变成这类未来证据；需要在新数据真正出现前承诺预测、然后等待有权限且独立的结果观测。控制实验可以持续推进，但结果必须仍标 exploratory/controlled/insufficient_evidence。

## 5. HIA 实际完成度：局部迁移可计数，整链完成不能按文件数推算

对最新检查的 `66b8702b:config/hia-migration-v1.json` 直接解析得到：

| 登记项 | 数值 |
| --- | --- |
| native components | 504 |
| native foundations | 142 |
| components 的 node_integration_complete=true | 0 |
| foundations 的 node_integration_complete=true | 0 |
| 保留 legacy Rust packages | 26 |
| retirement_accepted=true | 0 |
| whole_chain_native / old_stack_can_be_removed / production_activation | false / false / false |
| blocking gates | 9 个，全部 OPEN |

九项是 system-io、persistent-node、cryptography、node-integration、service-budget、cross-target、model-loop、consensus-research、retirement。原始 registry SHA-256 为 `a5c4252d6815656b2d732d83575368c11e762e4dc271334903e9f1d2877b90ca`；统计在 `hia-status-66b8702b.json`。

较早计划段落的 443/120、历史 AUDIT 段落的 92/30，以及先前 `1d950c66` 的 499/140 都不可当作最新状态。最新增加的 release-finality 文件读取/验证 owner 仍明确未解决独立 pin 来源、原子文件快照、live Node、durable acceptance 与 activation。

不能把 504 个 kernels 除以一个任意分母给“整链完成百分比”。代码移植、语义等价、原平台支持、完整节点集成、实际学习闭环、经济/公开网络安全、性能服务预算分别是不同验收轴。现在删除 Rust 参考实现或其依赖链会移除尚未被完整替代的 owner、差分 oracle、运行和恢复能力。

## 6. 本次已关闭的真实代码缺陷

文件：`scripts/ci/chain_hepta_qualification.py`，原基线第 564 与 774 行；回归位于既有 `test_chain_hepta_qualification.py`。

**缺陷：** 总体 `learning_issues()` 和逐阶段 `stage_qualification_gaps()` 都只把 cold_fetch/installation/load/next_task 的 manifest/bundle 与 learning.selected_* 比较，却漏掉 selection 阶段。攻击材料可以令 selection 指向另一 artifact 或缺失 hash，随后 load 指向声明的 selected artifact；诊断仍返回 `learning_blockers=[]` 且 `selection.stage_context_consistent=true`。UPDATE 与 NO_UPDATE 两种路径均可复现。

**影响级别：中等诊断/证据关联缺陷。** 这会掩盖选择来源与后续加载的断裂，污染“哪个阶段材料一致”的审计结论。原 reader 始终 HOLD_NO_GO、所有 production/FinalUse 权限始终 false，故本次没有证明它能越权激活模型或直接支付。

**修复：** 两个现有版本比较集合各加入 `selection`；不改 wire schema、签名域、训练或评价结构，不将声明证据升级为可信证据。NoUpdate 的 selection 也必须绑定实际保留的完整 parent manifest/bundle。

**红绿：** 新增一个 test method、8 个 subcases：UPDATE/NO_UPDATE × manifest/bundle × null/foreign。先在原生产代码运行，8 个负控全部失败；修复后同方法和既有 qualification/command_binding/identity 三个模块合计 95 tests 通过。回归还验证后续 load 与 next_task 的一致性不会反过来掩盖错误 selection，并保持总体 HOLD 和 production_activation=false。`git diff --check` 通过。

原始日志：`selection-binding-red.log`、`selection-binding-green.log`。基线源码未变更签名、Rust 或节点执行逻辑；未为这项 Python 修复声称运行 Rust 全图。父审计员会在最终集成候选上执行适用的整体门禁。

## 7. 保留与重构建议

### 应保留

1. 一个 durable domain 一个 writer；TaskFlow/kernel.operations 记录真实副作用，链只改变当前 entitlement，不回滚现实事实。
2. Unknown 必须按原 idempotency key 和原始包查询；不能更换 operation ID 把疑似执行改成新任务。
3. 训练产生不可变 next-snapshot candidate；当前执行的模型、目标与权限不能由候选自己改写。
4. NoUpdate 是完整合法结果；服务履约、模型改进和工作安全分开结算和审计。
5. 模型完整闭包、源权限、withdrawal、schema/dtype/shape、loader profile、generation 和资源预留一起验证；缓存也检查这些事实。
6. 原生差分 oracle、失败日志、崩溃/旧观察/错误 source controls 和 HIA 的尚未退休登记。

### 需要在原 owner 之间完成的集成

应将现有契约连成一条受控路径：当前 source/evaluation-purpose 权限 → 真实训练与全成本 → 冻结独立评价 → Select/NoUpdate → 同一任务/包结算身份及当前确认策略 → 完整版本闭包冷取 → safe loader 与 fresh FinalUse → 新普通任务实际 loaded-model 读回 → canary/rollback。各箭头都需要当前 source pair、durable state 与失败恢复，不是只传一个 hash。

把“普通节点推理”“局部 Cell/Head 适应”“跨节点版本发布与结算”“基座/拓扑/共识升级”分成不同时间尺度。用户任务、每个 tick 与 token 不应等待出块。共同 Cell 集合只说明具备某些 bytes；完整模型必须由明确版本根与全部依赖闭包定义。去中心化分发也不能召回已取得的副本，withdrawal 约束后续可信节点使用，而非物理消除所有传播。

Hepta main `SHARED_ENCODER_STEM_CELL_EXPERIMENT.md:8–40` 的共享 Encoder、轻量 per-Cell heads 是可测方向，但 421M 重复部署、候选模型参数量与 4096 Cells 容量都是需实测的假设；第 34 行明确当前 Vec clone 无 zero-copy 证据。应测真实 encoder+head+route+queue+checkpoint 各段成本、冷/热缓存、串行与共享权重对照、前景推理公平性；不能把“节省权重存储”直接当作线性增加有效计算吞吐量。

## 8. 研究支持与实施约束

- [VeriLoRA，NDSS 2026 官方论文](https://www.ndss-symposium.org/wp-content/uploads/2026-f2361-paper.pdf)：表中单样本 mini-batch 的证明 121.93–249.38 秒，验证 1.87–3.73 秒，commitment 另需 156–554 秒；环境包含 192 核 EPYC、503.35 GB RAM 和 A100 80 GB。可借鉴精确定义 LoRA 计算语义和验证关系，但不应外推为廉价全模型共识。其 Hyrax/BLS12-381/离散对数及经典 ROM 依赖也不满足“原样抗量子”。正确计算证明仍不证明效用。
- [Fang 等，Proof-of-Learning is Currently More Broken Than You Think](https://arxiv.org/abs/2208.03567)：已有训练轨迹类工作证明可受到低成本伪造；项目必须对最便宜攻击策略而非诚实训练时间建立工作下界。它不证明所有训练 ZK 方案不可能。
- [Choi、Shavit、Duvenaud，Proof-of-Training-Data，NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/file/03e33e1f62e3302b47fe1d38a235921e-Paper-Conference.pdf)：可借鉴预承诺随机性与局部数据归因设计，但其 verifier 信任/数据访问与启发式检查不能自动成为无需信任的公开 PoW。
- [Bagdasaryan 等，How To Backdoor Federated Learning，AISTATS 2020](https://proceedings.mlr.press/v108/bagdasaryan20a.html)：诚实执行聚合或拥有训练计算证明，不等于候选权重没有后门；需要独立数据、鲁棒性和切片退化检查。
- [Dwork 等，Generalization in Adaptive Data Analysis and Holdout Reuse，NeurIPS 2015](https://proceedings.neurips.cc/paper_files/paper/2015/file/bad5f33780c42f2588878a9d07405083-Paper.pdf)：多次依据同一 holdout 选择候选会使原始统计假设失效。锁定一个数据文件 hash 不会消除自适应泄漏。

下一批最有价值的工作是关闭当前主线 owner 调用和 observation 版本契约，然后做独立未来任务与原预算下的端到端实验。增加更多局部 receipts、更多签名 key 或更长重复运行，不足以替代上述缺口。未得到真实第三方来源/独立评价/后续未来窗口/生产 owner 授权的项目必须保留 OPEN，不能由本地脚本把它们改成闭合。

## 9. 继续追踪：当前 wire 并不是差一个版本号

### 9.1 三种不同类型必须分别解释

当前 Node `exact_packet_observation` 生产 21 个顶层字段，`accepted_task` 非空时有 8 个字段。当前 Hepta Agentd 所调用的 HTTP adapter 却消费另一套四字段 `WireAck`。两者的顶层字段集合没有交集，且 HTTP 类型有 `deny_unknown_fields`。因此在不另建翻译层的前提下，任意当前 Node v3 完整响应都不可能被当前 Hepta `WireAck` 解码；只把 v3 字符串改成 v4 不改变这个结论。

**Chain 生产字段逐项映射：**

| 当前字段 | 实际语义与检查 | 不能推导的权限或事实 |
| --- | --- | --- |
| `schema` | 固定字符串 `pon-native-exact-packet-observation-v3` | 没有已发布的 schema-4 wire 定义可由它自动升级 |
| `block`, `stored_exact` | 本地已保留 packet 的链协议 ID，原始编码逐字匹配 | `block` 不是 HTTP effect key，也不能按长度直接当作原始 packet SHA-256 |
| `block_height`, `block_chainwork_hex` | 本地保留块的高度与 512-bit 累计 work；没有本地包时 null | 不等于接受任务、模型收益或最终性 |
| `active_tip`, `active_tip_height`, `active_tip_chainwork_hex`, `generation` | 一个当前视图的 tip、高度、累计 work、本地链视图 generation；返回前再次核对 tip/generation | 不能转换成 Hepta Runtime 的本地模型 generation；不独立证明调用者期待的网络/参数/genesis |
| `active_chain_member`, `active_depth`, `active_work_depth_hex` | 当前祖先关系及派生高度/work 差；inactive 时差值 null | 差值不自带确认阈值、威胁模型或 finality certificate |
| `active_membership_sql_lookups`, `active_membership_sql_budget` | 本地祖先查询的资源诊断 | 不是共识字段或服务吞吐保证 |
| `accepted_task` | null 或下述八字段单一接受事务观察 | null 不是未执行证明；缺失可源于多接受包、状态裁剪、inactive 或尚未接受 |
| `local_target_only` | 固定 true | 只能描述当前观察目标 |
| `global_absence_authority`, `confirmation_authority`, `finality_authority`, `execution_authority`, `production_activation` | 均固定 false | 消费者不能因前面存在正面观察而把这些权限翻转为 true |

**嵌套 `accepted_task`：** `schema_version=1`；`task_id`；`owner`；`provider`；`output_sha256`；`accept_tx_id`；`accepted_in_exact_packet=true`；`current_status="settled"`。`task_observation.rs:76–185` 从选定 legacy/PQ wire 解码，要求恰好一个 tag-5、64 字节 task/output payload、事务根匹配、当前任务状态与 sender/output/provider 一致且 settled/remaining=0。PQ 路径的 `accept_tx_id` 是实际 signed-wire ID；不能换成 signature-independent statement ID。该观察不解释 `output_sha256` 的 Hepta 模型含义：它只是链上绑定的输出字节。源注释与集成测试都说明，测试输出只是 stand-in digest，不是已评价模型。

**Hepta 实际 HTTP wire：** `codex-rs/model-provider/src/provider_effect.rs:496–527` 只认 `effect_key`、`payload_sha256`、`provider_operation_id_sha256`、`status`。wire 本身没有 `schema_version` 字段；构造出的内部 `ProviderEffectAck` 使用 effect 协议版本 1，HTTP header 也传这个版本。该版本与 PoN observation v3/v4 是不同协议。`status` 仅 accepted/completed/rejected；随后分别验证 key 与 exact payload digest。它不能表达当前 chainwork、task settlement、model selection 或 FinalUse。已有 ACK 后附一个 `accepted_task` 也被拒绝，而不是自动启用模型升级。

### 9.2 已执行的原生解码负控

新增证据在 `wire-conformance/`。使用原 Hepta 主线 `WireAck` 第 496–503 行逐字提取，包含原 serde annotation；excerpt SHA-256 为 `3925907dca4b59d2deb60b4864f6c6420635a27837e8dc2769a5debda820350e`。在配置的 CPU 主机上以 Cargo 1.95.0 离线编译，serde/serde_derive 1.0.229、serde_json 1.0.154，全部 11 个解析依赖的版本和 registry checksum 对齐原 Hepta Cargo.lock。

9 个 synthetic schema 用例覆盖 valid four-field ACK、完整 v3 字段、仅改名 v4、CLI 包装、ACK 附加 accepted_task/native_observation/execution_authority、缺 operation identity、重复 status。原类型全部达到预期，进程退出 0。仅移除 `deny_unknown_fields` 的独立注入变体错误接受三个附加字段用例，退出 1，证明这些负控能够检出宽松解析退化；**这不是宣称原解析器存在这项缺陷**。

第一次离线解析依赖图自动选中了更高版本的 itoa/syn/unicode-ident/zmij；身份检查拒绝执行并保留 `attempt-01/RESULT.json`。精确 pin 到原 lock 后才执行原生负控。原始 stdout 的 SHA-256 为 `01f1526209dfedafb41ce68ccf43c2b0510991fda5c70dcd7fb87c003f14067b`，11 个取回文件再次校验 SHA-256 全匹配。

这个实验关闭的是“原 serde 边界能否接受这些形状”的可重复判定，不是整个 `parse_wire_ack` 后续摘要/status 语义，不是 HTTP 服务器、Node 生产、完整 daemon 或当前两仓产品路径的资格。输入文件有明确 synthetic 标识；没有借用伪造 fixtures 冒称原生 Node 输出。

### 9.3 Original owner 决定哪些事实，不能由适配器补造

| 事实 | 原 owner 与当前真实类型 | 当前链观察能否代替 |
| --- | --- | --- |
| 源数据用途、withdrawal、artifact 最新 head | Hepta artifact/withdrawal owner；Chain `HeptaArtifactAdmissionV1` 携带 17 项 owner facts，其 V1 编码还含版本项 | 不能；`SignedHeptaAdmissionV2::verify_for_context` 必须比较独立当前 expected admission，不能从收到的 envelope 反推 expected |
| 选择的具体权重及独立 selector | Hepta `SignedArtifactSelectionV1` 绑定 registry/head/current witness/trust、artifact/generation/predecessor/content、objective/support/compatibility、selector credential/authority epoch/expiry | 不能；签名选择只允许确切不可变加载，本类型明确没有 activation/canary/promotion/effect 权限 |
| 一次真实效果的 durable identity 与不确定性 | 原 TaskFlow/kernel.operations；`AuthorizedEffectIntent` 绑定 run/step/attempt/operation、subject/destination/payload/scope/policy generation；`ProviderEffectKey` 保留跨物理尝试的逻辑身份 | 不能；链当前分叉变化不能清除曾执行的真实效果 |
| 到适配器入口前的 live authority | Hepta `FinalUseAuthority` 与 `FinalUseBinding`，后者绑定 subject/destination/request/scope/payload；原 revocation owner 和一次 nonce 消费维持栅栏 | 不能；合法接受任务和合法 selection 都不能自行签发 FinalUse |
| 已加载权重与前景请求是否使用该版本 | 原 inference/Neuron runtime 与 loader/resource owner，绑定 runtime generation、实际 tensor/feature readback 与下一任务 | 不能；“已取到 bytes”与“已消费模型”是不同事实 |

其中 `HeptaArtifactAdmissionV1` 的 17 项是 operation、artifact、owner_admission、family、source_digest_profile、可选 parent、generation、withdrawal_scope/head、registry_head、evaluation_plan、task_scope、export_permission、payload_digest/len、created/expires。这些 owner facts 已有强类型，仍没有自动产生允许任意候选升级的许可。

### 9.4 两个容易在接线时引入的高风险反例

**局部未找到被变成全局未执行。** 当前 Agentd `automation_effect_host.rs:358–359` 正确地把 HTTP `NotFound` 和 `Unknown` 保持为 Indeterminate；不过同一 Hepta 主线的通用 `ProviderEffectTaskFlowDriver::lookup` 在 `authorized_effect.rs:410–412` 会把具备 qualified provider 合约的 `NotFound` 解释为 `ProvenAbsent`。这针对其原 provider 语义，不是当前 Agentd 中已触发的缺陷。但新的 PoN adapter 若把某 Node 的 `stored_exact=false` 映射到这个 `NotFound`，就会把“另一 peer 可能已收到/执行”错误提升为可重新派发的事实。负控必须模拟 A 已接收且 ACK 丢失、B 查不到，并证明不会派发第二次；原 key 和 terminal facts 始终保留。

**支付成功被变成模型授权。** 一个包可以真实接受任务、绑定正确 output digest、拥有足够本地 work-depth，但仍对应过期撤销头、错误实际 parent、另一个 evaluation decision 或不兼容 tokenizer。若适配器据此直接输出 Runtime activation，链没有验证的事实会被悄悄补造。应在原协调器把 evaluated release、proposed parent 与实际 loaded-parent/readback、decision identity、完整 closure/profile、原 owner generation 绑定为明确版本的上层 handoff，并由各 owner 重新检查。HANDOFF:340–346 明确说这些语义不是已经存在于 TCM1/TCR1 或所谓 schema-4 packet-status 中的新字段；本轮不能擅自命名/冻结一个新 wire 冒充原协议。

### 9.5 跨仓抗量子边界仍未迁移

链的 PQ-only `SignedHeptaAdmissionV2` 是研究接收类型，不能使其外部 owner 自动抗量子。固定 Hepta main 仍在以下实际安全边界使用 Ed25519：HTTP provider contract attestation（`model-provider/src/provider_effect.rs:174–239`）、artifact selector（`hepta-learning-artifacts/src/selection.rs:18–19,323–327`）、FinalUse grant（`hepta-contracts/src/final_use.rs:18–19,572–577`）。

因此“Chain 的某个证明/签名已采用 ML-DSA”不能推出“Hepta 模型发布、选择、最终执行全程抗量子”。需要跨 owner 的版本化信任根和撤销/轮换迁移、域分离、持久记录兼容、禁止经典 OR 回退的 PQ profile，以及真实端到端负控；不能只替换一个链 SDK 的验签函数。

## 10. 本轮能否安全关闭，以及端到端依赖

这张表是原 PN/I06–I10 路径的审计依赖投影，不建立第二套计划，也不把未来方案记为实现。

| 原边界 | 当前可用事实 | 本轮结论 | 关闭所需证据或前置 |
| --- | --- | --- | --- |
| 同源材料中 selection 版本关联 | reader 已存在；本次发现且修复缺失比较 | **已关闭这个具体诊断缺陷** | 红绿 8 subcases、95 tests；总体 HOLD 不变 |
| 当前 HTTP decoder 与 Node v3/v4 形状兼容性 | 精确源码及原生 serde 执行 | **已关闭“不兼容是否真实”的调查问题；集成仍 OPEN** | 不能直接互传；需要原协调器的明确适配契约 |
| I08 observation schema-4 定义 | Node 是 v3；旧文档同时写 v3 对象和后续 v4 要求 | **不能安全关闭** | M14/Hepta owner 冻结版本、canonical vectors、缺/未知字段语义、同包/同任务绑定 |
| I06 当前 source/evaluation-purpose grant | 已有 owner admission types 与研究验签；最新 head shadow 仍 DENY_ALL | **不能由本轮脚本补造** | 当前真实源 owner 的 scoped grant、训练暴露与撤销头、实际源执行回执 |
| I07 独立评价与选择 | 原生计算/评分/选择工具，历史暴露和 synthetic 控制 | **未证明效用** | 冻结 equal-budget baseline、独立未来样本/标签、全尝试记录、retention/safety、统计阈值 |
| I08 当前 ordinary TaskFlow → Chain | 当前 main 是 HTTP adapter；无该路径的 PoN consumer | **不能只改版本号关闭** | 在原 TaskFlow owner 接入并测试 exact payload、lost ACK、Unknown、多peer缺失、重组，不创建第二账本 |
| I09/I10 完整模型冷取与 Runtime 使用 | Chain closure/residency 等组件；本地真实 owned-target 部分闭环 | **产品调用仍 OPEN** | 选定版本/闭包/资源预算、原 selection/load owner、fresh FinalUse、三轮真实 next-task loaded readback 与 canary/rollback |
| PN1/PN2 公开工作安全与有界服务 | 独立共识/资源审计项 | **不是本次 decoder 实验可关闭** | 公网 PoN 声明仍以相应研究与原预算验收为前提；受控 I06–I10 工程可先推进 |
| PN4/独立储存与结算 | Byte commitments/本地开发账本不等于完整现实成本 | **OPEN** | 独立原付款 owner、有效服务、完整成本、funded repair/byte-time 责任 |
| 全程 PQ | Chain 局部 PQ 组件；Hepta 以上三个权限入口仍 Ed25519 | **OPEN** | 原 owner 的 PQ trust-root/rotation/revocation 迁移，兼容与降级负控 |

下图给出验收关系而非已经执行成功的流程。源权限、链 entitlement、完整 bytes 与 FinalUse 必须在加载入口相交；链重组不能回滚原副作用账本。

```mermaid
flowchart TD
    A["Source 与 withdrawal owner"] --> B["真实训练候选与完整成本"]
    B --> C["独立 evaluation 与 selector"]
    C --> D{"Select 或 NoUpdate"}
    D -->|Select| E["选定 release 与完整 closure"]
    D -->|NoUpdate| F["实际 retained parent"]
    E --> G["原 TaskFlow 意图与一次效果账本"]
    F --> G
    G --> H["同包任务接受与当前确认策略"]
    H --> I["当前链 entitlement"]
    H -->|重组或不确定| J["暂停后续资格并按原 key 对账"]
    E --> K["M09 冷取与兼容性验证"]
    F --> K
    A --> L["Fresh owner 状态与 FinalUse"]
    I --> M["Loader 与 runtime generation fence"]
    K --> M
    L --> M
    M --> N["普通下一任务实际加载读回"]
    N --> O["Canary 与 retention 窗口"]
    O -->|接受| P["下一快照发布资格"]
    O -->|拒绝或未知| Q["保留或回滚已授权 parent"]
```

这条路径中的类型、数据、权限和现实证据缺一项都不能由另一项代替。尤其不能通过 Node 的 `accepted_task` 多加几个自报字段来创建独立评价，不能通过 HTTP `completed` 创建链最终性，也不能通过签名合法创建统计上的未来收益。

## 11. W1 历史材料复现阻断点已关闭，现行使用仍正确拒绝

在 main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` 的独立 `test/chain-proof-gate-20261207-06bb` 工作树中，原 `scripts/ci/test_w1_upstream_security.py` 首次结果为 13 PASS / 1 ERROR：稀疏检出缺少 `evidence/pon-w1-full-v2-20261105/succinct.bin`。原 `w1_upstream_security.py --require-current` 也因该缺失退出 2。初次错误和子进程真实退出码全部保留，未用成功 wrapper 的退出值覆盖。

本轮按原 mapping 列出 16 个项目文件、6 个保留证明相关文件、1 个压缩上游快照，合计 23 个文件、1,268,614 字节，最大单文件 375,928 字节；再加 register/mapping，即 reader 的 25 个真实输入。仅补齐其中缺失的 7 个 Git 文件，共 950,176 字节。每个文件均核对原 Git blob、字节数和 SHA-256，执行前后原身份不变；checker、测试、fixture、配置、权限和资格均未修改，工作树保持干净。

| 原始命令 | 补齐材料前 | 补齐材料后 |
| --- | --- | --- |
| `python -B scripts/ci/test_w1_upstream_security.py` | 13 PASS / 1 ERROR，退出 1 | **14 PASS / 0 ERROR，退出 0** |
| `python -B scripts/ci/w1_upstream_security.py` | 未执行这一模式 | 退出 0，`KNOWN_AFFECTED_SELECTED_PROFILE` |
| `python -B scripts/ci/w1_upstream_security.py --require-current` | 退出 2，`missing source` | **退出 2，`selected proof profile is not eligible for current use`** |

最后两次 CLI 的 stdout 完全相同，SHA-256 为 `ee34488048e35a2797411174cdfe4b74ec7ce8c2e09a7ea5e671cb2795f7ba29`；current-use 模式另外写拒绝 stderr 并以 2 退出。这表明“历史材料可读取并诊断”与“允许当前采用旧证明”保持分离。完整前后材料和依赖闭包见 [proof-gate 复现说明](proof-gate/README.md)、[结果与命令回执](proof-gate/RESULT.json)、[原始 Git 身份列表](proof-gate/REQUIRED_GIT_BLOBS.json)。

该原 reader 按冻结的 2026-11-11 上游观察，报告三个 backend 中合计 15 项受影响锁定包实例，即 5 个包各出现在 3 个上下文，不是 15 种独立漏洞。两个 verifier 的 SDK 声明为 `=3.0.6`，guest-v2 为 `=3.0.3`。`UPSTREAM_AFFECTED_LOCKED_PACKAGES`、`NO_REVIEWED_MIGRATED_PROFILE`、`REGENERATED_PROOF_AND_VERIFIER_BINDING_REQUIRED`、`HISTORICAL_IDENTITY_REQUIRES_MIGRATION_REVIEW` 仍全部存在。

这 14 项测试中 1 项读取真实所选源码，其余是原测试自建的 synthetic 临时负控；没有重新生成或验证 zk 证明，没有重现 W1 漏洞，没有执行 Rust verifier/prover，也没有更新依赖。`current_proof_use_eligible`、`migration_approved`、`fresh_verification_performed`、`actual_w1_exploit_reproduced`、`whole_chain_pq_qualified`、`production_activation` 均仍为 false，量子位强度与寿命失效界仍为 null。冻结 reader 不代表重新查询了最新上游公告；源码声明和历史 bytes 的绑定不代表观测到真实加载的 crate 闭包。

因此，本轮关闭的是**缺少原 Git 材料导致审计无法复现的工程阻断点**。旧 profile 的安全迁移、全关系和递归验真、新旧 receipt 拒绝/接受边界、现行准入及完整 PQ 组合资格仍需沿原协议单独验收，不能用这次 14 PASS 抵消。
