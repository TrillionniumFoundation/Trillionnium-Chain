# BEP52 原始失败与同源码串行对照

**结论：同一固定源码、同一 debug 构建、同一 147 项测试在显式串行执行时全部通过；原始默认并发的 140 通过 / 7 失败观察仍保留。没有证据支持为这些失败修改运行时协议或放宽 deadline。串行结果不关闭默认并发负载、WAN 数据可用性或生产验收问题。**

固定源码：`8089632b9307882fdade69e20d951bcdcf6d3d15`。范围仅为 BEP52 存储传输的功能正确性、资源边界与测试执行条件；没有修改密码算法、deadline 或测试断言。

## 原始实测

命令：`cargo test --locked -p trnm-data-availability --lib cell::bep52`。

结果：147 项执行，140 项通过、7 项失败、0 ignored，856 filtered out；测试阶段 28.17 s；含首次构建总墙钟 230.68142127990723 s，exit 101。标准错误显示 debug/unoptimized 构建耗时 3 min 21 s。命令没有显式指定 libtest 线程数；父代理确认这次以默认并发运行，并与宿主其他工作存在竞争。原始收据没有记录精确测试并发数或资源隔离，因此不能据此推导特定并发度下的性能。

原件来自 desktop 的 `/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/bep52-baseline.*`。本目录的三份副本经字节数和 SHA-256 对比，均与远端原件一致；验证结果在 `bep52-baseline-local-copy-validation.json`。后续结果不得替换这一失败观察。

## 七项失败与实际覆盖边界

下表名称均以模块路径 `cell::bep52_...` 开始；完整名称保留在 stdout。

| 测试末级名称 | 实际失败位置 | 原始边界与诊断含义 |
|---|---|---|
| `tcp_slow_fragmented_handshake_does_not_renew_original_deadline` | `bep52_peer/tests.rs:666`，`elapsed < 600 ms` 失败 | 客户端 original deadline 为 120 ms，已确认 fetch 返回错误；这次证明返回路径墙钟超过 600 ms，尚无实际耗时或调度分解。该测试允许缓存入口工作在拨号前耗尽预算，故不能仅由名称认定碎片握手已运行。 |
| `parallel_ready_supplier_finishes_before_stalled_setup_consumes_original_deadline` | `parallel_controls.rs:223`，创建 session 得到 `Invalid("BEP52 original deadline")` | `started` 在创建目标 SQLite 存储之前记录，300 ms 预算已在调用 fetch 之前耗尽。这次没有测到所声称的成功供应者传输。构造器按源码明确拒绝过期截止时间。 |
| `parallel_slow_setup_observation_keeps_original_deadline_and_verified_payload` | `parallel_controls.rs:167`，fetch 返回 deadline 错误 | JSON 原始观测：第一个有效请求 1.970952217 s、慢端收到握手 1.967576396 s、调用完成 2.295353803 s；原始 2 s deadline、200 ms 请求 timeout 未延长；`verified_completion=false`、`qualification=HOLD_NO_GO`。 |
| `parallel_partial_metadata_and_keepalives_cannot_renew_the_metadata_request_timer` | `parallel_setup_controls.rs:270`，worker 返回 `BEP52 storage deadline` | `raw_peer` helper 在启动前设置 2 s deadline；此失败发生于 worker join。客户端为 1 s original deadline、80 ms request timeout；后续 500 ms 与有效收字节断言没有完成。不能宣称 keepalive 对照已成功抵达预定阶段。 |
| `parallel_partial_handshake_write_retains_exact_original_send_allowance` | `parallel_setup_controls.rs:302`，worker 返回 `BEP52 storage deadline` | 同一 helper 的 2 s deadline 失败；预期恰好写入 17 字节的断言未完成。 |
| `parallel_setup_rejects_wrong_identity_metadata_and_correlation_before_any_chunk` | `parallel_setup_controls.rs:177`，worker 返回 `BEP52 storage deadline` | 循环 8 个错误场景，helper 的 2 s deadline 失败；原日志缺少当前场景编号，不能称 8 个拒绝原因均已覆盖。 |
| `parallel_stalled_first_handshake_does_not_hide_the_ready_second_supplier` | `parallel_setup_controls.rs:105`，`stop.send(()).unwrap()` 得到 `SendError` | 清理控制通道接收端已关闭，原 fetch 结果尚未打印。这项失败本身不能区分主传输 deadline、peer 提前退出或其他原因；不能以清理 panic 替代协议缺陷判断。 |

