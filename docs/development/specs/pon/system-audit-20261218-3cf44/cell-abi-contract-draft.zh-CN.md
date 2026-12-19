# Cell-v2 接口闭合与正常任务验收契约草案

**状态：设计草案，尚未实现、尚无当前跨仓原生闭环证据。** 本文不改变协议、CURRENT、FinalUse、密码算法或资格标志。缓存优化源码保持冻结；本任务只生成独立规格及证据 schema。

审阅基线：Chain `a5ddf8550c82248b027ba2ab20128adf86131e28`；Hepta `14454b96147fb56f24b9ac83fc61c0b08a2cc6d7`。实现后必须记录新的 source pair、tree、patch 与 binary。本文的静态审阅不能充作新代码运行证据。

## 1. 两个明确的接口工作项

CLI 解析成功不足以关闭 ABI。最小验收包含精确 producer bytes、标准 executable、实际 loader、原 owner 的当前选择与使用授权、真实输出及持久 readback。

| 工作项 | 输入与目标 | 通过后可支持的结论 |
| --- | --- | --- |
| A：旧 Cell-v2 精确兼容 receiver | 接受现有三个 flags，严格读取 `hepta-smollm-cognitive-cell-host-v2`，执行十一文件 SmolLM profile | 当前 producer 能到达标准 receiver，并在真实 owner 下完成这一有限 profile 的本地使用 |
| B：完整版本 receiver | 新 host-format/schema，复用 CTS1/TCV1/TCV2、CHB1、CPV4 与 sealed model/environment，并连接当前 Hepta owner | 同一完整模型和环境在当前授权下安装并用于下一实际任务 |

A 不自动完成 B。既有 handoff-v3 只选择 `protected-installed-elf-v1`，没有把十一文件 sidecar 升级为 TCV1/TCV2。旧 sealed-ELF handoff-v2 对 ordinary host 有文档明确的 helper/PID-namespace 限制；正向验收使用独立 installed profile，不静默回退。[C1] [C2]

## 2. 当前字段、flags 与标准入口映射

### 2.1 CLI、环境和 owner 输入

| Chain 当前输入 | 当前 Hepta 接口事实 | 实施要求 |
| --- | --- | --- |
| `--host-format cell-v2` | Agentd main 和 worker `native_cli.rs` 都没有此分支 | 在标准 Agentd daemon 参数解析位置新增显式模式，保留原 helper 分发合同 |
| `--host-config PATH` | 无 Cell host 接收器 | 独立 owner 文件，最大 65,536 bytes；严格 DTO、重复/未知字段检查及精确 pin |
| `--host-config-sha256 HASH` | 不是 plasticity descriptor digest | 只验证 host bytes，不能改名后作为另一配置的 pin |
| `workspace` | `AgentdConfig::load` 检查当前目录和 Fleet manifest | 与已有 workspace 相符；transport 不创建 Fleet 或修改身份 |
| 六个 Fleet/Agentd/CODEX 环境变量 | 当前 Agentd 直接读取，检查 Starting generation、home/run 根、writer lock | 保留实际值和原检查；记录原身份及 deployed ELF |
| `executable: {path,sha256}` | producer 已有 sealed/installed profile | 独立部署者提供；argv probe 不能替代实际 daemon |
| `owner.final_use_authorizer_config` | 当前 `UnixFinalUseAuthorizer::open` 有实现 | 端口 operation 固定 `runtime.codex.turn_start`；Cell 使用需要独立明确 operation |
| `--plasticity-bootstrap-descriptor` + digest | Agentd main 已调用 `with_plasticity_runtime_bootstrap` | 复用真实 bootstrap；不能从下载内容重建信任或 recovery floor |
| `with_shared_terminal_runtime` | 当前配置 API 和专门测试存在，标准 main 未安装 | 使用此学习路径时必须做真实 process bootstrap 接线 |
| `--profile native-app-server --model MODEL` | 当前 hosted-provider 路径 | MODEL 是 provider 名，不能等同本地 Cell root、已加载权重或其句柄 |

