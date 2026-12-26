# 让两端取消的测试真正覆盖两端

[测试专用补丁](public_bridge_sync_tests.patch)只针对已有 V3 并行控制用例和测试端启动辅助函数。此研究分支的旧生产树不包含并行测试入口，故在研究目录提供补丁，以便对[已固定的桥接源码与隔离候选](public_bridge_chain.md)做直接验证。两处均通过 git apply --check，没有对上游分支应用补丁。对隔离候选实际应用后，完整工作区源码与[已验证的同步候选](public_bridge_trace.md)逐字节一致。旧超时、请求、收发和断言都保留，新增请求到达同步和两端触发数检查。

[负控实验](public_bridge_faults.py)在另一份一次性副本中追加两个单独命名的测试。两者均由已同步的原用例复制，两个真实回环端均须先收到请求，随后只让端 0 触发取消。在既有用例之外，分别检查触发数大于零和触发数等于二。没有改库实现，遗留的正数检查只在对照用例中单独使用。原测试和新增严格断言版本都保留。

| 场景，每组 20 个独立进程 | 通过 | 计数断言失败 | 其他失败 |
| --- | ---: | ---: | ---: |
| 正常双触发，要求两次 | 20 | 0 | 0 |
| 只触发一次，只要求正数 | 20 | 0 | 0 |
| 只触发一次，要求两次 | 0 | 20 | 0 |

[记录](public_bridge_faults_results.json)明确保留故意引入的失败。20 次均在实际值 1、期望值 2 的断言处停止。旧测试曾允许只触发一次，原来只验证取消后锁存的性质，不能从旧通过数推断两端都触发。这里针对双端场景强化检查，没有要求实际协议必须等到两端都取消才停止。

在仓根预检后进入本目录。沿用[主线候选](public_bridge_chain.md)的 main、bridge、hepta 和离线依赖，work 为独立外部目录，实验使用 Rust 1.96。

```bash
set -eu
python3 -B -m unittest test_public_bridge_faults
git -C "$bridge" apply --check "$PWD/public_bridge_sync_tests.patch"
python3 -B public_bridge_faults.py "$main" "$bridge" "$hepta" "$work/patch"
python3 -B public_bridge_faults.py --negative-controls "$main" "$bridge" "$hepta" "$work/control"
(
  cd "$work/control/qualified"
  export CARGO_TARGET_DIR="$work/control-target" CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
  cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --no-run > build.log 2>&1
  cp "$(sed -nE 's/^ +Executable .* \((.+)\)$/\1/p' build.log)" test-executable
  mkdir probe
  for i in {1..20}; do
    for name in parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared one_trigger_with_positive_count one_trigger_with_strict_count; do
      ./test-executable --test-threads=1 --nocapture "$name" > "probe/$name-$i.log" 2>&1 || echo 'Failure retained'
    done
  done
)
python3 -B public_bridge_faults_report.py "$work/control/qualified/probe"
```
