# Revoke → CURRENT → FinalUse：最小合同与有限实验

## 结论和证据范围

**最后一次读取 CURRENT 后，撤销仍可能抢先提交，而随后效果照常执行。** 本次在新建 SQLite journal 中，用两个实际线程和事件屏障复现了这个顺序。相同调度改用共享写事务内的 epoch/gate 检查后，效果被拒绝；撤销前已经提交的同 ID、同 payload 请求，在撤销后只能取回旧 receipt，没有第二次效果。

这是**本地协议模型的并发时序见证**。实际效果只有任务自有数据库 `effects` 表的 INSERT，未调用 Hepta FinalUse、撤销发布接口或真实业务服务；未生成或伪造 Hepta CURRENT、签名或 checkpoint。它也没有把现有仅允许只读 callback 的 API 说成允许效果的生产漏洞。

固定源码依据仍为 `hepta-private-ci@7b19b2269f57776d464d0f5364dd601a2765ba2b`，其已核缺口见 `../REVOCATION_CURRENT_GAP_ROOT_REVIEW_ZH.md`。`prepare_dataset_revocation` 可以准备合法 Revoke successor；现有普通 publication 末项必须为 Register；内存 withdrawal frontier 不等于 signed CURRENT 的持久发布。因此，真实 Revoke → signed CURRENT 的公开生产提交路径仍为 OPEN。本实验没有修改该仓库，Phase6 的 22 项 Rust 候选源码也未改变。

## 精确运行身份

| 项目 | 实际值 |
| --- | --- |
| 任务 | `trnm-a04fb8df-revoke-finaluse-model-01` |
| HeptaRuntime 原 job | `1a25f2429d3-10ced-2538` |
| 原幂等键 | `chain-a04f-revoke-finaluse-model-once-01` |
| 独立远端目录 | `/home/qian-qi/chain-a04f-revoke-finaluse-model-01` |
| 源码 | `protocol_model.py`，34,541 B，SHA-256 `977b1f7eb40e3c89f761eeb9fcce824703940c94b27749e5637b9f2509e7377d` |
| 输入计划 | `model-plan.json`，2,961 B，SHA-256 `01d72310c34bb1a4eb49fb04d8dd86436c4bca37981c1f7627e9aa9ec77d978a` |
| 原结果 | `result.json`，50,901 B，SHA-256 `14cbb22eb7633c0d371bc7073e20856b04d7122c532b96a00a3e290ee5f2fc7c` |
| 监督状态 | authoritative succeeded，exit 0，terminal confirmed；stdout 1,235 B、stderr 0 B |
| 实际约束 | cgroup CPU `100000 100000`，MemoryMax `268435456`，affinity `[0]`；外层 120 s，程序内部原始 90 s deadline |
| 实际程序观察 | 0.304380 s；peak RSS 25,924 KiB；CPython 3.14.4、SQLite 3.46.1 |

这里的运行时间是这份小型检查器的观察，不是 Hepta、链吞吐或 SQLite 业务性能基准。仅执行过这一个模型任务，没有放大分母或通过延长运行时间制造完成度。

## 最小状态、身份与线性化点

单个撤销 scope 的持久状态至少需要：当前 epoch、撤销 tombstone/gate、完整撤销 intent、expected predecessor head、准备好的 successor snapshot/witness 身份、实际已发布 CURRENT/floor/checkpoint 状态，以及 effect receiver 的 operation → payload → result 去重记录。重试次数、一次性 ID 和已发生效果不能因为链头回退而重置。

效果操作身份应覆盖 namespace、authority instance、scope、recipient、purpose 和 operation ID；payload 身份应覆盖实际操作内容及其依赖根。相同 ID 搭配不同 payload 必须拒绝。CURRENT 的时点观察和内容根不能替代实际 FinalUse purpose/issuer 授权。

| 动作 | 拟议线性化点 | 必要前提 |
| --- | --- | --- |
| 撤销生效 | 同一共享 fence 内，exact expected head/epoch CAS 的持久提交；同时关闭被撤销 scope 并保存完整 winning intent | 真正经过鉴权的撤销证据、合法 successor、原 owner 写 fence；输入不是 caller bool |
| 第一次效果发生 | receiver 对当前权限/epoch/gate 检查与实际效果、去重记录一起提交的持久事务 | 与撤销 CAS 相同的可信串行化域；相同 epoch 的异步副本不够 |
| 同 ID 重放 | 查到同 payload 的已提交记录，返回原 receipt | 不再次执行效果；不同 payload 拒绝 |
| 撤销成功应答 | 原 winning intent 的 signed CURRENT、floor/checkpoint 及所需 durable 证明已共同完成后 | 可由真实 reader 回读；不能仅凭准备文件存在应答 |

**撤销生效可以早于 CURRENT 发布完成。** 这段间隙的旧 reader 可能仍看到旧 CURRENT，receiver 仍须根据已经持久提交的 fence 拒绝陈旧效果。协议不能要求所有 reader 先及时获知新 head 才安全。

本模型把 fence CAS、receiver 校验和效果/去重放在一个真实 SQLite 数据库的 `BEGIN IMMEDIATE` 写事务域中。它没有用两个独立锁来假装共享 fence，也没有把 deferred 读事务升级失败后只重试 INSERT。跨主机实现需要一个真正提供这种共同顺序的协议或接收方事务边界；模型没有证明现有 Hepta 已具备它。

## 持久化与崩溃合同

