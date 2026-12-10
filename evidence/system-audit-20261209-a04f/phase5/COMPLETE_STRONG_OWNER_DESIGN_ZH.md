# 完整 model/environment 强内容 owner：静态设计审查

审查基线：`bf8121942397043195a1f82e295786f668668b0b`。日期：2026-12-09，America/New_York。

**结论：可以增量实现一个真正覆盖完整声明版本的强内容接收 owner，不需要重写现有 BEP52 传输。推荐新增显式 V3 plan/session，保留 V1/V2 原语义；将完整 TCV2 root、每个成员的实际下载字节、同一个累计会话和完整最终读回接在一起。** 该组件可以关闭“完整声明 model + environment 的强内容取得与观察”这一具体缺口，不能关闭真实 Hepta 执行、当前授权、长期 DA 或整链 PQ。

仅在 `CellBep52ReleaseSessionV2` 外增加一个 metadata wrapper 不足。最小有意义实现必须同时具备：独立 root 准入、完整成员覆盖、每成员真实强校验、跨成员/重试不重建的预算与取消状态、完整实际字节读回，以及与最终实际 sealed 对象的明确连接。特别需要保留原最终读回中的 BEP52 subtree 检查，不能用只验证 SHA-256/SHA-512 的函数无声替换它。

本次只读审查，没有修改仓库源码，没有编译或执行新测试，没有启动远端计算或写 GitHub。下文的类型和测试名都是待实现建议，不是已存在的功能或通过记录。源码身份见同目录 [SOURCE_IDENTITY.json](SOURCE_IDENTITY.json)。并行进行的私有 `CheckedStorageBytes` 优化尚不属于本审查基线；后续可用其受约束 borrow 避免重复 legacy 校验，但本设计不预先依赖该未整合 API，也不将 token 本身视作完整版本证明。

## 1. 当前调用链的真实边界

| 现有实体 | 实际行为 | 关键缺口 |
|---|---|---|
| `CellBep52ReleasePlanV2` | 验证完整 TCV1 model/environment union；要求 canonical manifest 与全部 V2 binding 一一相等；16 GiB / 4,096 chunks 上限；SHA-512 commitment 绑定 TCV1 commitment 和每个 mapping/infohash | commitment 不含 TCV2 原始内容承诺 |
| `CellBep52ReleaseSessionV2` | 同一个不可克隆 transport owner；成员与重试共用原 deadline、连接、消息/字节计数、拒绝集合和 cancellation latch；完整读回有累计 attempts/bytes/chunks | `fetch_member` 与 `fetch_member_parallel` 仍走 legacy 入口；`verify_complete` 只检查原 SHA-256/BEP52 |
| `fetch_cell_bep52_storage_parallel_with_content_v2` | exact manifest 在 cache/socket 前检查；缓存块与接收块先验 SHA-256/BEP52 和 TCV2 chunk SHA-512，再入 CAS；最后对完整有序 payload 验双承诺后才增加 member completion | 只处理一个 manifest，不拥有完整 release 的责任与完成状态 |
| `CellVersionContentV2` / `PinnedCellVersionContentV2` | TCV2 包含完整 TCV1 metadata，以及每个文件的独立 payload/chunk SHA-512；`pin_for_owner` 验当前调用方提供的 loader context 和 root；`Pinned` 只代表已选定 metadata | `Pinned` 不证明实际内容已经读取，也不自行证明 pin 来自真实当前 authority |
| `verify_cached_controlled` | 先 reserve 整个版本的累计 scan，再从实际 cache 读取全部 model/environment manifest 和 chunk；验原 SHA-256、实际 SHA-512 chunk/完整 payload；每个阶段调用 owner checkpoint | 不检查 BEP52 subtree；`CellContentReadSessionV2` 没有自己的 cancellation latch，依赖调用者 checkpoint |
| sealed loader | Linux memfd 实际复制、NOEXEC/WRITE/GROW/SHRINK/SEAL 限制、seal 后读回 SHA-256 和 TCV2 payload SHA-512；返回持有原 resident borrow 的精确 FD 对象 | 每次 snapshot 的 limits 不等于跨两个 closure/重试/多个在存 bundle 的累计资源 owner；不会安装模型或签发 FinalUse |
| `verify_sealed_version` | 要求一个 model bundle 和一个 environment bundle；比较完整 closure，而非只比较 SHA-256 ID；检查每个实际 sealed payload 的 SHA-512 | 只比较已有 sealed 对象，未产生这些对象；没有真实 owner 查询、全局预算或实际推理；内部只有 deadline 检查 |

