# 在不扩展预算的条件下复查两个并发传输测试

[先前的主线重建](public_bridge_chain.md)在 Rust 1.96 下曾出现已连接工作线程报 UnexpectedEof 或 BrokenPipe。这里在同一台 Linux 主机上复制同一候选，记录真实回环连接及收发计数。所有实验副本在项目外，未改变线上协议、传输实现和原始分支。用的是合成字节，不涉及用户轨迹。

## 可复现的竞态

[时间线与完整分组统计](public_bridge_trace_results.json)列出各组序号为 1 的延迟样本以及所有通过和失败计数。计时相对本次进程首个事件。客户端收发量按会话累计，脚本端按各自会话累计，两者不能相加。角色 0 是首个脚本端，1 是第二个脚本端，2 是真正的完整块提供端。样本只保留角色和计数。

* 半帧用例中，完整块提供端在 6.46 和 8.66 毫秒完成两块存储。客户端已收 131,507 字节，于 9.93 毫秒返回。角色 0 在 30.76 毫秒才进入握手，未发半帧。原断言在回收工作线程时遇到 BrokenPipe。这个样本没有覆盖想测的半帧超时。
* 中途取消用例中，先服务的端收到请求，开始取消。另一端还没进入握手，客户端已返回。两批原观察组中，56 次失败都只记录到一次取消动作。原断言只要求一次，另有 8 次虽通过也只有一次。
* 以上顺序来自附加探针的重现。原失败日志没有记录全部这些事件，不能把同一种报错都归因到这一种顺序。第一批原观察组还有 1 次两端都没能完成建立连接。

## 只同步原测试的前置条件

[候选生成器](public_bridge_sync.py)在不带探针时仅改动 `peer/tests.rs` 及 `peer/tests/window/parallel_controls.rs`。半帧端成功写出长度与 10 字节正文后才通知完整端进入服务。另一个用例的两个脚本端收到各自的真实请求后互发到达通知，再进入原取消路径。每个等待使用原有绝对截止时间减去当前时间，通道关闭即报错。保留全部旧断言、80 毫秒半帧请求限制和 250 毫秒停发，另加两端均须触发的断言。只改善目标场景的复现性，不能替代任意时序下的整个系统验证。

以单个进程只跑一个用例，避免共享角色登记。自然顺序、首脚本延后 30 毫秒、次脚本延后 30 毫秒各跑 12 次。半帧用例只有一个脚本，故延后次脚本是空操作对照。第一批按组顺序运行。第二批固定相同的输入并交替先后顺序，每个输入两组各先跑 6 次。

| 条件，每格分母为 36 | 原观察组半帧 | 同步半帧 | 原观察组取消 | 同步取消 |
| --- | ---: | ---: | ---: | ---: |
| 第一批 | 19 | 36 | 7 | 36 |
| 交替批 | 21 | 35 | 9 | 36 |
| 两批通过且目标事件齐全，分母为 72 | 40 | 71 | 8 | 72 |

原观察组 32 次半帧失败均未发半帧，其中 31 次已存两块。同步后 144 次中有 143 次通过并发生了预期事件。余下 1 次两端都未能完成建立连接。30 毫秒扰动之后，50.74 毫秒才开始握手，85.40 毫秒才到元数据阶段。原 80 毫秒预算已经用尽，两个端先后拒绝。调度延迟、主机并发负载和观测开销均可能影响这些数字，没有为得到全绿而调宽限时。所有结论限于这些本地进程。

## 无探针的完整库验证

独立同步候选通过 Rust 1.96 的格式及严格 Clippy。首次完整双线程运行 1,021/1,024。两个子进程重启用例在通过 current_exe 启动时遇到 NotFound。此次跑库期间另一个实验共用 Cargo 目标路径重编了同名程序，旧路径失效，构建环境污染了结果。另一个不应答测试确实超时，发出两轮共四次请求，收零字节，四次都拒绝，2.080 秒后返回绝对限时错误，违反原 2 秒限制。此次结果完整保留。随后从构建完成即固定的独立可执行路径启动同一个二进制，双线程完整复跑 1,024/1,024 通过。第二次在整个复跑期间未重建该路径。

## 重放

先在仓根执行 `bash scripts/project-preflight.sh`。进入本目录后使用[主线重建](public_bridge_chain.md)中相同的绝对路径 main、bridge、hepta 以及已构建的 out。Rust 使用 1.96。work 是外部全新目录，Cargo 依赖已齐备。每次编译后立即将可执行文件复制到独立位置，避免同路径被替换。不要把一次运行的结果当作确定值。

```bash
set -eu
python3 -B -m unittest test_public_bridge_trace
mkdir "$work"
python3 -B public_bridge_trace.py "$main" "$bridge" "$hepta" "$work/original"
python3 -B public_bridge_sync.py "$main" "$bridge" "$hepta" "$work/sync" --trace
python3 -B public_bridge_sync.py "$main" "$bridge" "$hepta" "$work/clean"
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
for label in original sync clean; do
  (
    cd "$work/$label/qualified"
    export CARGO_TARGET_DIR="$work/target"
    args=(--offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability)
    cargo test --no-run "${args[@]}" --lib > build.log 2>&1
    cp "$(sed -nE 's/^ +Executable .* \((.+)\)$/\1/p' build.log)" test-executable
    if [[ "$label" = clean ]]; then
      cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check > fmt.log 2>&1
      cargo clippy "${args[@]}" --all-targets --all-features -- -D warnings > clippy.log 2>&1
      cargo test "${args[@]}" --lib -- --test-threads=2 > da-sync.log 2>&1 || echo 'Cargo failures recorded'
      root="$PWD"
      cd trillionnium/crates/trnm-data-availability
      "$root/test-executable" --test-threads=2 > "$root/da-hardlink.log" 2>&1 || echo 'Standalone failures recorded'
    else
      mkdir probe
      for i in {1..12}; do
        for order in natural first_late second_late; do
          for name in parallel_partial_body_peer_times_out_without_losing_other_verified_chunks parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared; do
            TRNM_TEST_ORDER="$order" ./test-executable --nocapture --test-threads=1 "$name" > "probe/$order-$i-$name.log" 2>&1 || echo 'Probe failure recorded'
          done
        done
      done
    fi
  )
done
python3 -B public_bridge_trace_run.py "$work/original/qualified" "$work/sync/qualified"
python3 -B public_bridge_trace_report.py "$out/qualified" "$work/original/qualified" "$work/sync/qualified" "$work/clean/qualified"
```