## 源码与现有 CI 条件

远端三份失败测试文件逐字匹配固定源码；preflight PASS，29 packages，工作分支 `fix/chain-functional-audit-20261223-0fcd`。初次读取时可见 48 个 logical CPU / affinity 0–47，loadavg `20.24 20.98 19.11`。这只是当时宿主状态，不是原始测试期间的时间序列。

`CellBep52PeerLimitsV1::validate` 拒绝不晚于 `Instant::now()` 的 original deadline；`CellBep52PeerSessionV1::check` 每次按 `min(request_deadline, original_deadline)` 检查。这与第二项在 session 构造期间失败一致，不能把正确拒绝过期预算自动当作协议 bug。

当前 [P2P workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/.github/workflows/pon-next-architecture-security.yml) 已在全局设置 `RUST_TEST_THREADS: "1"`，并在 P2P 完整回归命令显式指定 `--test-threads=1`。默认并发运行与该既有 gate 的测试执行条件不同。此次诊断将继续使用原 debug 构建，不借用 release 优化把原失败替换为成功。

固定源码定位：

- [BEP52 session 与预算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs)
- [V1 TCP 测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/tests.rs)
- [parallel controls](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/parallel_controls.rs)
- [setup controls](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/parallel_setup_controls.rs)

## 受控诊断契约

已准备 `run_bep52_diagnostic.py`：核对 source 与关键依赖未变化、再次执行 preflight、记录 toolchain 与宿主负载，在可见的 Cargo/Rustc/Trnm 竞争进程存在时拒绝开始，保留 stdout/stderr/exit、哈希、二进制摘要和 source 前后状态。输出路径若已经存在则拒绝覆盖。

父代理节点 baseline job `1a2a2743ddc-d253-12377` 结束后，已以同一 debug 源码完整执行 147 项，显式 `--test-threads=1 --show-output`。这个控制只隔离 libtest 测试并发；既不改变内部 peer 的并发测试行为，也不保证宿主绝对空闲。此次通过仅证明该串行条件下的原断言通过；默认并发失败仍保留。没有再扩展到无关 crate 测试或为了覆盖失败而重跑直到成功。

本任务没有源码或测试修改；没有把任何生产性能或网络验收 blocker 判为闭合。

补充：desktop clone 是有意按所需文件物化的工作树，全仓 `git status` 不能当作 clean checkout 证明。已只读核查 3 个 crate：当前缺少的是未纳入此次 DA `--lib` 命令的独立密码后端测试脚本、C 文件及测试语料 LICENSE；它们不会由此命令执行。runner 因而显式核对 workspace manifest/lock、toolchain、3 个 crate 的 manifest 与完整 `src` 目录，而不声称仓库所有 tracked 文件均已物化。

## 实测对照结果

| 项目 | 原始默认并发观察 | 同源码串行诊断 |
|---|---|---|
| 源码 | `8089632b9307882fdade69e20d951bcdcf6d3d15` | 同一 SHA，执行前后关键源目录/manifest/lock 均无 diff |
| 构建 profile | debug / unoptimized + debuginfo | 同 profile；Cargo 已缓存构建，启动 0.54 s |
| 测试选择 | `cell::bep52` | 完全相同的 147 个名称，集合比对通过 |
| 结果 | 140 pass、7 fail、0 ignored、856 filtered | 147 pass、0 fail、0 ignored、856 filtered |
| libtest 墙钟 | 28.17 s | 99.40 s |
| 含 Cargo 的总墙钟 | 230.68142127990723 s，包含首次编译 | 100.11546763172373 s |
| 其他编译竞争 | 父代理确认存在；原收据没有完整时间序列 | 开始前和结束后可见 Cargo/Rustc/Trnm 进程列表均为空；期间父代理协调不启动 candidate 编译 |
| 原 2 s setup observation | 首次有效请求 1.970952217 s，完成 2.295353803 s，未完成验证 | 首次有效请求 0.148226343 s，完成 0.271201468 s，验证完成 |
| observation 资格字段 | `HOLD_NO_GO` | 保持 `HOLD_NO_GO` |