这些事实分别来自 [release owner][S1]、[legacy parallel release][S2]、[新增单成员强入口][S3]、[TCV2 类型与 scanner][S4]、[sealed loader][S5]。

### 必须说清的 current 语义

现有 `current(pin, expected)` 检查取消/期限、保存的 plan pin，以及 `verify_for_loader(expected)`。它**不会查询**真实 registry、withdrawal journal、selector、系统时间可信源或 FinalUse owner。`CellVersionLoaderContextV1` 是调用方提供的独立视图；其字段覆盖 commitment、两个 closure context、generation、loader profile、角色及容量。[S1]、[S6]、[S7]

因此新 owner 应保留每次调用前后检查，但仍必须由真实执行 owner 获取新鲜且可信的 expected。重复传入同一个过期 snapshot，不会因为方法名叫 `current` 就变成当前授权。

## 2. 推荐的最小 V3 数据与类型设计

### 2.1 新 plan 把两个完整承诺绑定到一个独立 pin

建议新增 `CellBep52ReleaseContentPlanV3`，内部仅保留：

- 完整 `CellBep52ReleasePlanV2`，包含原 TCV1 union 与 exact bindings；
- 完整 `CellVersionContentV2`；
- 构造时确认二者的 **完整 `CellVersionManifestV1` 值相等**。更稳妥的构造签名只接受 TCV2 和 bindings，由 `content.version().clone()` 构造原 transport plan，避免外部传入两个可不一致的版本对象。

V3 commitment 使用新的域，例如：

```text
SHA512(
  "TRNM/Cell/Bep52CompleteReleaseContent/v3\0"
  || transport_plan_v2.commitment()   // 固定 64 bytes
  || content_v2.commitment()          // 固定 64 bytes
)
```

该结构不会把 TCV1/TCM1 的 SHA-256 locator 本身变强；强内容保证来自 TCV2 对实际原始字节的另行覆盖。两个固定长度根加新域构成无歧义绑定，内容与 mapping 不可在另一个 release 上混用。

消费者的新 session 必须接收**由当前可信 owner 独立取得的 `expected_plan_v3`**，在任何 cache/socket 操作前核对。不能从收到的 peer metadata 或刚下载的数据 `capture_cached` 出一个 root，再把该 root 当作消费者的独立期望。对于测试，fixture 生成方可先冻结 root；但测试中的自签/自选 fixture 不等于外部当前 authority。

TCV2 自身编码仍是原 `TCV2` 和原 `TRNM/Cell/CompleteVersionContent/v2\0`。不要把新 plan 称作 TCV3，或修改旧 TCV2、V2 release commitment 的字节含义。新增本地 plan/session 不要求重新解释任何旧签名或旧数据库；若将新 plan root 放入签名 discovery、release certificate、journal 或持久 schema，必须另建版本化签名域/schema 与精确拒绝测试，不能把 V3 root 填入原字段后声称原协议已覆盖。

### 2.2 一个不可克隆 session，只有一条强接收路径

建议 `CellBep52ReleaseContentSessionV3<'a>` 持有：