1. 验证撤销来源、scope、expected predecessor、完整 successor 与 policy，准备不可变 snapshot/witness。只有合法的准备数据可以进入新撤销 namespace；保留旧 Register 事务原义。
2. 将需要恢复的准确 intent 和不可变对象持久化。在共享 fence 内再次检查 expected head/epoch，以 CAS 原子提交新 epoch、撤销 tombstone 和 winning intent。这里是撤销生效点。
3. 根据该唯一 intent 完成 signed head/witness、CURRENT、floor/checkpoint 与目录持久化。**具体文件顺序必须由上游现有 reader/checkpoint/fsync 合同决定。** 有限模型选择先 `model_current` 后 `floor` 来暴露一个中间窗口；这不是批准 Hepta 采用同样的文件写入顺序。
4. 只有全部发布证据都匹配同一个 intent，才返回撤销成功应答。出现未知结果应查询原 operation ID，不得换 ID 推断原提交不存在。

崩溃前若没有持久 fence，准备文件只是未生效材料。若 fence 已提交、发布未完成，恢复必须保留关闭状态和 epoch，继续完成原 intent；不能通过恢复旧 CURRENT 或链头回退把本地 fence、dedup 或已发生效果清空。并发 CAS 输家没有接管赢家 intent 的权利。

**恢复成功应答与重新开放 gate 是不同动作。** 本模型针对已经撤销的 artifact scope，发布完成后仍保持关闭。合法重新授权、新 artifact 或新 scope 需要另外的授权与版本合同，本实验不推定它存在。模型同时验证未撤销状态可以成功提交效果、旧 receipt 可以回读，以及既有 winning intent 在不再故障时可以完成应答，安全结论不是依靠永远拒绝一切得到的。

如果真实效果发生在事务域外，例如外部工具、支付、邮件或另一个独立服务，先写 dedup 可能在崩溃后丢失实际效果，先做效果再写 dedup 则可能重复效果。durable outbox 本身不能消除这些窗口；接收方必须提供与 operation/payload 绑定的原子效果与去重语义，或采用足以提供同样保证的共同提交协议。这个实际接收方边界仍为 OPEN。

## 实际并发反例与阳性控制

无共享 fence 的 journal 留下以下实际事件：

1. 执行线程读取 `epoch=0, model_current=0`，随后通过事件屏障暂停。
2. 撤销线程依次提交 snapshot、fence、新 `model_current`、floor 和 ack；每次使用真实 SQLite 事务。
3. 原执行线程恢复，在新事务里写入效果。最终行记录 `receipt_epoch=0, authority_epoch=1`，证明它在撤销提交之后仍发生。

同一因果调度启用 receiver 共享事务检查后，结果为 `STALE_REJECTED`，`effects` 为空。另一个阳性先成功提交一条效果，然后撤销：同 ID、同 payload 得到 `CACHED_RECEIPT`；替换 payload 得到 `CONFLICT`；新 operation 搭配旧 epoch 被拒绝；效果总数始终为 1。

七项本地 journal 控制还包括三个阶段的连接关闭后重新打开（fence 后、CURRENT 后、floor 后），以及两个真实并发 expected-head CAS 竞争。后者实际得到一个 `WIN`、一个 `CAS_CONFLICT`，发布和应答绑定原赢家。连接重新打开不是杀进程实验，更不是断电、文件系统或硬件持久化证明；这些限制在原结果中保留。

## 有限枚举结果

检查器使用确定性 BFS。边界为 2 个 operation ID、2 个 payload 身份、每 ID 至多 2 次递送、每路径至多 2 次逻辑 crash/recover、一次 scope 撤销、2 个竞争 CAS intent、一次外部链头回退、深度最多 18、每图最多 80,000 states / 1,500,000 transitions。任何预算截断都返回 `NOT_EXHAUSTED`，不能算通过；此次两个正确模型均实际穷尽，最大深度分别为 16、14。

| 模型 | states | transitions | 结果 |
| --- | ---: | ---: | --- |
| 共享事务 epoch / effect / dedup | 3,280 | 10,024 | 完整有限图中未见所列安全性质违反 |
| exact expected-head CAS 与原 intent 恢复 | 680 | 1,700 | 完整有限图中未见所列安全性质违反 |
| 取消 receiver fence 检查 | 106 | 177 | 找到 4 步陈旧效果反例 |
| 效果与 durable dedup 分开提交 | 261 | 503 | 找到 5 步 crash 后重复效果反例 |
| CURRENT / ack 先于 durable fence | 553 | 1,187 | 找到 4 步不完整应答及 6 步应答后陈旧效果反例 |
| 链头回退错误耦合本地 epoch / dedup | 134 | 223 | 找到 epoch 回退、dedup 清空及 4 步重复效果反例 |
| CAS 忽略 expected head | 57 | 88 | 找到 4 步同前驱双赢家反例 |

mutation 搜索达到预定反例目标即停，不声称穷尽对应错误协议的整个状态图。`result.json` 保留每个最短反例的完整逐步状态，而不仅是 PASS 字符串。BFS 的“最短”限于明示状态和动作集合。

正确核心图还对 2,560 个已有持久 fence 的状态检查了一个无新故障的完成应答路径；CAS 图对应 640 个 winning-intent 状态。最长均为 4 步。这是**条件性恢复路径存在性**，不是网络分区下的活性、任意调度的进展保证或无限状态机器证明。

## 没有被关闭的问题

本实验提供了一个可复现的局部协议证据，并排除了几种会直接产生具体反例的简化方案。它不关闭真实 Revoke → signed CURRENT 的上游实现、现有 FinalUse purpose/issuer 权限、真实接收方共 fence、跨主机分区政策、生产 crash/fsync 恢复、密码学或后量子边界。Phase6 来源桥接仍不能据此授予效果权限。

完整输入、原始进程收据、首次 SSH 上传失败及恢复检查、监控连接失败和终态回读都保留在本目录。终态重哈希确认 source 与 plan 未改变。没有把 transport 成功、job exit 0 或单个 mutation 拒绝单独作为产品闭环结论。
