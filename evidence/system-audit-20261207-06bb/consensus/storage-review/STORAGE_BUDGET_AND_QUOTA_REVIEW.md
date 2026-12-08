# BEP52 预算补丁复核与原 4 项失败的环境归因

## 结论与边界

对 `budget-fix-and-controls.patch` 的复核没有发现预算返还、重新创建 owner、延长原截止时间、跳过完整内容校验或改变内容权威的路径。补丁有一项明确且合理的失败语义变化：已有供应 peer 获准接入时，连接预算耗尽只停止额外接入，允许已接入 peer 使用剩余的原始字节、消息和时间预算完成传输。没有已接入 peer 时，耗尽预算仍然拒绝连接。该变化应在变更说明中直接写明。

原始默认并发 `113 PASS / 4 FAIL` 不能用随后同时更换 TMPDIR 的串行 `117 PASS` 宣布闭合。本轮把两个变量分开，并抓取一次实际失败系统调用：rog 的 `/tmp` 为带 `usrquota` 的 tmpfs；当前单线程写入 fixture 就返回 **EDQUOT / errno 122**。换到独立 home TMPDIR 后，同一二进制在 1 线程、4 线程均通过四个原失败 selector；进一步保持 libtest 默认并发，全部 **117 PASS / 0 FAIL**。因此，这一轮默认并发测试 gate 已在明确记录的可用存储环境下通过，修复动作是为实验选择有可用用户配额的临时目录。

这些结果不证明所有并发问题都不存在，也不证明原历史日志中两条 `pinned chunks unavailable` 的底层 errno 一定相同。历史日志没有保存对应 session refusal 内容或系统调用；不补造历史观测。

## 固定对象

本节只覆盖 storage agent 的候选对象，不把它冒充主线或远端最新 BT 的原样执行：

| 对象 | 固定身份 |
|---|---|
| 候选源码基线 | `dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236` |
| 预算补丁 SHA256 | `4f0adfded5be36dd457c0cdd437d07bd51326f05fb377d84283c713d43dbc41e` |
| 原生构建 source manifest SHA256 | `9a50a82de330d97dc5c9859313bbdd60358ce7b78f3b89a522c081cd48c5cb97` |
| 复用测试二进制 SHA256 | `b3581526437c543ec29dcc9ca7f2dc909f14fa6aa849f674b7f0905bc8907a37` |
| 运行资源限制 | CPUQuota 200%，MemoryMax 8 GiB，nice 10 |
| 取回校验 | 25 份远端原始文件逐字节 SHA256 核对，3 份实际执行 stdin 脚本保存 |

二进制从 storage agent 已完成的构建目录复制到独立目录 `/home/qian-qi/chain-storage-concurrency-06bb`，复制前后核对 SHA256。没有重编译、编辑其 source/target、安装依赖、改动预算或改写断言。本次二进制重用的边界写在 registration 中。

## 预算补丁的具体审阅

下列行号对应 storage agent 的已打补丁源码；路径均以 `trillionnium/crates/trnm-data-availability/src/` 为前缀，具体文件字节受上述 source manifest 和补丁固定。

| 部位 | 源码定位 | 判断 |
|---|---|---|
| connection owner | `cell/bep52_peer.rs:112–138` | Session 本身不 Clone，usage 与 limits 为私有字段；构造新 reservation 不在本次补丁中发生。 |
| 原截止时间与取消 | `cell/bep52_peer.rs:189–200` | 取消会 latch；request deadline 仍为 `min(now + request_timeout, original_deadline)`。 |
| 连接计数 | `cell/bep52_peer.rs:203–216` | 新 helper 只提取原先同一比较式；connection 仍先检查 deadline、取消和剩余字节，再检查连接/DHT 共用预算，最后才计数。 |
| 新 admission 行为 | `cell/bep52_storage/peer/parallel.rs:148–158` | 只有 `!active.is_empty()` 且没有连接余量时 break；没有 active peer 时依然执行原 `connection()?`。 |
| 传输期检查 | `cell/bep52_storage/peer/parallel.rs:183–223` | admission 后和主循环继续检查原 deadline；收到原完整 chunk 后先校验，再带原 deadline 写 cache。 |
| 失败保留 | `cell/bep52_storage/peer/parallel.rs:234–239`；`cell/bep52_peer.rs:153–177` | peer/本地存储错误仍记录为 refusal；不退款，不把 refusal 自动等同作恶。 |
| 完成条件 | `cell/bep52_storage/peer/parallel.rs:269–274` | 缺 chunk 则拒绝；完成仍需要 ordered full-payload readback，之后才累计 completed_fetch。 |

