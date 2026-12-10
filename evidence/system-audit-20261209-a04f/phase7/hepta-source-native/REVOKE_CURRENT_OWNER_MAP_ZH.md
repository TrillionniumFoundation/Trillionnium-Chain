# Revoke → CURRENT：真实 owner、格式与数据关系的最小变更设计

状态：**静态源码映射与下一实现合同；尚未实现、尚未通过原生撤回发布验收。**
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

## 最小协议类型，不改旧 schema

第一阶段可以限定为 `ArtifactRevocationPublicationV2`，接受经过 host 认证且指向精确 artifact
身份的撤回事实。它只证明这些显式目标的撤回发布，不声称 dataset 全覆盖。新 cause 是枚举，区分
显式 artifact notice 与完整 dataset withdrawal；二者的权限和证据不能共用模糊布尔值。

新 intent 应绑定：固定 namespace/version、operation ID、registry ID、withdrawal scope、
storage binding、原 CURRENT head、原 withdrawal head、原持久 floor、源 notice digest、
认证规则/trust digest、独立 evaluator、确切目标 ID/manifest digest/generation 集合、
完整 successor head 与 signed head/witness 身份、原 writer lease digest。StableId、目标数、
proof/notice 大小、编码长度和扫描量都需固定界限及 checked arithmetic。

数据来源权限需要一个实在的 verifier/已认证 host 输入。现有 withdrawal notice 的
credential/key **digest 字段本身不是认证**，现有 producer writer lease 也不能自动赋予
撤回任意其他 producer 工件的权限。新的可信输入须由真实 host 安装、可审计、与请求字段分离。
仍保留 evaluator 与目标 producer 的独立性检查。当前 Ed25519 链路仍是经典密码学。

新 checkpoint 使用独立魔数，建议 `HEPTA-ARTIFACT-REVOCATION-CHECKPOINT-V2`。统一内部 decoder
可返回 `RegisterV1` 或 `RevokeV2` 两种枚举；未知魔数、未知 phase、缺项和多义编码拒绝。
不能把 `DatasetRevocationSummary` 填入旧 `ArtifactPublicationReceiptV1` 的 admission 字段。
不同类型的 intent/state digest 必须用新域分离。

事务 ID 的冲突策略也需统一。可保持 owner 内 raw operation ID 唯一，Register/Revoke 不得复用
一个 ID；存储路径再使用类型 namespace 防止编码碰撞。相同 ID 与全部绑定相同只返回原 terminal
receipt；相同 ID 但 notice、目标、前驱、签名/规则身份变化必须冲突，不新开另一事务。

## 正常状态机与物理发布顺序

1. 在实际 writer fence 下重读 CURRENT 与独立 floor，认证源 notice、权限、scope、时间和
   当前 lease，校验 exact expected head。纯 preview 先生成完整 Revoke-only successor，
   逐项检验目标与每个新事件，拒绝夹带 Register、改变历史前缀或缺失闭包。无效请求不留下 Prepared。
2. 创建新类型 Prepared checkpoint，绑定全部输入。源 notice 和目标证明要有真实 durable
   receipt；dataset 类型同时持久保存并重读对应 withdrawal snapshot。原始操作身份持久保留。
3. 写新的 immutable registry snapshot，完整读回验证字节、长度、file digest、records、
   before/after head 和 binding，再持久保存 RegistryDurable checkpoint。
4. 校验新 signed witness 的 registry/scope/binding、前驱、代数、epoch、signer、时间；
   写 witness 并 sync，写 immutable signed head 并 sync。重新调用实际共享 reader，得到该精确
   successor registry，且目标 `is_eligible` 为 false。这是真正 CURRENT 可见性边界；ACK 更晚。
5. 在真实外部独立 rollback domain 中前进 floor，并取得其持久 receipt；这里不能用同 root 内
   一个可随备份一起回滚的新 JSON 文件宣称独立持久性。完成新的 Witness/FloorDurable checkpoint
   与最终 ACK 后，服务内存 registry/frontier 才对应这个已完成结果。

如果新数据集 notice 只命中已撤回项，不能创建 `head == predecessor_head` 的假后继；当前 head
链遍历依赖严格前进，这会破坏语义。应返回明确的已生效证据/原 receipt，保持 CURRENT 不变，
并给这一无新增事件分支独立的 operation 终态和 source coverage 合同。

步骤 4 的 head 一旦成为可见事实，就不可因步骤 5 失败撤销或恢复旧 head。故 prepared、
snapshot、witness、head、floor、ACK 每一个持久边界都需要 exact-byte 恢复与 uncertain 状态；
新请求应被 pending fence 拒绝，直到原操作恢复完成。这里需要对真实文件系统的
create-only、file sync 和 directory sync 做工程验证；SQLite 模型或连接 reopen 不能替代它。

## 版本兼容和恢复，不能只改发布侧

原 V1 reader 只接受一种 13 行 checkpoint（`owner_host.rs:1146–1170`）。因此新 `.checkpoint`
魔数会使旧二进制明确拒绝，这是可以设计的安全迁移边界；不能为兼容而令旧 writer 静默忽略新的
pending Revoke。先部署同时认识两种 codec 的 reader/host/service，再在显式新 profile 中允许
Revoke。旧 Register 的字节、签名域、模式 marker 和恢复行为全部保持不变。

如选择不同文件扩展名或目录，旧 V1 扫描会跳过新记录，必须另有旧二进制也会拒绝的持久能力边界；
否则“新撤回已 Prepared，但旧 writer 未发现”这个兼容问题依旧存在。不能用新目录来绕开恢复扫描。
默认产品不应因为库中新增 API 就自动采用新 profile。

恢复扫描要合并所有类型并验证 phase 连续、原 intent/lease 不变，禁止凭新 lease 覆写原 Prepared。
HEAD 可见、floor 未完成时只能精确完成原操作；terminal replay 是读 receipt，不能再次写 Revoke。
所有匹配当前 head 的 checkpoint 必须一致，不能选择“第一个看起来能用”的 receipt。
既有历史 ACK 可以在时间过期后作为历史证据返回，但永不重新成为当前使用许可。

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
