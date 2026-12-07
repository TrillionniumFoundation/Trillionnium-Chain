## 2026-12-07 — HIA 原生组件：检查点、入口判定与增量差异

[首批 239df6e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/239df6efc6dfb3790654b0f30905d8f740c4a63e)
交付 [M08 委员会顺序与 quorum](../../src/consensus/RELEASE_FINALITY_QUORUM.md)、
[M12 恢复检查点值](../../src/service_settlement/GENERATION_RECOVERY_CHECKPOINT_V3.md) 和
[M13 增量差异选择器](../../src/state_import/INCREMENTAL_DELTA_DERIVE_SELECTORS.md)。
同一发布源码树本地通过 6 项原 Rust 对照/原生测试、28 项项目边界控制和
仓库检查（9,528 个本地 Markdown 链接）。默认 Rust 全工作区测试构建因
Dot 验证磁盘耗尽而中止，不能当作通过；重新运行关闭 debug 符号和增量缓存，
不改变源码、锁文件、功能或测试断言。

本批增加 [M03 外部 journal 检查点解码](../../src/checkpoint_store/EXTERNAL_JOURNAL_CHECKPOINT_V1.md)、
[M04 proof ingress 只读判定](../../src/transport/PROOF_INGRESS_DECISION.md) 和
[M12 恢复上下文](../../src/service_settlement/GENERATION_RECOVERY_CONTEXT_V3.md)。
后者把真实原 Rust SQLite owner 提供的固定配置编码与 journal identity
送入原生上下文，再把原生输出送到首批检查点内核，分别与原 Rust 输出对照。
这些端到端**值计算**不授予 journal、permit、finality、Node 或生产 authority。
26 个原始 Rust 包保留、0 退役，9 项整链资格门维持 OPEN。

### 第三批：签名消息与非空 journal

[Release Finality V2](../../src/consensus/RELEASE_FINALITY_VOTE_TRANSCRIPT.md)
生成原始域和规范 JSON 签名消息，并保留整数与证书的拒绝次序。
[事件根计算](../../src/service_settlement/GENERATION_EVENT_ROOT_V2.md)
重放两份冷开后原 Rust SQLite 观测的六条实际已提交事件负载。
[原生同调用恢复值检查](../../src/service_settlement/GENERATION_RECOVERY_MATCH_V3.md)
无需 host 中间摘要，原生计算配置上下文与恢复检查点，只在全部匹配时发布。
这些内核不执行 journal 语义回放、实际事务 fencing 或 live finality 验证。

### 第四批：Borsh 解码、局部事件回放、严格签名验证

[八种 M12 事件解码](../../src/service_settlement/GENERATION_EVENT_CODEC_V2.md)
逐项对照锁定原 Rust Borsh，包括两份冷重开的真实日志。
[局部回放](../../src/service_settlement/GENERATION_REPLAY_LOCAL_V2.md)
用原始 `State::apply` 对照 BindJob、Failure 和 Cancel；由同一不可变事件
提供更新字段，保留拒绝次序。这不替代 SQLite 和其余五个事件阶段。
[M08 单票验证](../../src/consensus/RELEASE_FINALITY_VOTE_VERIFY.md) 原生
执行委员会成员/顺序、原签名消息和 strict Ed25519；两种后端各匹配
117 个原证书路径用例，并通过 14 个 ABI/副作用检查。不接受整份证书。

### 第五批：单阶段证书与 Prepare → Intent → BindJob

[单阶段证书](../../src/consensus/RELEASE_FINALITY_CERTIFICATE.md)在已校验的
委员会与上下文下，原生检查票数门槛、签名者严格顺序与每张签名。两种后端
对照 52 个原 Rust 用例，含 22/32 精确门槛和 32 票完整签名验证。
[M12 Prepare](../../src/service_settlement/GENERATION_REPLAY_PREPARE_V2.md)
和 [Intent](../../src/service_settlement/GENERATION_REPLAY_INTENT_V2.md)
保留原 State::apply 检查次序，用两份原 Rust 冷重开日志执行原生
Prepare → Intent → BindJob 候选，可重放但未接管持久 owner。委员会信任、
跨阶段签名证书与 Node 接线仍不在本批通过范围。