| 状态 | 生命周期要求 |
|---|---|
| `&'a CellBep52ReleaseContentPlanV3` 与保存的独立 V3 pin | immutable；所有成员使用同一个完整版本 |
| 已准入的原 `CellBep52PeerSessionV1` 状态 | 构造一次，跨所有成员和重试原位借用；不能 clone、subdivide、reset |
| 原 `CellBep52ReleaseLimitsV2` | 保留原 deadline 和 transport/readback 上限；不得每成员重新准入 |
| 一个 `CellContentReadSessionV2` | 构造一次，使用原 release 的累计 readback bytes/chunks/attempts 和同一 deadline |
| 有界 member-attempt/local-scan 账本 | 见第 3 节；避免全缓存调用绕过网络预算反复做免费本地扫描 |
| 完整成功计数/私有 readback 类型与私有实例身份 | 只有最终全部实际字节通过且最后 current/checkpoint 成立才产生；caller 复用 operation ID 不能把另一个 owner 的 readback 移入本实例 |

可在 private composition 中复用已有 `CellBep52ReleaseSessionV2` 的 transport 状态，但不能向外提供 `DerefMut`、`into_legacy`、可变 inner accessor 或由它访问 legacy fetch/verify 的旁路。若复用旧对象内未使用的 readback 字段，新 API 必须只有一个可花费的最终 scan 账本；不能让 legacy 和强 reader 各获得一份完整同额预算。

每次 `fetch_member_parallel` 的顺序应是：

1. 用原 transport `check(original_deadline)` 观察并锁存取消，即使接下来 caller 的 pin/index 错误也不能绕过已观察取消。
2. 检查保存的 V3 root、当前独立 loader contexts、完整 plan/content 一致性与 canonical member index。
3. 在读取 cache 或拨号前扣除该 member attempt 的累计本地 scan 预留。
4. 调用**真正的** `fetch_cell_bep52_storage_parallel_with_content_v2`，传同一个 `PinnedCellVersionContentV2` 和 `&mut original_peer_session`。
5. 保留成功、失败、部分 wire、refused peers、已消耗额度；重新检查原取消/期限和 caller 当前视图后才返回该成员观察。

初版只公开这条强 parallel acquisition 入口即可。W=1 / 单 peer 仍可用这个入口，但不要暗中调用旧 serial fetch。旧 source peer 可以继续作为不可信字节供应者，消费者实际强校验才是这条路径的内容边界。若要新增 strong source API，必须另行保留 [source-work owner][S8] 的唯一读/哈希/thread-CPU 账本，不可退回旧无 source-work 计量的 `serve_member`。

## 3. 预算：必须防止两个不同的“续杯”

### 3.1 网络与最终完整 scan 均只准入一次

原 release limits 是显式 V2 工作量准入：最多 16 GiB payload、4,096 chunks、1,024 connections、8,500,000 messages；最终 readback attempts 为 1–8，累计 readback bytes/chunks 的上限也是该原 profile 的固定倍数。新 owner 不应扩大这些上限。[S1]

构造唯一 `CellContentReadSessionV2` 时，使用原 `max_readback_bytes`、`max_readback_chunks`、`max_readback_attempts` 和 **完全相同的 `Instant` deadline**。不要每次 `verify_complete`、每个 member、每个 source 或每次 retry 调用 `new(...)`。

还要注意细节：`CellContentReadSessionV2::reserve` 先增加 `attempted_scans`，再检查 cumulative bytes/chunks；原 V2 `verify_complete` 在全部容量检查成功后才增加 attempts。若 V3 声称保留原拒绝前计数语义，应在调用强 scanner 前按原剩余额度做一次外层 admission，不能无意改变“预算不足且没有开始 I/O”时的计数。失败发生在 scan 之后，完整预留必须永久保留；不得根据实际只读到一块而退还余量。

### 3.2 仅共享 network session 还不足以约束重复全缓存工作

现有单成员强入口即使不建立任何连接，`prepare_fetch_pinned` 仍会逐块检查缓存，`verify_complete_pinned` 又会扫描一次完整有序 payload。网络 counters 对这些全缓存调用可以保持不变。因此“同一个 network session”不能被写成“每次 member retry 的本地读和哈希也都已计费”。[S9]

推荐 V3 limits **显式增加**有限 member attempts 与累计 local-scan bytes/chunks 预留，owner 构造一次。按当前源码，两个显式 cache payload pass 的保守预留为：