`Plan.exec_owner()` **只传三个 Cell flags**，不会顺带传入 Agentd 的 plasticity/authbus/intelligence 参数。工作项 B 因此需要独立 owner 预配置的 startup descriptor，逐项映射已有配置入口；增加三个 parser case 不会自动装配学习 owner。[C1] [H1] [H2] [H3]

### 2.2 generation 必须分开命名

| 字段 | 所属序列 | 应匹配对象 |
| --- | --- | --- |
| `HEPTA_AGENT_GENERATION`、`AgentdIdentity.spawn_generation` | Fleet 的进程代际 | Fleet Starting record；native worker 的 Agentd `--generation` |
| `ResourceGrant.generation` | 推理 worker 实例代际 | `InferenceWorker::new` 的 generation |
| handoff/sidecar `generation` | 被选择模型的代际 | parent generation、TCD1 selected generation、对应 Hepta bundle |
| CHB1 `owner_generation` | host owner 代际 | 实际 host owner 当前视图 |
| CHB1 model/environment generation | 两个内容闭包各自代际 | 各自 closure selected generation，二者可不同 |
| selection/current revision | 对应 owner 的位置 | 原 head/floor，不等于模型 generation |
| authority epoch/revocation revision | 授权和撤销序列 | FinalUse 当前状态 |

同一任务要求各序列在自己的 owner 下连贯，**不要求所有数字相等**。最小绑定保存整个 tuple。已有 CHB1 已经区分 owner/model/environment 三代际，应直接保留。[C3] [H2] [H4]

### 2.3 旧 Cell-v2 的精确数据范围

host 外层键为 `schema, owner, sidecar, dependency_closure, dependency_closure_id, operation_id`。schema 是 `hepta-smollm-cognitive-cell-host-v2`，nested owner schema 是 `hepta-smollm-cognitive-host-v2`。sidecar 和 closure 分别固定到本次输出的 `consumer-cell-sidecar.json`、`consumer-release.tcd1`。[C1]

producer 实际访问 worker 的 `python, script, materials, runtime_snapshot, source_pins, action_completions, target_contract, wrapped_adapter, contract_digest, adapter_digest, backbone_digest, tokenizer_digest`；fixture 还给出 `run_directory`。owner fixture 包括 `descriptor, worker_id, resource_grant, inference_journal, inference_journal_capacity, final_use_authorizer_config`。[C4]

producer 对 nested owner 只做部分字段使用和 schema 检查，不能代替 receiver 的完整类型/语义验证。A 应将这些字段定义成显式 DTO。fixture 明示为 synthetic transport；其中 grant、descriptor 不能被当作实际授权。

此 profile 是三份 adapter 文件加八份 base/config/tokenizer 文件，sidecar 明示 `controlled-native-load-only` 和 `smollm2-135m-f32-r4-dense-single-adapter-no-fallback-v1`，还绑定两个 action completion、CPU 设置及 runtime snapshot/source closure。A 必须真实运行对应 worker-v2，不能用合成 `ModelDriver` 输出填成功结果。[C1] [C2]

## 3. 完整版本接口草案

### 3.1 新外层入口

建议新增，**当前不存在**：

```text
--host-format cell-complete-v1
--host-config ABSOLUTE_PATH
--host-config-sha512 LOWERCASE_128_HEX
```

JSON schema 建议为 `hepta-cell-complete-host-v1`。旧 `cell-v2` 和 SHA-256 flag 保留旧含义；新模式只接受新 pin 长度。模式对应固定受支持实现，不允许配置任意验证器入口。

