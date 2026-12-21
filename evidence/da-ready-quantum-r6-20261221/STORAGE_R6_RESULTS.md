# Trillionnium-Chain Storage R6：固定 Q1 / Q64 服务量子与完整 ABBA 证据

## 结论与证据等级

本轮实现并验证了一个显式可选的服务策略：每个 peer 每轮最多执行 64 次原有非阻塞 `ActivePeer::step`。正常完整矩阵中，它确实让已验证的多个块在同轮末进入既有批量提交路径。Q64 两轮共发布 240 块，使用 208 个成功批次；Q1 两轮同为 240 块，使用 237 个成功批次。候选相对逐块提交少 32 个事务，相对本轮 Q1 少 29 个事务。**这是本地正常负载下的机制证据，稳定吞吐提升仍未建立。** [E1–E4]

预登记主条件为 32 MiB、两个并行 peer、源预算开启。六个对应重复的 B/A goodput 比值几何均值为 **1.2520284743**，但两个执行顺序的三次重复中位数比为 **0.7610539668**、**0.8432936915**，均不利于 Q64。不能只摘取前一个统计量宣称“提升 25.2%”。所有慢行、较快行以及未改动路径的波动均保留。R6 仍为明确调用的新 API，旧默认 API 与 R5 API 均维持 Q1。 [E1–E4]

已实现：八源文件候选、固定二值枚举、数据期服务计数和独立 schema。已验证：32 次限定测试执行、同源双 feature 编译/严格 Clippy、一次完整 ABBA 的 144/144 原始观察和独立旧入口三观察兼容集。源码论证覆盖调用次数界与原成功/错误契约；未完成统计稳健性、真实跨主机/全模型、崩溃断电、全项目工程资格。 [E1,E5–E8]

## 1. 固定源码与最小改动

基线为已发布的 R5 `887803518ebaaad11256c34332beb5f4241e83ee`，独立 checkout 为 `/home/qq/chain-storage-r6-service-quantum-4dcd2e25/repo`。准确来源 fetch 后，数据可用性 crate 的 258 个文件先与冻结 R5 逐字比对，再叠加本候选。执行时源码身份为“该提交 + 八源文件 patch + 唯一计划准备条目”，不能将运行未提交 overlay 写成当时已发布的提交。运行前后 3,412 个实际物化条目一致，42,772 个 sparse 缺省条目未在本工作区验证。 [E5,E6]

| 源文件（相对 `trillionnium/crates/trnm-data-availability/`） | 改动用途 |
|---|---|
| `src/cell.rs`、`src/cell/bep52_storage.rs` | 导出新显式 API、枚举和诊断 report |
| `src/cell/bep52_storage/peer.rs` | 两值服务策略、checked 计数类型与公共调用分派 |
| `src/cell/bep52_storage/peer/parallel.rs` | 有界重复原 step；既有轮末批提交边界保持 |
| `src/cell/bep52_storage/peer/tests/window.rs` | 注册正常功能测试模块 |
| `src/cell/bep52_storage/peer/tests/window/service_quantum_positive.rs` | 新正常成功、合法控制帧、容量拒绝回归 |
| `examples/parallel_throughput_observer.rs` | 新调用入口、实际服务/批次计数报告 |
| `examples/parallel_throughput_observer/selection.rs` | 固定 Q1/Q64 选择与原矩阵兼容约束 |

`ActivePeer::step` 本身以及 store/cache_wal/staging、请求窗口、原缓冲、Owner、验证、FULL/checkpoint 均未改写。Q 是 **step 调用次数**，不是帧数、请求数或完成块数；一次 step 可能只推进一个已有读写游标的一部分。仅有 `SingleStep` 和 `UpTo64Steps` 两种选择，没有结果出现后的 Q 搜索。 [E6–E8]