\[
\mathrm{member\_scan\_bytes}_i = 2\,|m_i|,
\qquad
\mathrm{member\_scan\_chunks}_i = 2\,K_i.
\]

这些值必须在第一个 cache 访问前 checked-add、检查剩余预算并扣除；全缓存成功、missing/corrupt cache、网络失败、取消与重试均不退款。另有 finite member-attempt 上限，避免零连接/小对象路径产生大量无计数尝试。

该预留**只界定两个源码中的显式 cache 扫描**，不等于 SQLite 物理磁盘计费、所有 SHA-256/BEP52/SHA-512 操作的精确 CPU 计费或进程 RSS。接收恶意/失败数据的实际 wire 仍由原 network allowance 计入，生产 hash/SQLite 仍是合作式 deadline 检查。若要宣称真实 CPU quota 或跨服务调用全局资源边界，必须另接实际 CPU/全局 owner，不应在本补丁用理论字节计数冒充。

`N = Σ manifest.size` 是 canonical manifest union 的读回成本；sealed model/environment 是按实际 file occurrence 复制。同一 manifest 在不同 file/closure 出现时，snapshot 字节可能被复制多次。不能将 CAS 去重字节直接当两个 sealed bundle 的总 RAM/复制预算。

### 3.3 单实例 owner 不是跨 owner/重启的全局计费

当前 `operation_id` 是 caller 输入，session 为内存状态。不可克隆只能约束该实例内部；攻击性 caller 重新构造 owner 或进程重启，并不会由这个 digest 自动触发 durable 去重。V3 必须防止自己在 member/retry 中重建状态，但跨 owner/重启的准入账本仍属于独立服务级义务，不能顺带声称闭合。

## 4. 最终完整读回：推荐单次真实读取、两组校验

### 4.1 不能直接用强 scanner 替掉旧 readback 的全部语义

旧 `CellBep52ReleaseSessionV2::verify_complete` 会对每个实际 chunk 调用 `binding.verify_storage_chunk`，包括原 SHA-256 和 BEP52 subtree；而 `CellVersionContentV2::verify_cached_controlled` 会验证完整版本、实际 legacy payload 和 TCV2 chunk/payload SHA-512，但没有 BEP52 mapping subtree 参数。[S1]、[S4]、[S10]

正确 TCV2 内容与某份错误 BEP52 mapping 可以同时被声明；强 content 扫描成功不能单独推出那份 mapping 对原字节也成立。故新 profile 若继续声称原 complete-release mapping 验证，必须保留此检查。

### 4.2 推荐的最小公共实现改动

在 `version_content.rs` 内增加 **crate 内部**的 controlled scan 变体，额外接收：

```rust
// 建议签名示意，尚未实现。
validate_original_chunk:
    &mut impl FnMut(&CellManifestV1, usize, &[u8]) -> CellResultV1<()>
```

核心 scanner 仍自行做完整 manifest/chunk 长度、SHA-256 和 SHA-512 校验；新增 callback 只能添加拒绝条件，不能取代内部验证、提供一个自报 digest 或跳过某个 member。旧 public `verify_cached_controlled` 委托给 no-op callback，维持原有行为与错误顺序。

新 V3 owner 的 callback 在**刚读出的同一 `&[u8]`**上匹配 canonical binding 并验证 BEP52 subtree；original peer-session checkpoint 在每次 manifest/chunk 读取、校验前后保留。这样一次完整 cache 读取就同时得到：

- exact TCV1/TCV2 metadata 和 model/environment 全覆盖；
- 同一原始字节的 SHA-256/BEP52 binding；
- domain-separated SHA-512 chunk 与完整有序 payload；
- 一次累计 readback reservation，不双重授予额度，不遗漏新 hash 工作的实际成本说明。

原 TCV2 域必须逐字保留：

```text
chunk   = SHA512("TRNM/Cell/ChunkContent/v2\0" || u32_be(length) || bytes)
payload = SHA512("TRNM/Cell/PayloadContent/v2\0" || u64_be(length) || ordered_bytes)
```