| 必需字段 | 类型和来源 |
| --- | --- |
| `schema` | 固定新 schema |
| `operation_id` | owner 预先建立的原 operation；重试不变 |
| `identity` | principal/agent/cell、spawn/worker generation、workspace，逐项匹配已有身份 |
| `agentd_startup` | 独立受保护 `{path,sha512}`；只引用受支持 bootstrap、trust、floor，不携带私钥或自造 grant |
| `release_binding_artifact` | 原 owner 已发布、独立 selection 已选择的有界绑定 artifact 和原始证明 |
| `snapshot` | CTS1 bytes 与 64-byte commitment |
| `version_content` | TCV2 完整内容与 64-byte commitment，保留原 TCV1 身份 |
| `host_handoff` | CHB1 bytes 和 64-byte commitment，复用现有 codec |
| `content_authorization` | CPV4、完整 signer SPKI、独立 current expectations 的有界引用 |
| `acquisition` | caller 选定的 cache、provider hints、有限网络/读回预算，不含 selection 权限 |
| `runtime` | 明确的 loader/tensor/composition/numeric/device profile 及 host inventory |
| `owners` | 原 artifact/current/selection、cutover、resource、FinalUse owner 的受保护端口/配置 |
| `evidence_sink` | 本次 append-only 观测位置，不接管权威 owner 日志 |

所有 hash 保留算法和域含义，32-byte Hepta 与 64-byte Chain 标识分列；禁止截断、补零或改名伪装相等。配置用 SHA-512 不会自动升级仍使用 Ed25519/SHA-256 的 Hepta 权限链。

### 3.2 直接复用 CHB1

worker context 的 runtime 是 source SHA-256；TCV1 model context 的 runtime 是 environment closure ID。已有 `CellHostHandoffDescriptorV1::bind_authenticated()` 正确连接它们：校验 descriptor/version/content/两个 closure 与各代际，核对共同 family/base/parent/tokenizer/layout，从 sealed environment 找到 worker/snapshot 的实际 bytes，并对两个完整 sealed scope 做 SHA-512 readback。B 调用现有实现，不重解释旧字段或将 CPR2/TCR1 升格为 CPV4。[C3] [C5]

`send_research_fds_v1` 已有 SCM_RIGHTS、完整 roster、seal、剩余 deadline 的研究通道，但其 schema 有两次请求等专用限制。ordinary receiver 需要单独的受支持端口合同，研究 receipt 不能自动成为 installation/FinalUse。[C6]

### 3.3 Hepta artifact 与完整版本的绑定

建议新增有界 `CellReleaseBindingArtifactV1` codec/profile，至少承诺：artifact/model generation、predecessor bundle、完整 `CellCompatibilityBundleV1` bytes/digest、CTS1/TCV1/TCV2/CHB1 commitments、model/environment closure 与 generation、transport-plan commitment、tensor/composition/numeric/runtime/device profile，以及 external payload manifests/bytes 总量。

它必须由现有 `LearningArtifactOwnerService` 真正发布，由 `ArtifactSelectionVerifierV1` 在真实 `VerifiedCurrentRegistryViewV1` 上验证独立 selection；receiver 不生成 selection。[H5] [H6]

当前 `LearningArtifactManifestV2` 的 byte 上限是 64 MiB。可以把小 descriptor 作为显式新 profile 的 artifact，但 `encoded_size_bytes` 只计算 descriptor，实际模型 payload、完整闭包和责任必须另行验证及计费。不能把 269 MB 权重说成通过了 64 MiB payload gate，也不能让 DTO 哈希代替签名 selection。[H7]

可考虑复用 `ArtifactKind::Model`，前提是新 `schema_profile_digest` 的 codec、兼容性规则、publication/selection gate 和 external payload readback 全部实现；否则需要明确的新 artifact kind/schema。不能靠降低原 size check 隐式决定此问题。

### 3.4 标准进程内部新增接口职责

以下为草案名，**不是已存在 API**：

```rust
CellRuntimeBootstrap::from_owner_descriptor(...)
CellDataAdmission::acquire_and_bind_complete_release(...)
CellModelDriver::load_exact_bound_release(...)
CellActivationOwnerPort::prepare(expected_predecessor, signed_selection, ...)
CellActivationOwnerPort::commit_prepared(original_operation, actual_load, ...)
CellActivationOwnerPort::reconcile(original_operation)
CellActivationOwnerPort::revalidate_current_use(...)
```

