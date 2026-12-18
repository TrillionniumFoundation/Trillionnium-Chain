# Hepta 集成与 Cell 数据平面：当前源码审查

本记录从属于[唯一开发计划](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)，不设新的激活路线，不改变生产开关、协议上限、支付语义或历史验收结果。

## 1. 固定来源与结论

审查日期：2026-12-18。

| 对象 | 固定来源 | 用途 |
| --- | --- | --- |
| Chain 开发前沿 | `feature/chain-hia-native`，`523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b` | 当前实现 |
| Chain 默认 main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 区分旧 main，不据此否定开发分支能力 |
| Hepta 当前 main | `1c9bba2f4add855f5f47bde99d340bad3b7ab731` | 本次实际检出；最新合并 PR #8605 |
| 12 月 17 日已有审计的 Hepta | `215ae819345d0211b512edcbfbe59a03176ee4b8` | 历史来源，不转授新组合资格 |

**Cell 已有实质实现：完整模型和环境清单、真实 TCP 分发、并行下载、互补持有者合成、严格 tensor 验证、持久留存与引用保护式 GC。它可作为去中心化 Hepta 的候选底层；最新两仓库组合尚没有完整证据证明其成为持续、独立多主体、经过有效性评估且取得 CURRENT/FinalUse 的自动进化闭环。**

本轮纠正一项初步判断：完整 release 已经接入并行下载。`bep52_peer/release/parallel.rs` 对同一 `CellBep52ReleaseSessionV2` 实现 `fetch_member_parallel`；`release.rs` 本体的 `fetch_member` 是另一条串行路径。只读本体会遗漏子模块中的 impl。不存在需要新增并行 wrapper 的这个 blocker；一个 peer 加显式窗口也能由现有 API 表达。[C01][C02]

本记录采用防御性源码审查、普通正向证据核对和明确假设的算术推导，未构造攻击输入或探测外部节点。恢复后工作树编写及此次更新前实际执行 `project-preflight.sh`，均返回 PASS。本轮团队已在固定 Chain 来源实际重跑现有两源正常 example test，1 PASS；本审查者独立读回日志及 1,802 个 workspace 文件哈希，全部一致。详见第 4.3.1 节；这不是最新 Hepta 组合的真实训练实验，也不是公网吞吐测量。

## 2. 实现与验证矩阵

| 能力 | 当前实现 | 已有验证范围 | 尚不能推出 |
| --- | --- | --- | --- |
| 完整版本身份 | TCV1 绑定 TMR1、环境 TCD1、二者全部 TCM1 和独立 loader pins | 编码向量、完整缓存读回 | 自动发现遗漏动态依赖、设备 ABI 相容 |
| BT v2 内容绑定 | SHA-256 infohash、16 KiB Merkle 叶、原始存储块与 BEP52 映射分别验证 | 原 TCP/CAS 测试及 observer | 长期可用、作者身份、模型效用 |
| 完整 release 并行 | 原私有 session、原 deadline、累计计数、最多 8 peers/64 window | 原 9-member 测试；本轮固定源码的两源 example test 1 PASS | 所有调用方默认采用并行、WAN 性能 |
| P2P 发现 | BEP5 查询、BEP43 只读标志、有界迭代和 endpoint policy | 受限查询及绑定测试 | 已部署公共 DHT/announce 服务、独立运营者 |
| 分布式组成完整版本 | 完整成员图、局部原始块、两源合成、最终全量读回 | 本轮单机不同 CAS/TCP、8 MiB+252 bytes tensor 的 cold/warm 正常测试；历史另有 8/16 MiB observer 矩阵 | 独立故障域、任意大模型正确执行 |
| Tensor/加载 | F32/F16/BF16 safetensors、完整名称/shape/dtype、受借用生命周期约束的 resident view | 精确字节、合成 F32 全元素；另有历史小模型研究 | 通用量化、任意 Expert ABI、GPU residency、质量提升 |
| 多版本留存/GC | TCA3 Pending/Active/过期未退休保护、外部 anchor、显式退休、原物理 arena | 冷重开、共享对象保护、退休仍计账等原测试 | 无限版本历史、多运营者持久服务 |
| Hepta 学习协调 | 七阶段 receipt core、冻结输入、重放及有界身份 | 原 core/owner 测试 | core 自行认证训练、独立评估、部署或授权 |
| Hepta 学习执行组件 | 可选 Agentd runtime 实际 freeze/train/publish/load/predict；窄 head 统计量合并 | 同宿主研究及原组件测试 | 通用大模型去中心化训练 |
| 当前 Chain→Hepta 闭环 | 只读 join、handoff、原签名/FinalUse 边界 | 历史固定组合的部分正向证据 | 最新组合全链闭合，训练/FinalUse/激活不能升为 true |

## 3. Hepta 的实际集成程度

### 3.1 协调与执行须分别认定

`hepta-learning-artifacts/src/learning_iteration.rs` 定义 Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse 七阶段，检查冻结请求、操作身份、逻辑角色、前序 digest、时间和 scope 一致性。`from_snapshot` 要求外层 owner 另持独立回滚边界。不同 actor ID 是形式分离，不能证明现实控制者独立。这个 authority-free core 不自行验证外部计算、签名、结算或模型质量。[H01]

本次固定 main 全文检索中，`LearningIterationCoordinatorV1` 出现在实现、同 crate scope 包装、导出及测试中；未发现产品 Agentd 启动直接安装它的调用。此结论只覆盖该符号及来源，不否认其他名字的学习 owner，也不否认历史 adapter。[H01][H02]

`shared_terminal_runtime.rs` 确有实际 typed Agentd runtime：读取原 ledger、冻结数据、调用 `fit_from_source`/`fit_bound_from_source`、发布到原 artifact owner、加载和预测。`config.rs` 要求显式 bootstrap 与既有 intuition owner 身份/generation 一致。`shared_terminal_publication.rs` 把 selection 与 FinalUse 留给产品调用方。因此既不能称只有概念、没有训练，也不能把同宿主窄 terminal-cell 训练称为去中心化大模型网络。[H03][H04]

`hepta-neuron/src/head_learning_contract.rs` 的 Q24/i128 Gram 与 RHS 充分统计量可在冻结 encoder、schema、归一化、目标单位、objective、prior 和 action 语义下合并，并检查 sample ID 重叠及溢出。这是有价值的窄分布式学习原语；它未证明样本来源真实/独立，也不是通用 Transformer 梯度、任意 Cell 权重或 Byzantine 聚合协议。[H05]

