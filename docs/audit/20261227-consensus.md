# 共识、状态机和 Hepta 集成审计：2026-12-27

## 源码与结论

公开候选基线为 PR #1119 的 `7036395693dc3d8512d6fe15b41281c0254c8afe`（V12）。初始本地检查曾使用 `6e783177b8915b060792d0016b2c1d700b6d6bdc`（V13）；其远端 commit API 返回 404，不能记为已发布。下文引用的状态配置、模块映射、Node store、当前 Hepta 桥、Cell/Task computation、奖励预算和 control-plane 文件，经 Git 比较在这两个版本间完全相同。工程修复已移植到公开 V12 工作树。

本地工作树采用 sparse checkout，省略大批 `evidence/` 路径；本地文件缺席不代表远端删除，也不作为公开 CI 失效的证据。引用的源码和文档以固定 Git 对象为准，历史测试记录与本次实际执行分别陈述。

仓库有实质性的原生开发实现：默认 Cargo 工作区 26 个包，M00–M17 共 18 组模块，派生导航登记 39 项过程；已有准入、确定性执行、分支状态、持久重组、恢复和局部任务资金接口。但[权威状态](../../config/consensus-mainline.json)仍为 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`public_testnet_ready=false`、`release_ready=false`。18 个模块的产品集成与独立验收字段均为 false。[实施导航](../architecture/CURRENT_IMPLEMENTATION.md)解释了这些完整产品状态与已有开发入口的区别。

已有详细技术文档，主要问题是集成和验收边界尚未闭合。完成度应逐项区分代码存在、指定源码执行、真实主体集成、公共服务验收，不能由文档数、代码量或累计测试数换算整体完成百分比。本次没有开展密码破解、密码数学弱点或工作难度下界研究。

## 应保留的实现

### 分支、重组与恢复

[Node store](../../trillionnium/crates/trnm-pon-node/src/store.rs)的 `activation_selection` 仅在候选累积 work 严格更高时推进 generation；相等时保留当前 tip。单步追加使用原子事务和回读；跨分支重组保留旧视图、持久写入 intent 与 staging，执行 detach/attach 后才发布新 tip。`recover` 选择最高累积 work 的已准入分支并调用同一激活路径。

[reorg cancellation](../../trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation.rs)限制取消操作只能终止未发布 staging 生命周期，不能借此修改 active pointer、State、peer replay 或本地撤销事实。这些 owner、generation 和持久操作边界应保留。新架构不应引入第二个并行 writer 取代它们。

`confirmations_with_progress` 核对请求唯一性、交易成员关系、存储 epoch、完整 ancestry、时间约束、累积计量及当前 tip，返回的 `finalized=false`、`execution_authority=false` 保持不变。达到局部 depth/work 条件并不授予模型使用或外部 effect 权限。确认路径仍逐 ancestry 访问 genesis，性能实验必须保留真实历史长度。

### 学习结果、节点选择和付款

现有[本地决策契约](../development/specs/pon/CELL_LOCAL_DECISION_COMPLETED_USE_V1.md)正确区分 PoN 有效性、训练结果、本地模型选择和付款。真实训练允许 `NoUpdate`；合格 proposal 也可导致 `AdoptCandidate`、`DeferCandidate` 或 `RetainParent`。保留 parent 不等于训练没有更新。矿工、模型作者和 commissioned provider 不必是同一账户。

[来源组合 v6](../../trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs)在已安装的 author→source 映射下先合并完整 parent-relative delta，再计算封顶和份额；它并不发现隐藏共控账户，也不证明联盟公平或未来收益。该已知来源归集逻辑有保留价值，不能替代独立来源与真实效用验证。

## 仍未闭合的产品边界

### 当前两个仓库的真实配对

[当前 selected Cell bridge](../../integrations/hepta-selected-cell-current-source-v1/README.md)是 opt-in 独立 crate，没有加入默认工作区。它固定 Chain `fbd312511e40a0c3e647ef62260a0c2ba3a2b67b` 与 Hepta `1bce98a6658fda4be816f29649c84c1b386a988e`，记录该固定组合 24 个本地原生测试通过。这些历史结果不能自动归属于今日两个 main；必须对当前源码组合、锁文件和真实所有权入口重新执行。

### Cell/Task 回读与实际使用