### 第六批：历史 Verified 与 Payment 候选回放

[Verified](../../src/service_settlement/GENERATION_REPLAY_VERIFIED_V2.md) 用锁定
原 Rust 状态逻辑对照已交付的型化证明记录；[Payment](../../src/service_settlement/GENERATION_REPLAY_PAYMENT_V2.md)
仅重放历史观察。现在八种事件已原生解码，七种具有 HIA 候选 reducer；
Settlement、原生持久事务 owner 和真实外部证明／付款路径都没有通过整链验收。
第五批首次合测恰逢本地验证分支切换，原 Cargo 隔离如预期拒绝变更，
随后在同一已冻结源码树完整重跑 7/7 通过。

### 第七批：八种候选回放与真实两阶段证书串联

[Settlement](../../src/service_settlement/GENERATION_REPLAY_SETTLEMENT_V2.md)
保留原状态拒绝次序，检查完整有界 operation roster 和原始结算线范围。
八种事件均有 native Borsh 解码和候选 reducer；真实同事务 SQLite
读写、完整状态 map、重放／提交故障切面仍需实装并单独证明。

[原生绑定](../../src/consensus/RELEASE_FINALITY_BINDINGS.md)计算原始上下文和
statement 摘要。用原始双阶段夹具先在 HIA 中派生摘要，再作为同一绑定
分别校验 availability 和 commit；原 Rust 对照为 view 1、4+4 签名。
篡改原始夹具中的 commit 签名会被拒绝，不产生成功输出。
测试编排不是原生 owner，不建立委员会信任或授予生产权限。

默认调试配置全工作区 Rust 测试因磁盘限制中止；无调试符号重跑仍在构建时
随云执行槽断线而中止。局部锁定原始 Rust 对照的结果与该全量基线分开记录。

### 第八批：原始日志的行、元数据、head 与委员会 ID

[M12 元数据与 head](../../src/service_settlement/GENERATION_JOURNAL_BOUNDARY_V2.md)
在两份冷重开和隔离测试副本上对照原 Rust 只读 load。
[行检查](../../src/service_settlement/GENERATION_JOURNAL_ROW_V2.md) 逐步同借用
校验原来六条提交的顺序、链根并接入原生 Borsh。没有宣称真实 SQLite
事务 owner 或原 fenced state readback 已被替代。
[M08 委员会 ID](../../src/consensus/RELEASE_FINALITY_COMMITTEE_IDENTITY.md)
原生导出规范策略及委员会摘要；两种后端各对照 274 个原 Rust 用例。
密钥严格准入、原始 JSON 与实际 Node 信任绑定仍需整合。

### 第九批：真实 SQLite 读事务与严格委员会密钥

[SQLite 原生读事务](../../platform/generation_sqlite_observation_v2/README.md)
使用固定 SQLite 和现有 HIA provider，在只读事务中检查原始 schema、
journal ID，读取元数据和可选的一行；真正 FINALIZE、COMMIT、CLOSE 后才发布。
保留 WAL 并发写入控制。仍不是完整日志快照或持久写入 owner。
[原生追加候选](../../src/service_settlement/GENERATION_JOURNAL_APPEND_V2.md)
对照六次原始 SQLite 提交，计算精确旧／新序号与事件根，不执行实际 CAS 或写入。

[M08 严格密钥准入](../../src/consensus/RELEASE_FINALITY_COMMITTEE_KEYS.md) 完成
完整定长 roster 的 Ed25519 非弱点和顺序检查，并以实际原始签名夹具串接原生
key gate、委员会 ID、上下文绑定与 availability/commit。不得将型化测试
串联解释为 production Node、完整原始 JSON 或持久 owner 已接通。

### 第十批：完整读快照、实测 CAS 与原始 JSON 叶对象

[读快照](../../platform/generation_sqlite_snapshot_v2/README.md) 在一个原生
SQLite 事务中读取全部排序事件，实测原始数据、WAL 并发、容量和拒绝边界。
测试把真实读取的值送入原生行哈希和 Borsh，不等于在持久 owner 内执行语义回放。
[私有追加 CAS](../../platform/generation_sqlite_append_v2/README.md) 执行真实
BEGIN IMMEDIATE、INSERT、CAS 和 COMMIT；原 Rust 冷重开对照了提交前回滚，
及实际 COMMIT 后没有成功输出的状态。禁止对 live DB 用该测试入口。

