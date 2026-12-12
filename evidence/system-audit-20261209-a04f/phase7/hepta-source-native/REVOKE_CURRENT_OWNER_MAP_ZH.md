# Revoke → CURRENT：真实 owner、格式与数据关系的最小变更设计

状态：**静态源码映射与下一实现合同；尚未实现、尚未通过原生撤回发布验收。**

2026-12-10 续审：从已发布 948770dc 的原文重新制作协议修订，原文 SHA-256
5de86e5d96e42f2b133163786adb6c44f1c8df83876c363c473a885b0c55370e。
本修订加入独立预留与 anchor/floor/history 原子提交前提，替代旧的 head 先可见顺序；
它不是执行环境重置前未提交补丁的字节恢复，也不声称新协议已经实现。
本设计不写 Hepta 源码、不修改默认产品配置，不产生 FinalUse、激活、释放或抗量子资格。
固定参考 Hepta `7b19b2269f57776d464d0f5364dd601a2765ba2b`；下文行号均指该 commit。
源码链接见末节。

## 先明确当前缺的不是一个发布函数

1. `dataset_revocation.rs:85–94,107–119` 只在传入 V1 registry 中寻找
   `manifest.support_digest == request.dataset_digest`，生成独立 staged successor。
   原 registry、磁盘和 CURRENT 都不变。
2. 当前 `owner_host.rs:515–558` 的 `stage_compatibility_registration` 把 V2 manifest 投影到
   V1：`support_digest` 在 552 行取 **validated V2 manifest_digest**，不是数据集 digest；
   535–540 行也仅在 V2 恰有一个 predecessor 时保留它，多个 predecessor 投影为 None。
   `registry.rs:255–268` 的后继失效追踪只有这一条 V1 predecessor 链。
3. 完整 V2 manifest 明确保有 `source_dataset_digests` 与 `predecessor_ids`
   （`closure_v2.rs:40–66`），但普通 owner checkpoint 只持久记录 admission/intent 等摘要
   （`owner_host.rs:167–181,1105–1170`）。仅凭兼容 registry 与这些 checkpoint，无法恢复
   所有 V2 数据集成员和多父谱系。
4. PFT 的特定 contract/descriptor 确实另外绑定 dataset，见
   `owner_pft_contract.rs:9–35,53–99`；它不能被当作所有普通 artifact 的通用 V2 provenance 索引。

所以必须拆开验收：**显式 artifact Revoke 的 durable CURRENT 发布**可以先成为有限增量；
**指定 dataset 的全部直接和间接依赖撤回**必须再证明完整 V2 provenance 覆盖。
不能把 `manifest_digest` 填入名为 dataset_digest 的字段，或只撤回请求方给出的一个子集，
便宣称数据集闭包已经处理完毕。这里是正常 API 的语义不匹配审查，没有执行异常利用。

## 各 owner 和读写点必须一起更新

