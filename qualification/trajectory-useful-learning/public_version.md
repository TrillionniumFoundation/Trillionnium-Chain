# 验证预算、模型代次与消费记录能证明什么

**验证许可被消费，只能说明一次验证预算已扣除。** 本次本机实测中 3 次预留全部扣除，其中 2 次绑定错误，另 1 次在重启后成功领取并随即丢弃。生产者工作记录、另一个核验所有者的预留和真实消费证据均为零。对消费端的三窗记录，还需把原计划的候选标识与实际报告逐窗核对。两个检查都无法证明外部授权或真实受益。

[预案](public_version_protocol.md)定于 7093644cff3f13ba248d4d72f93cec6d03861f2d。[汇总](public_version_results.json)来自开发节点和本仓既有公开合成样例。原生样例和三窗样例是各自独立的对照。对应表是事后固定的测试输入，只能用于回归。未产生外部许可、真实交易、工作证明、部署、奖励或共识变更。

## 一次领用的完整边界

[Rust 探针](public_version_probe.rs)调用[已有开发夹具](../../trillionnium/crates/trnm-pon-node/tests/grouped_verification_authority_v0.rs)的固定样例生成函数。节点和两个 SQLite 日志均在临时目录。测试只接受编译时固定的材料，不读取外部提交，也不输出许可、密钥、签名、模型或动作。

| 观察位置 | 实测 | 能证明的范围 |
| --- | --- | --- |
| [模型材料](../../trillionnium/crates/trnm-pon-node/src/grouped_verification_authority_v0.rs) | 身份版本、矩阵元素、请求各改一个值，原有关系均拒绝。到期边界也拒绝 | 既有 FrozenRelation 对准备好的 INT257 模型承诺和请求重新核对 |
| [单个研究日志](../../trillionnium/crates/trnm-pon-node/src/grouped_fresh_admission_v0.rs) | 上限 256，预留 3，已扣 3。到期无法预留。错误胶囊及模式各消耗一次，重复领取均失败 | 单一受信日志内的预算和请求绑定 |
| 同一日志重开 | 另一策略不能领用或重开。原策略可重开并消费未领取的第 3 项。再重开后不能重复领取 | 检查重开下的持久状态。最后一个内存令牌未执行任何工作 |
| 另一个多接收者所有者 | 两个接收者共享上限 8，单个候选上限 4。前一日志操作前后预留都为 0 | 此处只验证策略和日志分离。没有跨日志、跨机器或抗回滚的全局上限 |

单个日志的 `reserve_verification` 会核对当前分支与时间。之后 `claim_verification` 按策略及请求标记该次预留已使用，参数中没有新时钟或撤回前沿。即使领取成功，后续原生计算仍有自己的检查。实验在此之前停止，明确不把领取计作工作或消费。撤回和当前代的对照只在独立本机检查层完成。没有以读取历史固定项代替当前所有者检查。

此次模型的数值和代号 1 均保持不变，只将 32 字节版本标识改为另一固定样例。准备后的模型承诺发生改变，原策略不能复用。完整版本 [TCV1](../../trillionnium/crates/trnm-data-availability/src/cell/version.rs) 另外包含模型、环境和成员清单。独立 TCV1 样例使用 64 字节承诺，模型选择代为 2，环境代为 1。消费报告的候选标识是 32 字节，合成对应表选择的是第 3 行报告。注册序号、模型代、验证序号、选择代和行号均有各自语义。即便两个数字碰巧相同，也没有给出跨类型的映射。

## 三窗消费与已存在的代际检查

**候选与计划的核对已由仓内代际验证器提供。** [初次对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/af89798a893adfbd512737d37b432974f4556126)只验证了较低层消费上下文，并额外重算计划来定位差异。复查时确认仓内已有更强的[代际入口](../../formal/pon-nakamoto-v1/model_generation_sequence.py)。本次删去临时计划验证逻辑，[三窗复验](public_version_history.py)直接调用已有实现，同时保留原来的上下文对照。代际序列的 V1 至 V3 和消费收据的 V1、V2 是两套版本编号。

