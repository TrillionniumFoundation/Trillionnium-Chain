# 两个 65,536 键连续性测试的独立复测

同一公开主线 `660e56ddb933c9a30740599d86ea932d07dc6f5e` 的两项原始测试均已通过。沿用此前超时的测试二进制，按原精确选择器单线程串行运行。测试进程与上游读取器均返回 0。没有修改测试、键数、操作、断言或应用门槛。结果只覆盖该开发构建和合成创世样例。

| 原例 | 外部墙钟秒 | RSS 采样最大值 KiB | 块记录数（含创世） | 原例与读取器 |
| --- | ---: | ---: | ---: | --- |
| 满额拒绝增长、保留 nonce、重开 | 624.844 | 503,988 | 22 | 通过 |
| 配额退款、回收槽位、两次重组、重开 | 1104.671 | 649,080 | 28 | 通过 |

四次历史超时保留。首例首次观察到高度 21 后，仍经过约 30.5 秒才完成。第二例在高度 22 看到过期配额，23、24、25 层活动键数依次为 65,536、65,535、65,536，活动链两次换支。两例的 2–20 层活动高度相邻首见时间间隔中位数分别为 25.399 和 25.368 秒。它们包括本地构造和测试流程并受采样与共享资源影响，不能据此换算生产吞吐量。

按记录重建六个时间点的副本，一共核对 104 次状态根，按区块 ID 去重后为 50 个含创世的版本。第二种验证不预读后续变更，分别从两个创世出发，验证了 50 个版本，完整比较 3,145,356 个键位置，其中 119 处变化。两个验证使用同一批数据库摘要和协议哈希定义，不能当成两次独立执行测试的通过数。

## 日志与来源

本目录的 [log_contents.json](log_contents.json) 按原相对路径逐份保存五份原始 UTF-8 测试日志，包含末尾换行。验证器解码后按各自的原始 SHA-256 校验。采集程序仍会直接生成原始日志。文中日志路径指归档中的键。工作区构建缓存和库文件不随记录发布。

## 何种证据支持什么结论

- `timeouts.json` 保存两例两轮未完成的原始记录。120 秒组及 600 秒组均为观察程序触发的超时，无原生结果。此次串行运行的进度停滞上限为 210 秒，总观察上限为每例 1,500 秒。二者均为外部收集器限制，原 Rust 输入、断言和协议限额保持不变。
- `fresh/` 保存原测试日志、逐次 CPU 与 RSS 采样、变化的已提交状态和原生退出码。每个单测启动独立进程并使用新的测试临时目录。采样名义间隔 5 秒。监测器仅向副本上的 SQLite 发出只读查询。复制需要稳定的 DB 和 WAL 文件大小及修改时间，读不到的采样会跳过。复制初期偶发 SQLite 尚未建表的情况。源码断言不依赖这些采样。首次观测时间是离散采样值，不能精确表示事务提交时刻。最后一个 CPU 采样也不等于全程 CPU 时间。
- `snapshots/` 保存六份开发夹具的紧凑描述。其中 `first` 和 `retry` 按旧测试执行窗口、预置账户数、配额状态、重放根与新运行前缀比对归属。旧运行没有同步保存目录到选择器的直接映射，不能把该归属当作进程签名。原始 DB 和 WAL 很大，包中仅保留摘要、可重建的预置状态、逐块前后差分和活动表摘要。SQL 查询已对稳定副本运行 `PRAGMA quick_check`。六份副本都只涉及仓库合成的本地开发状态。
- `replay.json` 保存独立数据重建结果。重复前缀会再次核对。统计唯一块时按块 ID 去重。状态根和活动表摘要可用包内数据重新计算，数据库原文件摘要只能供持有原件者对照。推导和适用条件见 `analysis.md`。`work-counts.json` 只统计指定代码路径的逻辑工作量。
- `controls/` 为另外一份 M06 release 开发测试程序的精确选择器结果。两例常规测试对应容量上限和全量遍历的对照。第三个是明确选取的上游默认忽略诊断。四档共 3,072 次容量调用，所有返回值与参照一致。每档各含 12 组 ABBA 交替测量，每段 16 次，包括返回值销毁。16,384 个无关账户时，按每段均值再取中位数，全扫为 209.422 微秒，命名空间范围遍历为 3.497 微秒。无关账户数为零时两者分别为 1.221 和 1.626 微秒。结论仅适用于该内存函数，未计状态根、SQL、主机、网络或确认开销。此组不增加 Node 通过数。

