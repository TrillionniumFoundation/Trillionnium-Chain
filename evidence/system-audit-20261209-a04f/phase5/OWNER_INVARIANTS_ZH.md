# V3 完整强内容 owner：局部不变量与条件性论证

本文是针对实际实现的人工源码论证，未经过定理证明器或模型检查器验证。它使用
[冻结的 1,886 项输入清单](root-final-combined-source.json)、
[V3 实现补丁](complete-strong-v3.patch)及
[后段 sealed 负控增量](sealed-late-control-review-03.patch)。
最终组合原生证据见 [真实执行结果](combined-native/result.json)和
[本地逐项核验](native-combined-archive-verified.json)。

## 1. 论证前提与信任边界

消费者必须事先从真实可信 owner 获得独立 expected V3 root。安全 Rust 的私有字段和
不可变借用保持有效；进程未被任意内存写破坏；SHA-512 对这里的域分离输入满足所需
绑定假设；Linux sealed 对象的实际内核 seals、private 构造及 seal 后读回成立。
这些前提不包含“某个签名提示天然代表当前授权”。真实 CURRENT、withdrawal、FinalUse、
缺失的运行依赖及 loader 的任意外部效果仍属于外部职责。

该组件接受的是声明版本。文件依赖图没有声明的动态库、ABI、设备分配或模型执行，不能
从文件内容相等推出。源清单、原生测试和本说明均不关闭全链 PQ、长期 DA 或 13 项联合
共识义务。

## 2. 从独立完整 root 到成员 pin

令 `T` 为完整原 transport plan，`C` 为 TCV2，`H` 为 SHA-512。V3 root 为：

```text
H("TRNM/Cell/Bep52CompleteReleaseContent/v3\0" || T.commitment[64] || C.commitment[64])
```

`T` 的 version 从 `C.version` 原值构造；排序后的每个 binding 必须与对应完整 manifest
值相等。长度、覆盖和成员唯一性由构造验证，不能只以相同旧 locator 代替完整值。
外部 expected V3 root 验证成功之后，代码向内部 transport / pinned-content 传入的两个
component commitment 已被外部完整 root 绑定。因此这里的内部派生 pin 不构成另一次
任由 peer 选择的信任授予。若外部调用方也从收到的同一 metadata 临时计算 expected root，
独立性前提便不成立；本库无法凭 API 参数检测这种应用错误。

root 只绑定声明。实际 bytes 的保证必须另由成员接收和完整 readback 建立。环境 payload
或 chunk 声明单独改变、保持原 TCV1 字节不变且独立选择其新 root 的负控，会进入实际
内容检查并被拒绝，证明实现没有把声明哈希直接当作已观察的原字节。

## 3. 累计额度的归纳界

完整 canonical manifest union 的 payload/chunk 数记作 `N, K`；第 `i` 次成员尝试处理
的成员大小记作 `n_i, k_i`。所有这些值来自已验证且在该 owner 内不可变的 plan。

成员账本初始为零。一次已准入调用在首个 cache/socket 效果前统一增加：

```text
attempts += 1
reserved_scan_bytes += 2 * n_i
reserved_scan_chunks += 2 * k_i
```

计数和剩余额度的全部条件先于变更，profile 的有限上限使其后加法不会溢出；无效 index、
错误 current/pin 或额度不足均不扣这次额度。准入后发生缓存命中、无可用源、网络拒绝、
强内容错误或取消时，既有扣除不退还。因此从初始状态归纳得到所有正常返回状态中的
累计量均不超过原上限；成员尝试不能通过 cache hit 或内部重建 session 重获额度。

`2 * n_i` 限定的是两个源码显式 cache payload pass 的保守预留。它不是 SQLite 所有
物理读写、store 内部修复/写入检查、所有哈希 CPU 或进程内存的测量/上界。网络错误
数据另计入原 transport 的实际 wire 额度；全局服务资源仍须由实际服务 owner 管理。

完整 readback 使用唯一 `CellContentReadSessionV2`。V3 在进入它前按原 V2 语义核对完整
剩余额度，避免内部 reader 在纯预算拒绝时先增加 attempt 的语义差异。对这个 wrapper 的
正常返回状态，完整准入后的预留满足：

```text
reserved_readback_bytes  = attempted_scans * N
reserved_readback_chunks = attempted_scans * K
completed_readbacks <= attempted_scans <= original_max_attempts
```

完整 scan 中途失败仍保留整份预留。取消发生在预留后、第一块读取前，也可能留下完整
预留；这是保守额度，不是实际工作计费。该实例内没有退款或 reset 路径。重新创建另一个
owner、进程重启或跨服务调用的 durable 配额均不由这些内存字段解决。

## 4. 三种完成计数不应混同

