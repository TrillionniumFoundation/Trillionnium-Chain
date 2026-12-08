# HIA PR949：固定 34 提交增量独立复核

## 结论与证据等级

本次复核冻结在 `66b8702b492fcc531df32f48cb316931c4a4cdf9` → `4540befa36f45428256c844a6a3b4ab110abaa53`，覆盖 34 个连续提交、111 个变更文件（88 新增、23 修改）。提交时间为 2026-12-08 01:50:31–02:45:27 UTC，即纽约 2026-12-07 20:50:31–21:45:27。没有追踪后续提交，也没有向 HIA 分支合并修改。

**最新 HIA 清单有实质进展，但不能写成完整 Node、去中心化模型进化系统或 Rust 替代已经完成。** 新增内容包括真实训练输出到 held 推理/数值准入条件的组合、真实 SQLite 事务的两个事件原子提交与进程切断控制、明确保留的 cold-restart 身份边界、链接原 Node 库的 finality shadow，以及调用真实 ML-DSA-65 owned verifier 的 PQ outer 组合。与此同时，9 个整体 gates 全部仍为 `OPEN`，26 个 Rust package 的退休验收全部为 false，所有 component/foundation 的 `node_integration_complete` 均为 false。

本轮实际执行的是 **源码身份、清单、提交连续性与有界整数计算复核**：113 个原始 Git blob 共 4,652,381 字节逐项核对 canonical Git SHA-1、SHA-256 与长度，其中 111 个 HEAD blob 又与 GitHub compare API 对齐；两个额外旧快照为原 config/index。相关 native HIA 测试的实现与差分设计已审阅，**本轮没有执行这些 HIA native suite，没有把测试函数存在当作测试通过**。固定 HEAD 的两个原生迁移 workflow 查询返回 `pending / conclusion: null`，详见保存的 [CI 原始元数据](ci-observation.json)。查询身份与时间不会由后来结果回填。[固定 compare](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/66b8702b492fcc531df32f48cb316931c4a4cdf9...4540befa36f45428256c844a6a3b4ab110abaa53)。

## 1. 更新清单，保留旧快照

| 计数或状态 | 旧 66b8702b | 新 4540befa | 正确解释 |
|---|---:|---:|---|
| migration components | 504 | **517** | 声明的分片/组件清单 |
| `native-kernel-implemented` | 503 | **516** | 源码标签，不是完整系统完成度 |
| `native-candidate-awaiting-qualification` | 1 | **1** | 仍为 `mempool/lane_quota` |
| native foundations | 142 | **146** | 平台或组合基础条目 |
| `hia/components.json` includes | 625 | **632** | include/依赖闭包索引；不是 632 个完整功能 |
| `node_integration_complete = true` | 0 | **0** | component 与 foundation 均未宣告完成 |
| legacy Rust packages | 26 | **26** | 全部仍为 `partially-ported` |
| legacy `retirement_accepted = true` | 0 | **0** | 不能移除旧 Rust 栈 |