不要混用另一套 `CellContentManifestV2` / TCM2 / CCH1 API；它与这里的 `CellVersionContentV2` 不是同一 wire 或 domain。名称相近不等于可互换。[S4]、[S11]

如果为最小代码范围选择两次扫描——旧 complete readback 后再强 scan——也可以保持正确，但必须先预留两次实际读取的**合计**预算、共用原期限/latch，并记录两遍成本。不能给两个内部 owner 各一份同额总预算；不能把两遍数据读回写成一遍。鉴于当前重点包含 throughput，推荐上面的单次扫描扩展。

### 4.3 返回结果不能是 metadata wrapper 或完成标记

建议私有字段类型 `CellBep52ReleaseContentReadbackV3<'a>`，包含来自真实 scanner 的 `VerifiedCellVersionContentV2<'a>`、V3 plan root、operation identity 和观测计数。外部只能读取，不能用公有字段伪造完成。最后一次 current/checkpoint 成立之后才增加 complete-version 成功计数。

`operation_id` 是调用方输入，不能独自充当实例身份。若 readback 不借用 session 本身、需要供其后可变方法继续使用，可在 session 构造时创建一个 private allocation identity，并让私有 readback 持有其身份引用；paired 方法以实例同一性核对，例如私有 `Arc<()>` 配合 `Arc::ptr_eq`。这只共享不可花费的身份，不 clone 预算或状态。另一 session 即使使用相同 operation ID、同一 plan 和同一 root，也不能接受该 readback 冒充自己的完整观察。不能为了绕过 Rust borrow 约束而省略这项绑定。

member 的 `completed_fetches` 仍是 member 计数；九个 member 完成不等于最后 cache 未被改动，也不等于完整版本现在仍可读取。`verify_complete` 必须重新扫描全部真实对象，即使全部内容来自缓存，或者调用者未显式下载某个已存在成员。成功结果是该次观察，不是永久冻结的 cache 证书。

## 5. 如何接到真正会被消费的 sealed 字节

### 5.1 最小且有实质意义的连接

新 owner 可以增加 Linux-only 的 paired-sealed 验证入口，接收：

- 同一 V3 owner/plan 的私有完整 strong readback；
- 已由真实 resident/sealer 创建的 model 与 environment 两个 `CellSealedLoaderBundleV1`；
- 当前可信 owner 提供的 V3 pin 与两个 loader contexts。

入口先检查原 latch/deadline/current，再调用扩展的 controlled `verify_sealed_version`，逐文件和返回前都执行原 checkpoint。返回的 `VerifiedCellSealedVersionContentV2` 必须借用这**两个实际 bundle**；应用应从这些借用对象的 FD/reader 消费内容，不再通过另一个 cache path 重开。

要求使用此前真正的完整 strong readback，是为了把 TCV2 chunk claims、BEP52 mapping 与最终实际 payload 连接起来，而不只检查一组 payload digest。paired sealed 检查仍必须逐字比较完整 closure 和全部文件及实际 seal 后 SHA-512，不能因为已有 readback 就跳过。cache 在扫描之后发生变化时，后续新 sealed 对象若不匹配应拒绝；已经正确封住的对象不受后来 cache 变化影响。

现有 sealed payload SHA-512 不是调用方任意填写的摘要：private 构造路径先完成 immutable kernel seals，再对实际 memfd 完整读回，随后保存在 private `SealedMember` 内。因而在既定 OS/进程信任模型中，比较这一有来源且不可变的观察是有效连接，不需要为了形式上的“重新哈希”再重开可变路径。[S5]

### 5.2 不得顺带宣称统一 snapshot 资源 owner 已完成

上述最小入口只接收已经存在的 sealed 对象。其复制、resident admission、FD/mapping 数量和设备分配由原实际执行 owner 负责；它并没有把 `CellSealedLoaderLimitsV1` 从 per-call bound 自动升级成跨 model/environment/retry 的累计预算。