[NativeCellTaskComputationObservationV1](../../trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/cell_task_computation.rs)绑定原始 request、model/input/output-spec、native Task binding、M12 checkpoint 和 Node epoch，完整计算 replay 后再次核对两个 owner。但源码明确保留 `actual_worker_execution_verified=false`、`physical_costs_verified=false`、`actual_consumer_use_verified=false`、`authorizes_native_payment=false`、`final_use_granted=false`、`atomic_external_final_use=false`。有限观察类型不能通过改名升级为远程 worker 完成、已付款或消费授权。

CURRENT 检查与字节载入保证的是检查时的选中来源。撤销可在最后检查后发生，链上重组不能撤回已经发生的外部效果。真正的最后使用需要实际推理/工具接收者执行 generation、withdrawal frontier、operation identity、一次性结果与恢复协议；桥接 JSON 或单节点报告布尔值不能补齐这个边界。

### 资金与资源

[五条奖励与容量预算](../development/specs/pon/REWARD_BUDGETS_V1.md)分别记录 mining、contribution、evaluation、storage、serving 负债。本地 obligations 并不 debit 或 lock 链上 escrow，观察仍为 `chain_funds_locked=false`、`payment_executed=false`、`execution_authority=false`。不同节点没有共享的本地去重集合，外部 target 仍需跨副本的 operation identity 与 reconciliation。

文档还明确记录 mining source 的成熟边界：成熟前当前资金条件拒绝，成熟时 M06 已移除原 reward 行并记入 miner 账户，因此旧 source 行不存在。可支出的 mining budget 需要真实 monetary owner 的 debit/lock；忽略 source 缺失会重新使用已经记入账户的钱。预算输入也未连到完整物理资源测量和 worker debt。不能用软件资金守恒替代真实 GPU、长期副本或输出交付证据。

### 独立收益

冻结评估、模型准入和字节检验支持特定语义的可重现性，不能据此推定标签真实、任务独立、运营者独立或未来任务会持续改进。下一阶段需要前瞻的多代任务、强基线、失败与 NoUpdate 的完整保留、来源归集、公共争议处理，以及实际 adopted-next-use 证据。

## 工程修复 A：有界观测保留

[ObserverRegistryV0](../../trillionnium/crates/trnm-control-plane/src/lib.rs)原先限制最多 64 个模块，却对 `(module_id, workload_digest)` 的观测表没有容量限制。新的有效 workload 键会持续扩大局部内存保留。这是非权威组件的资源边界缺口，不是已经确认的公网利用或共识破坏。

修复增加跨模块共享的 4,096 条观测上限与独立 `MeasurementCapacity = 27` 错误，保留所有已有错误码。满载时新 key 拒绝，完全相同的重试仍成功，同 key 不同事实仍为 `MeasurementSubstitution`；非法 measurement 和未知 module 维持原错误优先序。拒绝不删除记录；descriptor 升级或注册新 module 也不重置容量。没有修改 signed payload、存储 schema、共识规则或生产状态。

4,096 是显式本地记录计数政策，不是内存字节或吞吐保证。两个新增控制覆盖最后一条成功、下一条拒绝、满载后首尾重试、同 key 冲突、非法/未知输入、全记录保持，以及跨模块容量和 descriptor 升级不重置。原 5 个测试与新 2 个测试在本地 Rust 1.95 上共 7 个通过，crate 的 strict Clippy 和格式检查通过。父审计另记录公开 V12 精确修复源的执行身份。

V0 观测 key 仍未绑定 descriptor generation；这一点未被混入容量修复。若希望对不同实现版本测量同一 workload，应定义新版本 measurement identity，显式绑定 descriptor digest、工作负载/有效区域和观察窗口。直接清空旧表会丢失证据，直接重解释旧记录会错误归因。

## 工程修复 B：大整数偏差阈值

[Oracle 数值检查](../../trillionnium/crates/trnm-oracle/src/lib.rs)原先先计算 `abs_diff.saturating_mul(10000)`，再除 baseline。乘法饱和会降低最终比率：`value=0`、`baseline=i128::MAX` 的真实偏差为 10,000 bps，旧实现却返回 2 bps；按比例放大的 499 bps 例子返回 4 bps。500 bps 政策因而会误接受严重偏差。

这是真实的普通整数数值缺陷。添加的新回归在原生产算法上原生执行为 0 passed / 2 failed，原始失败日志保留。该 oracle 是 application evidence 的可复用组件，源码索引未发现默认原生 Node 直接调用它；本修复不能宣称改变已部署共识行为。