### 3.2 最新组合没有取得端到端身份

Chain `cell_learning_iteration_join.py` 能读回冻结请求和 receipt 链，但明确输出 `full_learning_iteration_completed=false`、`native_origin_authenticated=false`、`learning_signatures_verified=false`、`real_model_training_verified=false`、`physical_installation_accepted=false`、`settlement_verified=false`、`hepta_final_use_accepted=false`、`production_activation=false`、`authority=DENY_ALL` 和 `HOLD_NO_GO`。[C10]

这些 false 是正确边界，不可为过测试而改成 true。`NEXT_HEPTA_OWNER_BINDINGS_V1.md` 区分当前 native `pon-native-exact-packet-observation-v3` 与未冻结的 schema-4 owner 契约。本次当前 Hepta Rust 源码对该 observation 名、旧 `trillionnium-pon-local-v1`、`HEPLCP04` 的全文检索无匹配；这支持新组合旧名字桥接未确认，不单独证明所有历史集成都不存在。[C11]

普通 host handoff 的完整字节、`EXEC_REQUESTED` 或可执行文件观察，不等于安装、原 owner CURRENT、实际消费 FinalUse 或结算。历史 sealed helper 的成功和失败都应保留原 SHA/宿主身份。[C12]

### 3.3 保留拆分与回滚方向

Hepta `CELL_SPLIT_OWNER.md` 已定义 artifact CAS、状态迁移、shadow child、独立 selection、FinalUse、parent fence、路由 CAS，以及每次外部 mutation 前后的独立 anchor ACK。它没有默认安装到 canonical Agentd 启动，真实 adapters 和权威仍是集成条件。[H06]

`cell_parameter_bundle_owner.rs` 回滚时创建新 successor/generation，不复活旧 head。链重组可改变链上候选状态，不能抹除已发生的本地消费、撤销、安装、训练成本或支付义务；补偿应有新身份及新证据。[H07][C05]

### 3.4 真实使用授权仍有经典密码学依赖

这不是从 Cargo 依赖名单推测：当前 Hepta `hepta-contracts/src/final_use_claim.rs:38–55` 解析 Ed25519 `Signature`，由配置的 issuer key 执行 `verify_strict`；`final_use_control.rs:672–684` 的审批/撤销 key ring 同样使用 Ed25519。`hepta-learning-artifacts/src/selection.rs:323–329` 验证 selector，`owner_service.rs:622–654` 验证 signed CURRENT registry head；`hepta-authbus/src/trust.rs:67–82` 验证可信时间 attestation。这些都是实际授权验证源码，不是仅测试中的签名工具。[H08]

Chain 的 ML-DSA publisher/CPV3 只能保护其指定声明。若后续使用仍必须经过这些经典签名的信任边界，不能宣称整个 Hepta 使用授权链已经抗量子。迁移应逐个冻结新的签名域、key identity、吊销/时间/epoch 和旧证据兼容规则，保持原 FinalUse 一次消费语义，不引入静默降级。这一结论不等同于证明某个当前实现可被现实量子设备攻破。

## 4. BT 数据平面的可行性及边界

### 4.1 内容分发可行，使用权和质量分立

节点可持有不同完整 Cell 或不同原始 chunk。消费者取得独立可信版本根和 loader profile 后，发现地址、按 digest 获取验证全部声明成员，最终在原 owner 权限及资源边界内加载。服务器不必持有完整模型；现有两源互补 CAS observer 已验证有限的这种组合。[C03]

BEP9 magnet 解决按内容身份获取元数据，BEP52 绑定 SHA-256 Merkle 内容。DHT 存联系方式，不存模型主体，也不保证未来仍有持有者。磁力链接不是持久存储承诺、模型作者身份、当前版本授权、数值质量或可用性证明。[R01–R05]

代码保留完整 32-byte infohash，同时用 BT/DHT 的 20-byte routing key；后续仍验证完整 metadata/chunk。不能把 DHT 键长直接解释为内容只验证 160 位；TCV1 的 SHA-512 外层也不会自动提升 SHA-256 叶及其他组件的抗量子级别。[C04][C06][R02]

### 4.2 模型组合不等于任意 Cell 拼接

完整模型要求成员覆盖、同一版本根、环境/tokenizer 一致、shape/dtype/encoder/router ABI 相容、真实可用和有效 FinalUse。两个各自哈希合法的 Cell 不必可组合。TCV1 约束模型和环境联合清单，tensor contract 约束 dense 字节，TMR1 保留 lineage；它们不自动发现未声明依赖，也没有通用 Expert ABI 或任意架构转换器。[C05][C06]

TCX1 重用相同 chunk，不执行权重差分程序。冻结 base 加小 adapter 可减少真实传输；dense 权重每项只有小数值变化，也可能使全部 chunk digest 改变。应测新增字节比例，不用参数变化幅度代替网络流量。[C07]

### 4.3 完整 release 已有并行实现和研究调用

| 入口 | 行为 | 当前实际调用 |
| --- | --- | --- |
| `fetch_member` | 顺序请求最多 16 KiB 数据块 | `examples/cell_sealed_research_v2/bep52.rs:407` 及原测试 |
| `fetch_member_parallel` | 显式 peers/window、同一 private session、每 peer 暂存一个原始 chunk | `examples/partial_release_observer.rs:228`、`release/tests/parallel.rs:81` |

`release/tests/parallel.rs` 的 9-member 正向 TCP 测试采用一个 peer，检查 operation/deadline、累计连接数、双端 wire 对账与完整读回。**同层两个真实源也已有正向验证**：example 的 `complementary_partial_sources_complete_release_and_all_typed_outputs` 调 `observe(0,8 MiB+252)`，phase 用两个互补 CAS、window 16，要求目标 member 实际由两源供块，cold+warm 复用原 owner，验证全部 F32 输出和独立整数参考。本轮复用了并实际重跑这个验收，未新增重复 fixture。[C02][C03][C15]