| 身份 | SHA256 |
|---|---|
| 八源文件格式后 patch，39,181 B | `8c206f6b964a54be21c08e1897ad593c2efff61aea405c207ad4b46a310f07f3` |
| 执行全 patch（含计划），45,498 B | `7e373d2d3a21ed1c65ae7fd63f9ca868f1f5145fb31210353e7edf9222d8b147` |
| 执行源 manifest | `65612254bea8bad712cbe2a5f7219f0aa483b1508a096371b4bcf0989f048ab3` |
| default binary，4,238,200 B | `73c3fa98fdf0837a4ff35decfd33b810a7e460c5867edd9c537e2c65632aa63c` |
| normal-phase binary，4,515,760 B | `5a5f1be407a027826561727a1e95e954c01fa5198328b237dc190e6f9553fc83` |
| v2 预登记 | `6f00d27660c728d574d2fb5e72d33ed70cd1db1eb1bfedbcd011c8871b7d7a5a` |

## 2. 有界性、数据与持久化语义

每个 peer 的原 assign 仍在量子循环外，一次轮转最多调用 Q 次原 step。遇到无进展、原完整块或原错误立即结束当前 peer 服务；每一步仍检查原绝对 deadline 和原 Owner。原全轮结束后才调用原 ready-set 批量存储。没有等待凑批、额外 payload 副本、新工作线程、载荷队列或跨轮积压批次。最多 P≤8 个 peer 时，一轮至多 8Q≤512 次 step；这仅是调用次数界，不是 wall-time 延迟保证。 [E6–E8]

对非空数据期的服务调用数 C、peer 服务轮数 R、实际最大每轮调用数 D，检查 `R ≤ C ≤ QR`、`1 ≤ D ≤ Q`、`D + R − 1 ≤ C ≤ DR`。Q1 必有 C=R、D=1。checked 总计溢出采用 sticky incomplete，不能把溢出伪装成有效零；诊断变化不会新增业务错误。成功新发布 N 块、K 批、最大批 L、P 个 peer 满足 `ceil(N/P) ≤ K ≤ N`、`1 ≤ L ≤ P`、`L + K − 1 ≤ N ≤ LK`。P=1 强制 K=N、L=1。所有 96 条并行观察都逐行验证这些界。 [E2,E3,E7]

成功返回继续要求相同块验证、binding 校验、Owner 计费与最终 ordered readback；原已验证 buffer 被借用传入既有最多八块批量 API。原 writer permit、WAL TRUNCATE checkpoint、BEGIN IMMEDIATE、FULL commit 和提交后检查均保留。只有批量存储成功后才更新 missing/assigned/信用；存储错误终止新调用，已有成功提交仍保留。原接口存在 commit 之后的检查错误，因此不能声称所有 Err 均无写入。相同 Owner 不退款、不自动续额；暖缓存再进入不会凭空恢复已用额度。 [E6–E8]

Q64 会改变 peer 轮转时机、原 step 的实际次数、哪些块同时 ready，以及原错误/期限触发的时序；这里没有宣称与 Q1 的执行 trace 完全相同。成功字节与持久化契约的正常路径检查、合法控制帧检查和容量拒绝检查，不能替代任意故障组合的形式化证明。 [E5–E8]

## 3. 门、矩阵与不变预算

Rust 1.95.0、locked/offline graph；独立 target；构建/功能门使用两 job、CPUQuota 200%、MemoryMax 6 GiB、nice 10。正式 native 对照没有附加 CPU 配额或降优先级。32 次测试执行来自 20 个独立测试名：新四项 default/feature 各一次；R5 两项各一次；selector 六项各一次；原 Collector/clock 七项及合法并行组合一项。包括正常一/二 peer、持久缓存重开、同 Owner 暖缓存再进入、合法 choke/unchoke、逆序有效回复、窗口 1/16/64、有效输入下容量拒绝保留既有提交，以及计数溢出功能检查。双 feature 的 lib/tests/example 严格 Clippy、release build、fmt、diff-check、preflight 均通过。门有原 stdout/stderr 和准确 argv；限定门不能升级为全仓测试。 [E5,E6]