## 如何验证

在本目录以 Python 3.11 或更高版本执行，保留默认断言。将 `CHECKOUT` 指向指定上游提交检出路径。第一项命令将对应文件内容与固定的 14 个 Git 对象摘要比较。有完整 Git 仓库时还可添加 `--git "$CHECKOUT"`。最后一项从头重建状态，对所有区块及两个重组分支分别复核。

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 identify.py "$CHECKOUT"
python3 test_replay.py
python3 work_counts.py
python3 cadence.py
python3 verify.py --full
```

## 如何原样执行

仓库根目录对应工具链为 Rust 1.95.0，启用默认特性，依赖缓存已按原锁填充。节点编译使用调试符号关闭、单任务、512 个代码生成单元、仅节点优化级别 0，保留整数溢出检查和调试断言。上游 Cargo.toml 的原节点优化级别为 3，本次没有满足该构建资格。若重新构建，可在新的目录收集以下命令的 Cargo JSON 并从 `compiler-artifact` 读取测试目标的 `executable`。

```sh
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_NET_OFFLINE=true MALLOC_ARENA_MAX=2 RAYON_NUM_THREADS=1
cargo test --locked --offline --config profile.test.package.trnm-pon-node.opt-level=0 \
  --config profile.test.package.trnm-pon-node.codegen-units=512 \
  --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib \
  --no-run --message-format=json
```

`BINARY` 是原始测试程序，`PACKAGE` 是仓库内的 `trillionnium/crates/trnm-pon-node`。测试进程的工作目录始终是该包目录。对每个测试依次执行原始选择器，原生退出码与上游日志读取器退出码须分别记录。测试程序必须返回 0，读取器也必须返回 0。

```sh
cd "$PACKAGE"
"$BINARY" --exact --test-threads=1 store::continuity_tests::actual_65536_key_native_chain_rejects_growth_keeps_nonce_and_reopens
"$BINARY" --exact --test-threads=1 store::continuity_tests::actual_capacity_reclaimed_after_refund_admits_new_account_and_reorganizes
```

使用相同二进制在 Linux 复现监控时，回到本材料目录。设置 `SCRATCH` 为现有可用临时目录，`OUTPUT` 和 `M06_OUTPUT` 均为尚不存在的新目录名。原收集器会固定 Node 程序、读取器和选择器，重新构建的二进制可能不同，独立构建请单列记录。M06 程序的工作目录是 `trillionnium/crates/trnm-mvcc-fee`。

```sh
READER="$CHECKOUT/scripts/ci/check_required_native_test.py"
python3 observe.py "$BINARY" "$PACKAGE" "$READER" "$SCRATCH" "$OUTPUT"
python3 capacity_controls.py "$M06_BINARY" "$CHECKOUT/trillionnium/crates/trnm-mvcc-fee" "$READER" "$M06_OUTPUT"
```

独立导出器 `capture.py` 可在这些合成测试的数据库与 WAL 同时存在时从副本生成紧凑摘要。它额外检查初始预置键构成和规范编码，限定到这两个合成场景。原单测正常结束后会清理其临时目录，因此如需导出，应在监测记录的活动高度已经到达 21 或 25 时单独执行。导出错过窗口不改变原生结果。

```sh
python3 capture.py "$FIXTURE_DIRECTORY" "$CASE_NUMBER" "$NEW_JSON_PATH"
```