唯一计划 2026-12-16 已有观察来源为 base `53b8a443c9112923ff4bf33f68432587cb91e5f5` 加 32-path patch：6 个 cold 阶段验证 75,499,704 bytes、总计 2,069,589,956 ns，即 **34.790529 MiB/s**；6 个 warm 阶段共 802,851,578 ns，即 **89.682988 MiB/s**，新增网络字节为零。它是单机 loopback、合成 affine-F32、源页面已暖的历史结果，不是当前 head 本次执行或公网吞吐。[C13]

### 4.3.1 本轮真实两源正常测试：正确性通过

2026-12-18T07:22:39.636297Z，在恢复后的固定 `523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b` 工作树启动以下原命令：[C15]

```text
cargo test --manifest-path trillionnium/Cargo.toml --locked \
  -p trnm-data-availability --example partial_release_observer \
  complementary_partial_sources_complete_release_and_all_typed_outputs \
  -- --exact --nocapture
```

| 事实 | 实际记录 |
| --- | --- |
| 结果 | exit 0；1 passed、0 failed、0 ignored、0 measured、0 filtered out |
| test harness 时间 | 2.79 秒；这是整个测试耗时，不是预注册的下载/加载分阶段计时 |
| 编译与执行命令总时间 | 121.074481469 秒，含依赖编译与启动 |
| 构建 profile | 仓库默认 test profile，unoptimized + debuginfo；`CARGO_INCREMENTAL=0`；build jobs=2 |
| 正常输入 | 原 fixture 的 8 MiB+252 bytes tensor；2 个互补 source CAS；window 16；同 owner cold/warm |
| 原验证 | 完整版本获取/读回、两个实际供应者、双端 wire 对账、无新增网络的 warm 路径、全部 typed F32 参考输出 |
| 来源前后检查 | 1,802 个 workspace 文件，前后哈希不变；本审查者随后再次重读 1,802 个文件，0 mismatch |

原日志为本次审计产物 `audit-output/partial-release-positive.log`，SHA-256 `2cf3ebd538eefe0ca38f930d83d12bf387d25b23d45f81d1260dc9cae35864f0`；执行记录 `partial-release-positive.json`，SHA-256 `4a2be39a9a3d9d9b308631057b3dea9634e8fa4d6126b39aca09550a5664ef6e`。`workspace-source-hashes.json` 的 1,802 项映射经 sorted-key/compact JSON 编码后的 SHA-256 为 `63cc1d5455c139f09446241af1b5c54103016b94e0028d1824ebff4f5a4c2145`；带缩进和结尾换行的原清单文件 SHA-256 为 `007b75b9849f9a94fd8b4011ee4f76fef9af0af1700cb454689b82911f7484b6`。二者是编码不同的同一映射，不混用文件摘要和规范内容摘要。

本次只提升该固定来源下的**正常路径正确性证据**。该 test 没有打印完整 observer 分阶段 JSONL，不能从 2.79 秒推算或宣传网络 goodput，不能把默认 test profile 与历史 release observer 性能比较。单机正常合成计算也不建立 WAN 吞吐、独立故障域、真实模型学习收益、Hepta 最新 pair 接纳或 FinalUse。

### 4.4 每条路径的规模上限必须分别认定

| 当前 owner/profile | 上限 | 作用域 |
| --- | ---: | --- |
| TCM1 单 Cell | 64 GiB、16,384 chunks，chunk 最大 4 MiB | 单个 manifest；不等于完整 release 上限 |
| TCV1 编码 | 8 MiB、512 manifests | 模型与环境清单；格式本身没有统一 16 GiB payload 常量 |
| 完整 BEP52 release V2 | 总 payload 16 GiB、总 chunks 4,096 | 一个完整 release plan/operation；多切 Cell 不绕过它的合计限制 |
| CRR2 paged retained plan V2 | **整个 canonical union 4,096 chunks**，最多 256 页、每页最多 128 chunks | 一个完整 paged root；页数不乘出新的总块预算 |
| Node grouped_v3 | 整个 plan 最多 128 chunks、128 manifests | 有界 grouped 原生操作，不是任意大模型扩展 |
| parallel | 8 peers、每 peer 64 个 16 KiB 请求 | 理想请求在途最多 8 MiB；原 chunk staging 另最多 32 MiB，均不是 RSS 上限 |
| TCA3 catalog | 128 历史版本、16 protected、64 MiB metadata、单 contract 16 MiB | 单个 catalog；退休历史仍占容量 |
| TCR1 arena | 最大 64 GiB、4,096 历史义务身份 | 单个物理 arena；空间复用不允许历史身份复用 |

这些边界来自实际常量及 admission。[C01][C04][C08][C09][C14] **不能把 BEP52 某个完整操作的 16 GiB 上限升级为全仓库、TCV1 格式或所有存储路径的全局模型限制。**

同时，现有 paged 路径没有自动解除这个量级的完整计划约束：`erasure/retained_plan/paged.rs:21–24` 明确写出 whole-plan `MAX_CELL_PAGED_RETAINED_CHUNKS_V2=4096`；`from_catalog` 与 `verify_current_catalog` 都把该上限传给完整 catalog snapshot；`paged/restore.rs:326` 再检查累计 chunk 数。由于每个原始 chunk 最大 4 MiB，一个 CRR2 根的 canonical payload union 至多 16 GiB，且模型、环境及受保护版本共享这个 union。分页降低的是每页工作集，并保留完整责任，不能把多个 page 当多个独立预算。`grouped_v3/mod.rs:26,54` 对整个 grouped plan 另限 128 chunks。[C14]

这里的 canonical union 还须与跨版本逻辑字节和原始重复 chunk 引用分别核算；实际可容纳对象也受 metadata、provider arena、资金身份、CPU、deadline 等其他条件限制。创建多根、多 arena 或分段程序在理论上可以扩展服务，但本次没有找到并验证一个能跨这些完整根、保持统一模型版本及原 owner 授权的超大模型产品加载闭环。

仅按原始参数算，70B BF16 约 130.39 GiB，理想 4-bit 也约 32.60 GiB，且当前 dense tensor profile 不接受该量化格式。因此上述 BEP52 单完整操作和 CRR2 单完整 plan 不能直接承载这些普通完整权重。它不是整个仓库绝不可能存放这些字节的证明。8B BF16 约 14.90 GiB 也只说明原始参数可能低于 16 GiB，环境/额外文件/chunk/设备需求仍须核算。这是算术，不是模型实验。