bootstrap 不持有 signer，由真实 AgentdConfig 消费一次。data admission 返回完整 verified/sealed 数据。driver 可复用 `model_worker.rs` 的 `ModelDriver`、`InferenceWorker`、`ResourceGrant`；实际 backend 必须输出加载参数/配置/运行时/句柄以及 request terminal 的 readback，并保留 unknown physical effect 的 `IndeterminateLifecycle`，不能把未确定结果当作已终止或可重试。[H4]

`ArtifactOwnerCurrentReaderV1` 是 registry 的时点视图，`VerifiedArtifactSelectionV1` 只允许精确不可变 candidate load、仍为 `DENY_ALL`，`CellBundleCutoverPlanV1` 自己也不执行状态切换。三者不能被重命名成 activation permit。[H6] [H8] [H9]

本次所读当前 Agentd/artifact 范围内，未找到可直接声称已支持通用 BT-release Adopt 的 durable activation caller。实现必须将 `CellActivationOwnerPort` 绑定实际当前 owner 和持久 operation。若该 owner 不存在，这项工程仍 OPEN；旧 PR 的 Version/CURRENT 文档不能替代当前可执行链。M09 transport 不新建替代 CURRENT 数据库来绕过缺口。

### 3.5 独立的 Cell FinalUse operation

现有 `UnixFinalUseAuthorizer` operation 固定为 `runtime.codex.turn_start`，scope 编码包含 App Server session/thread/provider/connection。Cell 应新增明确 operation，例如草案 `hepta.cell.model_use.v1`，由原独立 issuer 显式允许。[H10]

其绑定至少覆盖：

- subject/destination：实际 agent/principal、当前 worker 实例和 loader profile。
- request：request/iteration/task 身份、输入与原 reservation。
- scope：spawn/worker/model/environment 各代际、完整 release binding、selection/current witness、state partition、resource grant。
- payload：实际模型输入、composition 和绑定内容。

使用新 application domain，保存全部原值；不能冒充 `runtime.codex.turn-start.scope.v2`。若复用现有 SHA-256/Ed25519 FinalUse，只能报告该实际安全 profile，整体 PQ 另行迁移。

在最后等待/IO 后取得 current view，并调用实际 `VerifiedUseToken::enter` 或现有 effect-fence API。已有 entry-linearization 允许稍后撤销排在已进入效果之后；整个 effect fence 是另一保证。实现必须选择清楚，不能承诺撤销会倒退已经发生的效果。[H11]

## 4. 一条正常学习更新的验收 schema

配套文件 `cell_normal_path_evidence_schema_draft.json` 使用 JSON Schema 2020-12，namespace 为 `hepta.cell.normal-path-evidence.v1-draft`，profile 为 `learning-upgrade-with-cold-restore-v1-draft`。它只验证采集结构，**不验证签名、真实性或跨事件语义**。

每次 run 预先冻结 source pair/tree/patch/binary/build、principal/agent/cell、各代际、source task/run/bundle、evaluation profile 和 held-out 数据承诺、owner roster/trust/floor、训练/前台/网络预算。不同 actor 字符串不等于独立管理员。

顶层 `operation_id` 是整次 iteration 的关联身份。各阶段原系统的 request/selection/publication/grant/M12 operation 可以各不相同，不能改写成同一个字符串。每个事件的 `owner.native_identity` 保存原 namespace、identity kind 和 value，原 receipt 保存完整原值；验收器核对预先声明的父子/消费关系，并保留重试的原 native identity。所谓同一因果链是这些关系可核验，不是所有 owner 共用一个 operation 名称。

以下十五个里程碑构成“有更新且完整冷恢复”的正常验收路径。每步引用原 owner 的实际原始 receipt，不用自行填写的 `passed:true` 代替。

