# Trillionnium-Chain PoN、持久化与奖励边界审计

审计基线：`feature/chain-hia-native`，`8089632b9307882fdade69e20d951bcdcf6d3d15`。
对照主分支：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。
本报告仅做防御工程、协议功能正确性、持久化与资源成本审查；不研究密码破解、密码算法的数学弱点或工作原语的困难性。

## 1. 结论和成熟度

当前链已经具有大量真实 Rust/HIA 开发组件、显式协议档案、持久化状态机和回归代码；仍不能把它认定为独立运营者可部署的去中心化 Hepta 进化基础设施。最新开发分支的机器注册表仍明确：`runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`public_testnet_ready=false`、`production_candidate=false`、`release_ready=false`。这些是源码声明的验收边界，不代表各个函数都没有实现。

最新生成视图为 **29 个 workspace packages、39 个登记过程、18 个 M00–M17 模块**。逐个读取 `module-maturity-v1.json`，18 个模块均为 documented / has_native_component / has_executable_contract = true，18 个模块均为 native_product_integrated / independent_accepted = false。因此不能用代码行数、组件数或累计测试条数算出一个有意义的全项目完成百分比。

来源：

- [共识主线注册表](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/consensus-mainline.json)
- [当前实现生成视图](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/architecture/CURRENT_IMPLEMENTATION.md)
- [逐模块成熟度](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/pon/module-maturity-v1.json)

## 2. 共识架构必须先辨清

选定 PoN 是 **Nakamoto 式竞争、独立区块有效性检查、累计已验证工作量选择分支、难度调整和概率确认**。它不使用常规验证者名单、按身份投票、QC/TC 或三阶段 BFT 最终性。PoCO-BFT 是已退出当前开发目标的历史架构。节点身份不等于投票权，模型评价者也不等于链的出块共识参与者。

独立的 `release-finality-v2` 读取器只检查已给定可信成员与上下文之下的 release statement。即使该读取器返回合法 statement，其结果仍明确不授予 model_quality、long_term_availability、Hepta FinalUse 或 production_activation。不能拿它的委员会阈值来证明 PoN 已获得确定性最终性，也不能拿一份模型评价记录当作出块工作量。

从非密码学计数规则看，该读取器将 manifest 限为 1–32 个严格有序且不重复的成员，并用 u128 检查 `n > 3f`、`2q > n+f`、`q <= n-f`。在至多 f 个故障成员这一前提下，任意两份各 q 个成员的集合交集超过 f，后一条使诚实成员数量在算术上足够凑齐阈值。这只是既定成员集的阈值必要条件和相交性质；它不证明成员由独立运营者控制、不实现公开成员加入，也不能单独证明网络活性或提供可信初始 manifest。

推荐保留的架构分离有三项：链记录顺序和权益；模型评价记录质量证据；Hepta 本地 owner 决定实际安装、执行和不可逆副作用。跨越其中任何一层都需要显式且版本化的接口。

来源：

- [PoN 协议总览](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/README.md)
- [共识规范](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/CONSENSUS.md)
- [独立 release statement 读取器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-pon-node/src/release_finality.rs)

## 3. 本轮核到的实际状态机实现

### 3.1 数值与分支规则

`consensus.rs` 实现 512 位累计工作数、checked add/subtract、非零 256 位目标值输入、checked successor height、分支自身的 retarget window 和最近最多 11 个时间戳的中位数。未来时间戳是 `TIME_DEFERRED`；不能把本机当前时钟暂时未追上当成永久的区块无效。重调目标使用有界整数算术，时钟和 future skew 的和用更宽整数比较。

`activation_selection` 只在目标累计工作严格较大时产生下一 generation；相等工作不会替换当前 tip。`recovery_target` 从本地已存储区块选出最大累计工作，然后仍通过 `activate` 的严格比较。较短但工作更大的分支与等工作保持原链属于应继续保留的功能约束。

这是代码功能审查，未对工作原语或其数学安全条件给出结论。

### 3.2 持久化和恢复

普通延伸使用同一事务应用 deltas、检查完整状态、发布 active tip/generation 和 event。真正的 fork 创建单独 staging slot，落盘有序 detach/attach steps 与 reorg intent，逐步检查 before-images，最后在根状态相符时发布 active/events/done。重启先完成已有 intent，再考虑更重已验证分支。

本地 journal、撤销历史和已产生的外部效果具有不同于链上分支的回滚规律。链重组不能授权再次执行同一个外部付款或 API 调用。文档对此区分清楚，值得保留；部署验收还需要普通 Hepta owner 路由和独立故障测试。

`confirmations_with_progress` 输出 `confirmed` 与 `reorged`，固定 `finalized=false`、`execution_authority=false`。它同时要求设定的 depth 和累计工作增量阈值，并在整批结束校验 active generation 与 SQLite 数据 epoch。此处的概率确认不构成不可撤销副作用的最终授权。

来源：

- [共识纯数值实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-pon-node/src/consensus.rs)
- [状态、激活、恢复、确认实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-pon-node/src/store.rs)
- [S2 恢复协议及各原生后继范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/STATE_RECOVERY.md)
- [外部效果与重组](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/RECOVERY_MIGRATION.md)

## 4. 本轮已复现的 active State epoch 边界与最小修复

固定源 `store.rs` 的 `read_active_with_readback` 在完成 State/根校验之后还调用最后一个 progress callback，之后只比较 active tip、generation 和 slot，再发布导出缓存和返回 State。它没有独立绑定 `admission_state_epoch`。相邻的 admission 和 confirmations 已有 SQLite `data_version` / `total_changes` fence。

本轮原生 baseline 已确认：最后回调完成同连接行写、generation 写后恢复，或另一 SQLite 连接两次真实提交，且最终 head/slot 等于原值时，函数仍成功返回早先 State。这是可以补齐的数据 epoch 观察边界。测试最后的所有逻辑行都与开始相同，所以结果不证明返回 State 已损坏，更不证明远端用户具有本地数据库写权限。

已经在独立工作副本添加四个原生回归测试：

- `native_active_read_epoch_refuses_final_same_connection_row_write`
- `native_active_read_epoch_refuses_final_generation_restore`
- `native_active_read_epoch_refuses_final_foreign_commit`
- `native_active_read_epoch_preserves_readonly_and_typed_cancellation`

每个测试覆盖 Legacy 与 AuthenticatedV1 两后端，保留正常读取的原始回调计数、所有逻辑行和冷重开结果。主代理在新建专用 desktop checkout 对仍逐字属于 parent808 的生产 `store.rs` 实际执行了修正版 test-only baseline：**4 个测试，1 通过、3 失败**；编译用时 12 分 52 秒，测试用时 1.07 秒。前三项分别在两后端都记录 `returned_success=true`，因此不满足新增的防御性 epoch 拒绝契约；第四项取消/CPU 预算错误保真通过。这里的失败是新契约回归用例对原实现的观察，不能误述成原仓库三个既有测试失败。

对应原始日志已复制到 `consensus_evidence/native_epoch_baseline_corrected.stdout.txt`、`.stderr.txt` 和 `.json`。报告中的本轮结果来自这次实际执行；文件及摘要在证据索引中登记，不使用过去 CI 报告替代。

测试输入经过一次明确校正：本轮 Python SQLite 3.55.0 观察发现，其他连接执行 `UPDATE value=value` 即使 `total_changes` 增加，也可能不改变读取连接的 `data_version`；不能把这一输入当作必然可检测的外部提交。第三个用例改成其他连接分别自动提交 generation +1、-1，并显式确认读取连接的 `data_version` 已改变，最终所有逻辑行仍恢复。此校正与观察保存在 `consensus_evidence/sqlite_regression_input_probe.json`；它不是原生 Node baseline 结果。

获得 baseline 后，重新运行项目 preflight PASS，并将准备好的 **4 行最小生产补丁**应用到本地候选工作树：初始 progress 成功后捕获已有 epoch，末尾保留原 active/slot 与 `validate_consumed` 检查，最后在发布派生缓存前比较 epoch。`git diff --check` PASS；修改后 `store.rs` Git blob 为 `8c2c900852ef2c58ab46a8bfa550949c82d7783f`。生产补丁为 `consensus_evidence/read_active_epoch_production_candidate.patch`。没有更改持久化 schema、协议、哈希、签名或工作原语。本分工未编辑 source-pin 配置，相应精确更新由主代理负责。

主代理在专用 desktop checkout 执行候选原生回归，已确认 **21/21 PASS**：完整 account-query 模块 15 项（含新增 4 项）、4 项既有库测试和 2 项既有 integration 测试。本分工没有重复执行或重复计算这些测试。首轮严格 all-tests Clippy 因缺少原有 `header.bin` / `work.bin` 输入而中止；拒绝原件保留，主代理补齐固定 Git blob 后继续复验。最终源码封包、来源绑定和 Clippy 的完成状态以主报告实际日志为准。精确测试选择器在 `consensus_evidence/active_epoch_validation_commands.md`。该修复每次读取增加两次 SQLite 数据版本观察，不能宣称吞吐提高。

这一 fence 的范围也必须保持精确：它沿用已有 `data_version` / `total_changes` 的数据变化观察，并不是覆盖所有 SQLite schema、连接或事务事件的通用隔离机制。已有 `PostWriteReadback` 的更强事务检查和 local-integrity 错误仍应先运行；新增普通 `STALE_VIEW` 不能覆盖它们。Node owner 对正常写入者的排除、实际事务和持久化根校验仍然必要。

### 4.1 HIA 来源校验兼容性必须单独闭合

本轮直接运行原逆换函数确认：固定 808 的 397,031 字节 `store.rs` 可通过现有 directory-sync 逆换；4 行新功能修复后的 397,314 字节文件被原完整身份检查拒绝。这是来源绑定真实变化，不能更新历史完整 hash 来消除差异。直接把 808 原文交给更早 cleanup 逆换本来就不适用，也不能把那个已有范围不匹配误报成本次回归。

经主代理批准，新增 `hia/platform/node_directory_sync_v1/active_read_epoch_original.py`、对应 inverse JSON 和 `hia/tests/test_active_read_epoch_original.py`。它只接纳完整的新源码，精确撤回两个已审阅字节区域，恢复完整 808 原文，再调用未修改的 directory-sync、cleanup 和 initialization 逆换。十个历史源文件仍核对原有完整身份；旧 helper、旧 manifest 和旧测试原文均未修改。新 helper 仅供历史源码比较，实际 Cargo 编译继续读取含修复和全部 15 个 account-query 测试的当前源。

固定本仓路径的 **4/4 纯来源控制测试通过**，包括完整旧层恢复、当前源或两个新增区域变化拒绝、父源/部分逆换/重复/额外字节拒绝、inverse 合同变化拒绝；正式 gate 不接受环境变量把它重定向到另一份 adapter。该四项属于新增来源检查，不能计作原生执行或独立验收。原始记录在 `consensus_evidence/hia_inverse_compatibility/epoch_outer_integrated.*` 和同目录 `report.md`。

当前发布接线由 Hepta 分工维护，本分工独立检查确认 refresh 和 Node qualifier 以显式两步恢复比较固定 `cdd51efb...` 原树；新 account-query 文件完整身份和保留的 19,189 字节原始前缀均被固定；fresh emission 来源列表包含三个新文件与完整当前测试。对 `qualify_node.py` 的 AST 比较显示只有 `main` 恢复调用变化，六个旧执行/ELF/链接/roster 函数保持不变，九个抽查的冻结 helper/测试文件逐字等于 parent808。详见 `consensus_evidence/hia_inverse_compatibility/current_wrapper_independent_review.json`。

独立复核还发现 standalone `node_directory_sync_v1/qualify.py` 仍把真实当前源直接交给旧 `test_node_directory_sync_original`。本轮精确执行该原有两项纯来源测试，结果 **1 PASS / 1 ERROR**；完整恢复例拒绝当前源，前后文件相同。错误记录在 `consensus_evidence/hia_inverse_compatibility/directory_original_current.*`。随后 Hepta 分工加入明确的当前外层；本分工调用其真实物化函数，在 11 文件的精确历史 tree 中实际执行未改的旧测试文件，**2/2 PASS**，全部物化文件与当前 qualifier 前后相同。原 `run`、`symbol` 和 `verify_elf` 等五个函数 AST 未变；当前 14 项来源控制另在真实当前 root 执行，Rust 编译也继续使用真实当前 root。此源码入口兼容问题已闭合，原失败仍保留。独立证据在 `consensus_evidence/hia_inverse_compatibility/standalone_source_review/review.json` 和 `consensus_evidence/hia_inverse_compatibility/standalone_source_review/original-tests.stderr.txt`。随后主代理在固定原工具链实际完成 fresh emission 和 install：19 个源码输入、14 项当前来源控制通过，Node15/Node16 来源闭包分别为 498/31，两份旧 archive hex 逐字未变，状态仍为 `INSTALLED_NOT_EXECUTED`。本分工完整取回 176 个小型 emission 输出及 4 个 publication 文件，经 cloud preflight 后仅同步这四个 manifest/binding；19 个输入、两份 hex、HEAD、分支和真实索引保持不变，逐项复核两条来源闭包。该 emission 阶段形成 23 文件候选 ready，当时仍须在固定最终 HEAD 上完成 6 个真实 ELF 和原初始化资格重跑；随后完成的 V3 实际结果见第 10.2 节。紧凑原始收据在 `consensus_evidence/hia_inverse_compatibility/fresh_emission/`，完整精确传输包随最终 Library 证据 ZIP 单独收录，原取回路径为 `/tmp/chain-audit-0fcd639f67e3/hia-emission-v1/emission-bundle.tar.gz`。

## 5. 吞吐瓶颈有源码依据，但没有新的 TPS 测量

在固定源 `store.rs` 中可直接核查：

下表中的完整 State 读取和复制结论主要属于 Legacy / AuthenticatedV1 路径，不能无条件推广到全部后端。`PermanentAccountGrowthV2` 刻意不提供 materialized complete State；普通 `Node::confirmations` 已分派到独立 growth owner，后者使用自身 read snapshot、working commitment/account checkpoint 与结束后的 epoch 再检查。其祖先观察仍走到 genesis，所以省去完整永久账户 materialization 并不等于消除了历史长度成本。

| 路径 | 实际行为 | 对吞吐的含义 |
|---|---|---|
| `confirmations_with_progress` | 每批限制 1–256 个查询；先完整 `read_active_with_progress`，随后沿 active branch 遍历到 genesis | 批量减少重复成本，但并没有消除随总 State 和历史高度增长的工作 |
| `read_active_with_readback` / `slot_state_with_progress` | 读取当前 slot 的全部行，检查类型、长度、canonical bytes、状态和根 | 不能把纯 arithmetic cache 当作数据库检查已经由 O(S) 变为固定 touched-set |
| fork staging | `INSERT INTO kv SELECT ... FROM kv WHERE slot=?` | 实际 fork 起点仍复制整个 State；写入、WAL、磁盘峰值需要与正常延伸分别测量 |
| `validate_native_budget_sources_v1` | 每条保留预算记录追查 `state_at(record.source_tip)` | MAX_RECORDS=128 虽有界，但历史重建成本可能重复，应测量 cold/warm 与共享 source 情况 |
| 历史查询 | bounded SQL batch，每次实际读取和验证，不缓存长期成功 verdict | 资源上界与处理的总历史量是两个维度，不能由 batch size 直接推导网络容量 |

Growth 路径依据：[实际原生确认实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs)、[明确 scope 与未完成验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/NATIVE_GROWTH_CONFIRMATION_V1.md)。本轮未重跑该后端的原生完整回归，因此这里属于源码确认的实现状态。

这里的复杂度结论来自读取代码，不是负载实验。正确的下一步是冻结同一 source/profile/hardware/workload，在固定 touched-set 下增加 State 大小与历史长度，分别量测 decode、等待、执行、完整状态校验、SQL/WAL、广播、确认及恢复时间。确认 goodput 必须以唯一且满足原确认规则的交易为分子，失败、取消、超时和未完成请求留在原 cohort。

代码已有 metadata-only ancestry、bounded batches、执行 worker、独立 authenticated/growth 后端；应先比较这些实际路径，再决定是否切换排序架构。单独换成 DAG 或多链不会自动消除完整 State 读取、公共资金热点或模型分发成本。

来源：[性能验收规范](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md)。其中 256 slots / 10 s = 25.6 slots/s 明确是参数预算，不能写成实测 TPS。

## 6. 奖励、评价与去中心化范围

仓库正确地区分 mining、模型贡献和服务补偿。新预算参考模型进一步把 mining、contribution、evaluation、storage、serving 的单位分别记录，金钱守恒与物理资源债务不能混算。链上会回滚的财务状态和不应回滚的实际资源/外部效果账本分离，是保留的主要工程设计。

但是 `native_budget.rs` 的 reservation 当前明确只是本地负债记录：返回 `chain_funds_locked=false`、`payment_executed=false`、`execution_authority=false`。观察到当前链上资金不等于已经把它锁定为该作业付款；记录 receipt 不等于已经通过目标执行 owner。这里仍需与链上锁资/退款、实际作业债务、目标回执和重组政策组成完整通路。不能把这项限制误述为整个链完全没有任何原生奖励/claim 操作。

这个本地预算适配器还只有 **128 条终身保留记录**，已完成记录同样占用限额。规范明确禁止随意删除旧操作身份，因为那会丢失本地重放保护；持久历史的保留/安全压缩及真实存储义务仍交由既有 retention/effect owner 集成。该限制是已知的开发边界，并非本轮首次发现的隐蔽缺陷，不能靠调大常量或直接清理历史就宣称支持持续运行。

历史 V3 首对评价顺序与 V4 分拆归因的缺陷被保留为原版本证据。当前已有 **两个不同 V6 开发配置**，不能笼统声称旧问题从未修：

- revision 17 `linear-source-composition-dev-v6`：先聚合同一已知 source 的完整 parent-relative 更新，再做 source omission 和 source-level payout；配置同时明确 unknown_sybil_resistance、coalition_proofness、truthful_bidding 均 false。
- revision 18 `linear-factor-source-composition-dev-v6`：完整 source 聚合、按源一份支付、显式 source/payee map；配置有三个固定 source/payee 条目，`unknown_common_control_discovered=false`。

这意味着：对已登记来源的一些拆分策略已获得开发级处理；对未知共同控制者、开放参与者独立性、长期公共经济与独立未来任务收益的接受仍未完成。不能用固定三个来源的受控模型实验代表 permissionless 模型进化已闭合。

来源：

- [经济设计与历史版本范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/ECONOMICS.md)
- [原生本地预算记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-pon-node/src/store/native_budget.rs)
- [预算适配器限额、保留与未完成范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/REWARD_BUDGETS_V1.md)
- [revision 17 配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/pon/model-composition-v6.json)
- [revision 18 配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/pon/model-source-composition-v6.json)
- [revision 18 原生实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs)

## 7. 文档治理上的具体缺口

详细技术开发文档确实存在，且包含字节格式、状态所有者、错误、资源限额、版本、测试选择器和未完成验收；不能评价为“只有概念说明”。不过独立开发计划长期累积大量历史增补，入口的一致性仍有问题：固定基线 808 的 `config/pon/applicability-v1.json` 和据其生成的 `CURRENT_IMPLEMENTATION.md` 列出 model-composition-v4 与 model-evolution-v5，却未列出以上两个 V6 配置。该现象只证明导航视图覆盖不完整，不能据此断言 V6 没有实现。

可小步修复的文档工作是把已存在的 profile/config/actual entrypoint/test selectors 注册进单一 applicability 来源，再用现有 reporter 生成视图，不手改生成文档，也不把 native component 标记升成 independent_accepted。

本轮共享候选工作树已经新增这两个注册条目与生成视图行；该改动由主代理管理，其验证和提交结果以主报告为准。本分工未修改这两个文件。

## 8. 本轮实际验证与环境事实

1. GitHub API 读取并固定最新开发线 source，核对 main 对照。
2. 本地项目 preflight 在完整 sparse checkout 上 PASS：29 packages，branch feature/chain-hia-native，remote_policy_mutated=false。
3. 从固定源原样提取 Python native consensus reference 与原测试文件，运行 **10 个原有纯数值/时间域测试，10/10 PASS**；两个输入的 Git blob 均与固定提交相符，source SHA-256 在运行前后相等。选中测试覆盖非零目标边界、u64 输入、retarget overflow、逆序时钟、空父历史、宽时钟和、偶数窗口上中位数、最近十一祖先。首次文本材料化多保留了一个末尾空行的运行记录单独保留；这里报告的是随后完成逐字 Git blob 核验的重新执行。
4. 这 10 个测试不运行 Rust，不运行工作证明，不是完整 repository gate，也不构成共识安全或网络验收。精确日志与 receipt 在 `consensus_evidence/native_domain_python*`。
5. 执行环境曾断连并被替换，旧宿主临时工具链不可继续引用；源材料已从此前 API 结果恢复。原生一致性 baseline 与候选 21 项回归已在主代理新建的专用 desktop 路径实际执行；首轮 Clippy 缺原始输入拒绝与最终来源/原生资格复验分开记录，不能沿用旧机器历史测试数。
6. 在完整 sparse checkout 上运行原有 `test_reward_budget_oracle`，**23/23 PASS**。八个输入源码/配置逐个与 parent808 的 Git blob 比对，并核验运行前后相同；范围是五类资金守恒、过期/退款、资源负债跨重组保留、操作身份与精确回执重试。它仍是 Python 参考模型，不能替代原生锁资、真实支付、独立身份或公开经济验收。原始日志与 receipt 在 `consensus_evidence/reward_budget_python*`。

7. 本分工只读核到真实可用的原 HIA 编译器：`/home/qian-qi/chain-hia-913b-desktop-toolchain-20261222/native-compiler.elf`，673,903 字节、SHA-256 `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`；配套 Hepta 工作树 HEAD 精确为 `f33d8da316de8fdf27b504371f1a5310997ff548`、无 tracked 修改，原 Rust 1.95.0 可用。只读探针没有执行编译器或启动 build，不构成 HIA 运行证据。初次观察的专用 clone 没有 local promisor/filter 设置且不是 shallow；所查原 manifest 与 `cdd51efb...` 的五个关键对象实际可读，这不代表全部历史 closure 完整。三次实际 runtime job 的输出及成功终态在 `consensus_evidence/desktop_hia_toolchain_readonly.json`。

8. 后续真实源码同步检查发现该专用 clone 有 8,611 个未物化 tracked 文件，对应 7,744 个缺失 blob，另有两个已验证候选源码 M。本分工先保留索引、删除列表、候选身份与原 preflight，再通过原 canonical GitHub 地址及已授权 ProfHepta channel 取回精确对象，仅为该 clone 补充标准 promisor/filter 元数据。恢复后逐个检查 8,611 个文件的原始 HEAD blob 和 mode（共 239,870,311 字节），缺失对象为零，worktree 只剩原 store/tests 两个 M，staged 为空，候选源身份、HEAD、分支均未变。Git 的 stat cache 刷新触发的中间严格检查拒绝已保留；最终以真实索引的逐字私有副本做只读 diff，并另查全部原始字节，真实索引也逐字还原操作前原件。未运行 native/研究测试、未暂存或提交。最终运行 job `1a2a2aafb72-d253-1299e` exit 0、输出完整持久；详证在 `consensus_evidence/worktree_recovery/result.json` 和 `runtime_receipt.json`。

## 9. 建议实施次序

当前读取一致性 baseline、最小候选、HIA 当前来源发布及固定提交 A 的原生资格 V3 均已完成；V3 的准确方法数、配置和证据见第 10.2 节。该结果闭合本轮普通读取一致性及来源发布的工程复验，没有闭合跨仓端到端业务验收。下一步应冻结实际作业、NoUpdate、贡献入库、独立评价、同源聚合、已资助奖励、完整 Cell release 获取、真实 Hepta loader、普通 inference、重组期间新作用停发与冷恢复的真实通路及验收输入。

性能工作优先建立 State/History/热点/网络大小的分离曲线，随后在保持原契约的前提下改状态访问、并行准备和有界提交。独立运营者故障实验、完整模型未来窗口收益、资金/物理容量和可持续服务仍必须提供各自真实证据。任何一项缺失都不能由多跑源码检查、更多本地进程或改状态字段补齐。

## 10. 固定提交后的原生资格 V1、V2 与 V3

本节记录第 9 节之后的实际执行增量；此前 baseline、候选回归与失败原件各自保持原适用范围。desktop 专用分支已形成提交 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`，包含 23 个源码文件和 230 个审计文件。提交阶段原摘要为 `COMMITTED_NOT_NATIVE_QUALIFIED`、`pushed=false`，不能仅凭提交完成宣称最终原生资格通过。来源：[code-commit 原摘要](native-final-v1/raw/code-commit-v1/summary.json)。