| 入口 | 本次实测 |
| --- | --- |
| [V2 消费收据](../../formal/pon-nakamoto-v1/model_window_history.py)及[附加上下文](../../formal/pon-nakamoto-v1/model_consumer_context.py) | [原合成夹具](../../formal/pon-nakamoto-v1/test_model_consumer_context.py)通过。只改一项前代、候选或已采纳标识，收据和代际行无法匹配 |
| 代际序列 V2 | 包含序列 V1 的初始模型、计划、候选与时序核对，另核对上下文及任务暴露。初始模型、计划正文和候选不匹配均被拒绝。原合成夹具通过 |
| 代际序列 V3 | 上一行夹具没有将 current-backbone 对照绑定到实际前代，V3 返回 `GENERATION_SEQUENCE_PARENT_CONTROL_BINDING`。未追改该夹具 |
| [单独的原始 V3 对照](../../formal/pon-nakamoto-v1/test_model_generation_sequence_parent.py) | 采纳、保留、再采纳三窗通过。第三窗评估的前代是第一窗采纳并由第二窗保留的模型。安装、授信与生产标志仍为假 |

对照只在公开合成夹具内重新生成自洽记录。末窗代际行和收据同时声明同一替代候选及其采纳，原历史保持不变。上下文验证通过，因为它的输入只有计划标识，没有计划正文。随后把相同材料连同既有计划交给原代际序列 V2，返回 `GENERATION_SEQUENCE_CANDIDATE_BINDING`。若把计划正文也换掉，则重算的计划标识不同，返回 `GENERATION_SEQUENCE_PLAN_BINDING`。这个对照说明各入口的保证范围，不能据此声称更高层入口接受了不一致候选。

逐窗验证计划 Pᵢ 的规范标识等于历史和代际行的计划标识，再验证 Pᵢ 内候选等于代际行候选。结合既有收据候选等于代际行候选，才得到收据指向计划所列候选。还需信任历史与初始模型的外部固定值，才能排除整体替换。V3 继续核对前代在计划中被放进指定对照位置。本次原始三窗材料共有 14 项拒绝对照。末窗分数提高但安全保留或同意撤回时，序列 V2 可以接收保留上一模型的报告，历史记录无法恢复当前许可。

## 发布材料审查与实际执行边界

[发布材料审查](../../formal/release-finality-v2/campaign_gate.py)本身调用代际序列 V3。[联合夹具](../../formal/release-finality-v2/test_learning_control_join.py)中，保持相同的 V3 代际结果，只改变合成控制材料，得到下列实测结果。

| 控制材料 | 材料状态 | 资格 |
| --- | --- | --- |
| 材料齐全 | MATERIAL_REVIEW_COMPLETE | HOLD_NO_GO |
| 缺少角色分离审查 | UNRESOLVED | HOLD_NO_GO |
| 训练者与评估者声明同属一个运营者 | CONFLICT | HOLD_NO_GO |

三类材料都未证明学习者和控制主体的真实对应、独立控制、装入上一模型、获准使用未见任务、实际神经训练与服务使用。检查器保留全部拒绝标志。在本仓稀疏检出中，运行器从当前 Git 树提取五个既有发布审查文件，逐一检查冻结摘要后才在临时目录中使用。没有创建或消费真实发布权限。

实测范围只到固定的开发节点与离线验证器。另对已有工程归档做只读重放。以下核查没有启动部署中的节点或服务。

- [M15 包声明](../../trillionnium/crates/trnm-pon-node/Cargo.toml)显式关闭生产激活和共识授权。[发布消费者](../../trillionnium/crates/trnm-pon-node/src/release_owner/consumer.rs)处理节点启动前的受控进程交接，验证环境、参数、工作目录和部署上下文。这一消费事件没有证明某个模型已被用户采用。
- [原生 Cell 验证](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)核对所有者请求、时钟和父状态，明确把当前授权、撤回、单次操作及 FinalUse 交给实际执行所有者。[模型更新边界](../../trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs)限定模型数据角色和执行环境，不能替代这些权限。
- [迭代读回](../../scripts/cell_learning_iteration_join.py)另行核对原生检查点、选择与首次使用。它保留 `DENY_ALL` 与 `NOT_EXPORTED`。本机预算日志和消费三窗没有提供这种实际检查点关联。即使存在原生工程读回，[商业读回](../../scripts/cell_learning_business_join.py)仍单列独立消费者、真实成本及结算证据。