| 序号 | 事件 | 必须保存并连接的事实 |
| ---: | --- | --- |
| 0 | `source_task_terminal` | source task/run、当时模型、输入输出、terminal、原 FinalUse |
| 1 | `experience` | 同一 task receipt、episode、真实 ledger binding/head、append receipt |
| 2 | `dataset` | episode、freeze snapshot、withdrawal frontier、实际 rows/bytes、freeze receipt |
| 3 | `training` | source bundle、该 dataset、实际 code/optimizer/numeric/seed、steps/time、candidate bundle/weights |
| 4 | `evaluation` | 事前 profile/data commitment、同一 candidate、独立 evaluator 报告和 qualified/no-update/incomplete |
| 5 | `proposal` | candidate、原 proposal owner 的 proposal/ack、composition |
| 6 | `publication` | 实际 manifest、release binding artifact、registry head、持久 publication receipt |
| 7 | `selection` | candidate、独立 signed selection、真实 CURRENT witness/trust/head |
| 8 | `acquisition` | 精确 CTS1/TCV1/TCV2/CHB1、实际 manifests/chunks/bytes、network counters、完整 readback |
| 9 | `retention` | 原 catalog anchor、完整 retained union、各 duty、实际当前 payload readback |
| 10 | `restore` | 同一 anchor 冷打开到空 consumer、实际 provider/domain/codec/index 证据、完整 readback、原 deadline/resources |
| 11 | `activation` | 原 predecessor、同一 selection/release、current-before/after、state cutover、实际 load、host inventory |
| 12 | `final_use` | next task/request、精确 grant/binding、当前 revocation head、实际 entry、原 reservation |
| 13 | `next_use` | 不同于 source 的 task/run、同一 principal/agent/cell、该 release/selection、真实 committed step/terminal |
| 14 | `settlement` | 对应原 work、该 next-use receipt、实际资源成本、原账本 readback 与 payment 范围 |

现有 coordinator 只有 Experience/Dataset/Training/Evaluation/Proposal/Selection/NextUse 七阶段。其余里程碑应作为相关阶段的**外部原始证据**采集，不能擅自扩充旧 enum。`record` 校验 stage/owner/operation/predecessor/time/scope，但 core 不认证外部 evidence；真实 host 先认证再 checkpoint。[H12]

### 4.1 只读验收器必须执行的语义规则

1. `evidence_class=observed`；source/build/binary/input 的实际 hash 一致，缺失文件不算通过。`illustrative` 仅文档示例。
2. 十五事件的 sequence、predecessor digest、原 operation 连贯；原生 receipt 按原 verifier 核对签名/域/issuer/trust/floor。采集哈希链不创造 authority。
3. training source 等于实际 source bundle/dataset；evaluation protocol 为事前值；trainer/evaluator/selector 满足 coordinator 原角色约束，独立管理另有证明。
4. candidate、publication、selection 与 acquisition/restore/activation/next-use 的 release binding 一致；所有 32/64-byte hash 保留原域，model 名相同不够。
5. source 和 next task/run 不同，principal/agent/cell 一致；各命名代际分别匹配；next-use 位于 activation 和实际 FinalUse entry 之后。
6. 实际 driver 从绑定 bytes 加载，并在 next request 使用该句柄；存在 output/terminal/committed-step，Ready、queue accepted、exec requested 或 probe 不够。
7. 未知效果、丢失 ack、部分 IO、过期和超额保留 failed/indeterminate；原 operation reconcile，不重建历史、不覆盖首次失败。
8. 完整数据与恢复满足第 5 节；host runtime 文件另列，snapshot metadata 不等于这些 bytes 已由 BT 传输。
9. budget/deadline 原始且范围明确；跨 host 的 monotonic 时间不可直接相减，须同一 clock domain 或有界时钟证据；编译与模型 operation 资源分开。
10. `development_reserved` 不等于 `paid_service`；质量结论来自事前 evaluation 与统计报告，不能由 training finished 推出。