第一次固定提交原生 controller job `1a2a2b8aeda-d253-12b5d` 已实际终止为 **FAIL，exit 1**。计划 18 阶段，记录了 5 阶段：preflight、workspace fmt、带 `--no-deps` 的 workspace metadata（29 packages）及 standalone qualifier 通过，随后 Node initialization qualifier 失败。Standalone 实际通过 **8 项 Rust、14 项当前来源控制、2 项历史来源测试**；这些测试属于 standalone 阶段，不替代第 4 节的 21 项候选回归，也不代表最终 Node 或整链资格通过。来源：[V1 原摘要](native-final-v1/raw/final-native-qualification-v1/summary.json)、[standalone 原报告](native-final-v1/raw/final-native-qualification-v1/standalone/report.json)。

失败位置是 default 与 selected 两种模式的完整离线 Cargo metadata：两者均返回 101，原 stderr 明确报告本地缺少 `clap_lex v1.1.0`，且 `--offline` 禁止下载。两种 mode 的命令清单均只到 metadata；**六个 Node ELF 尚未开始构建，后续 controller 阶段未执行**。原始 `status=FAIL`、`complete=false`、`all_passed=false` 与 `whole_chain_qualified=false` 全部保留。来源：[default 原 stderr](native-final-v1/raw/final-native-qualification-v1/node-initialization/default-commands/commands/000-default-metadata/stderr.raw)、[selected 原 stderr](native-final-v1/raw/final-native-qualification-v1/node-initialization/selected-commands/commands/000-selected-metadata/stderr.raw)、[阶段事实复核](native-final-v1/observed-outcome.json)。