修复保留 `checked_mul` 正常快路径；偏差已达到基线绝对值时直接执行既有 10,000 bps cap；乘法溢出时，用最多 14 次精确比较求整数 floor。比较式为 `difference >= ceil(denominator * q / 10000)`，通过先除 denominator 再乘 q 避免溢出。整个结果范围仍为 0–10,000，零基线、等阈值拒绝和正常舍入语义不变，没有引入浮点、近似值或新依赖。

新增端到端政策测试、正负极值和半量比率测试，并对 0–10,000 每一 bps 的正负基线、精确边界及边界下一整数逐项校验。加入以下计数修复后，在公开 V12 加本次补丁的源码上执行整个 `trnm-oracle` crate，129 个测试全部通过，strict Clippy 和 rustfmt 检查通过。

## 工程修复 C：汇总计数守恒

`OracleValidationObservation` 和 `OracleValidationMetrics` 的公开反序列化字段允许完整 `u32` 范围，但原汇总直接执行 `u32` 加法。构造 `stale=4,294,967,295`、`quorum=2`、其余 outcome 为 0、`sample_count=1` 的 report，字段形状仍合法；精确 outcome 为 4,294,967,297。独立原生 harness 通过公开 JSON 入口反序列化后，debug 实际在 `bridge_contract_consistent` 内出现 overflow panic，release 实际返回 `true`。这是应用观察契约的整数错误，尚无证据说明正常远程请求会到达此输入；正常 `validate_snapshot_observed` 仍只生成一次观察的 0/1 计数。

修复保留公开 `u32` 字段、方法返回类型和序列化 schema。既有 total helper 作为展示值饱和到 `u32::MAX`；真正的守恒、分类错误和未分类错误旁路均以精确 `u64` 汇总判断。四个 `u32` 字段之和完全落在 `u64` 范围内。总数超过 sample count 时拒绝，不能因为展示值饱和后等于 `sample_count` 而认为守恒。

四项新增测试覆盖各拒绝 lane 与 accepted 的溢出、公开 JSON 的环绕伪守恒、未分类错误零计数旁路、饱和值伪相等，以及合法 `u32::MAX` 聚合的接受边界。修复后同一 harness 在 debug 和 release 均返回 `false`，没有 panic。两项 Oracle 修复合计由原 122 个测试扩展至 129 个；整个 crate 的执行结果不代表全 workspace CI、共识验收或真实部署安全。

### 本次执行身份

Oracle 两项修复及其测试的 `src/lib.rs` SHA-256 为 `b4cdddacafbff73da34ec447b8f40dbaa10569e9d2797a0270ee52d468cf0148`；每条执行前后源码摘要相同。运行 Rust 1.95.0，公开基线为上述 V12，工作树补丁尚不等于新的已发布 commit。执行记录保留 argv、UTC 时间、源码与日志摘要。主要命令为：

```sh
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-oracle --all-targets --all-features
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-oracle --all-targets --all-features -- -D warnings
rustfmt --edition 2021 --check trillionnium/crates/trnm-oracle/src/lib.rs
```

未执行包含本轮禁止研究范围的整套 `ci_job`；不以局部测试替代该 lane 或改变发布 gate。最终提交后的精确源码身份与集成测试由总审计记录独立给出。

## 实施顺序

1. 固定公开 Chain 候选与当前 Hepta 的真实源码配对，保留锁文件和 owner 边界，执行允许范围内的功能、恢复、反例与严格编译检查。
2. 把正常路径接到真实 actor：task begin、worker 执行、cost/completion、冻结评估、proposal/local decision、实际 CURRENT publication、next use。各阶段继续使用自己的 typed owner。
3. 用真实 monetary owner 的 debit/lock 和资源 meter 接通 M12；pending 和结果不确定性必须保留，重启或重组不得重新开放已支出资源和外部 effect。
4. 在固定预算下测试分区、重组、恢复、撤销、延迟和过载；指标必须来自实际确认的有效业务及真实模型使用。
5. 完成独立运营者、前瞻多代任务和长期数据可用性验收后，才改变公共服务状态。新增源代码、报告或一次局部测试不能自动关闭系统级 blocker。

重构应集中在真实执行/授权接缝、长期资源保留和当前集成入口。确定性执行、持久重组、严格 owner、来源账本等已有实现应保留。