事件 hash 草案采用单独固定规范编码，domain `hepta.cell.normal-path-evidence.v1\0`，SHA-512，不包含 event_digest 自身。实施时须给独立语言编码向量；目前不声称已互操作。schema 用 canonical decimal string 保存 u64，语义层另检查 u64 上界及字段非零要求。

`NoUpdate` 是合法结果，旧 coordinator 仍要求 selection 与另一任务实际使用旧 bundle。应走独立 no-update profile，不能伪造新 publication/activation 来凑齐本表。schema 可以保存 partial/failed run，只有上述完整实际证据才关闭本 profile；schema valid 不等于 qualified。

## 5. 分布式版本和 DA 的可核验不变量

以下命题以相应哈希/签名安全假设、可信 owner pin 和准确故障模型为条件，不是无条件安全定理。

### I1：完整成员集合

令模型闭包成员为 M、环境成员为 E、TCV1 canonical manifests 为 U。要求 `set(U)=M union E`，canonical order 唯一，每项 metadata/实际文件符合 manifest。全局去重可减少物理拷贝，不能删掉闭包依赖关系。验证出口为原 TCV1 verifier 与完整 readback；传输计数不能代替集合覆盖。[C5]

### I2：version、tensor、composition 一致

CTS1 的 TMA1 root 等于其中 TCV1 model root，composition-file 是同一 model closure 的 Configuration 成员；caller 独立选择 composition/loader profile。真实 loader 还须实现 shape/顺序/rank/numeric 语义。hash 一致只证明 bytes，不证明模型质量。[C7]

### I3：两种 runtime context 的正确桥接

`model.context.runtime = environment.id`；CHB1 的 worker runtime 等于 sealed worker source SHA-256；runtime snapshot bytes 等于其独立 pin。family/base/parent/tokenizer/layout 逐项相符。CHB1 验证完整两个 scope，不将 CPR2/TCR1 当作 CPV4。[C3]

### I4：每次执行持有一个完整版本

任务在 entry 时取得 `(model-root, environment-root, CTS1, composition, model-generation, environment-generation)`，同一 invocation 保持同一不可变对象，不能分别切换模型/环境指针。现有 borrow/CAS 支持进程内配对；分布式 currentness 仍需实际 owner entry。合法更新影响按 entry 顺序开始的新任务，旧任务按原授权语义结束。[C8]

### I5：当前授权与内容身份分别验证

`ByteVerified(V)` 不推出 `CurrentAllowed(subject,task,V,time)`。最终 use 在等待/IO 后重新检查 current/withdrawal/revocation，并进入实际 FinalUse。可写成：

```text
UseAllowed = ByteVerified AND Compatible AND ResourceAdmitted
             AND CurrentSelection AND FinalUseEntered
```

任一证据缺失都不能产生 authorized-use。不可变 metadata cache 不缓存这些 live 条件。[H6] [H8] [H11]

### I6：内容回滚不回滚权限历史

重新选择过去 bytes 是新 owner generation/selection 事件。catalog anchor、registry floor、nonce 消费、revocation 和 operation history 不下降。重启先核对原独立 retained floor，再重建允许的 bytes。恢复 cache 不恢复许可；Pending/丢失 ack 沿原 operation reconcile，不重复初始效果。[C9] [H8]

### I7：shard 坐标与实际编码行绑定

每个 stripe 的 shard 绑定完整 version/manifest/chunk、codec profile、编码矩阵、index 和实际内容承诺。重复副本只增加同一 index 的支持域，不增加编码秩。一般线性码检查 surviving rows 的秩；只有已验证 MDS(n,k) 才能将 k 个不同 index 当作充分解码条件。恢复后仍验证原 chunk、完整 file 和 version。[C10]

### I8：共同故障模型下的完整恢复