V1 原件已通过固定文件版本的 36 个分块取回，完整 tar 为 **2,310,024 字节**、SHA-256 `2b8314902e1dc65e5e4509678144e95e968f500809e2b7cc4bcdb0a13d16ba11`。其中包含 138 个原始文件及一份 transfer manifest；每个包含文件均复核大小、摘要和 mode。按要求排除的 14 项原件包括两个原始索引、一份以 ELF magic 确认的大型 standalone ELF 及 11 个历史来源物化文件，全部原路径、大小、摘要和原因保留在完整 manifest，这些排除项在该次归档观察时留在 desktop；后续持续可用性不能由该清单自动保证。交付目录只展开原摘要和关键日志，完整 10 MB 展开树不重复提交。来源：[V1 紧凑交付说明](native-final-v1/README.md)、[完整归档](native-final-v1/final-native-v1.tar.gz)、[transfer manifest](native-final-v1/raw/transfer-manifest.json)。

V1 的前后快照使用不同字段名：before 的 `files` 与 after 的 `sources` 两个映射包含相同的 2,254 项源码身份，Git、工具和外部输入共享字段也相等。原 job 的输出 complete、durable、terminal publication confirmed，stdout 为 838 字节、stderr 为 0 字节且无截断；子命令 stderr 单独保留。因此归档完整性通过与原资格失败是两个独立事实。来源：[传输及运行读取凭据](native-final-v1/transport-receipt.json)、[解包身份复核](native-final-v1/extraction-verification.json)。