四轮固定为 A1(Q1)→B1(Q64)→B2(Q64)→A2(Q1)。每轮 2 个 payload（8/32 MiB）×3 个 mode（window、并行 1 peer、并行 2 peer）×2 个源预算 arm×3 次重复=36 观察、42 原始行。四轮总计 144 观察、168 行、16 条 source_final（32 个 arm 状态）。两臂均使用同一 default binary 和同一新计数入口；A 不是旧逐块发布 API。window 模式保持原路径，量子和 batch 字段为不适用。没有新增 warmup、额外重复或结果后的筛选。 [E1–E4]

原数值保持：每源 Owner 线程 CPU 上限 10 s、payload deadline 500 s、请求超时 5 s、代理单向注入 10 ms、原窗口 64、原读/哈希/网络/连接预算和 no-progress sleep 1 ms。每 payload 下 peer/arm 的源 Owner 跨模式、重复、连接累计；三次重复不是三个独立 Owner 实验。每臂只有两次预登记的独立完整 invocation。 [E1,E2]

## 4. 全量实际计数

| 调用 | Q | 并行观察 | 新发布块 | 成功批次 | 多成员批出现的观察 | step 调用 C | peer 服务轮 R | 最大 D |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 1 | 24 | 120 | 119 | 1 | 106,305 | 106,305 | 1 |
| B1 | 64 | 24 | 120 | 101 | 9 | 84,674 | 14,989 | 64 |
| B2 | 64 | 24 | 120 | 107 | 7 | 84,890 | 15,155 | 64 |
| A2 | 1 | 24 | 120 | 118 | 2 | 107,975 | 107,975 | 1 |

Q1 合计 C=214,280、R=214,280；Q64 合计 C=169,564、R=30,144。Q64 实际进入了最多 64 次调用的分支，且 16/48 个并行观察形成至少一个多成员批；Q1 也有 3/48 个。所有 P1 条件仍为单块批，符合理论界。`N−K` 是相对逐块提交省下的成功块事务数，不能解释成 fsync 次数、节省的毫秒数或端到端吞吐增益。 [E1–E3]

## 5. 全部 12 条件与主条件的分歧

下表为各 invocation 三次重复的 goodput 中位数，单位 MiB/s；两个顺序比依次为 B1/A1、B2/A2。GM 是预登记六个同条件同 repeat 比值的几何均值，全部为描述值。`window` 是未改动对照路径，Q 不适用；不能把其跨 invocation 差值归因于量子。 [E1–E4]

| MiB | mode | 源预算 | A1 | B1 | B2 | A2 | 顺序比 1 | 顺序比 2 | 六配对 GM |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 8 | P1 | off | 6.537 | 9.159 | 17.335 | 18.878 | 1.400989 | 0.918237 | 1.286920 |
| 8 | P1 | on | 3.676 | 15.666 | 14.416 | 17.441 | 4.261346 | 0.826564 | 1.654945 |
| 8 | P2 | off | 3.062 | 11.205 | 15.113 | 17.431 | 3.659611 | 0.867014 | 1.883738 |
| 8 | P2 | on | 3.290 | 20.341 | 26.608 | 21.579 | 6.182793 | 1.233068 | 2.324793 |
| 8 | window（Q不适用） | off | 3.902 | 7.052 | 10.877 | 15.101 | 1.807417 | 0.720290 | 1.409909 |
| 8 | window（Q不适用） | on | 3.013 | 4.975 | 12.065 | 8.654 | 1.651277 | 1.394170 | 1.437734 |
| 32 | P1 | off | 7.866 | 12.171 | 15.032 | 13.866 | 1.547290 | 1.084063 | 1.296412 |
| 32 | P1 | on | 5.994 | 7.305 | 14.135 | 12.258 | 1.218707 | 1.153135 | 1.193313 |
| 32 | P2 | off | 12.818 | 12.432 | 18.032 | 18.159 | 0.969853 | 0.993016 | 1.001908 |
| 32 | P2 | on | 18.309 | 13.934 | 16.775 | 19.892 | 0.761054 | 0.843294 | 1.252028 |
| 32 | window（Q不适用） | off | 14.685 | 11.014 | 16.375 | 13.498 | 0.750044 | 1.213172 | 0.825780 |
| 32 | window（Q不适用） | on | 11.049 | 9.410 | 14.207 | 14.686 | 0.851652 | 0.967394 | 0.977745 |