单次诊断本身不是时延分布、吞吐量或宿主独占证明。串行前/后宿主 loadavg 分别为 `22.38 21.21 20.27` 与 `20.46 21.04 20.32`；I/O pressure 仍非零。这里只排除了测试入口可见的 Cargo/Rustc/Trnm 进程，并协调了本团队的编译；没有停止或控制用户的其他工作。原始收据未记录等价的资源时间序列，因此不能把改善严格归因于单一因素。

串行命令：

```sh
CARGO_TARGET_DIR=/home/qian-qi/chain-audit-0fcd639f67e3-target-20261223 \
CARGO_BUILD_JOBS=2 \
cargo test --locked -p trnm-data-availability --lib cell::bep52 -- --show-output --test-threads=1
```

工作目录为 `/home/qian-qi/chain-audit-0fcd639f67e3-20261223/trillionnium`。实际 toolchain 为 Rust 1.95.0，`x86_64-unknown-linux-gnu`。此次 native job `1a2a28073eb-d253-1249a` 状态 succeeded，exit 0，无外部 timeout。执行的测试二进制是原 baseline 也记录的 `debug/deps/trnm_data_availability-021b7cee2923eda4`；此次 SHA-256 为 `7aee7e1778fe2b525b77d121a16d8afff214ac166dfbf1f435a4285bad34cfc0`。原 baseline 没有记录二进制 SHA，故不声称做了前后文件哈希恒等证明。

## 可以关闭与仍然开放的事项

可以关闭的是“尚未在实际 Rust/native 环境重现这一组 BEP52 功能测试”的证据缺口：147 项同源码测试已实际执行并通过，包含真实 TCP/UDP、原始预算共享、元数据/块校验、重试与多 peer 并发断言。原 7 个失败名称分别在串行日志中为 `ok`，没有删除、添加、忽略或替换用例。

不能关闭的是默认并发条件下的可重复通过、宿主 I/O/调度竞争下的 deadline 完成率，以及跨 WAN、独立管理域、72 h 存储网络验收。原始观察至少有一项在 fetch 之前就已耗尽 fixture 期间的 300 ms，另有 helper 的 2 s deadline 和清理控制通道先失败。现在的证据更符合执行条件敏感的测试/可用性现象；它没有证明生产代码存在需要放宽 deadline 的缺陷，也不能证明负载相关问题永远不存在。

需要在今后的负载实验里补齐失败阶段的独立时间戳：cache open、session admission、首个握手、metadata admission、首个有效 request、最后 chunk publication、complete readback、cleanup。原始日志中 `stop.send` 的 panic 会遮住已存入 `result` 的主 fetch 错误，属于诊断可观测性不足；本次保留原断言，没有用修改清理路径掩盖原始失败。

## 交付与校验

- `bep52-baseline.{stdout,stderr,json}`：原始失败逐字副本。
- `storage-bep52-serial-unchanged-01.{stdout,stderr,json}`：本次串行结果逐字副本。
- `bep52-comparison.json`：147 个测试名称集合恒等、原 7 失败全部对应 `ok`，以及三份串行原件 SHA-256 的本地逐字复核。
- `run_bep52_diagnostic.py`：本次实际执行的可复用诊断脚本；拒绝覆盖既有证据，不编辑 repository。
- `bep52-parent-status-timeout.json`：中途一次状态查询超时；之后只读通道恢复，确认旧 job 退出才开始新测试。
- `parent_process_observation.json`：旧 job 结束时的宿主负载/pressure 观察。

串行三个原件 SHA-256：stdout `9be21c7d706733e2a034aa40939d4f3d6296cce7ead6b94eac40fb7c86b93191`；stderr `8828d6d5be580ab5a329a92161d9d67b9af6a2e76eb935abd31cff4ac920d564`；JSON `1938fe968c0d5031b9829fce28867f1e52856259e406332ac5156b2f603f6a4e`。