依赖缓存缺口随后已在保持原锁文件的条件下精确修复：新增 16 个 crate archives，全部匹配 lockfile；无已有 archive 修改或删除，源码、Git、Cargo 配置和锁文件不变。default/selected 完整 offline metadata 已各自通过；这次缓存准备没有运行构建或测试。来源：[缓存修复原摘要](cache-and-selection-v1/dependency-cache-restore-v1/summary.json)。

截至本分工 **2026-12-23 12:09:39 UTC（纽约时间 07:09:39）**的一次只读观察，V2 job `1a2a2c5fd37-d253-12c9f` 的权威状态仍为 **running**。default 与 selected 最新目录分别为 `002-default-unit-build` 和 `002-selected-unit-build`，两处尚无完成命令记录，stderr 末尾均正在编译 `trnm-pon-node`。该片段只证明当时构建进度，**当时 V2 终态与最终资格仍待定**，其后取消终态见第 10.1 节；本分工未启动 compiler/test，也未循环监控。来源：[V2 实时快照说明](native-final-v2-live/README.md)、[原始快照](native-final-v2-live/snapshot.raw.json)、[单次读取运行凭据](native-final-v2-live/runtime-receipt.json)。

### 10.1 V2 取消终态与已完成子步骤

上述实时快照之后，V2 job `1a2a2c5fd37-d253-12c9f` 已终止为 **CANCELLED / exit -15**，`cancelled=true`、`timed_out=false`。原配置为 14,400 秒超时；匹配 job/nonce 的 `cancel-request.json` 只有时间、job ID 和 nonce 三个字段，不含取消原因、操作者或审批字段。本轮未观察到权限或安全审查拒绝原因，不能将未知归因猜成某个会话或资源管理行为。完整 stdout 601 字节、stderr 0 字节，均无截断且已持久发布。来源：[原取消请求](native-final-v2/raw/runtime-job/cancel-request.json)、[原 exit](native-final-v2/raw/runtime-job/exit.json)、[原 request](native-final-v2/raw/runtime-job/request.json)。