| 实际模块 / 行 | 当前职责 | 新版 Revoke 必须满足的接线 |
|---|---|---|
| `publication.rs:104–136,185–224` | 普通 V1 transaction；最后新增事件严格为 Register | 保持原合同不变；另建版本化 Revoke transaction，不能删除 Register 检查 |
| `dataset_revocation.rs:94–205` | 直接 support digest 的纯准备、稳定 event ID、重放冲突 | 明确 legacy direct-support profile；新 V2 dataset closure 使用完整已验证 manifest 索引 |
| `owner_host.rs:421–461` | 真实目录、writer lease、唯一 OS writer fence | 同一 fence 覆盖 Register/Revoke、重试与恢复；不新造平行 writer |
| `owner_host.rs:485–558` | 当前发布开始、producer lease 约束、V1 compatibility Register | 新接口验证撤回权限/独立 evaluator 与 exact CURRENT 前驱；正常发布仍调用原路径 |
| `owner_host.rs:615–777` | snapshot、witness、签名 head 的真实写入和 readback | 新 Revoke 分支按自己的 phase/intent 写真实 snapshot/witness/head；复用受审文件边界，不伪造 V1 checkpoint |
| `owner_host.rs:817–861` | 按 head 恢复 registry；只读 V1 `.checkpoint` | 通过同一受界限 decoder 区分 RegisterV1/RevokeV2，全部 matching receipt 必须一致 |
| `owner_host.rs:918–1002` | pending 扫描、phase 连续性、exact snapshot resume | 两种事务共用 pending fence；不能只扫描 V1 而漏掉未完成 Revoke |
| `owner_host.rs:1012–1170` | checkpoint 路径、codec、phase code | 新魔数/namespace 与确切类型；保留原 V1 字节与原 phase 数值 |
| `owner_current_reader.rs:107–157,166–214` | 验证 CURRENT 的 snapshot receipt、签名 witness/绑定、两次发现 | reader 同时理解新旧 checkpoint，仍只返回真正 opaque verified view；新 Revoke snapshot 必须能原路读回 |
| `owner_current_reader.rs:217–359` | signed head 链、唯一前驱、代数/epoch、外部 floor | 继续复用真实 head 链约束；不能只更新内存 CURRENT；明确何时持久前进独立 floor |
| `owner_service.rs:100–145,294–514` | 启动恢复、单写者服务、auth/preview、失败时 recovery fence | API、startup、drain、terminal replay 及 uncertain I/O 全部识别 Revoke；多个 pending 或 conflict 拒绝 |
| `owner_service.rs:250–269` | 同 scope withdrawal frontier 的内存安装 | 不当作 durable revoke ACK；新的 dataset 操作还要提交真实 withdrawal snapshot/receipt |
| `owner_pft_sidecars.rs:140–211,224–273` | 原 PFT 模式 marker、sidecar、exact guard/replay | Register 原行为不变；Revoke 不接收 payload 或借 PFT ACK 路径越过新合同 |
| `selection.rs:280–329,395–409`；`pinned.rs:274–294` | 实际选择/加载读 current eligibility | 继续接受现有 verified registry view；实际相关 artifact Revoke 后重新读取必须拒绝，不能凭旧 token 回退 |
| 上游 host / 真正 effect owner | 源 notice 认证、独立持久 floor、FinalUse recipient fence | 这是外部真实 owner 依赖，不能用组件内 bool、caller digest 或同目录备份文件代替 |

## 新事务身份：消除循环摘要，保留旧 schema

状态仍为设计，新增协议实现/原生验收数为 **0**。本节替代初稿中
“先使 head 成为 CURRENT、再单独推进 floor”的顺序；这种两阶段独立写入
不能作为完整抗回滚发布的论证。以下依赖真实独立持久 authority，不由组件内布尔值代替。

第一阶段仅允许经过认证的显式 artifact 撤回，使用独立
`ArtifactRevocationPublicationV2` namespace。dataset 全闭包另立 profile；
权限、来源和覆盖条件不可合并为一个未验证的 bool。V1 Register 的签名域、字节、
phase 数值和 PFT 合同不变。新 profile 的 Register 与 Revoke 必须共享同一新提交顺序；
不能让旧 Register 旁路新的 authority。

承诺按下面的有向顺序构造，禁止相互包含自身的 digest：

1. canonical RequestCore 绑定 namespace/version、operation ID、registry/scope/storage、
   exact expected committed anchor、原 floor/withdrawal 前沿、认证后的 notice 内容与签发者、
   trust-rule identity、独立 evaluator、原 lease 和有界排序目标集合。
   目标包含 artifact ID、manifest digest、generation；dataset profile 另绑定覆盖索引 root。
2. request_digest = H(new request domain || RequestCore)。目标事件 ID 从新 event domain、
   request_digest、目标序号及目标身份派生；事件不包含 successor digest。
3. 用这些事件追加不可变原历史前缀，生成 canonical successor snapshot；计算完整 snapshot 摘要。
4. witness 绑定 request_digest、原 anchor、snapshot 摘要、scope、epoch、generation、
   来源/规则与授权 signer；再生成 signed head。head 与 witness 的格式不得互相引用对方的最终签名。
   如果既有 head 格式有不同依赖顺序，必须先给出无环编码合同再实现。
5. CommitIntent 绑定 request_digest、reservation token、snapshot、witness、head 的最终身份、
   新 floor 和 operation terminal digest。它不进入上述已固定事件或 snapshot。
   receipt 再绑定 authority 提交结果；receipt 的自身 digest 不能成为它自己的输入。