`connection_attempts + dht_query_attempts` 的加法不是本补丁新增算术。字段没有外部可变访问，原 v1 limits 将连接上限限制在 1..=8；本补丁没有扩大任何上限或引入大整数输入。跨 release 的原扩展 reservation 设计仍须单独按其代码审计，不能由本补丁复核替代。

新增正向控制同时检查：一个连接预算下从已接入良好 peer 完成；未使用的 listener 不被拨号；再次向空 cache 使用同一 exhausted owner 仍拒绝，计数不变。新增 slow-setup 控制记录良好 peer 的首请求仍受第二个握手 admission 等待影响，保留原 deadline 和完整校验；它是对串行 admission 延迟的观测，并没有修复该 head-of-line 行为。

## 原失败与原控制必须一起保留

原命令为 `cargo +1.95.0 test --locked -p trnm-data-availability --lib --all-features bep52 -- --nocapture`。原日志 SHA256 `0c6c104ee1c3463b1efb8c04070c35488aaa08fd415d8fe36f7af14d3955ef63`，117 项中 113 成功、4 失败。

| 原失败 selector（省略共同前缀 `cell::bep52_storage::peer::tests::`） | 原可观测错误 |
|---|---|
| `native_tcp_4mib_pieces_use_16k_requests_and_preserve_two_original_cache_rows` | `tests.rs:73` pack_file 的 SQLite extended error 778 / disk I/O error |
| `source::metered_source_normal_windowed_transfer_preserves_full_original_verification` | `source.rs:126`，`BEP52 storage pinned chunks unavailable` |
| `source::metered_source_one_byte_piece_thrashing_exhausts_work_while_cache_hits_are_free` | `tests.rs:73`，同一 SQLite 778 |
| `window::native_windows_preserve_original_four_mib_rows_and_complete_readback` | `window.rs:161`，`BEP52 storage pinned chunks unavailable` |

原串行对照日志 SHA256 `520f2f9d75e68a977cfa0468ebb79f6d9db0c3677cf070523d91b194543ba356`，同时引入 `--test-threads=1` 和 home TMPDIR，117 PASS；所以原对照本身无法区分两个变量。

静态检查发现 fixture 每次创建独立 tempfile directory（`tests.rs:67–73`）；TCP listener 使用回环地址的端口 0；window 接收数据库位于该测试自己的目录。重复 operation ID 是独立内存 session 的输入，没有发现进程全局 owner registry。所检查 BEP52/store/cache 路径没有发现修改进程 TMPDIR、rlimit、全局 SQLite fault injector 的代码。这些负面检索只限制于检查过的路径，不是全库无 race 的形式证明。

## 预先固定的 2×2 对照

只选择上述四个 selector；先用 `--list --exact` 确认恰好 4 项，再执行每格一次。保持二进制、CPU/内存限制、断言、deadline 和字节预算不变，无失败重试或删除。

| TMPDIR | libtest 线程 | 结果 | 实测总时长 |
|---|---:|---:|---:|
| `/tmp` | 1 | 0 PASS / 4 FAIL，exit 101 | 0.164112681 s |
| 独立 home 目录 | 1 | 4 PASS / 0 FAIL | 0.968993084 s |
| `/tmp` | 4 | 0 PASS / 4 FAIL，exit 101 | 0.069376650 s |
| 独立 home 目录 | 4 | 4 PASS / 0 FAIL | 0.527845813 s |