V2 的两个模式分别保留了 13 条返回 0 的子命令：metadata、ordinary/unit/integration 三类构建、三份 roster、4 项初始化单测、1 项初始化 integration，以及各自 strict Clippy。十条 exact 测试原始 stdout 均实际记录 `1 passed; 0 failed`。六个 Node ELF 均已实际生成，逐项大小、ELF magic 和完整 SHA-256 已核对；它们仍不能替代完整资格结果。总 `summary.json`、`sources.after.json`、Node initialization `result.json` 以及外层 stage 004 的 `command.json` 均缺失，因此**不能把部分完成改写成最终初始化资格或整轮 PASS**，也没有补造 V2 的来源后快照。来源：[已完成步骤与六个 ELF 身份](native-final-v2/observed-outcome.json)、[V2 紧凑交付说明](native-final-v2/README.md)。

在 V3 启动前，对原 V2 cgroup、原进程后代/session/process-group 及专用 native target 匹配进行了一次只读检查，匹配残留进程为 0；未发送任何停止信号。该观察的时刻和范围保留在 [initial-observation.json](native-final-v2/raw/investigation/initial-observation.json)，不能扩展为后续 V3 运行期间的进程状态。

V2 完整紧凑 tar 为 **3,979,409 字节**、SHA-256 `77f55fa8ea1f4cae8c55dc76e627458f6dfeaaed119334499cc01c9db540d27d`，含 227 个保留原文件和完整 manifest；19 项大二进制/索引/历史物化来源原件逐项登记，并在当次归档观察时保留于 desktop；这不是后来各路径仍可读的保证。所有保留文件在云端逐字核验，取消状态不变。[完整归档](native-final-v2/native-v2-cancelled.tar.gz)、[包含与排除清单](native-final-v2/raw/transfer-manifest.json)、[传输凭据](native-final-v2/transport-receipt.json)和[解包核验](native-final-v2/extraction-verification.json)均已交付。V2 归档时 V3 的终态尚待独立核对；随后完成的最终核对见第 10.2 节，不改写 V1 的 FAIL 或 V2 的 CANCELLED。