operation ID 在实际 owner 内跨 Register/Revoke 唯一。相同 ID/相同 RequestCore 只调和原事务；
相同 ID/不同输入明确冲突。不能通过改 request type 或换 lease 把旧未完成操作重开成新操作。
所有编码、目标数、图节点/边、notice/proof 字节及恢复扫描均需有界与 checked arithmetic。

## 独立 authority、预留与唯一提交点

定义 authority 的已提交状态 C 为
(registry binding, generation, committed head, monotonic floor, withdrawal frontier,
operation-history revision, capability profile)。它处于独立回退域，提供真实认证读、
exact-previous CAS 和持久事务；这里没有假设它已由当前源码实现。

authority 至少有两类持久记录：

- Reservation：以 exact C、request_digest、operation ID、原 writer fence 和唯一 token
  预留后继位置；同一 registry 同时最多一个有效未完成事务。
- Commit：在一次原子持久事务中更新 committed anchor、floor、withdrawal frontier
  与 operation terminal history，并消费 reservation。相同 token/相同内容的重试返回同一结果。

**只有 Commit 的线性化点改变 V2 CURRENT。** 目录中新 snapshot/witness/head 的出现、
checkpoint 的 Prepared、notice 已验证、或者 writer 返回成功，都不能单独产生 CURRENT 权威。
V2 reader 先获得认证的 committed anchor，再核对其指定的不可变链、snapshot 和证明材料；
它不能扫描“最大的可见 head”并自行提升权限。

如果外部 floor owner 只能单独写整数、不能把 anchor 与 operation history 原子绑定，本设计的
前提没有满足。不得用同目录 JSON、普通备份文件、或假定所有机器时钟相同来替代该能力。
独立 owner 的服务可用性与安全性也必须进入系统总假设和生命周期预算。

## 发布顺序与条件性不变量

在实际单 writer fence 下：

1. 重读 C 和当前 lease，认证源 notice 与撤回权限，校验 scope、时间、evaluator 独立性和 exact
   predecessor；纯 preview 完整校验有界目标/事件闭包。无效请求不获得 reservation。
2. authority CAS 创建 reservation，取得持久 receipt；本地记录新 namespace 的 Prepared。
   如响应不确定，按同一 operation ID/request_digest 查询原 reservation，禁止盲目重发或换 key。
3. 将已认证 notice、目标证明、必要 withdrawal snapshot 及新 registry snapshot 写入不可变对象，
   完成文件和目录同步，并完整读回字节、长度、摘要、绑定及事件前缀；记录 RegistryDurable。
4. 写 witness 和 signed head，同步并用共享解码/验证逻辑重读；这些对象此时只是 prepared objects。
   可以验证目标在 proposed registry 中失去资格，不能把 proposed view 当作已授权 CURRENT。
5. 向独立 authority 提交精确 CommitIntent。authority 校验 reservation 与原 C、原 lease/fence 的
   适用语义、所有必需证明身份和单调约束，原子提交 anchor/floor/frontier/history。
   若证明对象位于另一存储域，必须声明其持久可用性假设；CAS 成功不自动证明远端字节永远可取。
6. reader 从 authority 读回确切新 C，沿原路径验证 committed snapshot，服务更新内存状态，
   持久保存提交 receipt 后才返回成功 ACK。ACK 丢失只影响请求者知识，不回退已提交 C。

条件性证明只在上述 authority、不可变字节验证、唯一 writer 及 reader 假设下成立：
未 Commit 的对象不能被 V2 reader 采用；每次 Commit 的 exact-predecessor CAS 产生唯一后继；
head/floor/history 同一事务前进；历史 operation 不能被重组或重复消息重新执行。
这是状态机不变量的推导，尚未证明实际文件系统、服务和独立 authority 满足这些前提。

预留后无新增 Revoke 事件的幂等分支也必须有独立终态。不得伪造
head == predecessor_head 的新链节点。authority 可在同一 committed anchor 上记录
“已生效”的幂等 operation terminal，但新 notice 的认证与覆盖证据仍需记录。
这类终态是否使 frontier 前进，必须由对应 profile 明确定义，不能悄悄复用旧成功 receipt。

## 恢复边界与旧版本迁移