多版本 GC 已有实质实现：Pending、Active、过期未退休版本保护成员；所有引用退休且修复对账后才允许物理退休。`version_retention/tests.rs:563` 明确验证退休身份不恢复 catalog 容量。无限持续演化需要独立 anchor 认证的分段/接续，保留旧义务、支付、撤销及重放身份；清库、改 ID、每轮开无总预算 owner 不解决此问题。[C08][C09]

当前 BEP DHT 是只读客户端，不 announce。最多 8 次查询、32 个 peer 候选及 endpoint policy 是资源边界；地址/node ID 仅提示。公共 bootstrap、多管理员、可达性/NAT、长期续种、独立故障域与持久义务仍需工程及观察。其他自有发现协议也不自动证明公共 BT 互通。[C04][R04][R05]

## 5. 来源绑定的吞吐分析与正向实验规格

应分别计量冷完整版本 verified goodput；实际新增字节及目标完整版本的更新 goodput；warm CAS 验证/解析/resident/设备复制/首正确结果；同预算独立评估下真实提升并进入后续使用的有效学习吞吐；共识/证明/DA/结算吞吐。网络 MiB/s 不能推出智能进化效率。

设 `b=16 KiB`、窗口 `w`、同时有效 peers `p`、RTT `r`。在数据充足、全部 peer 供数且窗口充分利用的理想条件下：

`G_request <= p * w * b / r`。

实际值还受消费者链路、提供者上行、热点块、SQLite/CAS 写入、hash、最终读回、解析及设备装载约束。成员顺序处理、小成员不填满窗口时，上式更松。[C01][C02]

| 假设 | RTT | 仅窗口上界，非测量 |
| --- | ---: | ---: |
| 串行 `p=1,w=1` | 100 ms | 0.15625 MiB/s |
| 单 peer `w=64` | 100 ms | 10 MiB/s |
| `p=8,w=64` | 100 ms | 80 MiB/s |
| `p=8,w=64` | 10 ms | 800 MiB/s |

不能把第一行当作整个 release 的上限，也不能把后两行当实测。增加窗口不创造提供者带宽、持久副本或模型质量。

本轮已完成既有 2-source example correctness test。下一轮普通实验继续复用原 observer/session，执行以下独立预注册矩阵：

| 层级 | 正常条件 | 必须原始记录 |
| --- | --- | --- |
| 原 observer | 原 8/16 MiB、2 peers/window 16、原 cold/warm | 固定 SHA/source digest、全 JSONL、双端计数、全元素验证 |
| 窗口贡献 | 同一合法 payload、1 peer、`w=1,8,16,64` | 获取/完整读回分时、CPU/RSS/disk/network，不只计数据循环 |
| 多源贡献 | 同一 payload、完整/互补可用源、`p=1,2,4,8` | 每源块、peak active/staging、同 owner 累计预算/计数 |
| 正常 WAN | 自有明确配置 Colab/Kaggle/其他节点、实测 RTT/上下行、有限真模型 | 管理员/地域/故障域声明和独立性未证状态；冷完整版本和 warm 首结果分开 |
| 连续版本 | base+adapter 与 dense 更新分别测，切换前保留两版 | 新增字节率、共享及峰值双版本空间、退休前后义务/anchor |

上表是**尚未执行的新增性能/连续版本实验设计**，不是把已通过的单个 correctness test 重标为矩阵完成。长时间观察应有科学问题、固定预算、对照和完成判据；不能以时长代替 blocker 闭合。多个云 notebook/进程不自动成为独立信任域，Colab/Kaggle 短生命周期也不能单独证明长期留存。

## 6. 保留项与未闭合条件

保留完整内容图、独立使用权、原 operation/预算/deadline/cancellation、显式并行及有界 staging、cache/付费留存分离、Pending intent/原 owner readback/外部 anchor、引用保护及历史身份不复用。Hepta 的原 artifact/selection/FinalUse owner 不应被链新造的第二套授权替代。

| 编号 | 实际未闭合原因 | 可复验闭合条件 |
| --- | --- | --- |
| HC-01 最新组合 owner 桥 | join false，旧 observation 不是新合同 | 固定两 SHA、真实 typed contract、原 task→训练→评估→selection→下一真实 use 的签名/当前 authority 读回 |
| HC-02 有效持续学习 | 同宿主窄学习不证明普遍持续提升 | 同预算独立留出、NoUpdate/冻结 baseline、未见任务、多个真实 successor、全部成本及无提升结果 |
| HC-03 公共发现及独立留存 | BEP DHT 只读；声明不等于可用性 | 多管理员部署、实际覆盖、长期可达/修复、原责任者续存付款及恢复 |
| HC-04 大模型跨完整 profile 集成 | BEP52/CRR2 单完整计划有 4,096 chunks 限制，dense/环境边界另限 | 版本化资源/格式及跨根组合合同、streaming/paged 验证、真实目标模型 load/query/unload；不能只抬常量或把多 page 当独立完整版本 |
| HC-05 长寿命历史 | 单 catalog 128 历史版本、16 protected、单 arena 4,096 物理历史 | 独立 anchor 接续、跨目录冷恢复、共享保护、原义务/撤销/重放连续 |
| HC-06 WAN 有效吞吐 | 强证据主要 loopback 和有限模型研究 | 原来源/预算下完整版本 verified goodput、CPU/disk/network 及首正确结果对账 |
| HC-07 Cell 语义组合 | 哈希/dense 合法性不提供 Expert ABI | tokenizer/encoder/router/层接口/精度合同、组合实测、回归及原 owner 接纳 |
| HC-08 端到端 PQ 授权 | 最新 Hepta FinalUse、selection、CURRENT、可信时间仍有 Ed25519 验证 | 每个实际权威边界的版本化迁移、密钥/吊销/epoch/回放与原使用语义验证；单个 ML-DSA publisher 不替代此条件 |

架构上宜让共识承载承诺、版本提案、资源责任和可验证结果；权重分发、学习、独立评估及设备 resident 使用留在各自原层。任务前预取，热路径用本地已验证工作集。远程模型分层执行应另研究 Petals 式激活传输/调度及隐私/正确性边界，不把它当作 BT 下载已有功能。[R07]

