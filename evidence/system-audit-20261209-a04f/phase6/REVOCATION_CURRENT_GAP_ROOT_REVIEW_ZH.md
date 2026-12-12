# Hepta 撤回到 signed CURRENT：独立源码复核与未闭合合同

本文件是源码审阅及下一步协议合同，不是原生执行报告。审阅对象固定为 `hepta-private-ci@7b19b2269f57776d464d0f5364dd601a2765ba2b`。没有修改该仓库，没有生成、替换或伪造它的 CURRENT、签名、checkpoint 或审批资格。

## 真实缺口

`hepta-learning-artifacts/src/dataset_revocation.rs` 的 `prepare_dataset_revocation` 真实构造带 Revoke 事件的独立 registry successor。它校验原 head、数据 digest、容量、事件重放冲突及 producer/evaluator 分离；已有 ancestry 规则会影响后代资格。返回值是准备结果，明确没有 durable acknowledgement、选择或擦除。

`publication.rs::ArtifactPublicationTransactionV1::record_registry_durable` 要求事务已进入 PayloadDurable，receipt 匹配真实 registry，最后记录前驱等于原 expected head，且最后事件必须是 Register，字段逐项匹配准入的 manifest。因此不能把 Revoke 末项的 successor 塞入普通发布事务。该检查与当前接口合同一致，不应删掉它来绕过限制。

`owner_host.rs::ensure_registry_durable_inner` 先持久化 registry snapshot，再调用上述事务检查并保存 checkpoint。它的存在不代表已提供撤回事务：检查拒绝时，一个内容寻址 snapshot 文件的存在不会赋予它 signed CURRENT 身份。

`owner_service.rs::install_withdrawal_frontier` 只接受同 scope 的单调前缀扩展，并更新该 service 的内存 frontier。源码明确把认证和持久分发交给 host。它不会自动发布新 artifact registry、signed witness 或 CURRENT。

本次沿公开 owner/current/publication API 阅读，没有找到从 PreparedDatasetRevocation 到真实 signed CURRENT 的完整公开提交路径。因此，原“真实数据／artifact 撤回后，桥接读取新的 CURRENT 并拒绝”的验收仍为 **OPEN**。新增无关 artifact 的合法 head 前进、源文件 I/O 失败或签名者撤回，各自有用，但不能代替这一验收。

## 最小所需上游事务合同

这是待实现的合同，不是声称现有 API 已实现以下行为。

1. **独立用途和状态机。** 新撤回 publication namespace、操作 ID、状态版本和签名字节域；保留旧 Register 发布事务原义。输入绑定数据来源撤回证据、当前 registry head、单调 withdrawal frontier、scope、被撤回对象集合和 policy。不能让仅自洽的 request digest 代替可信来源认证。
2. **同一真实 owner fence。** 在当前写 fence 下重新检查 expected head、当前 signer 和 withdrawal 条件；不接受 prepare 后已经过期的 registry。确认 successor 只是该原 registry 的合法、完整撤回扩展，没有夹带 Register、任意状态重写或前缀回退。
3. **持久化次序和恢复。** 持久 snapshot → 与原 head 相连的签名 witness/head → checkpoint/单调 floor → 原子 CURRENT 发布及目录 fsync → 可重读的 durable acknowledgement。具体顺序必须与现有崩溃恢复合同共同证明，不能仅照此文字排列文件写入。
4. **准确的一次性语义。** 同 operation 和相同字节重放只能读回原结果；同 operation 不同字节拒绝。未知提交必须调和原身份；不能通过生成新 ID 推断原效果不存在。链重组不得回退本地撤回和效果历史。
5. **真实 reader 回读。** 用未改写的 ArtifactOwnerCurrentReaderV1 从实际磁盘重新打开，验证签名链、floor、checkpoint、registry 和两次 CURRENT 一致性。旧 selection 必须因实际 registry 资格或严格 head 改变而被拒绝；失败后的旧 bridge session 不得恢复。

所需原生证据包括：原合法模型/环境加载阳性；实际数据撤回提交及 reader 新 head；直接对象和后代拒绝；stale expected head、错误 scope/signer、producer self-evaluation、同 ID 冲突、容量及中途崩溃；提交后重启的单调性；撤回期间旧 session 关闭。每个 failure injection 的实际提交状态与副作用都需保留，不能只断言返回 Err。

## 撤回提交仍不等于 FinalUse

读取前后都检查 CURRENT，只能发现观察窗口内的变化。若未来把有副作用的推理/工具执行放进该窗口，执行可能已发生，而后置检查才发现撤回。现有 `with_current_result` 限于有界只读 callback，不能把这个未来组合风险写成现有允许效果接口的漏洞。

要给“撤回确认后不能再产生新效果”一个准确含义，撤回和最终效果授权必须在同一可信状态机内有可比较的线性化点，并由真实效果接收方执行 fencing token/epoch 检查及一次性记录。只给两端签同一个 epoch、只做事后拒绝、或让两个独立本机锁各自成功，都不足以推出这个性质。跨主机延迟、已开始计算、结果提交和信息擦除也必须分别定义。

当前 phase6 仅连接真实来源、私有预期根、同一 V3 session 与实际字节/密封对象；它不授予 FinalUse、下一任务效果或端到端 PQ。Hepta 来源签名仍含 Ed25519，源 digest 仍有 32-byte 组件，64-byte 内容根不能自动升级整个授权链。

## 固定源码

- [dataset_revocation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs)
- [publication.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/publication.rs)
- [owner_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_host.rs)
- [owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_service.rs)
- [owner_current_reader.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)