若本轮要让 V3 owner **自己准备并封住两个 closure**，还需另加真实的非 clone snapshot session：在第一个 descriptor 创建前按两边所有 file occurrence 预留总 bytes/files/attempts，并在失败后保留已消耗工作账；model 成功、environment 失败时不能返回半个“完整版本”。内部 sealer 的每个检查点需要调用原 owner 的 latch，不能只传一个可清零的新 `AtomicBool`。这是新增工程范围，不能由简单 wrapper 达成。

这类累计 session 应区分“已经花掉的 copy/hash 工作”与“仍在存的 live memfd/RAM 容量”。丢弃 unpublished FD 可以释放其 live capacity，但不能退回已花费的 copy/hash 工作。caller 的显式 `dup`、mmap 或跨进程 FD 转交可能超过 bundle 生命周期，必须由真实 process/resource owner 继续记账；drop bundle 不能证明所有下游对象已回收。

### 5.3 实际执行权限仍在组件之外

sealed file 保证已声明字节的不可变快照，不 sandbox 任意 loader，不阻止 loader 打开其他路径，也不证明动态库解析、GPU/NPU ABI、tokenizer/量化解释正确。`verify_sealed_version` 需要一个 model 和一个 environment，两个 model、调换顺序或缺环境均应拒绝；环境 Configuration bytes 的存在不能触发动态执行。

CURRENT、withdrawal、真实 generation、资源准入与 FinalUse 必须在实际使用时由执行 owner 持有。收到已验证借用后产生的复制、计算或外部效果，不能由日后的取消信号撤回。本组件也不能让链 reorg 倒退本地撤回/effect journal。[S5]、[S12]、[S13]

## 6. 必要测试：证明真实经过该路径

所有负向用例先有同样环境的未变异正向基线；不可用错误 pin、错误 fixture 或未达到关键阶段的测试冒充强校验成功。下表是测试义务，名称可据实现调整；不预先宣称固定新增数量或 PASS。

| 测试组 | 关键因果前提与断言 |
|---|---|
| 完整真实 TCP 正向 | 复用原九成员 model/environment fixture；用真实 TCP 将全部成员从独立 source SQLite 传入 destination；每次都走强入口；最终强完整读回覆盖全部 manifests/bytes/chunks |
| 完整纯 cache 正向 | 同一 independently pinned 完整版本无需 socket 即成功；仍实际读回；验证 local-scan 计费，不能只看 connections=0 |
| 双 peer 正向 | 至少一个 4 MiB+tail 成员由两个真实 supplier 提供，双方真实首 request 到达后才释放 payload；保留原 deadline 内 barrier，防止“配置两个 peer 实际只有一个” |
| root / namespace 错误 | 错 V3 root、旧 V2 root、新 content 配旧 root、零 root，在任何 cache/socket 效果前拒绝；原 V1/V2 正向保留 |
| 全版本覆盖 | 缺/重复/外来 binding；model 正确而 environment 不同、missing 或强 pin 错；两个完整 metadata 对象仅 locator 相似也不能通过 |
| 真实 chunk 强拒绝 | 在 SHA-256/BEP52 一致的 fixture 上单独改变 TCV2 chunk claim，并独立选择其变异 root；cache 和 wire 两条路径都因真实 SHA-512 不符拒绝，wire 不得先把该坏块入 CAS |
| whole payload 独立拒绝 | 保持全部 chunk claim 正确、只改 environment 的 payload SHA-512，证明不能只按 chunk 成功就算完整版本成功 |
| mapping 不能被省略 | 构造 canonical、独立 pinned 但不匹配真实 bytes 的 BEP52 subtree mapping；TCV2 内容本身正确；最终单次 scan 必须拒绝，证明新增 callback 真正使用实际 bytes |
| member → final 之间变化 | 先完成所有 member，然后删除/破坏环境实际 cache 对象；完整最终 readback 失败且不增加完整成功计数，保留所有 wire/scan 消耗 |
| 最终失败不退款 | 第一轮缺环境或晚 SHA-512 不符；修复 cache 后同一 owner 重试；每次扣完整预留，达到预算后正确源也拒绝，且拒绝发生在 I/O 前 |
| 全缓存重试有界 | 不产生新 connection 的重复 member 调用仍消耗有限 attempts 与 local-scan reservation；额度耗尽后不能通过 reset/rebuild inner 获得第三次扫描 |
| 跨成员网络状态保留 | 九成员共享 connection/message/bytes/refused 状态；错误 peer 在另一个 member 中仍拒绝；超额新连接或 message 不被静默续杯 |
| 中途取消因果控制 | 先证明至少一个真实 chunk 已读/验或一块 wire data 已被接纳，再通过 bounded barrier 发取消；后续清除外部 bool 也不能解除同一 session 已观察 latch；无完整成功返回 |
| 原期限 | 先有真实进展，再在原 deadline 到达前后进行 continuation；不生成新 deadline，缓存命中也不能续期；单纯在调用前过期只是补充用例 |
| context/current 拒绝 | 相同 release 的 stale generation/profile、模型/环境互换、缩小任一容量以及错 complete commitment 均在真实当前调用边界拒绝；不伪装成已查 live authority |
| 新最终 scanner 兼容 | 原 `verify_cached_controlled` 全部正向/负向照旧；新 per-chunk callback 每个 manifest index 和实际 bytes 均出现；拒绝 callback 不能生成 Verified token，且完整 reservation 不退 |
| Linux sealed 完整正向 | TCP→完整 strong readback→真实 model/environment resident→seal→paired strong bind→从返回的两个精确 FD 读真实 bytes，独立重算 TCV2 payload 域/长度/摘要 |
| sealed 错配与变化 | 两个 model、反向 model/environment、另一个正确但不同版本、same legacy locator 的错 strong payload 均拒绝；cache 在 seal 后改变不改变返回 FD 内容；不能以 unrelated path reopen 替代读取 |
| sealed 中途/资源失败 | 若新增 owner-owned sealing：两边合计超预算在第一个 FD 前拒绝；第一个 closure 后取消或第二个失败，无半成品版本返回，累计工作不退款；原 no-mutable-fallback 保留 |
| 类型边界 | 私有强 readback 不可由公有 metadata 字段构造；两个相同 operation ID/root 的不同 session 也不能互换 readback；sealed borrow 活着时不能从安全 Rust 切换/evict 原 resident；没有公开 legacy/fresh-budget 逃逸口 |