DiLoCo 可借鉴多步本地更新、减少跨计算岛同步；特定论文通信收益不能转授本项目，也没有证明不可信参与者训练真实性或 PoN 安全。应在冻结目标、同预算和真实更新下先评估。[R08]

### 6.1 最小依赖图与实际可执行顺序

下图描述下一步实验的输入依赖，不把一个通过的组件 test 提升为所有后继已完成。HC-03/04/05/08 可以与最小模型 owner 桥并行；先测一个受支持的小模型，不必等待超大模型、长期保存或 PQ 迁移全部完成才验证功能。

```mermaid
flowchart TD
    A["固定两仓库、预算及验收合同"] --> B["已通过：两源字节和 typed 正常测试"]
    A --> C["HC-07：所选模型的 ABI 合同"]
    A --> D["HC-01：原 owner 接口与身份桥"]
    A --> H["HC-08：各授权域的 PQ 迁移"]
    B --> E["一代真实训练到下一次使用"]
    C --> E
    D --> E
    E --> F["HC-02：多代与独立质量对照"]
    E --> G["HC-06：WAN 下的有效吞吐"]
    B --> I["HC-03：独立留存与正常恢复"]
    B --> J["HC-05：目录接续与历史连续"]
    B --> K["HC-04：跨完整根的大模型"]
```

可执行顺序应为：先固定当前接口和真实依赖，再用一个受支持模型运行最小真实闭环，之后分别扩大代数、网络、权重规模和留存寿命。每次扩大都保留原预算、原失败及原输入身份，不能通过变更成功含义绕过上一步。

| 工作 | 必须先具备的最小输入 | 最小正常实验与独立读回 | 当前阻塞性质 |
| --- | --- | --- | --- |
| HC-01 | 两仓库固定 SHA；明确当前 producer/consumer 版本；真实 task、artifact、selection、CURRENT、resource、FinalUse owners 的入口及独立信任 pins | 用原 owner 产生一次合法小模型任务；实际冻结/训练/评估/选择；传输确切权重；原使用 owner 记录下一次真实输入/模型/输出和 FinalUse 消费；链只读回精确原 operation | 接口/owner 组合和可用输入尚缺；多跑旧 reader fixture 不能补齐 |
| HC-07 | 一个明确且当前受支持的 dense 模型 profile；真实 tokenizer/encoder/router/环境清单；独立参考执行 | 同一固定输入，先由独立参考加载完整模型，再由按 Cell 获取的完整同根版本执行；逐项比较布局、数值允许误差及任务输出；保持相同 generation | 所选 profile 可以有限验收；不能扩大成任意 Cell 的普遍可组合性 |
| HC-02 | HC-01 的真实单代证据、HC-07 所选 profile；冻结 baseline/NoUpdate、独立留出集和总成本账 | 预注册多个真实 successor 的固定任务与未见任务；记录所有候选、失败和 NoUpdate；用独立评估及预定统计规则判断收益，再观察下一次真实使用 | 正确运行不保证正收益；无收益须保留，不强行安装 candidate |
| HC-03 | 可运行提供者、独立管理员/故障域、完整覆盖及原付费/续存职责 | 源发布者正常下线后从其余真实域恢复完整版本；记录时间、实际读写/网络/修复成本和续存责任；预注册长期可达观察 | 需要外部持续服务与独立控制者；同一操作者多进程不满足 |
| HC-04 | 版本化跨根/分段模型清单与全局预算合同、原 loader 的完整性语义；目标模型明确 | 先验证页/根级完整覆盖和全局 admission，再实际传输、加载并运行超出现有单完整 profile 的目标版本；同一个全局 deadline/资源账覆盖所有根 | 当前 paged/grouped 实现不提供超出整根 4,096 chunks 的该组合；需先实现合同及路径 |
| HC-05 | 原 catalog/arena owner、独立 rollback anchor、原资金/撤销/重放身份；版本化接续合同 | 在受控有限小数据集上正常跨越原历史目录容量边界；显式接续、冷重开、读回共享对象及既有义务；旧身份不复用、旧撤销不丢失 | 不是把配置上限改大；当前退休后历史不回收，必须实现并验收接续 |
| HC-06 | 已通过的字节路径；若测真正模型首结果，另需 HC-01/07；真实合法 WAN 节点与原预算 | 在相同固定模型/格式下预注册 RTT、带宽、窗口、peer 数；分开报告 cold 全版本、warm 首正确结果及总 CPU/磁盘/网络成本 | 可先测字节 WAN；有效模型吞吐必须有实际 consumer，不从 test 总时间倒算 |
| HC-08 | 完整信任域清单、各原 owner 的吊销/epoch/消费语义、版本化 PQ 签名与 key 标识 | 各真实授权域分别产生并验证正常 PQ receipt，再连接实际 selection/CURRENT/FinalUse；观察旧证据、密钥轮换与当前使用语义如何受明确迁移规则约束 | Chain 单个 PQ admission/publisher 的测试不改变 Hepta 内部 Ed25519 权威 |

这里的“原 owner 产生”要求现有真实组件，不能在审计脚本中以自签测试身份伪装当前产品 authority。实验输入、source hash、编译产物、命令、原始流、资源计数、真实 readback 与未完成项要同时保留。跨根、多代或换目录后的预算合计必须与实验前冻结的上限一致。

### 6.2 是否还有一个现成 normal test 可直接验证最新 pair

**本次检查到的现有候选中，没有一个可直接认定为同时执行当前 Chain `523f1bf...` 与当前 Hepta `1c9bba2...` 的普通产品闭环 test。** 这是已查候选的结论，不是对所有历史或未公开工作树的存在性证明。

三个容易误记为“最新跨仓库已验证”的候选，应保持以下范围：