主条件的全部 12 行如下；所有计时均进入统计。 [E1–E4]

| 调用 | repeat | 完整传输 s | goodput MiB/s | 成功批次 / 8块 | 最大批 | step C | 服务轮 R |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 11.722298 | 2.729840 | 8 / 8 | 1 | 8973 | 8973 |
| A1 | 1 | 1.736827 | 18.424401 | 8 / 8 | 1 | 9320 | 9320 |
| A1 | 2 | 1.747779 | 18.308955 | 8 / 8 | 1 | 8354 | 8354 |
| B1 | 0 | 2.611020 | 12.255744 | 5 / 8 | 2 | 5641 | 994 |
| B1 | 1 | 2.296524 | 13.934103 | 5 / 8 | 2 | 5641 | 1002 |
| B1 | 2 | 1.454716 | 21.997427 | 4 / 8 | 2 | 5601 | 978 |
| B2 | 0 | 1.425565 | 22.447246 | 4 / 8 | 2 | 5592 | 956 |
| B2 | 1 | 1.907631 | 16.774729 | 4 / 8 | 2 | 5616 | 986 |
| B2 | 2 | 2.000200 | 15.998401 | 8 / 8 | 1 | 5756 | 1113 |
| A2 | 0 | 1.387359 | 23.065414 | 8 / 8 | 1 | 9365 | 9365 |
| A2 | 1 | 1.608694 | 19.891918 | 8 / 8 | 1 | 8684 | 8684 |
| A2 | 2 | 2.301344 | 13.904917 | 8 / 8 | 1 | 9435 | 9435 |

A1/repeat0 的 11.722298 s 是原始成功观察，没有删除。其配对 B1/repeat0 为 2.611020 s，这个高比值影响几何均值；三次重复中位数不以相同方式响应该行。两种预登记摘要因此指向不同方向。主条件 Q64 为 48 块/30 事务，Q1 为 48 块/48 事务，且 Q64 的最后一个主条件观察仍是 8 个单块事务，说明不会保证每轮凑满。源线程 CPU 的六配对几何比为 0.9698088468；同样不能把该单组描述值提升为整体资源收益。 [E1–E4]

全进程耗时和 I/O 原始字段仅用于暴露环境差异：

| 调用 | 进程 wall s | user CPU s | system CPU s | ru_inblock | ru_oublock | major faults |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 185.264947 | 6.735946 | 4.020198 | 595056 | 2931272 | 12 |
| B1 | 96.281422 | 6.556435 | 3.831176 | 271384 | 2886808 | 3 |
| B2 | 53.799612 | 6.303736 | 3.624965 | 1056 | 2885696 | 0 |
| A2 | 55.758809 | 6.260180 | 3.569224 | 968 | 2919384 | 0 |

进程 wall 包含 fixture 创建、所有条件、清理等；wait4 的块 I/O 字段并非某行传输字节数，也不证明持久化完成时间。未改动 window 路径也有明显跨轮变化。由这些记录可确认本轮环境/顺序差异不可忽略；不能据此唯一归因为 OS 缓存、磁盘竞争或某个 fsync，也不能删除 A1 后重算成新预登记结论。 [E1–E4]

## 6. ext4 证据与被保留的 v1 失败

v1 外部探针从 native 进程启动即开始，最多 31 次扫描、每次最多 128 fd、100 ms 间隔、合作式 3 s 窗口。它观察到 source.sqlite 和相关 sidecars 位于 ext4，但未观察到 destination.sqlite：fixture 准备耗时 5.912479261 s，而探针实际 30 次/3.059276507 s 已结束。原 native 子进程 exit0、3/3 功能观察和旧九段统计都成功，但父环境证据门正确 exit1。v1 状态保持 `FAILED_NATIVE_COHORT_PRESERVED`，其完整 ABBA 启动数为零。这里是缺少位置证据，不是实际观察到位置错误；不能改 false 为 true。 [E9]