中途测试的 barrier 应挂在“已经取得真实 `&[u8]`/已接纳真实 data”这一可证明阶段，或使用受限 `cfg(test)` 观察点。不要用“第 N 次空 callback”近似实际进展，也不要忽略 BrokenPipe 来制造绿结果。原九成员、readback retry、latched cancellation、V1 connection cap 和旧 parallel tests 都继续保留。[S14]、[S15]

## 7. 最小 patch 范围与可选扩展

### 推荐第一批：完整 strong 内容 owner + 真正完整读回 + paired sealed 绑定

| 文件 | 最小职责 |
|---|---|
| 新增 `cell/bep52_peer/release/content_v3.rs` | 新 domain/profile、immutable joined plan、非 clone session、成员 strong acquisition、一次累计最终 scan、typed readback、Linux paired sealed binding |
| 新增 `cell/bep52_peer/release/content_v3/tests.rs` | 上述完整真实正向与特异负向；可按内容/预算/sealed 拆子模块 |
| `cell/bep52_peer/release.rs` | 增加 module/re-export；如需要复用内部初始化，只提取保持原 V2 验证/计数语义的私有 helper，不改原 public 行为 |
| `cell/bep52_peer.rs`、`cell.rs` | 显式导出 V3 类型；保留所有旧入口，无默认切换 |
| `cell/version_content.rs` | 新的 crate-private 同字节 chunk validator scanner；旧 API 继续委托无附加 validator；必要时增加 sealed paired controlled checkpoint 变体 |
| `cell/version_content/tests.rs` | 原行为与新增 validator/controlled checkpoint 的实际因果验证 |
| 新规范 `docs/development/specs/pon/CELL_BEP52_RELEASE_CONTENT_V3.md` | 准确域、根来源、limits、预算含义、current/observed/verified 区别、拒绝和适用范围；它是 spec，不是第二开发计划 |
| 唯一开发计划及现有 inventory/current source correspondence | 记录精确 scope 与真实执行证据；逐项审阅后更新当前映射，冻结 V1 历史输入不改，资格 flags 不翻转 |