[原始委员会](../../src/consensus/RELEASE_FINALITY_COMMITTEE_JSON.md) 与
[上下文 / statement](../../src/consensus/RELEASE_FINALITY_SUBJECT_JSON.md)
直接接收原始规范 JSON 叶对象，不标准化或接受未知 shape；本地拒绝码
不冒充原 Rust 全部错误类别。证书完整原始输入和两阶段 owner 仍须独立验收。

### 第十一批：从原始证书到原生验证，同事务日志准入

[证书解析](../../src/consensus/RELEASE_FINALITY_CERTIFICATE_JSON.md) 和
[原始外层](../../src/consensus/RELEASE_FINALITY_BUNDLE_SPANS.md) 将真实原始
三份输入送过原生叶解析、绑定与两个签名阶段，再与原 Rust 对照；拒绝
改签名、改变独立 context 和异常外层。测试中的载体只搬运原生输出与精确输入，
不决定业务结果。不宣称已经成为一个原生 Node owner。
合测首次跨 manifest 编辑时，编译器正确拒绝变化；以隔离冻结树重测。

[同事务哈希检查](../../platform/generation_sqlite_snapshot_checked_v2/README.md)
与 [Borsh 准入](../../platform/generation_sqlite_snapshot_admitted_v2/README.md)
在实际 SQLite BLOB 尚未推进到下一行时验证；重新计算合法根但损坏的 Borsh
也会拒绝。 [检查后写入](../../platform/generation_sqlite_checked_append_v2/README.md)
在任何实际写动作前原生检查 Borsh 和链根，再走私有真实 CAS 的原 Rust 冷重开
对照。原始全部语义状态归属和 live Node 路径仍未被替换。

### 第十二批：原生语义前缀、真正文件检查与原子委员会

[原生三事件回放](../../src/service_settlement/GENERATION_NATIVE_PREFIX_V2.md) 在同一个
HIA 调用里以原生前序结果驱动 Prepare → Intent → BindJob；真实 SQLite 快照
直接喂给该调用。Borsh 合法且重新计算正确根但记录 ID 错误仍在语义阶段拒绝。
[本地索引](../../src/service_settlement/GENERATION_REPLAY_IDENTITY_INDEX_V2.md)
对照 Rust BTreeMap 达到 4,096 记录和 8,192 operation 的有限容量，不宣称服务预算。

[文件预检](../../platform/generation_sqlite_path_preflight_v2/README.md) 和
[读入串接](../../platform/generation_sqlite_snapshot_fenced_v2/README.md)
在实际打开 SQLite 之前原生检查四个同路径条目；不能证明 lstat/open 间竞争免疫。
[原子委员会](../../src/consensus/RELEASE_FINALITY_COMMITTEE_OWNER.md) 在一条 HIA
调用里完成原始解析、严格密钥、门槛和原始摘要。
[证书帧](../../src/consensus/RELEASE_FINALITY_PHASE_ASSEMBLE.md) 由原生生成，原始链路
对照 Rust 并通过两阶段签名；整个 release owner 和 Node 接入仍未替换。

### 第十三批：原始双阶段分区、后缀回放与检查后写入

[原始准备](../../src/consensus/RELEASE_FINALITY_RAW_PREPARE.md) 一次原生调用
解析原始输入并产出唯一帧；[双阶段验证](../../src/consensus/RELEASE_FINALITY_PAIR.md)
在同一组固定参数下原子验证两阶段。完整单体超过钉住编译器的 128 函数限制，
因此这是两次原生调用，不是单体 owner。没有把证明或信任检查交给测试宿主。

[原生后缀](../../src/service_settlement/GENERATION_NATIVE_SUFFIX_V2.md) 用前序
原生结果驱动 Verified → Settlement → Payment；成功与拒绝样例对照
原有 State::apply，尚未接入外部支付、证明或持久状态 owner。
[检查后原子写入](../../platform/generation_sqlite_fenced_append_v2/README.md)
在四项路径检查后才启动真实 SQLite 写入，并对照原 Rust 冷重开。
现有预检不保证跨 lstat/open 的竞争免疫。

### 第十四批：真实 Node 公开接口对照、同一 SQLite 事务中的语义与新连接确认

[Node 公开接口差分](../../src/consensus/RELEASE_FINALITY_NODE_PUBLIC_DIFFERENTIAL.md)
调用原 Node 库的真实公开入口，对照完整的 402 字节结果事实；不是新增 CLI
或把 HIA 切到生产 Node。
[原生生命周期](../../src/service_settlement/GENERATION_NATIVE_LIFECYCLE_V2.md)
单次 HIA 调用对照六事件 Rust 状态机。前三个事件来自原始冷重开数据库，后三个
来自受控测试输入，未授予证明、付款或生产权限。

[同事务语义回放](../../platform/generation_sqlite_semantic_prefix_v2/README.md)
在原 SQLite 有序语句完成但尚未释放时回放三个原始事件；合法 Borsh 和根无法
绕过语义检查；候选结果只在真实关闭后发布。
[独立冷读确认](../../platform/generation_sqlite_reopen_append_v2/README.md)
在写连接关闭后由新 SQLite 只读连接确认身份、配置、序号和根；拒绝发布不等于
回滚已持久化的提交，恢复和生产接入仍未证明。

### 第十五批：原子公开结果、双记录路由和只读对账

[原子公开结果](../../src/consensus/RELEASE_FINALITY_PUBLIC_RESULT.md)
由 HIA 重新派生绑定摘要，两阶段通过后才原子发布 402 字节结果，
精确对照原 Node。没有输出信任或生产权限。
[双记录路由](../../src/service_settlement/GENERATION_TWO_RECORD_ROUTE_V2.md)
以原生解码、索引和 Bind 处理在限定有序历史里交错执行两记录；
对照原 Rust 的全局 ID、任务、operation 冲突与记录内拒绝策略，
不宣称一般多记录状态 owner。

[中断后只读对账](../../platform/generation_sqlite_reconcile_append_v2/README.md)
使用新连接检查指定配置、身份和预期 head。只能确认当前 head 是否精确匹配，
不能证明较早写入从未发生，也不授予再次写入许可。
同事务语义拒绝额外封存继续状态，重复调用不能读出被拒绝的原始快照。

SQLite 写入测试载体现在每次在独立进程按摘要校验、封存并加载唯一指定的后端。
不同后端不复用同进程 `/proc/self/fd` 加载路径，这一变化不修改原生写状态机。

### 第十六批：原始终局输入直接生成原生交接帧

[原始交接帧](../../src/consensus/RELEASE_FINALITY_RAW_CAPSULE.md) 从原始
bundle、committee、context 生成完整原生公开结果输入，不经宿主解释或拼接
任何主题字段。旧准备 ABI 仍按原字节输出；第二阶段核验两阶段证书，并与原
Node 库 402 字节结果一致。仍是两个原生分区，不是已接管生产 Node 的证据。

### 第十七批：单个私有终局调用、满委员会和双记录全局语义

[私有链接桥](../../platform/release_finality_shadow/README.md) 把两段 HIA 机器码
收在同一验证 ELF 里，只向测试宿主提供一个调用。C 桥只搬运和分配检查，
不执行签名验证或授予任何权限；生产 Node、精确错误顺序和 API 兼容未迁移。
新增 32 成员、两阶段各 32 签名及门槛 22 的原始 Rust 公共接口对照，两后端
验证最大合法 commit view 和 402 字节输出，并拒绝不足、重复或损坏签名。

[双记录原生语义](../../src/service_settlement/GENERATION_TWO_RECORD_PREFIX_V2.md)
由原有 Rust 冷重开事件构造两记录受测顺序，检查全局 Anchor、两组时钟/截止、
资金、共享 operation、记录及任务约束。它不覆盖一般多记录、原子持久
owner 或生产接入。

### 第十八批：真实 SQLite 双记录语义与原始终局输入上界

[真实 SQLite 双记录语义](../../platform/generation_sqlite_two_record_prefix_v2/README.md)
在实际有序查询已结束、事务仍持有时完成六事件原生语义回放。先前原 Rust
状态机独立验证相同序列；测试持久化使用原 SQLite schema 和行哈希规则，
不声称六行由原生产 API 写入。候选只在实际读 COMMIT 与 CLOSE 后发布；
WAL 并发写者和合法结构但语义错误的行也经过拒绝控制。

[原始终局输入上界](../../src/consensus/RELEASE_FINALITY_RAW_CAPACITY.md)
钉住现有语法的最大有效帧 31,047 字节，带实际双阶段签名的见证已对照原 Rust。
不把这个上界偷换成任意无效原始输入的错误或错误顺序相同。

### 第十九批：原始终局输入错误顺序和交错验证/结算

[输入顺序](../../src/consensus/RELEASE_FINALITY_LOAD_PRECEDENCE.md) 对照原 Rust
公开入口，原生按三个独立输入的顺序区分受证的 Size、Canonical 和 Unknown。
超出受证的数字、转义或序列化范围不误报拒绝类型。实际单输入 2 MiB 边界由
支持该物理长度的 pinned Selfhost 复验，不能把较小 Direct ABI 当成相同覆盖。

[双记录 Verified / Settlement](../../src/service_settlement/GENERATION_TWO_RECORD_VERIFIED_SETTLEMENT_V2.md)
同一 HIA 调用处理两条记录的交错验证和结算，原 Rust 对照共享 operation、
全局 anchor、时钟与状态绑定。证明结论是合成的受控输入，未执行证明验证、
真实付款、持久化或生产切换。

### 第二十批：双记录付款语义和真实两行原子提交

[原生付款语义](../../src/service_settlement/GENERATION_TWO_RECORD_PAYMENT_V2.md)
在同一原生生命周期内交错核验两条 Payment，检查全局 anchor、operation 和
付款绑定。受控测试结论不是实际付款、外部证明验证或生产权限。

[两行原子提交](../../platform/generation_sqlite_batch_append_v2/README.md)
在同一 SQLite 写连接中执行两次 INSERT、一次旧 head 比较后更新和一次 COMMIT。
独立读连接在提交前只看到旧 head，实际提交中断和冷重开由原 Rust 对照。
范围仅为实测两行及其 Borsh/链根约束，不宣称一般语义写 owner。

### 第二十一批：终局语义拒绝的原始错误分类

[语义拒绝](../../src/consensus/RELEASE_FINALITY_SEMANTIC_REFUSAL.md) 在同一原始
字节先通过原生输入顺序检查时，只对已受证的委员会、上下文和声明错误给出
原 Rust 类别，歧义显式返回 Unknown。这个阶段接受不代表验签通过，
也不构成生产接口的完整兼容。

### 第二十二批：两事件冷重开与先验 availability 的拒绝顺序

[批量提交冷确认](../../platform/generation_sqlite_batch_reopen_v2/README.md)
先完成两行写事务并关闭，再用独立 SQLite 只读连接验证身份、配置、序号和根，
只在新连接关闭后发布成功。提交后中断不给出假成功，当前 head 被合法推进
也不能确认旧预期；实测用原 Rust 冷重开对照。

[先验 availability](../../platform/release_finality_availability_shadow/README.md)
用真实 HIA 阶段先验 availability 签名，可保留原 Rust 在已覆盖的复合错误中
先报签名失败的顺序，不被后续畸形 commit 内容遮蔽。非对象 commit 等未受证输入
仍返回 Unknown，前缀通过不是整份证书通过。

### 第二十三批：原 Node 重组发布事件的有序核对

[发布事件](../../src/node/REORG_PUBLICATION_EVENTS.md) 使用原 Rust 实际事务
检查时捕获的非创世 fork 行，原生对照序号、类型、区块哈希、行数和顺序。
只改变测试预期来触发原事务查询拒绝，不修改认证的读范围；原用例独立验证
冷重开。HIA 对照当前在进程外，并未注册为生产事务的否决或发布权限。

### 第二十四批：真实测试重组事务提交前的原生接受和否决

[事务内实测](../../tests/REORG_PUBLICATION_EVENTS_LIVE.md) 将同一原生比较器接到
一次性的原 Node 测试构建，在实际重组事务提交前取回绑定结果。匹配时原事务
提交；不匹配时原事务回滚，并由独立冷读核对所有持久状态。提交前钩子仅在
测试构建存在，生产环境和原文件未修改。