### 10.2 V3 最终通过及其明确范围

在上述 V2 残留检查完成后，主代理以相同控制器、提交 A 和冻结来源输入启动 V3 job `1a2a2df55b6-d253-12f1b`。本次权威 runtime 终态为 **succeeded / exit 0**，`cancelled=false`、`timed_out=false`。完整 controller summary 实际记录 **18/18 阶段 PASS**、`complete=true`、`all_passed=true`；其原始文件为 67,470 字节、SHA-256 `f17d6fa90fe2cf5c62b002aaa53801a82c4637c2fcbd9a41803b732064f56277`。stdout 7,376 字节、stderr 0 字节，输出完整持久且无截断，独立 exit witness 精确匹配 job、nonce 和原 exit 字节摘要。来源：[V3 原摘要](native-final-v3/raw/qualification/summary.json)、[原 exit](native-final-v3/raw/runtime-job/exit.json)、[原 witness](native-final-v3/raw/runtime-job/exit.witness.json)、[原 stdout](native-final-v3/raw/runtime-job/stdout.log)。

| 已实际完成部分 | 数量和范围 |
|---|---|
| Standalone qualifier | 8 项 Rust 测试、14 项当前来源控制、2 项精确历史来源测试 |
| Node initialization qualifier | default / selected 各 ordinary、unit、integration，共 6 个真实 Cargo ELF；8 次真实 CLI 调用；每种模式 5 项原初始化测试 |
| 附加回归 | 每种模式 15 项 account-query（含新增 4 项）、4 项旧库测试、2 项旧 integration，合计 21 项；两种模式共 42 次执行 |
| 检查工具 | workspace fmt、29-package metadata、两种模式原 strict Clippy，以及最后 default `--lib --tests -- -D warnings` |