底层 `network.completed_fetches` 是单成员 transport 完成计数。底层成功后，V3 的最后
current/cancel/deadline 检查仍可能拒绝，因此它不必等于 `member_usage.completed`。
只有后者表示 V3 已接受该成员观察。两者都不等于完整版本 readback 数。

成员全部获取之后，cache 仍可能变化。`verify_complete` 必须再次扫描整个 model/environment
union，末次 owner 检查成功后才增加完整完成计数并构造 private readback。真实 TCP 正向
测试随后删除环境 cache chunk，新完整扫描必须失败；已封住的准确 FD 则仍持有原字节。
这两个结果分别验证了“当前 cache 观察”与“已有不可变对象”的不同生命周期。

## 5. 同一实际 byte slice 与完整顺序 payload

scanner 对实际 manifest 做完整值比较，读取实际 chunk，检查长度并计算 TCV2 chunk
摘要、完整有序 payload 摘要及原 legacy payload 摘要。额外 validator 在同一个实际
`&[u8]` 上检查 canonical binding 的 BEP52 subtree。安全 Rust 的不可变 slice 不允许
该调用在两套检查之间替换底层 Vec 字节。

validator 只能增加拒绝，不能提供替代 digest、跳过内部检查或遗漏一个成员。单独更改
BEP52 mapping、保持 TCV2 和实际 payload 正确的负控，证明该原验证维度没有被新 scanner
省略。scanner 的任何失败都不能构造 `VerifiedCellVersionContentV2`。

这种扫描是有限时段内对各实际字节的观察，不是对可变数据库的一次永久原子快照。
统一强 root 约束所有观察值的逻辑版本；最终不可变消费对象还需要下一步 sealed 绑定。

## 6. 实例身份与 sealed 连接

V3 readback 的字段私有，其构造路径保存实际 scanner 结果和一个私有 allocation identity。
`operation_id` 是调用方输入，不能单独判断 owner 相同。`Arc::ptr_eq` 检查实例同一性；
readback 仍持有这份 allocation 时，其身份不能因原 owner 被丢弃而被新 allocation 复用。
两个 operation/root 相同的 owner 各自先完成完整 readback 与 sealed 正向，再交换结果的
双向负控，会因实例不同被拒绝，且不改变各自额度。

paired sealed 方法要求真实 model 与 environment 对象，逐文件核对完整 closure、长度和
private post-seal SHA-512。该摘要源于实际 memfd 完成内核 seals 后的完整读回；调用者
不能任意填一个 metadata digest 充当真实 sealed 对象。返回值借用这两个准确对象。

已有完整 readback 为 chunk claims / mapping 提供观察；sealed 比较把完整 payload 连接到
真正消费的不可变字节。root 的绑定假设下，两阶段对同一 payload root 的匹配约束一致内容。
相同 bytes 不推出真实模型效用，也不授权 loader 打开别的路径或产生外部效果。

## 7. 取消与期限的严格措辞

“单调取消”指原 peer engine 已观察到的取消：它一旦锁存，清空外部 AtomicBool 不会
恢复该实例。尚未被任何检查点观察、便已被外部清空的瞬时信号，不构成被确认的取消。
哈希和 SQLite 检查仍是合作式的，不能写成硬实时可抢占。

完整 scanner 和 sealed 的每个受控边界都借用原 peer engine，不新建 latch/deadline。
后段 sealed 负控在正常真实双对象正向之后，分别于环境末文件边界和 pair 返回前，从
两个精确 FD 读回并独立验证 bytes，然后置原取消标志并进入原 engine check：无 pair
返回，清 bool 后同一 public owner 仍拒绝。该新增测试已在最终 1,093 项完整运行内通过。

绝对 `Instant` 期限不会因成员、peer、retry 或 cache hit 重设；期限过后继续调用仍拒绝。
一个已经返回的 FD 借用或已经发生的外部计算效果，不会被日后取消自动撤回。真实执行
时的 FinalUse 和撤回/effect journal 必须继续由执行 owner 管理。

## 8. 证据足以支持什么

最终精确组合记录了 1,093 项 DA default-feature all-targets 通过，其中 library 1,024、
其他目标 69；独立 doctests 17；严格 Clippy、workspace fmt、26/183 locked/offline 图、
generated inventory 与 node examples 编译检查均通过。七个阶段重新核对同一 1,886 项
输入；targeted 的 14 项和新增后段控制属于完整运行的子集，不叠加计数。

这些结果支持本组件在固定实现、配置、平台和测试情形中的工程连接与拒绝行为。本文的
归纳论证补充其设计解释，没有把测试提升为穷尽证明，也没有把完成声明版本内容取得
提升为长期 DA、当前权限、真实 Hepta 自动演化、PoN 安全性或生产资格。