1. `scripts/test_cell_learning_local_use_join.py` 的正向用例固定历史原 actor `93fc43f6e87c4514485adcb01a7ffec8ad3b632f`；它验原 HEPLCP04 capture 的历史字节关系，不能重标最新 Hepta 执行。`test_cell_learning_completion_join.py` 的正常案例同样是历史 native engineering fixture，明确继续拒绝 full iteration/真实训练/FinalUse 资格。[C16]
2. `scripts/ci/test_llm_cell_host_handoff.py::NativeProducerTests.test_real_transport_to_exec_contract_probe_never_claims_model_success` 是可运行的正常跨 **Chain native transport→host exec-contract** probe；它使用真实 `TRNM_CELL_BIN`，但 fixture 是合成文件，`--hepta` 指向 `hepta-not-used-for-probe`，target 不调用；成功也保留 `native_receipt_status=UNVERIFIED`。它可以单独检验传输/host argv 合同，却不是最新 pair、真实模型或 FinalUse 验收。本轮不为增加测试数量而自动运行。[C16]
3. 当前 Hepta `hepta-agentd/tests/native_terminal_capture_driver.rs` 和 durable driver 使用实际 public daemon/config/driver，但模型响应与独立 Observer 是本地 fixture，没有调用 Chain。它们适合 Hepta 内部回归，不应被当成已接上 Chain 的证据。[H09]

当前最有价值的下一步是 HC-01 的 **producer/consumer 合同冻结与真实 owner 输入盘点**，然后编排最小真实单代正常运行。继续重复旧 reader 或两源 byte fixture 无法跨越这条接口边界。本记录不擅自改 Hepta runtime，也不提供伪造签名/授权来填补缺失输入。

## 7. 固定源码证据索引

以下 Chain 路径固定在 [523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b)，Hepta 固定在 [1c9bba2f4add855f5f47bde99d340bad3b7ab731](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1c9bba2f4add855f5f47bde99d340bad3b7ab731)。`cell/` 为 `trillionnium/crates/trnm-data-availability/src/cell/` 的缩写；`examples/` 为该 crate 的 examples。行号只对应审查来源。