stripe s 的 index i 支持域为 A[s,i]；故障 F 完全丢失的编号数 `ell_s(F)=#{i:A[s,i] subset F}`。对于正确认证的 MDS(n_s,k_s)，精确条件是所有允许 F 都满足 `ell_s(F)<=n_s-k_s`。

当全部 stripe 使用同一全局故障域和允许集合时：

```text
for every allowed F, every stripe s is recoverable
iff
for every stripe s, every allowed F preserves its recovery condition.
```

这是全称量词交换，不需要假设 stripe 或故障独立。一条 stripe 的多余 shard 不能补另一条缺失的编码行。已有三域 RS(6,4) 循环布局在每个幸存域确实持有四个不同正确编号时满足条件；domain/operator 标签仍需现实证据。[C11]

### I9：故障域必须覆盖共同依赖

provider 依赖同一 operator、administrator、机房或电源时，一个事件可能同时移除多个 provider。不同 key/IP 不等于独立域。保存 provider-to-event 的完整关系、独立证据摘要及有效区间，关系变化后重算最坏 surviving rank。署名认证声明主体，不认证独立管理事实。[C10] [C11]

### I10：可用性带时间、范围与期限

`Recovered(V,t0,t1,budget)` 证明本次在 t1 前实际恢复 V，不推出任意未来 t 的可用性。未来责任应有 retain interval、租期、维修期限及持续服务证据。一次 ACK、历史 M12 Done、合法 infohash 或 DHT peers 列表都不能代替当前完整 readback。[C9] [C10]

### I11：完整责任并集保护

Pending、Active、过期但未显式 retire 的版本责任继续保护全部依赖；in-flight handles 另有引用保护。GC 只能删除不在这些责任/引用并集中的对象。新 publication 不自动 retire 旧版，也不能删除历史身份腾出 replay cap。[C9]

### I12：重试不重置资源 owner

连接、bytes、签名、readback、修复和尝试按各原 owner 单调计账；partial/failure 不退款；continuation 继承绝对 deadline。BEP52 session 是进程内 owner，不是持久预算账本。跨崩溃重试需上层原 durable operation 承接，不能重新构造 session 后便宣称全生命周期预算连续。[C12]

### I13：传输 roster 与 host runtime roster 分列

runtime snapshot 可能只引用 host interpreter/native libraries。其 hash 被检查，不意味着 bytes 位于 BT payload。报告至少分别列 transferred roster、sealed-FD roster、host inventory，并给出缺失/额外依赖处理规则。[C6] [C13]

### I14：质量提升独立验证

I1–I13 支持完整性、条件恢复、一致性和合法执行，仍不证明泛化/NDU 改善、无遗忘、训练数据质量、经济安全或计算不可替代。evaluation profile 事前冻结，保留真实 NoUpdate；不能为了获得闭合结论强制接受候选。[H12]

## 6. 优先工程增量与退出条件

| 增量 | 可交付工程 | 正常验收出口 |
| --- | --- | --- |
| 1 | 当前 source pair 的 ABI fixture、严格 DTO、hash 域/generation 映射、旧 Cell-v2 parser | 标准 daemon 在真实 Fleet identity 读取原 pin，helper 行为保持，未实现部分明确拒绝 |
| 2 | 真实 SmolLM driver、资源接线、新 Cell FinalUse operation | protected installed ELF 实际 load 和普通 request，完整 owner/driver terminal readback |
| 3 | 有界 release-binding artifact、CTS1/TCV2/CHB1 receiver、完整 runtime inventory | 实际多源传输后，从同一 sealed pair 加载；实际 weights 消费证据 |
| 4 | 原 artifact/current/selection 与实际 activation owner adapter、operation reconciliation | 正常 publication/selection、真实 CAS cutover、下一任务、重启恢复同一 owner 决策 |
| 5 | 标准 Agentd 安装实际 learning owner，连接原七阶段 coordinator | 冻结计划后的真实训练/独立 evaluation/selection/next-use，完整十五里程碑 |
| 6 | 独立 provider/domain、租期、冷恢复；按新 profile 扩大模型/并发 | 现实域证据、期限内完整恢复、bytes/CPU/RSS/p95/repair 结果，未达到则保持 OPEN |

