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

## 一项仅靠消费记录内部一致性无法发现的差异

[三窗复验](public_version_history.py)首先使用[已有集成夹具](../../formal/pon-nakamoto-v1/test_model_consumer_context.py)，依次调用[代际与消费决策](../../formal/pon-nakamoto-v1/model_window_history.py)和[消费上下文](../../formal/pon-nakamoto-v1/model_consumer_context.py)的完整验证入口。控制组通过。测试再按[计划验证器](../../formal/pon-nakamoto-v1/llm_adapter_contract.py)逐项重算三个计划标识，并核对计划内的候选与同窗代际行。

1. 只改一项前代、候选或已采纳标识，收据与代际行无法匹配。改变先后顺序、把使用时刻放在观测时刻或下一窗注册时刻也被拒绝。
2. 用现有公开开发夹具创建内部自洽的末窗对照。末窗代际行和收据同时声明同一替代候选及其采纳，并重新生成该测试样例的上下文。原历史保持不变，原有上下文验证通过。它的输入只有计划标识，不含计划正文。该接口明确将候选与计划的对应交给外部固定。
3. 增加原计划正文核对后，同一组数据被 `candidate_binding` 拒绝。若替换计划正文中的候选，重算出的计划标识又被 `plan_identity` 拒绝。
4. 把末窗改为分数提高但因安全保留或同意撤回而暂不更新，两种 V2 对照均保留上一模型。历史记录可证明这种报告关系成立，不能据此恢复当前授权。

因此对每窗 i 都需要先验证计划 Pᵢ 的规范标识等于历史和代际行的计划标识，再验证 Pᵢ 内候选等于代际行候选。结合既有收据候选等于代际行候选，才得到该收据指向计划所列候选。还需信任已有历史锚，才能排除整体替换。这里不推断安装的字节、模型加载环境、控制权独立性或实际使用。三窗实测共拒绝 12 种不合条件的输入，包含上面只有附加检查才拒绝的情况。

## 独立本机交叉检查

[比较器](public_version.py)仅允许固定的合成材料、窗口、用途及顺序。测试对应表分别指定原生上下文、完整版本样例和三窗报告的摘要。没有对应表时拒绝比较。还要求合成的当前登记、授权范围、代、撤回头与测试时钟满足预期。逐项缺失、修改、错序、重复、过期、撤回、以核验计数替代消费等 100 个负控均被拒绝。多数负控针对已固定的样例摘要，不能将这个数解释成 100 项独立的生产安全保证。

正对照只报告这几份测试材料匹配固定夹具。它没有验证外部签发的映射。若两个世界向检查器提供完全相同的历史报文和预算日志，其中一个加载了已批准模型，另一个根本没有安装，检查器读取的字节相同，判定也相同。要区分两者，仍需独立来源提供真实模型版本与用途的对应、当前许可与撤回、实际加载回读、真实使用与受益记录以及可靠时间和不可回退的状态。实验始终关闭授权、执行、奖励和激活。

## 复验

本机使用 Rust 1.95.0，与[原有消费探针](public_consumer.md)相同的离线缓存没有原锁的 serde 1.0.230 和 serde_json 1.0.157。[临时目录构建](public_version_build.py)复用原隔离构建器，仅在临时副本按已登记兼容锁使用 serde、serde_core、serde_derive 1.0.229 和 serde_json 1.0.149，检查 SQLite 布局见证。原锁验证仍缺。测试原锁时省略兼容参数及其值，在另一新目录执行并单独报告。不能把兼容结果改记为原锁通过。

[运行器](public_version_run.py)每次让原生程序在两个独立进程中重建临时状态，比较固定样例摘要，再单独运行三窗检查。锁文件和二进制需由受信本机构建者提供，报告记录其摘要，无法仅凭两个文件证明构建来源。不同构建路径可能导致二进制摘要不同。本机两轮运行器的结果逐字节一致。离线 [Python 测试](test_public_version.py)重跑三窗检查，并核对已保存的原生观测和负控。原生实际执行另需以下构建和运行步骤。

~~~bash
set -eu
bash scripts/project-preflight.sh
root=$(mktemp -d)
git show 8089632b9307882fdade69e20d951bcdcf6d3d15:trillionnium/Cargo.lock > "$root/prior.lock"
(cd formal/pon-nakamoto-v1 && python3 -B -m unittest test_model_window_history test_model_consumer_context)
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_version
rustfmt --edition 2021 --check public_version_probe.rs
export CARGO_NET_OFFLINE=true
python3 -B public_version_build.py "$root/build" --compatibility-basis "$root/prior.lock"
python3 -B public_version_run.py "$root/build/version-probe" "$root/build/trillionnium/Cargo.lock" > "$root/results.json"
cmp "$root/results.json" public_version_results.json
~~~

编写检查器时曾尝试深拷贝整个单元测试对象，Python 拒绝复制其中的模块。改为仅深拷贝五组可变样例字段，保留实际验证模块，之后完成所有对照。