清单仍声明 `IN_PROGRESS`、`old_stack_can_be_removed=false`、`whole_chain_native=false`、`production_activation=false`、`historical_failures_preserved=true`。**111 个变更路径中没有 `trillionnium/` 生产 Rust 修改**；新增 test adapter 链接原库，并不构成原生产 Node 已切换。`516/517` 不能作为项目完成百分比：子例程清单粒度与完整持久 owner、外部信任、性能和集成验收没有同一分母。[配置行 14–59 与 8888–8892](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/config/hia-migration-v1.json#L14)。

9 个未闭合 gates 分别为 `system-io`、`persistent-node`、`cryptography`、`node-integration`、`service-budget`、`cross-target`、`model-loop`、`consensus-research`、`retirement`。本轮新增 13 个 component、4 个 foundation 的确切 ID、旧条目变化、计数与原文 scope 均保存在 [清单差分](inventory-delta.json)；独立重算在 [independent-result.json](independent-result.json)。

## 2. 训练、held score、升级数值前置条件

### 已有源码和真实 reference 设计

新链路使用真实 `CCT00001` 有界训练，规范序列化候选权重，再对独立生成的 held feature probes 执行 ordinary Int257 推理。`HPE1` bridge 消费原始预测 record 与 metadata，不接受 host 直接提供的最终 score/类别替代物；native scorer 对输入长度、route、logit 与 canonical argmax 约束。差分 reference 调用锁定原 Rust trainer/ordinary 实现及原 formal evaluator，覆盖预先声明的改进、退化、分数均值、19 个 cluster 不足 20 的控制，以及 zero-step 基线。[真实训练/推理差分测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_cell_train_held_paired_score.py#L108)。

新增 `cct_ordinary_input_reader` 直接从实际 CCT 请求、训练结果与 held bytes 解出 3,084 个候选权重、771 个 router 值，约束权重与 257 维特征范围，输出 ordinary packet；这一后续路径去掉了 host 重建训练权重的步骤。上限为 833,136 字节输入、81,216 字节输出；训练 scratch 为 933,376 字节。没有增大原编译器限额。由于当前 HIA core 缺 offset-aware borrowed read/slice，生产融合仍需要检查过的子贷款或等价受限组合。[reader 合约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/src/model/CCT_ORDINARY_INPUT_READER.md)。

`held_fixed_dataset_value` 计算固定数据集上的精确有理数分组指标；`held_upgrade_net_prerequisite` 对 candidate/current/best_single/mean_merge/pooled 五条 track、20–64 个 cluster、四类声明成本计算净收益 strict margin。`held_upgrade_evalue_prerequisite` 在固定 precision 与范围内计算四个对照的精确 e-value 前置位，测试含 equality 两侧、零因子、高声明成本、sequence=1024 与非法输入/容量。组合测试调用实际训练和推理输出，而非只拿手填预测作为唯一正例。[e-value 差分与实际链路](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_held_upgrade_evalue_prerequisite.py#L95)。

### 独立算术上界复核

按源码已验证输入域，设 cluster 数 `N≤64`，有理数分子/分母上界 16，每 cluster 总成本 cap≤10¹²，固定四桶成本之和≤4×10¹²，alpha 分量≤10⁹，sequence≤1024。逐项读取 guard 后保守取同时最大值（即使不满足最简分数，也只会放宽上界）得到：

| 量 | 本轮独立整数上界 |
|---|---:|
| `B` | 17,408,000,000,032,768 < 2⁵⁴ |
| 单个分子因子 | 557,056,000,001,048,576 < 2⁵⁹ |
| 单个分母因子 | 278,528,000,000,524,288 < 2⁵⁸ |
| 分子完整 cross-product bit length | ≤ 3,803 |
| 分母完整 cross-product bit length | ≤ 3,761 |
| 每侧实际 limb 容量 | 4,096 bits |
| 一位乘积加 carry 的严格上界 | < 8,912,896,000,016,777,216 < 2⁶³ |

这支持该**已限定域**内末尾 carry 必为零、固定 radix-16 数组足够的局部论证。独立脚本没有执行 native HIA，也不是任意 HIA 程序证明；更不是自适应/恶意数据下的统计 e-process 有效性证明。源码已绑定在结果中的 SHA-256。[guards 与 cross-product](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/src/model/held_upgrade_evalue_prerequisite.hepta#L3)。

### 仍缺失的系统性质

原 `UpgradePolicy.evaluate` reference 被 Python trace **刻意停在 `_receipt` 调用前**，仅读取原有理数累加量；测试明确保持 frozen、不消费 cluster/content，不创建 receipt。e-value 测试中的 sequence=1024 来自 1,023 次 inert cancel，仍没有新的授权结果。成本为 fixture 声明，不是物理计量。训练/推理等多次调用间由 host 保管和组合字节；相同字节或正确算术并不证明独立数据来源、未来时间窗口、不可重用的成本 owner、stale parent、canary、Adopt/NoUpdate、奖励、下一任务或 cold recovery。因此 model-loop gate 应继续 OPEN。[停在 receipt 前的原方法观测](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_held_upgrade_net_prerequisite.py#L60)。

## 3. SQLite pair owner、custody 与 restart

新的 pair owner 确实按同一 retained `BEGIN IMMEDIATE` writer handle 做完整历史语义 replay，**先验证两个事件再执行首个 INSERT**，依次两次 INSERT/CAS 与 held scan，最后一次 COMMIT；之后重新 readback 并实际 close。先后 event 限额为 16,384 / 14,000 字节，总输入 31,048 字节；没有因为第二个事件增大旧输出或 compiler arena。新的 C carrier 是从固定原 v4 carrier 做三处受控修改产生，并核对 provider/route/native code 身份，scope 仍是 qualification-only。[pair-owner 合约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/platform/generation_sqlite_pair_owner_v2/README.md)。

测试源码不是仅伪造一个 crash 标志：会启动真实 subprocess，在 provider 的实际 phase hook `SIGKILL`；首/次 held scan 前后独立 reader 仍见旧行，竞争 writer 得 `SQLITE_BUSY`；pre-COMMIT cut 后原 Rust cold probe 见旧 head，post-COMMIT/post-CLOSE 丢答复后见完整 pair。reverse/duplicate 第二事件拒绝发生在首 append 前，两个 native emitter 都有测试路径。[实际 cut、原 Rust reopen 与竞争 writer 控制](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_settlement_generation_sqlite_pair_owner_v2.py#L100)。这些是已审测试实现；本轮未重新执行。

custody observer 在实际 SQLite Unix descriptor、独立 nofollow O_PATH anchor 与 pathname 的 dev/inode 间做采样比较，并在两次 INSERT 前与 COMMIT 周边留记录。observer 不改变 provider reply，也不把观测值变成 writer 授权条件；部分工具符号暴露只为 qualification observer，allocated code/relocation 身份仍核对。**采样 main file 不等于原子 fence**，未覆盖 WAL/SHM 等 sidecar、采样后替换、mount 或多实例恢复。[真实 writer custody 测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_settlement_generation_sqlite_transaction_custody.py#L59)。

尤其应保留新增的负面结论：原 V2 journal、V3 context/checkpoint 都随文件复制。测试在旧 entry 仍存在时，把**同一 pathname** 冷替换为逐字节完全相同、不同 inode 的文件，新 Rust 进程依旧返回相同的 168 字节 `journal || context || checkpoint`；HIA read-only 历史分类也相同。独立初始化的 wrong-journal pin 仍拒绝。这个控制**没有启动 Node witness，也没有证明副本具备 writer 私钥或获准产生效果**，故不能夸大为已完成的 Node 双花 exploit；它清楚证明逻辑恢复 pin 本身不编码物理 incarnation。[实际 exact-copy restart 测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_settlement_generation_sqlite_restart_epoch.py#L66)。

仓库提出的新外部、认证、单调 admission epoch / exclusive writer-session fence 明确标为 **not implemented**。新 UUID 或本地 hash 仍可复制；若真正需要认证物理 copy，还需独立不可复制凭据或受控存储对象与 I/O custody 绑定。这个问题与允许自由复制的模型权重数据平面不同，不应把 BT replica 当作 budget-owner 可复制的理由。[已披露边界与未来条件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/platform/generation_sqlite_custody_v2/RESTART_EPOCH_BOUNDARY.md#L36)。

## 4. Raw finality：真实 Node 库 shadow，生产接线仍缺

新的 raw verifier 对 canonical bundle、独立 committee/context、availability 与 commit 的顺序、签名成员/order、逐票严格 **Ed25519** 验证与 quorum 做有界 native 实现；晚到坏签名不会因前面已达 quorum 而忽略。输出为 402 字节 public projection，scratch 17,088 字节；direct 的 1 MiB ABI 限制保留，selfhost 覆盖原 2 MiB document 边界，测试不把 direct ABI high-word 拒绝改写成 Rust 语义一致。[raw finality 合约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/src/consensus/RELEASE_FINALITY_PUBLIC_RAW_ORDER.md)。

新的 test-only Rust executable 真实链接 locked default-feature `trnm_pon_node` rlib 与私人 B60 object，readback 对最终 ELF 的 native text/call targets 作核对。同一原始 bytes 先由原 Rust `verify_certificate` 再由 native shadow 验证。**第四个 receiver pin 文件在 bundle 前读取，pin 只与原 Rust typed result 比较**；不能从 bundle 或 shadow 输出反推“独立 pin”。有 match/conflict/absent pin、坏晚签名、非规范序列化与尺寸控制。只有原 Rust 成功、独立测试 policy 同意、完整 shadow parity 一致才输出原 Rust facts。process exit 0 本身不是授权，因为 parity 正常而 policy 不同的诊断 case 仍可退出 0、但不输出 facts。[adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/platform/release_finality_raw_shadow/adapter.rs#L80)；[11 种输入与 policy 对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_release_finality_raw_shadow.py#L45)。

这修正了“完全没有 Node-library 集成证据”的过强说法；它仍**不是生产 startup hook/live finality consumer**，没有真实 canonical-finalized-state pin resolver、pin 授权与重启恢复。facts 中 model quality、长期数据可用性、Hepta final use、production activation 仍为 false。这条 Ed25519 路径也不能被 PQ envelope 的进展自动认证为抗量子 finality。[明确的 shadow 边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/platform/release_finality_raw_shadow/README.md#L38)。

## 5. PQ outer：区分结构、preflight 与真实签名

新 outer envelope 由 caller 独立选择六种 profile/direction（PNQ2/PNP2、PQT1/PQS1、PQE1/PQR1），校验 magic 与大端 payload length，保留原 3,495 至 2 MiB wire 范围，允许合法空 payload。新 TPQ1 header 检查长度、version、算法、purpose、reserved 位；**这两个部分只是结构判定**。preflight 另对独立 context/key/generation/sequence/expiry 与 SHA-384 statement 做处理，输出 176 字节 statement 与 3,309 字节仍未验证的签名。[outer 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/src/transport/pq_outer_envelope.hepta#L3)。

值得明确肯定的新增实质是 `test_pq_outer_owned`：原 Rust issuer 在子进程内生成临时密钥，只交出 public SPKI 与真实签名 frame；成功的 outer 原始 frame/payload 被送入**既有真实 owned `verify_frame`**，该 API 重验 raw frame、独立 pin、完整 statement 与 Pure ML-DSA-65。preflight 只是旁路观测，没有被当作授权票据。控制包括六种 selector、wrong pin/context、expired、changed payload、signature size 与数学错误签名，以及同 owner 后续正常验证。[owned 差分测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tests/test_pq_outer_owned.py#L90)。

两个 emitter 对 outer 与 preflight 各自有路径；owned provider 仍是既有 pinned selfhost build，**不能写成两个独立 owned-provider backend 都已完成**。没有 TLS socket、传输 admission、Node replay/budget 副作用、authorized request/response dispatch 或生产身份。该增量支持“真实签名验证组合已写入可执行差分”，不支持“全栈抗量子 / permissionless identity / production ingress 已完成”。[组合边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/src/transport/PQ_OUTER_OWNED.md#L19)。

## 6. Service budget、对象 provenance 与 CI

`service_budget_wait4` 使用 Linux x86 真实 exact-child wait4 terminal status 与受限 μs rusage；测试设计覆盖退出码、signal、WNOHANG、已 reap/ECHILD 等，异常 usage 不能退回 terminal owner 或重取 reap。它仍不提供 cgroup/RSS/付费计量/入口/压力/调度/cleanup 全体验收；原 `0.25 CPU / 2 GiB / zero-swap / 256 PID / 4 s / 16 request` contract 保留。新增 pipe drain/collection helper 也不等于完整 host IO owner。[wait4 scope](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/platform/service_budget_wait4/README.md)。

`qualify.py` 新增完整 linked-object provenance：独立固定 schema/export/role/source roster，核对各私有 object、最终 ELF、各阶段编译器及 source-map 身份，并诚实记录 `mixed`。只把实际 HIA object 分为 direct/selfhost；C/ELF bridge 不会因链接而变成 selfhost HIA。`qualify_components_ci.py` 允许 linked builds 提供真实 native build evidence，但仍要求至少一个实际 selfhost 对象/compiler pin 及相应 shared-runner 观测。[验证逻辑](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/hia/tools/qualify.py#L627)。

CI 从 `split-checkpoint-model-history-margin-v1` 演进到 `split-sqlite-node-cold-margin-v1`，增加 finality values/owners/raw 与 SQLite cold Node 分片及必需下载/聚合，readback schema 前进到 v23。原迁移 workflow 含 timeout 的 job 从 85 到 89，全部仍为 **20 分钟**。这表示增加并行分片与聚合义务，没有把单 job deadline 调大；本轮没有测得 CI 总资源、总时长或吞吐收益。[workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/.github/workflows/hia-native-migration.yml#L1150)；[deadline 身份](workflow-timeout.identity.json)。

固定 HEAD 的 PR run `47973455857` 与 push run `47973426922` 均在保存时返回 pending、无 conclusion。**“新增测试已定义”“开发文档描述了差分”“本轮只读审阅了测试”“该 HEAD 已实际跑过并通过 CI”是四个不同事实；本报告只主张有证据的前三类以及独立源码/算术检查。**

## 7. 独立保留的依赖缺口与下一步

两个 HIA 快照的原 Cargo.lock 完全一致：42,397 字节，Git blob `349d058fdff780c83c90bf4c2f1fda38cf4dc13c`，SHA-256 `6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f`；其中 `serde_json` 仍为 **1.0.149**。本轮 a1ec 审计整合线的依赖更新与精确 graph 验收不能自动传播到 HIA 这条不同 lock。此处只确认身份和版本；版本公告/可达性由安全审计另证，不能仅凭版本宣称已有利用成功。[原 lock 身份](retained-lock.identity.json)。

后续应保留这些已实现的局部 native 路径及负面控制，把验收推进到明确 owner 与集成边界：认证/独立 held window 与 cost receipt；真正的 Adopt/NoUpdate 后续任务和重启；外部持久 admission epoch/fencing；原生产 Node finality/pin resolver 与不扩大权限的迁移；PQ ingress replay/budget 与真实 TLS/身份组合；原性能/进程资源约束下多节点和冷启动验证。缺口应由各自完整 source identity、失败到通过控制、原预算下的实际证据闭合，而非靠清单数量增长或复用旧分支资格。

## 复核文件

运行 `python3 -B verify_hia_delta.py` 只重放本地身份、计数、提交连续性、固定上界计算，不启动编译器或服务。压缩快照内为原始 113 文件，脚本在内存读取，不解压未知路径。`delta.patch` 是这两个 Git 对象之间的完整 binary diff，SHA-256 `6cf2ba447192daab8694e814aa0632ab82f19dd3ace5b71a0a0a4d4f8644ac76`。原生测试留待有完整工具链、exact source、实际原限额的专属 lane 验证。