先用小而真实且受支持的模型闭合接口，再扩大模型/训练规模。GPU 优先用用户指定的 HeptaRuntime Colab/Kaggle；ABI/codec/currentness 的 CPU 验证不需要制造长时间 GPU 作业。持续运行时长不是成功条件，每次实验必须有可证伪目标和原始结果。

## 7. 当前源码依据

路径相对于固定 Chain（C）或 Hepta（H）根，新接口均已在正文标为草案。

| 标记 | 路径 |
| --- | --- |
| C1 | [scripts/llm_cell_host_handoff.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/llm_cell_host_handoff.py) |
| C2 | [docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md) |
| C3 | [trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs) |
| C4 | [scripts/ci/test_llm_cell_host_handoff.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/ci/test_llm_cell_host_handoff.py)（synthetic transport fixture） |
| C5 | [trillionnium/crates/trnm-data-availability/src/cell/version.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version.rs) |
| C6 | [trillionnium/crates/trnm-data-availability/src/cell/host_handoff/fd_handoff.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/host_handoff/fd_handoff.rs) |
| C7 | [trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs) |
| C8 | [trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs) |
| C9 | [trillionnium/crates/trnm-data-availability/src/cell/retention.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/retention.rs)、[version_retention.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs) |
| C10 | [trillionnium/crates/trnm-data-availability/src/cell/recoverability.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/recoverability.rs) |
| C11 | [docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md) |
| C12 | [trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)、[erasure/retained_plan/paged.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/erasure/retained_plan/paged.rs) |
| C13 | [docs/development/specs/pon/CELL_BT_OWNER_CONVERGENCE_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_BT_OWNER_CONVERGENCE_V1.md)、[CELL_STORAGE_CONVERGENCE_DEV_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_STORAGE_CONVERGENCE_DEV_V1.md) |
| H1 | [codex-rs/hepta-agentd/src/main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/main.rs) |
| H2 | [codex-rs/hepta-agentd/src/config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/config.rs) |
| H3 | [codex-rs/hepta-infer-worker-host/src/native_cli.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/native_cli.rs)、[native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/native_app_server.rs) |
| H4 | [codex-rs/hepta-infer-worker-host/src/model_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/model_worker.rs) |
| H5 | [codex-rs/hepta-learning-artifacts/src/owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/owner_service.rs) |
| H6 | [codex-rs/hepta-learning-artifacts/src/selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/selection.rs) |
| H7 | [codex-rs/hepta-learning-artifacts/src/closure_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/closure_v2.rs)、[model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/model.rs) |
| H8 | [codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs) |
| H9 | [codex-rs/hepta-learning-artifacts/src/cell_bundle.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs)、[cell_parameter_bundle_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs) |
| H10 | [codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs) |
| H11 | [codex-rs/hepta-contracts/src/final_use.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-contracts/src/final_use.rs) |
| H12 | [codex-rs/hepta-learning-artifacts/src/learning_iteration.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)、[learning_iteration_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs)；[codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs) |

[C1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/llm_cell_host_handoff.py
[C2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md
[C3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs
[C4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/ci/test_llm_cell_host_handoff.py
[C5]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version.rs
[C6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/host_handoff/fd_handoff.rs
[C7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs
[C8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs
[C9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/retention.rs
[C10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/recoverability.rs
[C11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md
[C12]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs
[C13]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_BT_OWNER_CONVERGENCE_V1.md
[H1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/main.rs
[H2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-agentd/src/config.rs
[H3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/native_cli.rs
[H4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/model_worker.rs
[H5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[H6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/selection.rs
[H7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/closure_v2.rs
[H8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs
[H9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs
[H10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs
[H11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-contracts/src/final_use.rs
[H12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