42 是两种模式的执行次数，不是 42 个不同测试方法；来源测试也没有被计作 Rust 测试。实际 Cargo 命令允许使用同一专用 target 的缓存，因此这里确认的是六份实际 artifact 及它们的真实执行，没有声称六份二进制都从零重编。Node initialization 原报告的 `directory_sync_qualified` 和 `node_initialization_qualified` 为 true；原报告保持 `whole_node_qualified=false`，controller 保持 `whole_chain_qualified=false`，两者都保留 `production_activation=false`、`research_targets_executed=0`。来源：[原 standalone report](native-final-v3/raw/qualification/standalone/report.json)、[只读结果复核](native-final-v3/observed-outcome.json)、[原 ELF 身份表](native-final-v3/raw/qualification/original-elf-identities.json)。完整 Node initialization 原报告位于下述 tar 的 `qualification/node-initialization/result.json`，为 1,126,866 字节，SHA-256 `713ce89e3cedca616ebecc65588d43e9f6fae48da5f45ae5ff4ee8c82cac3bf5`。

本分工在终态之后只读核对控制器跟踪的 **2,254 项来源身份和 23 项冻结修改输入**，并核对每阶段的前后来源、Git 和外部输入结果。完整 `sources.before.json` 的 `files` 与 `sources.after.json` 的 `sources` 映射相等；共享 Git、工具及外部输入字段也相等，两份原始 Git index 逐字一致。六个 qualifier ELF 及六个原 Cargo artifact 均实际读取完整字节并验证大小和 SHA-256，分别与原 qualifier 记录一致。这里只覆盖控制器明确跟踪的来源范围，不把来源快照称为全部仓库文件内容。来源：[六份 ELF 与原 Cargo 身份配对](native-final-v3/elf-identities.json)、[传输与运行核验](native-final-v3/transport-receipt.json)、[云端解包核验](native-final-v3/extraction-verification.json)。

V3 完整 tar 为 **4,425,903 字节**、SHA-256 `172e335bac18a189a7c66a31c2db954738e622acac20589a7ca724a2143f2b0a`，通过 68 个固定文件版本分块取回。它包含 282 个文件及完整 manifest；文件中包括一份本次生成的只读复核记录，其余为原运行输出及 runtime 原件。全部包含文件的字节数、SHA-256 和 mode 均已验证。20 项排除的大型 ELF、原始索引及历史物化文件在当次归档观察时保留于 desktop，并逐项登记原路径、大小、摘要和原因；六份捕获 ELF 及其六份 Cargo 原件的后来缺失见下一节。紧凑目录只展开关键小原件，完整 25,423,870 字节展开树没有重复提交。来源：[V3 交付说明](native-final-v3/README.md)、[完整归档](native-final-v3/native-v3-final.tar.gz)、[完整包含与排除清单](native-final-v3/raw/transfer-manifest.json)。

这次通过闭合了本轮 active-read epoch 最小修复、当前 HIA 来源发布、精确历史逆换兼容及指定原生回归的验证链。它没有新增公开共识、真实长期模型进化、独立运营者、已锁定资金、分布式可用性或吞吐验收；第 2、5、6、9 节的这些范围限制继续成立。