两格 `/tmp` 失败都在 `tests.rs:71` fixture `fs::write`，错误为 `Os { code: 122, kind: QuotaExceeded, message: "Disk quota exceeded" }`，比原日志的 SQLite 写入更早。不同运行时点的用户配额余量会影响最早失败位置，不能把本次早期失败伪装成原故障栈的逐行复现。

执行 job `1a253931289-e37d-1a185`。原始 `matrix.json` SHA256 `c9ed90e37b1141438e35f1e276f6b49f2fb6f6bcdd1244c4d022ffe0140fbd69`。所有原始 stdout/stderr 和单格 receipt 在 `native/`，包括失败。

## 一次系统调用证据

只在 `/tmp`、单线程、第一项 selector 上运行一次 strace，记录失败的写入/截断/同步系统调用。其时序受 ptrace 影响；不作为吞吐量测量。

观察到的挂载信息：`/tmp ... - tmpfs tmpfs rw,nr_inodes=1048576,inode64,usrquota`。实际失败调用是：

```text
write(...</tmp/.tmp31goh4/source.bin>, ..., 2756859) = -1 EDQUOT (Disk quota exceeded)
```

同轮 `/tmp` 的 `statvfs` 可用总量仍为 13,174,407,168 字节；全文件系统的可用空间无法替代用户配额余量。没有删除其他会话的临时文件或修改系统 quota。

strace job `1a25393d2f4-e37d-1a18c`，`tmp-io.trace` SHA256 `55384837cdf0d352a729edc7be5fd686163fddf6c4b6fb4ea5286779251437fb`。

## 默认并发 gate 的补足

最后只运行一次完整的 focused BEP52 117 项测试：

```text
TMPDIR=/home/qian-qi/chain-storage-concurrency-06bb/tmp
/home/qian-qi/chain-storage-concurrency-06bb/trnm_data_availability bep52 --nocapture
```

没有 `--test-threads` 参数；清除 `RUST_TEST_THREADS`，保持 libtest 自己的默认调度。不是把 4 线程控制冒充默认，也不是串行运行。结果 **117 passed; 0 failed; 858 filtered out**，exit 0，实测 4.581658826 秒。stderr 为空。job `1a253951874-e37d-1a19e`；stdout SHA256 `d1b8e7d5627024f104d08f1090a0cd52f4c52e217d07cd8b8a2e7b8ee989f8e9`。

gate 的准确状态是：**同一候选构建在配额可用的 home TMPDIR 上，通过原默认并发的全部 117 项 focused 测试**。这不是全 975 项库测试、WAN 测试、长期压力测试或所有平台认证。

## 最小处置与剩余责任

1. 实验/CI runner 使用独立且配额可用的 TMPDIR，记录文件系统、资源限额、实际配置。仅检查 `df` 不足以说明用户配额可用；不因本次故障放宽 CellStore 容量或 I/O 安全检查。
2. 保留原 113/4、串行控制、本轮两格失败、strace 和默认 117 成功。不能以末次绿灯覆盖历史失败。
3. 测试遇到 generic pinned-unavailable 时，把已有 `session.refusals()` 和 usage 加入失败诊断即可；无需改变生产拒绝语义。当前源在 session 中保留了被截断但具体的原错误，旧断言没有输出它。
4. 后续 head-of-line admission 的优化由另一项工程任务验证；本补丁只修连接余量用尽时错误放弃已接入供应者的问题。

恢复完整性由 `recovery-manifest.json` 核对；`remote-evidence-bundle.json` 保留远端文件身份、job 创建与终态、实际执行脚本文本。外层 Python job 的 exit 0 只表示所有测量记录完成，不表示矩阵中的失败测试被计为通过。