这些文件默认位于 `trillionnium/crates/trnm-data-availability/src/` 下。已有 `bep52_storage/peer/parallel.rs` 的强单成员实现可保持原样；旧 `release/parallel.rs` 仍保留 legacy 入口，不更名冒充 V3。

若新 final callback 需要带 deadline 的 BEP52 subtree API，可将现有 `verify_storage_chunk_until` 只提升到 `pub(in crate::cell)` 并保留行为；或在原公开有界 chunk 检查前后执行原 checkpoint。两者都不能宣称把本机 hash/SQLite 变成硬实时可抢占。

### 只有宣称统一 snapshot preparation 时才加入

- `cell/residency/sealed_loader.rs`：新增累计 snapshot session 和 owner-controlled checkpoint 路径；旧单次接口语义保留。
- 对应 sealed tests：验证总 copy/read/hash/file 预留与真实两 closure 失败切点；不能只测试新字段有值。
- 必要的 `CellResidencyV1` 显式加入动作：保证实际两边 resident 准入、original expected、deadline/latch 及资源上下文完整；不能以新 descriptor 上限替代 resident/global/device budget。

如果暂不实现这一扩展，第一批交付应准确称为“完整强内容取得、完整观察与已有 sealed 对象绑定”，不能称“全链路统一内存/FD/加载 owner”。

## 8. 验收顺序及不能由本组件关闭的事项

先让真实完整正向贯通，再做每个独立错误维度的拒绝；之后运行原 release/content/parallel/sealed 回归、DA default-feature all-targets/doctests、严格 Clippy/fmt 和 locked graph。若涉及 feature/platform，新结果按实际命令和目标分别登记。本轮旧 `1,074 + 17` 只是基线，不能转授新源码。保留新失败、错误 target 的零测试和 source-check 拒绝，不重复运行筛绿。

必须继续开放的边界：

1. **权限与独立性：** 本地 root pin 的真实性、实时 CURRENT/withdrawal、独立 selection/evaluation、FinalUse、真实执行效果。
2. **完整依赖与运行：** manifest 未声明的库/二进制/ABI、设备内存/量化格式、真实 Hepta 下一任务；哈希不能发现遗漏依赖。
3. **长期 DA：** 独立 provider、eclipse/Sybil/NAT、付费保留/续租/repair、3 个独立域/72 小时原合同；取得一次完整 bytes 不是长期存储保证。
4. **服务资源：** 跨 owner/重启的 durable 配额、真实物理 CPU/磁盘/RSS、下游 FD/mapping 生命周期、硬实时抢占。
5. **密码组合：** 原 SHA-256 CAS 的 locator 冲突仍可能导致安全拒绝/不可用；Hepta 真实 Ed25519 权威链与 PoN 量子资源义务未变。
6. **共识与经济：** 13 项联合义务、实际有用更新、唯一支付、reorg 下外部效果、生产/public-testnet qualification 均未由该组件关闭。

**建议实施决定：接受 V3 增量方案，拒绝无声升级 V2；最终读回用同一实际字节 scanner 加 BEP52 validator；必须设置跨 cached member retry 的有限本地工作预留；paired sealed 结果坚持两份真实不可变对象。** 若统一 snapshot session 暂不在这批实现，应明确保留其资源和实际加载门，不把这一具体内容工程进展扩张成全系统完成。

## 固定源码来源

[S1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs
[S2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/parallel.rs
[S3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs
[S4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/version_content.rs
[S5]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/residency/sealed_loader.rs
[S6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/version.rs
[S7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/closure.rs
[S8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/source.rs
[S9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs
[S10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs
[S11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/content_v2/cached.rs
[S12]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/residency/version.rs
[S13]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md
[S14]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/tests.rs
[S15]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bf8121942397043195a1f82e295786f668668b0b/trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs
