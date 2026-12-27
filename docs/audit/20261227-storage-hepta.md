# Cell 权重分发与 Hepta 接入审计（2026-12-27）

## 基线与结论

本记录属于[唯一开发计划](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。
交付基线是远端 PR #1119 的 V12 `70363956`。首批逐读和 Python 执行在本地未发布
V13 `6e783177b8915b060792d0016b2c1d700b6d6bdc`；父审计确认两者存储源码相同，
随后相关 Python 命令在 V12 重跑。Hepta 相关远端源码固定为
`beab161a409ec0c621d016065c632a7af905cae3`。

**BT 式 Cell 分发的基础组件已经实现，公开去中心化存储服务和普通 Hepta 自动
进化闭环仍未完成验收。** 应保留内容寻址、完整闭包、累计预算、取消、版本保留
和受限加载组件，优先完成实际 owner 组合和独立节点实验。
当前 Chain/Hepta 配对的两个原互操作 targets 实跑 **23 项通过**，但原三-target
24 项组合因 Hepta 当前 owner 缺持久 Revoke 方法而编译失败；完整接入尚未闭合。

## 已实现组件

| 能力 | 源码 | 边界 |
| --- | --- | --- |
| TCM1 与 CAS | [manifest](../../trillionnium/crates/trnm-data-availability/src/cell/manifest.rs)、[store](../../trillionnium/crates/trnm-data-availability/src/cell/store.rs) | 实际 chunk 和完整 payload 检查。 |
| TCX1 delta | [delta](../../trillionnium/crates/trnm-data-availability/src/cell/delta.rs) | 固定 base、完整 target，最终检查整个目标。 |
| 完整模型/环境 | [version](../../trillionnium/crates/trnm-data-availability/src/cell/version.rs) | 完整成员集合与 loader context；Cell 集合不自动定义可执行模型。 |
| BEP52 V1 | [binding](../../trillionnium/crates/trnm-data-availability/src/cell/bep52.rs)、[peer](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs) | 真实 TCP/BEP10/BEP9；16 KiB chunk，单对象最多 256 MiB。 |
| storage V2 | [mapping](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs) | 16 KiB 传输叶子映射到独立检查的 TCM1 storage chunk。 |
| 并行传输 | [parallel](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs)、[window](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/window.rs) | 每 peer 窗口最多 64，最多 8 peers，payload staging 最多 8 × 4 MiB；其他 buffers/SQLite 另计。 |
| complete release V2 | [release](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs) | 全部 model/environment 总和最多 16 GiB、4096 storage chunks，成员/重试/读回共享预算。 |
| content V3 | [content](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs) | 完整内容绑定和 Linux sealed 验证，显式库入口。 |
| DHT | [lookup](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup.rs) | IPv4 只读，最多 8 queries、32 peer hints；无 announce、持久路由表或自动拨号。 |
| 普通 CLI | [trnm-cell](../../trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs) | 显式 experimental `fetch-bep52-release`；seed/lookup 仍是库 API，不自动选择 V3/member scheduler。 |
| RAM/加载 | [working set](../../trillionnium/crates/trnm-data-availability/src/cell/residency/working_set.rs)、[sealed](../../trillionnium/crates/trnm-data-availability/src/cell/residency/sealed_loader.rs) | 预取容量准入、热读、非可执行 sealed 文件；选择/设备/FinalUse 由实际 owner 完成。 |
| 保留/恢复 | [TCA3](../../trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs)、[RS(6,4)](../../trillionnium/crates/trnm-data-availability/src/cell/erasure.rs) | 已有职责、共享对象保护和重建；付款、独立故障域、已执行修复另需证据。 |

规范见 [BEP52 map](../development/specs/pon/CELL_BEP52_PEER_V1.md) 和
[网络验收](../development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)。
不同 profile 必须显式选择，后续检查和上限不能追溯赋给旧入口。

N 个参数、每参数 b bits 的名义权重字节为 `N × b / 8`，另加全部依赖。700 亿
参数、4 bit 编码仅权重约 35 GB，超过当前完整 release 的 16 GiB。网络总容量
不会自动扩大单 release；扩展需一起验证 metadata、member/chunk、完整读回、
临时空间、设备和并发预算。

## 一致性与资源控制

binding 要求独立 manifest/context，mapping import 另要求独立 mapping pin；
release 构造逐项比较完整 canonical membership。magnet、DHT endpoint、peer ID、
bitfield 和完整下载只提供各自的内容/位置观察，不决定 CURRENT 或执行权限。
响应不能同时成为自身的可信期望值。

BEP52 定义文件树、16 KiB 叶子、piece layers 和 v2 标识；BEP9 metadata 仅发送
info dictionary；BEP10 extension IDs 由接收方宣告。受限 Cell profile 保持实际
传输检查与模型权限分离。依据：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、
[BEP9](https://www.bittorrent.org/beps/bep_0009.html)、
[BEP10](https://www.bittorrent.org/beps/bep_0010.html)。

Session 保留同一绝对 deadline、累计 socket bytes/messages、connection attempts、
DHT transaction IDs 和 latched cancellation。frame 长度及剩余字节预算在 body
分配前检查；TCP 分片不重新开始 request deadline。失败完整读回计费且限次。
cooperative deadline 尚不等于内核 CPU/RSS/PID reservation。

缓存命中仍须实际读回。`ValidatedLoaderInputs` 只缓存不可变 metadata 在精确
owner input 下的判断，未缓存 payload 可用性或 live authorization；穷举字段
比较使新增字段触发编译期复查。

## Hepta 接入和历史证据

[selected source bridge](../../integrations/hepta-selected-cell-source-v1/src/source_owner.rs)
使用真正的 `ArtifactOwnerCurrentReaderV1`、selection verifier 和
`RevalidatingCandidate`，把 descriptor 绑定至完整 content V3 传输。CURRENT 查询、
head 变化、取消、读回和 sealed 对象分别处理；源码明确这些观察不会使 CURRENT
与模型执行自动线性一致。

[current-source profile](../../integrations/hepta-selected-cell-current-source-v1/README.md)
位于默认 workspace 外。历史 24 个通过测试含真实 TCP reads、sealed descriptors、
head-change refusal、reopen 和 durable Revoke；仅绑定下列源码：

| 对象 | 历史源码/环境 |
| --- | --- |
| Chain | `fbd312511e40a0c3e647ef62260a0c2ba3a2b67b` |
| 原 bridge | `c8cdaf300e5d690c890e6811e90ad783f03c8763` |
| Hepta | `1bce98a6658fda4be816f29649c84c1b386a988e` |
| 环境 | Rust 1.96.0；Linux x86-64 GNU；lock 142 records |

[observation](../../integrations/hepta-selected-cell-current-source-v1/validation/current-source-observation.json)
记录 hosted CI、production activation、consensus authority、FinalUse authority 均为 false。
本轮 Hepta `beab161a...` 仍保留所需
[APIs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/lib.rs)
和[依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/Cargo.toml)，
但当前源码对和 lock 必须单独编译运行，不能沿用旧 24 项结果。

本轮进一步固定当前 Hepta 的三个实际路径依赖：`hepta-learning-artifacts`、
`hepta-types` 和 `third_party/getrandom-0.2.17`，并保留原 workspace manifest。
GitHub 固定提交的递归树共 165 个文件、1,393,184 bytes；逐 Git blob 核对后
材料化于与 Chain checkout 并列的隔离目录，没有修改 Hepta 工作仓库，也没有
把它伪装成 vendored stub。仅比较同名 API 不足以支持兼容性结论。

Rust 1.96.0 对当前配对执行 `cargo metadata --locked --offline --filter-platform
x86_64-unknown-linux-gnu` 已通过，解析出 **97 packages：7 个真实 path packages
和 90 个 registry packages**。90 个 Linux 可达 registry archives 均独立核对
lock checksum；最初缺少的 3 个 archive 通过 HeptaRuntime 从官方
`static.crates.io` 下载，限时/限字节，传输前后逐 SHA-256 校验。142-record lock
保持原字节，SHA-256 为
`2e1c07884d6af5e55b66aee3572c601a22ae5d8ae5406c349eea6baf66201fe2`。
首次离线 metadata 因缺 `cc 1.2.59` exit 101 的观察单独保留；依赖准备成功不
追溯改写首次失败，也不等于 native tests 通过。

### 当前配对的实际 native 结果

在上述锁和源码下，使用 Rust 1.96.0
`ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`、Linux x86-64，单 build job、
`CARGO_PROFILE_DEV_DEBUG=0`、`CARGO_PROFILE_TEST_DEBUG=0`、`CARGO_INCREMENTAL=0`，
所有命令保留 `--locked --offline` 和 `--test-threads=1`。资源配置只减少编译
产物和并发，没有改变任何源码或测试断言。638 个选中 Chain/Hepta 输入逐 Git
blob 校验，执行前后 SHA-256 一致。

| 实际执行 | 结果 | 解释 |
| --- | --- | --- |
| 原 `source_root_current`、`current_source`、`durable_revocation` 三个 targets | exit 101；160.622 s；编译失败 | `durable_revocation.rs` 三处 E0599：当前 `LearningArtifactOwnerService` 没有 `prepare_dataset_revocation` / `publish_dataset_revocation` 方法。 |
| 显式限定原 `source_root_current` 和 `current_source` 两个 targets | exit 0；26.327 s；22 + 1 = **23 tests PASS**；0 ignored，0 filtered | 验证实际 owner/CURRENT/完整内容传输/预算/重开，不能代替失败的持久 Revoke target。 |

三-target 失败输出 SHA-256：
`fad11c1b73b70af877cd774e1651517f2e2b1ff0fec688cc659790718a02e43d`。
两-target 通过输出 SHA-256：
`bf4543935d9a844ba0c6ac849522d4dd614677b8e033121efe0b1be60612d56c`。

本轮 23 项实际覆盖九个真实 TCP members、完整 readback 和精确 sealed 文件
descriptor，CURRENT 前进/回滚/读失败导致终止，取消不可恢复，缓存重试保留累计
reservation，以及 writer drop 后重新打开。source-root 二进制实际 22 项耗时
22.36 s，current-source 二进制实际 1 项耗时 0.79 s。签名者的定时撤销测试
通过，不等于 dataset artifact 的 durable Revoke 已通过。没有改写冻结 V1
测试、私有 Hepta 源码或历史 24 项记录。

### 持久 Revoke 缺口及真正的修复范围

先读取当前 Hepta 的
[AGENTS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/AGENTS.md)
和组件约束；本轮对 Hepta 仅作只读评估。当前
[dataset revocation 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/DATASET_REVOCATION.md)
及[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs)
明确：free function `prepare_dataset_revocation` 只在 registry clone 上生成
Revoke 候选；最多 256 个直接 targets 和 4096 registry records。它不写 source
outbox，不持久发布 witness，不 ACK，也不提供执行权限。`begin_drain_durable`
只是持久关闭服务准入，不能冒充 artifact 状态变为 Revoked。旧桥接测试本身
已经注明依赖另一份 reviewed Revoke candidate；这不是当前 API 的简单改名。

当前[owner service](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/owner_service.rs)
和[owner host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/owner_host.rs)
已经实现 ordinary/PFT publication 的真实 writer fence、纯预验证、Prepared →
PayloadDurable → RegistryDurable → WitnessDurable → Acknowledged、失败后的
recovery fence、原请求重试和实际文件读回。registry snapshot、独立 witness 文件
和有签名的 CURRENT head records 分别持久化；ACK 前再次打开独立 witness 并
核对 CURRENT、registry receipt 和 witness receipt。应保留这些基础，不能把
普通 Register transaction 直接当作持久 Revoke transaction。

需要在 Hepta 的实际 owner 中完成以下工程工作后，再以新精确 source pair 重跑：

1. **撤销准入。** 对真实 source notice、scope 和精确 dataset/support 关系验证，
   绑定当前 withdrawal frontier、artifact predecessor、request identity、当前
   writer lease 和时间。对 producer/evaluator 冲突、过期 lease、过时 head、
   drain、目标和记录上限，在首个 durable checkpoint 前整体拒绝。
2. **撤销专用事务。** 明确 Revoke 的持久 checkpoint/receipt 和同 operation ID
   重试语义；请求变化必须冲突。没有新权重 payload 的撤销不能伪造 admission
   或 Register payload 来绕过已有发布类型检查。
3. **多对象顺序。** 先持久化精确 successor registry 及目录，再在原 writer fence
   下重新检查 predecessor，持久化合法 witness 与 CURRENT head record。ACK
   必须实际读回并核对所有引用；两个文件的 fsync 不产生跨 source outbox 的
   分布式原子事务。
4. **崩溃和未知结果恢复。** 覆盖每次副作用完成而 checkpoint 尚未完成的窗口。
   重开后按原请求/原操作身份 reconciliate；有未决操作时阻止另一 operation
   越过 fence。丢失 source ACK 不得改操作 ID 重放副作用，也不能退款或把旧
   reservation 重置为新请求。
5. **消费者与未来准入。** 原 CURRENT reader 应读到真正的 Revoked registry，
   原已选 source owner 必须终止且保留预算；scoped withdrawal snapshot 还应
   阻止以后重新发布源自被撤销 dataset 的新 artifact。撤销不自动证明已有
   推理进程终止、训练数据完整追溯或物理删除，FinalUse 仍由真实执行 owner 管理。

闭合证据应包含多目标撤销、实际 writer drop/reopen、相同操作重试、变更请求
拒绝、每个持久阶段的故障恢复、两个独立对象不一致时拒绝 ACK，以及原 bridge
durable target 与另外 23 项的重新执行。当前只完成缺口定位和有限互操作验证，
没有用预览 shim、跳过断言或重新标记旧测试来声称修复完成。

[当前 requalification 状态](../../config/pon/cell-learning-private-current-requalification-v1.json)
中 `actual_model_execution_accepted`、`independent_control_accepted`、
`native_origin_authenticated` 仍为 false，qualification 为 `HOLD_NO_GO`。

## 本轮执行和验证入口

V12 的四个 Python 命令均在 `7036395693dc3d8512d6fe15b41281c0254c8afe` 执行，
未修改被测源码。

| 命令/检查 | 本轮 V12 观察 | 支持的范围 |
| --- | --- | --- |
| `bash scripts/project-preflight.sh` | PASS；26 packages | 项目边界/开发分支。 |
| 在 `scripts/experiments/cell_storage_window_v1` 执行 `python3 -B -m unittest discover -v` | 18 tests，0 failures，unittest 0.788 s | 合成 placement/demand 模型对照。 |
| `python3 -B scripts/ci/test_cell_storage_convergence_ci.py` | 27 tests，0 failures，unittest 3.140 s | CI/source contract。 |
| `python3 -B scripts/test_cell_adoption_readback.py` | exit 5；setUpClass error；0 tests | 本地 sparse checkout 未材料化 adoption fixture；环境失败。 |
| `python3 -B scripts/test_cell_learning_completion_join.py` | exit 5；setUpClass error；0 tests | 本地 sparse checkout 未材料化 completion fixture；环境失败。 |

原始输出 SHA-256 依次为：

- storage model：`8a6a0a358e368d8adf6b5e187066889b13be4f78a69eddbeb6af1ba489fa04d1`；
- storage CI contract：`cd4032a9838e9cc5bb2fbee002fc6844adc5056fc331ea827ec5122726b5d575`；
- adoption reader：`b7cb4924b9a8ac112463a2fafa52fec56705e3d11c0a24cb3be0c5157de06bc8`；
- completion reader：`ba4eb67968839aa2d518fbbbdb4c65db04dbf770c50946e3e6b3718d6fd0f6c4`。

两项 reader 未进入测试 body。本地未材料化的路径分别为
`evidence/cell-adoption-20261108/native-readbacks/fixture-manifest.json` 和
`evidence/cell-learning-completion-20261108/native-readbacks/fixture-manifest.json`。
本轮随后核实 `git ls-files -v` 对两者均标记 `S`，共享 source 的 sparse 规则
排除了 `/evidence/`；它们仍是固定 V12 提交跟踪的文件。父审计也从远端成功读取
manifest。因此初次失败是本地 checkout 材料化问题，**不能据此声称仓库删除
证据、公共 CI 断链或 reader 逻辑错误**。上述失败日志保留为环境观察；只有在
展开同一公开提交的原始 fixture 后的新执行才能计入 reader 验证结果。

仓库已有 [private evidence overlay](../../scripts/ci/stage_private_evidence_overlay.py)，
要求独立 private root、immutable plan 和原始 payload。这是另一个有条件的材料
读取路径，不能与公开提交中的 fixture 是否存在混为一谈。应记录实际使用的
来源，在隔离目录重放，或在真实当前 owner 生成并单独绑定新的工程 exports。
缺失时精确失败，不跳过为绿、不用合成 JSON 替换原 exports、不重标历史 raw。

首批 V13 亦为 18/27 tests 通过，两个 reader 在 setUpClass 失败；默认 PATH 的
rustup 调用 exit 127，未执行 Rust 测试。后来使用真实 Rust 1.95.0，对 V12 执行
`cargo test --manifest-path trillionnium/Cargo.toml --locked --offline -p trnm-data-availability --lib cell::bep52 -- --test-threads=1`。
该次 Cargo 在 124.673 s 后 exit 101：编译 `trnm-data-availability` 的测试二进制时
rustc 收到 SIGKILL，**未进入测试**。318 个选中 Rust/manifest/lock 文件的执行前后
hash 一致，输出 SHA-256 为
`fe7262b1fc82f79dd11d5c508870a07d19fd0dc5f8829019add75a2b614a0274`。
本机当时临时盘接近容量；没有可读取的 cgroup OOM 计数，不能把 SIGKILL 的确切
原因写成已证实的内存耗尽。此结果是构建未完成，既不是测试通过，也不是存储
断言失败；不能把 Python 通过数算作 native qualification。

随后将同一公开 V12 提交的 89 个原始 Git blobs（1,032,540 bytes）在隔离目录
材料化，逐项校验 Git blob 身份并在运行后复核不变。adoption reader **26/26
通过**（unittest 0.093 s，输出 SHA-256
`c63b73793448371268d560f76ffdca1043cfb97ca6f1efa0737a95caadb928f6`）。
completion reader 则在 setUpClass 精确拒绝，0 tests，输出 SHA-256
`90bfe8f23137f2933312169ae6fdc00091983ffd85d5d203a024aea3d170b096`。
此时原因已不是 sparse 缺件：历史 fixture 要求原 stdout
`dd87a08e99c8fd1f9d4aa3fff7032d71f8b429574cc8e590098af22245f4003e`，公开保留
日志为 135,708 bytes，SHA-256
`f5469040f3f54e4e65b62edf3224ca7e5c7e444ce20b8aa0f824ba2ec4214bdf`。
全部 export 文件自身 digest 正确，但 10 个原日志 capture offsets 不再匹配。
远端精确 V12 的 manifest/stdout blobs 与本地 Git 对象一致，排除了本地修改。

这是[私有当前 requalification 配置](../../config/pon/cell-learning-private-current-requalification-v1.json)
已经明确记录的 **historical refusal preserved**：公开日志经过隐私路径清理，
历史不可变断言没有被重标。不能将其描述为新的未知损坏，也不能反向恢复隐私
或改旧 digest 使历史测试通过。现有
[finality workflow](../../.github/workflows/release-finality-reference.yml) 直接调用
该 reader；公开 checkout 上这一历史验收入口不可计为通过。私有新 capture、
私有原件 overlay 与公共原 gate 必须分别保留身份和结果。

18 项存储模型不含真实 operators 或 WAN 时间；其
[说明](../../scripts/experiments/cell_storage_window_v1/README.md) 标记零 live
operators、零 operator hours。请求节省是有限模型观察，queueing、RTT、实际编解码
和跨地域负载需要实测。

## 架构和吞吐方向

完整版本的不可变依赖闭包记为 `C(v)`，节点当次验证可读集合为 `P(i)`。网络恢复
至少要求 `C(v) ⊆ union P(i)`；k-of-n erasure 下每个所需块还需足够正确、当次
可读 shares。故障后应重查，endpoint 或 key 数量不等于独立故障域。

1. 版本目录保存完整 model/environment/loader closure、successor 和授权 selection。
2. 存储服务按 digest 和 public/private policy 访问 peers。权重留在链外，传输与
   内容和版本授权分离。
3. 保留/修复 owner 持久化 lease、付款方、故障域、repair budget 和结果；GC
   保护 current、rollback、pending 及其他未退休职责引用的共享对象。
4. Hepta owner cold-fetch 必需闭包，完成 RAM/device、sealed bytes、CURRENT、
   revocation 和 FinalUse 检查，再执行真实下一任务。热推理使用已准入工作集。

Cell 互换需要架构、维度、dtype、量化、router、tokenizer、位置编码和 ABI 相容。
Cell 更新收益来自精确字节复用和局部传输；变化 chunk 比例必须测量。

每 peer 在途窗口 w 个 16 KiB blocks、p 个活跃 peers、RTT r 时，理想窗口上界
为 `p × w × 16 KiB / r`。r=50 ms、w=1、p=1 时约 0.3125 MiB/s；w=64 的
单 peer 约 20 MiB/s，p=8 约 160 MiB/s。这是预算算术示例，不是项目 benchmark。
共享上行、验证 CPU、SQLite writer、读放大和重传可能形成更低瓶颈。

以同一 workload、budget 和 deadline 比较既有 window、parallel、ready batching、
service quantum、idle wait 和 member schedule。测量 cold/warm/reopen 成功率与
p50/p95/p99、payload/socket bytes、完整读回/repair 成本、CPU/RSS、慢 peer
队列影响，以及每秒真实下一任务成功数。失败、取消、NoUpdate、未知结果保留在
分母。优先收敛已存在的实现入口，避免新增语义重叠的选择而无实际性能对照。

## 闭合顺序

| 优先级 | 剩余项 | 完成条件 |
| --- | --- | --- |
| P0 | 当前 selected-source 持久撤销 | 当前 23 项通过；补齐真实 Hepta owner durable Revoke，再以新精确配对执行原完整 24 项和故障恢复。 |
| P0 | 普通下一任务闭环 | 独立来源完整获取 → 实际 loader/device → 当前权限 → 真实任务；恢复无重复效果。 |
| 本轮已复验 | reader 材料化 | adoption 26 项通过；completion 明确保持历史脱敏日志拒绝。原 sparse 环境失败与历史公开 gate 限制分别记录。 |
| P1 | 存储服务 owner | 启停、accept loop、export、peer budget、续租、quota、取消、crash recovery 真实组合。 |
| P1 | 独立可用性 | 原 PN5 至少三个独立管理员故障域和至少 72 h，覆盖 loss/churn/corruption/repair/renewal/restart/flash crowd。 |
| P1 | 更大完整模型 | 固定依赖和容量预算；超过 16 GiB 用显式新 profile，验证 metadata/临时空间。 |
| P1 | 保留和付费修复 | 真实资金、续期、repair readback、未知效果 reconciliation、无误删。 |
| P2 | profile 收敛 | 对照后选维护成本低的默认路径，保留旧 namespace、上限和执行身份。 |

存储、模型收益、共识和执行权限分别验收；本轮有限通过结果只支持上述明确范围。