| 中断边界 | 必须保留 / 恢复的事实 |
|---|---|
| 1. 纯验证之前或期间 | 没有 authority reservation；无 CURRENT/效果变化 |
| 2. reservation 请求发出、响应未知 | 查询原 operation/token；Unknown 不能当作失败后重新执行 |
| 3. reservation 成功、本地 Prepared 未落盘 | authority 仍能找回原事务；旧 writer 被能力边界挡住 |
| 4. Prepared 完成、notice/withdrawal 记录未完成 | 重读同一来源身份；不能换 notice 或扩大目标 |
| 5. snapshot 创建中 | 不完整文件没有 authority；create-only 与同步语义需真实验证 |
| 6. snapshot 完成、RegistryDurable 不确定 | 完整字节读回后调和同一 phase，禁止凭路径存在判定成功 |
| 7. witness 创建中 | 原签名、scope、epoch 与 request 必须一致 |
| 8. signed head 已写、尚未 Commit | 仍是非权威对象；不得被新 reader 扫描成 CURRENT |
| 9. Commit 请求发出、响应未知 | 查询 authority 同 token 的确定提交状态；不回退、不新开事务 |
| 10. authority Commit 成功、本地 checkpoint 未完成 | 从 committed C 恢复原 terminal；旧本地快照不能降级 floor |
| 11. receipt 已持久、ACK 未送达 | 返回同一 receipt；不再次追加 Revoke 或再次产生外部效果 |
| 12. ACK 后重启、旧备份恢复或后续 Register | 认证新 C、保持单调历史；当前许可须重新检查 |

abort 也必须由同一 authority 裁决且保留不可变操作历史。已经 Commit 的事务永不可 abort；
未知状态不能猜成未提交。未 Commit 的孤立对象可按保管规则回收，但不能借 GC 改写历史证据。
安全可停止不意味着能够自动解除所有永久 pending，恢复服务的活性是另一个待验收合同。

旧 V1 reader 只认识旧 checkpoint，旧 writer 也可能跳过新目录。因此迁移应有实际 host 强制的、
不可被旧程序忽略的 capability/profile 边界：先安装认识新 reader/decoder/recovery 的 host，
确认所有写入口受同一 authority 管束，再显式启用新 profile。无法保证这一点时停止迁移。
把新记录放另一个扩展名让旧扫描看不到，不是兼容方案。

恢复扫描必须覆盖新旧两类记录，核对每个匹配 head 的 receipt 一致性、原 intent/lease、
phase 连续和 pending fence。历史成功 receipt 只能说明当时结果，不能自动成为新的当前使用许可。

## 最终使用仍是独立事务边界

FinalUse 必须由真正的效果接收者落实。它至少绑定 exact committed anchor/withdrawal revision、
artifact root、scope、目标执行者、资源预算、operation ID、有效期与不可伪造的当前授权。
在效果开始的线性化点，它与撤回共享权威顺序；旧 token 的本地二次检查不足以建立这种顺序。

协议必须分别定义“撤回提交前已开始的效果”“尚未获准开始的效果”与“已开始但完成未知”。
dispatch ACK 不能冒充效果完成；完成未知时按原身份调和，不能再执行一次。
允许已经开始的长任务继续、合作取消或必须停止，是上层合同选择，必须在授权前明确，
不能在错误后由不同节点各自猜测。链重组不得回退真实效果历史。

## 24 项实施验收合同（本轮尚未执行）

以下是有限设计验收，不是已经通过的测试列表：