## 11. 当前 C 验证及历史二进制的后续可用性

在 C 提交的独立复验准备中，原 A V3 receipt 登记的六个 Node ELF 捕获路径和六个 Cargo artifact 路径均返回 ENOENT，共 12 个路径、6 个角色。只读观察没有取得它们的当前内容，未确定移动或删除原因，也没有扩展成全文件系统搜索。固定缺失 inventory 为 6,925 bytes、SHA-256 `16095d060ac506c80197d3fab0224537bfec0949408b7a0b5439a5c31333d09a`；原 A 六角色身份 receipt 为 2,666 bytes、SHA-256 `6963cea144cf3bd3d9fd1e0e5d66eb911881a7096313f4032743188096117d73`。

前述 A V3 PASS、当时实际二进制读取和原始日志仍是有效的历史观察，但原大产物的持续物理保有现在没有证据。本节更正前文可能被理解成“现在仍全部留存”的现在时表述；不改变任何原 receipt、失败记录或旧文件摘要。缺失并不由新 C 构建补填，不能把不同来源的新产物改名成 A 原件。

C Native V1 的外层来源闭包扫描重复处理了以 bytes 运输的 Rust 文本，导致编译前拒绝；V2 修正该外层扫描后在原 A 产物缺失处拒绝。两次均未进入任何测试阶段。V3 外层单独核验固定 inventory、原 receipt 与精确 12 路径 ENOENT，明确记录 `historical_a_continuous_physical_preservation=false`，当前 C 的全部实际构建、原 qualifier 与执行仍须独立完成，不能从缺失观察推出测试通过。[完整记录](native-cli-final-c/README.zh-CN.md)。

C Native V3 随后在前 **10/23** 阶段通过后取得权威 **cancelled / exit -15** 终态，`timed_out=false`、`automatic_retry=false`。原 Node 初始化完成两种配置各五个原始方法、八次真实 CLI 调用及六份当前构建产物；这不能替代整轮 23 阶段完成。运行时终止时间为 2026-12-23 14:51:00.306 UTC，原 stdout 3,780 bytes、stderr 0，记录完整持久且无截断。取消来源尚未确定，原始终态及日志独立保留，产物的后来可用性按精确路径另行核对；后续新轮次不改写该 CANCELLED。

### 11.1 当前 C 的 Native V4 完整复验

实际 V4 job `1a2a377ac82-d253-13d3a` 于 2026-12-23 15:14:18.882–15:41:42.902 UTC（纽约 10:14:18.882–10:41:42.902）执行；权威终态 **succeeded / exit 0**，`cancelled=false`、`timed_out=false`、`automatic_retry=false`。完整 23/23 阶段通过，未执行阶段 0；stdout 9,122 bytes、stderr 0，输出完整持久且无截断。summary 为 106,038 bytes、SHA-256 `4c2c10d09469a4352f10143bbe4fe1c50b86a0c3680034b5f027f0155d2f9959`。

| 实际执行组 | 结果与分母 |
|---|---|
| 原 preflight、workspace fmt、metadata | 全通过；29 个 workspace package，CLI 完整依赖图 186 个节点 |
| Standalone | Rust 8 项、当前来源控制 14 项、历史来源控制 2 项通过 |
| 原 Node 初始化 | default/selected 两种配置，各五个原始方法，共八次实际 Node CLI 调用；重新构建 ordinary/unit/integration 各两份，共六份 ELF |
| 附加原生行为 | 每种配置 21 项，共 42 次执行，0 failed、0 ignored；覆盖实际读取、末尾写入拒绝、取消与原错误优先级、角色界限、状态 generation 和冷恢复相关行为 |
| 新增完整 release CLI | 两份新 Cargo ELF；七个精确方法全部通过，0 failed、0 ignored、0 filtered out；这是独立于前述八次 Node CLI 调用的七方法组 |
| 静态与编译门禁 | 原两配置 Clippy、较广 default `--lib --tests -D warnings` 以及 CLI scoped strict Clippy 全部通过 |

本轮 2,394 项实际来源、准确 C 的 HEAD/语义 index、工具链和外部输入在资格区间内保持一致，累计 28 份变更来源与 30 份 C 新增审计输入均绑定实际身份。六份 Node 与两份 CLI 的实际 capture/Cargo 文件由本轮构建，原 A 二进制未用于当前执行。原有 HIA emission 在核对固定输入与原机器码身份后复用；复用 emission 不等于复用缺失的 A ELF。[本轮原件、精确方法与产物身份](native-cli-final-c/README.zh-CN.md)。

C V3 取消后的可用性观察单独记录：六份 capture 的完整内容双读与原 receipt 相同，六份 Cargo 路径返回 ENOENT，其他错误 0；原因未知。保全归档前后的来源一致性不替代原 V3 缺失的完成检查。V4 的成功也不改写 V1/V2 的零阶段失败、V3 的 CANCELLED 或 A 的 12 路径缺失记录。

完整结果仍明确保留 `whole_node_qualified=false`、`whole_chain_qualified=false`、`production_activation=false`。新增 CLI 的七方法为 loopback TCP 功能证据；没有公共 WAN 性能结论，没有 hard-link 发布后 fsync 晚期故障注入，也没有据此取得普通 Hepta CURRENT/FinalUse、独立管理域或真资金执行资格。