另行运行[既有原生读回测试](../../scripts/test_cell_learning_iteration_join.py)的两个正对照，直接核对[原始归档](../../evidence/cell-learning-iteration-20261108/native-readbacks/fixture-manifest.json)的 HEPLCP02 字节。保留和采纳各有待交付与已确认两个时点，合计是两项工程案例的四份快照。四份都能绑定选择与下一任务使用，仍返回 `HOLD_NO_GO`、`DENY_ALL`、`NOT_EXPORTED`。同一案例的确认改变交付检查点，未改动学习头或冻结学习字节。没有把该归档与本次三窗或验证许可拼成同一次操作。

## 独立本机交叉检查

[比较器](public_version.py)仅允许固定的合成材料、窗口、用途及顺序。测试对应表分别指定原生上下文、完整版本样例和三窗报告的摘要。没有对应表时拒绝比较。还要求合成的当前登记、授权范围、代、撤回头与测试时钟满足预期。逐项缺失、修改、错序、重复、过期、撤回、以核验计数替代消费等 100 个负控均被拒绝。多数负控针对已固定的样例摘要，不能将这个数解释成 100 项独立的生产安全保证。

正对照只报告这几份测试材料匹配固定夹具。它没有验证外部签发的映射。若两个世界向检查器提供完全相同的历史报文和预算日志，其中一个加载了已批准模型，另一个根本没有安装，检查器读取的字节相同，判定也相同。要区分两者，仍需独立来源提供真实模型版本与用途的对应、当前许可与撤回、实际加载回读、真实使用与受益记录以及可靠时间和不可回退的状态。实验始终关闭授权、执行、奖励和激活。

## 复验

本机使用 Rust 1.95.0，与[原有消费探针](public_consumer.md)相同的离线缓存没有原锁的 serde 1.0.230 和 serde_json 1.0.157。[临时目录构建](public_version_build.py)复用原隔离构建器，仅在临时副本按已登记兼容锁使用 serde、serde_core、serde_derive 1.0.229 和 serde_json 1.0.149，检查 SQLite 布局见证。原锁验证仍缺。测试原锁时省略兼容参数及其值，在另一新目录执行并单独报告。不能把兼容结果改记为原锁通过。

[运行器](public_version_run.py)每次让原生程序在两个独立进程中重建临时状态，比较固定样例摘要，再单独运行三窗检查。锁文件和二进制需由受信本机构建者提供，报告记录其摘要，无法仅凭两个文件证明构建来源。不同构建路径可能导致二进制摘要不同。本机两轮运行器的结果逐字节一致。离线 [Python 测试](test_public_version.py)重跑三窗检查，并核对已保存的原生观测和负控。以下复验命令按完整工作树编写。仅运行本目录的测试时，发布审查目录可以由 Git 对象提供。

~~~bash
set -eu
bash scripts/project-preflight.sh
root=$(mktemp -d)
git show 8089632b9307882fdade69e20d951bcdcf6d3d15:trillionnium/Cargo.lock > "$root/prior.lock"
(cd formal/pon-nakamoto-v1 && python3 -B -m unittest test_model_window_history test_model_consumer_context test_model_generation_sequence test_model_generation_sequence_context test_model_generation_sequence_parent)
(cd formal/release-finality-v2 && python3 -B check_existing_learning_owner.py && python3 -B -m unittest test_control_separation test_learning_control_join test_control_domains)
(cd scripts && python3 -B -m unittest test_cell_learning_iteration_join.NativeLearningJoinTests.test_four_original_codec_exports_join_original_actor_bytes test_cell_learning_iteration_join.NativeLearningJoinTests.test_ack_changes_delivery_without_rewriting_frozen_learning_history)
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_version
rustfmt --edition 2021 --check public_version_probe.rs
export CARGO_NET_OFFLINE=true
python3 -B public_version_build.py "$root/build" --compatibility-basis "$root/prior.lock"
python3 -B public_version_run.py "$root/build/version-probe" "$root/build/trillionnium/Cargo.lock" > "$root/results.json"
cmp "$root/results.json" public_version_results.json
~~~

编写检查器时曾尝试深拷贝整个单元测试对象，Python 拒绝复制其中的模块。改为仅深拷贝五组可变样例字段，保留实际验证模块，之后完成所有对照。部分克隆的批量归档命令试图下载额外对象，因空间不足中止。清理该次未完成的临时包后，仅逐个读取本地已有的 Git 对象，在独立临时目录复验原生读回。