| ID | 验收要求 |
|---|---|
| R01 | 新 namespace、canonical codec、版本和长度界限明确；旧 V1 字节保持 |
| R02 | request→event→snapshot→witness/head→intent→receipt 的摘要依赖无环 |
| R03 | 权限来自真实 host verifier，不接受 caller 自报 credential digest 作为认证 |
| R04 | exact artifact ID/manifest/generation 与 evaluator/producer 独立性 |
| R05 | 实际 authority 的 exact-previous CAS，不能靠只读后普通覆盖模拟 |
| R06 | Register/Revoke 共用 reservation 和 operation 冲突域 |
| R07 | 同请求重放返回原事务；不同输入同 ID 不改变原历史 |
| R08 | notice 和 withdrawal 输入持久化与读回身份一致 |
| R09 | snapshot 原历史前缀、全目标事件和有限闭包完整 |
| R10 | witness/head 的 scope、epoch、前驱、签名和来源绑定完整 |
| R11 | 磁盘 prepared head 不改变 V2 CURRENT |
| R12 | anchor/floor/frontier/history 的真实原子持久 Commit |
| R13 | Commit 响应未知时查询原 token，不重新申请或重执行 |
| R14 | 提交成功后本地缺 checkpoint 仍能恢复同一 terminal |
| R15 | 旧本地备份不能降级真实 authority 或恢复已撤回使用权 |
| R16 | 多个匹配 receipt 一致性检查，不能选第一个可解析结果 |
| R17 | 无新增事件幂等分支不创建自前驱链节点 |
| R18 | 真实正常关闭/重开覆盖上述全部持久边界 |
| R19 | 目标文件系统 file/directory sync 与进程中断另立证据；不冒充断电证明 |
| R20 | 旧 writer/reader 的能力边界由实际 host 实施 |
| R21 | V2 canonical provenance 和多父图与 CURRENT 同版本持久绑定 |
| R22 | 旧数据覆盖迁移明确 missing，不能把查不到当作无依赖 |
| R23 | 真实效果接收者执行共享顺序下的 FinalUse，并保留 once-only 历史 |
| R24 | dispatch、effect complete、unknown 分别记录；源、资源和外部 owner 失败保留 |


## Dataset 闭包的后续必要增量

显式 artifact 路径通过后，dataset 全撤回还需要：

- 新 Register 事务持久保存 canonical V2 manifest/完整多父 provenance，绑定既有 manifest digest，
  让 CURRENT 对应的 registry epoch 有可恢复、可证明完整的 provenance 索引。
- 对已有 V1 compatibility records 进行显式覆盖迁移。只有可从实际受验证 descriptor/历史提交
  重新获得并与已承诺 manifest digest 精确匹配的 V2 条目才可纳入；缺条目时报告覆盖不完整，
  不猜测 dataset digest，不把“找不到匹配”当成不存在依赖。
- 基于完整索引验证所有直接 dataset 依赖以及多父递归闭包。存储额度、全量条目和边的界限要
  提前定义；索引必须与原 registry head 同一事务绑定，不能使用过期旁路缓存判定“全覆盖”。
- PFT 特定 descriptor 的 dataset 绑定可以作为它自己的已验证输入，仍需用显式 profile 解析，
  不推断普通 external adapter、Model 或 Parameters 都具有同一编码。

## 验收矩阵与最小提交顺序

第一提交应是新 codec/intent/state 纯语义和 old/new checkpoint decoder，完整保留旧 V1 roundtrip。
第二提交同时完成 host、CURRENT reader 与 startup/pending recovery 的存储接线，先限定显式 artifact。
第三提交接实际 service、真实 source authentication 和独立 floor owner；这三方不可由测试桩代替。
第四提交才是完整 V2 provenance 与 dataset closure。每个提交应保持 reviewable，遵守 Hepta 的
AGENTS 约束，在独立 worktree 中使用原 `just test -p codex-hepta-learning-artifacts` 路由，
不修改 sandbox 环境控制，也不把测试执行改成默认全仓或偷换工具链。

正常语义验收至少覆盖：真实发布后由原 CURRENT reader 重开并拒绝旧选择；精确前驱 CAS；
相关与无关目标；同 ID 相同请求重放与不同请求冲突；多目标全有或全无；跨 scope 拒绝；
新旧 Register/PFT 后续写入；每个真实持久边界的关闭/重开恢复；明确 pending fence；
独立 floor 下旧备份拒绝；新版本未知时旧 reader 明确停止；dataset/multi-parent 的完整覆盖。
最初可以做文件正常关闭/重开；process-kill、掉电与目标文件系统证明必须单独标明未验证，不能
用一项测试替换所有故障模型。

上述工作仍不能关闭 FinalUse：已有 readback token 可能活到未来，最后一次 CURRENT 检查之后
仍有后续 publication。真实效果接收者需要与撤回共用有权威的顺序/fence，并有 once-only delivery
和不随链重组回退的本地 operation history。这些是实际执行 owner 的独立条件。

## 固定源码

- [owner host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_host.rs)
- [owner service](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_service.rs)
- [CURRENT reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)
- [V1 publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/publication.rs)
- [pure direct-support revocation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs)
- [V2 closure and withdrawal registry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/closure_v2.rs)
- [V1 registry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/registry.rs)
- [PFT contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_pft_contract.rs)
- [PFT sidecars](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_pft_sidecars.rs)