v2 仅修订父进程只读观测：读取已有 stdout 的第一条完整 preregistered_limits 控制行后启动相同 fd 窗口。stdout 前缀每次≤64 KiB、最多8次、总量≤524,288 B，100 ms 轮询；原 1100 s 外部 timeout 从 native 启动计时，从未重置。没有改子进程代码/stdout、加入同步屏障、读取 SQLite/权重 payload，或放宽原业务预算。先完成独立 root 静态复核，再执行一次 v2 兼容门与唯一完整 ABBA。四项 fake-clock 正常功能模型单独记录，不计入 32 次 Rust 测试或 native 矩阵。 [E10]

| v2 调用 | stdout 前缀读取次数 / 字节 | fd 扫描次数 | 双角色完整 | fixture 准备 s |
|---|---:|---:|---|---:|
| phase-compat | 1 / 5694 | 2 | True | 12.164128 |
| A1 | 1 / 4552 | 2 | True | 13.819199 |
| B1 | 1 / 4551 | 1 | True | 0.189413 |
| B2 | 1 / 4551 | 1 | True | 0.730376 |
| A2 | 1 / 4551 | 1 | True | 1.628459 |

五个 v2 进程均实际观察 source/destination 的打开路径落在各自显式 TMPDIR 下，设备 `259:2`、`st_dev=66306`、ext4；无探针错误。记录是父进程观察时刻，不是 native 发出 stdout 的时刻。位置证据采样每 invocation 的早期真实数据库角色，未声称逐行追踪每一个临时库。正常 FULL 代码与 ext4 打开路径证据，均不构成断电持久性证明。 [E1,E10]

## 7. 兼容、归档、命令与复查入口

v2 旧 normal-phase 入口单独执行 3 观察/6 行：6 个 publication parent、54 个互斥子段；253 项原 Owner/算术检查和 295 项子段/scope 检查通过。该 subset 没有并入 144 行性能矩阵。批量 API 仍可使用通用 Collector，但旧每 chunk 九段 publication bank 不覆盖批量路径；example 明确拒绝混用旧 phase flag 与新批/量子 flag，因此本轮不会把 batch 伪装成旧九段完整归因。v1 的同一三观察仅作功能算术复算，环境失败状态不变。 [E5,E9,E11]

四轮原始数据通过 6,724 项继承 Owner/算术检查和 3,299 项新增完整矩阵、服务/批次、来源与探针检查。本地从取回原始数据重算，九份 JSON 与远端结果逐字相同；没有再次运行任何 native 工作负载。完整 archive 在下载后核对整体 SHA、245 个文件的准确集合、每文件长度与 SHA，总文件字节数 9,689,181（不含 manifest）。native binary 未放入 archive，仍保留在记录的 ai395 路径，字节数与摘要固定。 [E2,E3,E12]

- Archive：`storage-r6-ready-quantum-evidence-20261221.tar.xz`，841,240 B，SHA256 `24dbf7bdca46759d8c918f81622c1a84692eff4574d673e56fdeab9aba54ae32`。
- Manifest：SHA256 `f7cfb46d08a82aa8315a281a0b23a855a6c229c749dfabb5d5295a189bf51fc7`。
- 最新 preflight：`/home/qq/chain-storage-r6-service-quantum-4dcd2e25/repo` 下 `bash scripts/project-preflight.sh`，PASS、26 packages、feature 分支、remote_policy_mutated=false；stdout SHA `467d6583b79a000b75cb368ef53ba1f4996727083d5204c3a6a2edda21da9815`。
- 原始矩阵命令：`artifacts/observer-default --matched-io-v2 --ready-quantum-v1 1` 或 `64`；准确 argv、TMPDIR、时窗和最终身份在每轮 summary/identity 中。
- 独立复算：`python3 independent_quantum_recompute_v2.py EXP_DIR SOURCE_MANIFEST OUT_DIR ORIGINAL_CHECKER`。
- 本地已执行复算入口：`run_local_verification.py`；结果在 `local-recomputation-v1/receipt.json`。
- 全144行平铺表：`all-observations.csv`；完整精度结果、全部条件和来源在 `compact-public-results.json`。