| 引用 | 真实文件与定位 |
| --- | --- |
| C01 | `cell/bep52_peer/release.rs`：13–18、47–70、157–213、298–314、354–406 |
| C02 | `cell/bep52_peer/release/parallel.rs`：19–45；`release/tests/parallel.rs`：5–120；`cell/bep52_storage/peer/parallel.rs`：16–40、177–354；`peer/window.rs`：6–26 |
| C03 | `examples/partial_release_observer.rs`：29–32、107–204、228、369、429–434 |
| C04 | `cell/bep52_peer/dht.rs`：1–3、16–18、59–90；`dht/lookup.rs`：10–12、127–143；`cell/manifest.rs`：7–10、90–110 |
| C05 | `docs/development/specs/pon/CELL_MODEL_STORAGE_V1.md`：39–90、229–355 |
| C06 | `docs/development/specs/pon/CELL_COMPLETE_VERSION_V1.md`：7–54、57–106；`cell/tensor.rs`：1–8 |
| C07 | `cell/delta.rs` |
| C08 | `cell/version_retention.rs`：1–11、43–58；`version_retention/catalog.rs`：344–350；`version_retention/owner.rs`：74–181、554–628 |
| C09 | `cell/retention.rs`：33、41–46、1832–1838；`version_retention/tests.rs`：563–590 |
| C10 | `scripts/cell_learning_iteration_join.py`：441–467 |
| C11 | `docs/development/specs/pon/NEXT_HEPTA_OWNER_BINDINGS_V1.md`：37–80 |
| C12 | `docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md`；`examples/cell_sealed_research_v2/bep52.rs`：407 |
| C13 | `docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md`：20280–20290；大模型/独立留存 HOLD 5882–5889 |
| C14 | `cell/erasure/retained_plan/paged.rs`：21–24、240–280、349–355；`paged/restore.rs`：326；`trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs`：26、54；`shard/plan/paged.rs` 及 `paged/recovery.rs` |
| C15 | 本次工作区审计产物 `audit-output/partial-release-positive.json`、`partial-release-positive.log`、`workspace-source-hashes.json`；实际命令、源码身份及三种摘要见第 4.3.1 节。它们属于本轮审计输出，不冒充固定 Git commit 中原有证据 |
| C16 | `scripts/test_cell_learning_local_use_join.py`：1–8、24–31；`scripts/test_cell_learning_completion_join.py`：1–5、61–85；`scripts/ci/test_llm_cell_host_handoff.py`：36–58、435–453；`scripts/run_llm_cell_native_handoff.py`：99–106、435–442 |
| H01 | `codex-rs/hepta-learning-artifacts/src/learning_iteration.rs`：1–5、27–40、80–127、287–333 |
| H02 | 同 crate `src/learning_iteration_scope.rs`、`SELF_ITERATION_RUNTIME.md` |
| H03 | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs`：1–5、355–405；`src/config.rs`：474–501 |
| H04 | 同 crate `src/shared_terminal_cell.rs`、`src/shared_terminal_publication.rs`：1–6 |
| H05 | `codex-rs/hepta-neuron/src/head_learning_contract.rs`：1–249 |
| H06 | `codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md` |
| H07 | `codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs`：166–240 |
| H08 | `codex-rs/hepta-contracts/src/final_use_claim.rs`：38–55；`final_use_control.rs`：672–684；`codex-rs/hepta-learning-artifacts/src/selection.rs`：323–329；`owner_service.rs`：622–654；`codex-rs/hepta-authbus/src/trust.rs`：67–82 |
| H09 | `codex-rs/hepta-agentd/tests/native_terminal_capture_driver.rs`：1–3、34–50；`native_terminal_capture_durable_driver.rs`：1–5、35–38；`tests/support/native_capture_driver_host.rs`：187–203、246 |

一手外部资料（本轮已读取）：

- **R01**：[BEP3](https://www.bittorrent.org/beps/bep_0003.html)。
- **R02**：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)。
- **R03**：[BEP9](https://www.bittorrent.org/beps/bep_0009.html)。
- **R04**：[BEP5](https://www.bittorrent.org/beps/bep_0005.html)。
- **R05**：[BEP43](https://www.bittorrent.org/beps/bep_0043.html)。
- **R06**：[SafeTensors 官方源码/格式](https://github.com/safetensors/safetensors)；[IPFS persistence/pinning](https://docs.ipfs.tech/concepts/persistence/)。二者不自行证明模型效用或永久可用。
- **R07**：[Petals: Collaborative Inference and Fine-tuning of Large Models](https://arxiv.org/abs/2209.01188)。协作执行不等于 BT 下载或无信任共识。
- **R08**：[DiLoCo: Distributed Low-Communication Training of Language Models](https://arxiv.org/abs/2311.08105)。论文通信结果不能转授项目安全性或吞吐。

## 8. 最新固定 pair 的最早可执行阻断

本节沿普通调用入口核对同一次任务的“训练或编辑 → Adopt/NoUpdate → signed CURRENT → 完整安装 → FinalUse → 普通下一任务”。运行时源码仍固定为 Chain `523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b` 与 Hepta main `1c9bba2f4add855f5f47bde99d340bad3b7ab731`。本次在审计提交 `686280f0` 后复核，工作树 HEAD 为 `427c6f17805d72400f48baff87752f987c125086`；所读六个 Chain handoff、training、fixture 与接口说明文件均与固定运行时提交逐字节相同。本节是源码证据，不新增 native、模型训练或部署成功记录。

### 8.1 标准 main 入口错配，历史接收端确实存在

Chain 的 [Plan.exec_owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/scripts/llm_cell_host_handoff.py#L240-L251) 执行原 owner 固定的 ELF，参数为 `--host-format cell-v2 --host-config PATH --host-config-sha256 HASH`。[接口说明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md#L1-L46) 指定接收者为 `hepta-neural-agentd`。

固定 Hepta main 的 [Agentd main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/main.rs#L31-L112) 不接受上述参数；[native worker parser](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-infer-worker-host/src/native_cli.rs#L55-L83) 要求 `--profile native-app-server`，也不接受该 Cell argv。两个标准 parser 都拒绝未知参数。当前 main 精确路径 `codex-rs/hepta-infer-worker-host/src/bin/hepta-neural-agentd.rs` 的 GitHub 获取返回 404；这里不能把标准 Agentd/worker 当成兼容接收者。

**这不是“整个项目没有接收端”。** 沿 Chain [现有真实指针](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md#L195-L205) 追到 Hepta `b93b7c3fc58d088baad281389547264894e864ef`，实际存在 [hepta-neural-agentd.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b93b7c3fc58d088baad281389547264894e864ef/codex-rs/hepta-infer-worker-host/src/bin/hepta-neural-agentd.rs#L44-L90)：它解析 Cell-v2，调用原 `load_smollm_cognitive_cell_host_inputs_v2`、`prepare_smollm_cell_neural_agentd_v2`，然后运行原 Agentd。这是已有实现的源码，不能因 main 检索未命中而抹去。

[精确 GitHub compare](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b93b7c3fc58d088baad281389547264894e864ef...1c9bba2f4add855f5f47bde99d340bad3b7ab731) 返回 `diverged`，merge-base 为 `2cd71bb9bd44b41313a483e9193c9fd0529b6b05`；历史 host commit 不是本次 main 的祖先。接口源码来自分叉开发线，不能描述成已合入当前 main 后又被删除。比较返回的 commit/file 列表受截断限制，本节不据其推断全部差异。

继续只沿历史 workflow 与关联 PR 中的命名指针查询，分支 `fix/hepta-pn-cell-closure-20261031` 的本次真实 ref 为 `4c93a641945044f904a656cbf1d23e358a074d52`。它相对历史 host [ahead 28、behind 0](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b93b7c3fc58d088baad281389547264894e864ef...4c93a641945044f904a656cbf1d23e358a074d52)，并仍有 [实际 host 文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c93a641945044f904a656cbf1d23e358a074d52/codex-rs/hepta-infer-worker-host/src/bin/hepta-neural-agentd.rs)，其 blob 为 `b7d93351cf035bc45f6b8c300edd19f8a42953c2`，与 `b93b7c3` 相同。这确认了一条仍保留实现的明确开发分支，不是泛扫分支得到的猜测。

但该分支 [smollm_cognitive_process.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c93a641945044f904a656cbf1d23e358a074d52/codex-rs/hepta-infer-worker-host/src/smollm_cognitive_process.rs#L145-L154) 仍要求 nested owner schema `hepta-smollm-cognitive-host-v1`；当前 Chain [配置校验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/scripts/llm_cell_host_handoff.py#L283-L310) 要求 `hepta-smollm-cognitive-host-v2` 及 runtime snapshot 等输入。因此仅换回历史 binary 仍不能认定当前 producer/consumer 兼容。历史 [Cell host 文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b93b7c3fc58d088baad281389547264894e864ef/codex-rs/hepta-infer-worker-host/CELL_HOST_V2.md#L101-L120) 也明确保留完整模型安装、精确 unified pair 与真实反馈轮次的未完成资格。

另一个沿该 commit 关联记录得到的 Draft PR #8419 head `b08031495246345f8bd8281566196a52cef93e45` 虽包含历史 ancestry，但本次查询该 head 的原 host、process 和 Cell-host 文档路径均返回 404；不能仅用“历史是祖先”证明那个 head 仍有同一运行入口。它不替代上面已实际读取的 `4c93a641` 分支源码。

### 8.2 库接口已有，普通产品调用仍须接线

| 边界 | 已实现的入口 | 当前固定 main 的具体缺项 |
| --- | --- | --- |
| 普通任务 → learning capture | `AppServerModelDriver::run_intelligence_with_learning`；`NativeTerminalLearningV1::new` 接受原 runtime handle、Replay policy、原签名 Decision、Observer 和 timeout | [worker main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs#L63-L86) 实际调用 `run` 或 `run_intelligence`，未安装 learning capture。普通 turn 终态不自行成为训练授权。 |
| 原 Agentd learning writer | `SharedTerminalRuntimeBootstrapV1::new`、`AgentdConfig::with_shared_terminal_runtime`；typed `Freeze → TrainBound → Publish → Load → Predict` 已实现 | [config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/config.rs#L474-L499) 要求同一原 intuition writer；标准 main 未安装 bootstrap。已检索到的调用为配置定义及明确的 test/qualification 组合。 |
| 跨 owner 复用 | `prepare_cross_owner_terminal_reuse` 验原 training/publication、recipient Replay grant、qualification、independent selection 和 relation | [cross_owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/cross_owner_terminal.rs#L59-L138) 是显式 host composition，返回 read-only admission。精确调用检索只有定义与 test/fixture，未找到本次最新 pair 的普通产品 caller；不能称为已部署跨 owner 进化协调器。 |
| 独立决策 | `prepare_self_evolution_selection_v1`、`admit_self_evolution_selection_v1` 验原 evaluator/observer/selector；plasticity adapter 能写认证 proposal | 仍需原 owner 对同一 candidate、parent、无变化基线、任务/profile 给出真实评估和选择证据。[plasticity_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-intelligence/src/plasticity_product.rs#L1-L8) 明确不 train/apply/activate/select。 |
| 跨阶段协调 → 下一任务 | `LearningIterationCoordinatorV1` 验 stage、operation、owner、predecessor、时间和 observations | [record](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs#L285-L333) 消费原 owner 已认证的结果，不执行外部工作或以摘要自行验签；标准 Agentd 未接入，限定 Agentd 目录的精确符号检索没有产品 caller。 |
| CURRENT → 完整安装 → FinalUse | 原 `LearningArtifactOwnerService::publish` 和 `UnixFinalUseAuthorizer` 的验证/消费存在 | publication request 要求原 authority 已签发 CURRENT；当前 native FinalUse 授权 exact App Server turn/start。仍需兼容 Cell host 在真实加载与使用边界接入，不可用 transport complete、argv probe 或成功 DTO 代替安装。 |

[SharedTerminalRuntimeRequestV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs#L35-L108) 是进程内 typed API，要求原签名与 File capability；其训练 family 是 tabular terminal policy。Chain [llm_inherited_runtime.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/scripts/llm_inherited_runtime.py#L185-L208) 已能调用真实训练 backend，产出 LoRA safetensors、target contract 和 wrapped adapter。缺的是原训练/artifact owner 对模型族和同次任务的准确桥接，不能把不同 family 的几个摘要字段直接对接，也不能误写为“没有训练代码”。

原输入与代码缺口必须分开：[publication config/request](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L39-L56) 需要原 trust、writer lease、withdrawal frontier、storage binding、payload、signed CURRENT 和 predecessor；[FinalUse config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs#L77-L107) 需要原 issuer socket、UID、公钥、epoch/revocation 与 durable authority store。本轮没有检查这些部署输入，不能声称部署 owner 不存在。审计者新建 key、grant、Fleet 或账本也不能填补“原 owner”的证据。

### 8.3 NoUpdate 无需虚构 successor，仍须真实 retained next-use

当前 [iteration types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs#L88-L159) 区分 `NextUse` 与 `RetainedModelNextUse`。NoUpdate 保留原 bundle，无需虚构 successor 或模型 cutover；它仍需要原 selection、当前性/撤销核验，以及不同 run 在同 principal/agent/cell 实际使用原 bundle 的 `committed_step_receipt` 和 `task_owner_publication`。

当前 Training observation 要求 candidate；随后 Evaluation NoUpdate/Proposal NoAdmissibleUpdate 才保留原 bundle。[next_stage/next_task_bundle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs#L217-L267) 不将保留决定变为 adoption grant。Chain [training-no-update interop test](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b/scripts/test_cell_learning_training_no_update_join.py#L1-L7) 明示原 codec 来自历史 `f97f3c90`，其 end-to-end readback 是 synthetic/零签名；不能借该 fixture 为当前 main 填训练、签名或成功回执。

若未来选择 CellSplit 的真实状态迁移和 route cutover，还需其 [明确列出的 live adapters](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md#L110-L127)。简单 NoUpdate 不应被迫经过虚构 split/successor。

### 8.4 三段原 harness 不能相加为 same-task 闭环

本节只定位源码中的测试，没有新增执行结果；测试应沿仓库原 `just test`/nextest recipe。

| 精确测试名 | 原代码覆盖 | 不能转授的结论 |
| --- | --- | --- |
| `intuition_policy::shared_terminal_runtime_tests::training::native_original_sink_to_bound_training_publication_load_and_current_use` | typed 原 writer、bound training、durable publication、load、prediction；使用 qualification keys/records，且断言 `DENY_ALL` | Chain P2P 安装、独立 Adopt、FinalUse、普通下一任务 |
| `runtime_codex_product_caller_commits_one_authorized_terminal_turn`，target `runtime_codex_product_e2e` | 实际 Fleet/Agentd/App Server、fixture Unix issuer、mock Responses provider、精确 FinalUse 和物理终态 | 本次训练的 Cell 已安装或采用 |
| `actual_driver_captures_censored_evidence_and_recovers_cancelled_reply`，target `native_terminal_capture_driver` | 实际普通 driver 到原 learning writer 的捕获/历史恢复，本地 fixture provider 与 Observer | 模型质量、独立 adoption 或 Chain 最新 pair 闭环 |

固定测试源码：[A](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs#L50-L51)、[B](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/tests/runtime_codex_product_e2e.rs#L68-L100)、[C](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/tests/native_terminal_capture_driver.rs#L1-L55)。三者即使分别 PASS，也未共享同一 task/operation、candidate、signed CURRENT、installed bundle 和 next-use owner，不能相加成 same-task E2E PASS。

最小下一步是确认要归并的兼容 host source/binary/schema，再由原 composer 固定同一任务、bundle、评估 profile 与预算，接上真实选择/CURRENT、安装/FinalUse 和下一任务 committed-use readback。标准 main argv、未接入的 bootstrap/caller 属于源码组合问题；尚未检查的原 issuer、配置和部署状态属于输入/访问范围。两者分别保留，不用更多计算、重复 byte fixture 或历史成功记录替代。

### 8.5 后续本轮观测

第 5 节保留的是当时的实验计划；其中原有固定 observer 的 8 MiB+252 B、16 MiB+252 B 各三组观测，已在本轮后续完成，**6 cases / 12 phases 全部 PASS**。按完整 phase 的总字节除以总 wall time，cold 为 **18.89461665 MiB/s**，warm 为 **23.21671778 MiB/s**；分母包括获取、完整读回验证、admission 和 typed compute，warm 无新增网络字节或连接。详见[主报告第 5.3 节](ADVERSARIAL_SYSTEM_REVIEW_20261218_ZH.md#53-本次真实正常路径验证)与[原生证据 README](../../../../evidence/system-audit-20261218/README.md)。这是单机 loopback TCP、原双源合成 affine-F32 fixture 的实际观测，不是公网吞吐或真实 Hepta 模型闭环；本次文档补记没有重跑实验。

上述完成状态只更新第 5 节的原 observer 行。其余窗口参数扫描、multi-peer 扩展矩阵、WAN 和 continuous/持续运行矩阵仍未执行；不能把已完成的原双源固定六组扩展为整个性能矩阵已经完成。