## 8. 剩余问题与实施边界

本轮闭合了“在原 Owner、验证和 FULL 语义下，普通接收器能否实际形成多成员批”这一限定机制缺口，也给出固定调度调用界和可审计计数。尚未闭合“稳定提高有效 goodput”“批量路径的实际 checkpoint/commit 归因”“跨主机、高并发、多种真实 Cell 布局与数据可用性”的问题。固定 Q64 没有获得稳定主条件收益，不应直接变成默认值或宣称全项目性能改进。 [E1–E8]

本轮不继续搜索 Q 或重复当前矩阵追逐较好数字。若后续再研究，首先应在单独预登记中明确要识别的因果量，保持并公开未改动控制路径的波动；需要批量提交成本归因时，应使用符合实际 batch 调用边界的新观察 schema，不能沿用旧 per-chunk 九段统计。生产启用、完整模型/共识吞吐、跨主机恢复与故障可靠性需要各自的真实来源、协议和实验，不能由本组件证据替代。

## 证据索引

下列路径相对解包后的 `evidence/`；外部辅助文件注明本交付目录。报告数字来自这些原始记录或列出的纯算术推导。

- [E1] `ext4-ready-quantum-abba-v2/{A1,B1,B2,A2}/native.stdout`、各自 `summary.json`、`identity-before.json`、`identity-after.json`、`actual-tempfile-paths.json`；包含所有 source_final。
- [E2] `ext4-ready-quantum-abba-v2/preregistration.json`、`input-original-independent-checker.py`；原预算与全部矩阵。
- [E3] `ext4-ready-quantum-abba-v2/independent-v1/summary.json` 及四份 `*-original.json`；`delivery-inputs/independent_quantum_recompute_v2.py`。
- [E4] 本交付目录 `all-observations.csv`、`compact-public-results.json`；全部来源均为 E1，无新增采样。
- [E5] `native-gates-v1/receipt.json`、15 项命令的原 stdout/stderr、`source-before-gates.json`；本交付目录 `native-test-log-inventory.json`。
- [E6] `apply-format-v1/`、`executed-source/`、`unchanged-contract-source/`、`delivery-inputs/formatted-source-v1.patch`；准备身份与源码实物。
- [E7] `delivery-inputs/DESIGN_AND_PROOF_OBLIGATIONS.md`、`TRANSITION_ARGUMENT.md`、`INTERPRETING_SERVICE_COUNTS.md`。
- [E8] `delivery-inputs/ROOT_STATIC_REVIEW_V1_ZH.md`、`ROOT_FORMATTED_STATIC_REVIEW_V1.json`；分别绑定未格式与最终格式候选，均不代替 native 证据。
- [E9] `ext4-ready-quantum-abba-v1/`、`failed-v1-functional-only-analysis/`、`delivery-inputs/failed-v1-diagnosis.json`。
- [E10] `delivery-inputs/OBSERVATION_V2_METHOD_NOTE.md`、`external-observation-driver-v2.patch`、`ROOT_OBSERVATION_V2_REVIEW.json`、`V2_POLICY_IDENTITY_REVIEW.json`、`check_external_trigger_model.py`、`external-trigger-model-result.json`。
- [E11] `ext4-ready-quantum-abba-v2/phase-compat/`；独立 subset，禁止混入完整矩阵。
- [E12] `final-freeze-receipt.json`、`MANIFEST.json`、`latest-project-preflight.stdout`；本交付目录 `local-archive-verification.json`、`local-recomputation-v1/receipt.json`。
