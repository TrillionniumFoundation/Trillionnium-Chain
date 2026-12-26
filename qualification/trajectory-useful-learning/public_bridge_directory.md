# 发现服务在限时前实际收到多少字节

[主线候选](public_bridge_chain.md)的完整测试曾在第三来源超时后报错。[记录](public_bridge_directory_results.json)保留原失败时钟、单独重放、受控时序干预及另一项限时拒绝测试。后两者使用 Linux 本机回环，不接入实际网络或节点，不修改签名、来源判定或存储逻辑。

## 收发边界

原始日志中三个来源分别返回 345、345、0 字节。第三次查询写完时为 465.72 毫秒，调用方的截止为 665.58 毫秒。读头到 684.78 毫秒以 WouldBlock 结束。第三端目录查询从 466.44 持续到 714.61 毫秒。准备好返回的帧为 345 字节，当时是 716.21 毫秒，服务方截止为 716.42 毫秒。写入返回成功已是 721.78 毫秒。成功写入套接字不证明请求方在截止前收到。原日志没有最终拨号数，不能据此回推。

第三端从时钟比较更新结束到开始提交的空白有 168.46 毫秒，提交本身另用 24.90 毫秒。只在原有观测框架内增加九处阶段计时，不改变等待和返回路径，独立复跑 24 次均通过。144 次查询耗时的上中位数、95 分位和最大值分别为 1.50、11.46、126.10 毫秒。复跑最慢的单个内部阶段是读回记录的 118.03 毫秒。原失败没有这些分段记录，不能把旧空白全归到同一条 SQL 或同一次调度。

## 在同一位置控制延迟

在另一份独立测试构建里，只在第三端第一轮查询的时钟更新后插入等待，保持原客户端 200 毫秒和服务端 250 毫秒的限时及全部断言。各端工作线程退出后读取原测试已有的接入计数，失败时照常记录。旧候选依序返回 A 的第 1 版、C 的第 2 版及 B 的第 1 版。第三条完整证据到达才能确认第 1 版有冲突。每组 12 次。

| 额外等待 | 第三端 345 字节 | 只收 9 字节头 | 收 0 字节 | 原断言通过 | 连接 C 的次数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 毫秒 | 12 | 0 | 0 | 12 | 0 |
| 150 毫秒 | 11 | 1 | 0 | 11 | 1 |
| 225 毫秒 | 0 | 0 | 12 | 0 | 12 |

23 次完整接收覆盖两轮，每次读到 2,070 字节并验证六条记录，候选数为零，三个监听端均未收到连接。13 次不完整接收都只验证两条记录，仍有一个候选，C 实际接入一次，原测试按预期报错。一个只收到头的样本在 585.93 毫秒截止，586.89 毫秒才读到头，随后拒绝读正文。没有把首部计作完整记录，也没有把这类报错改为通过。结果定位了本地限时造成的证据缺失，未证明所有来源已完整应答时存在同样现象。

## 另一项两秒限时

在[同步测试](public_bridge_trace.md)的首次完整运行中，V3 的两个不应答端各收两次查询，客户端共读到零字节。四次尝试全部被拒绝，2.080 秒返回绝对限时错误。分配到每次请求的时长上限为当时剩余时长除以剩余来源数加一，且不超过原请求上限。忽略所有额外开销，轮内两次分别使用三分之一和剩余的一半，两轮结束时只余初值的九分之一。每次等待和后续调度都可能消耗余量。实测 12 次独立复跑全过，耗时 1.793 到 1.877 秒，单次读头结束相对该请求限时最多晚 40.04 毫秒。原故障缺少分段时钟，不能断定其具体分布。没有扩大预算，也没有放宽完成时钟断言。

## 重放

在仓根执行项目预检后进入本目录，沿用[构建环境](public_bridge_chain.md)和独立外部目录 work。运行前确认 main、bridge、hepta 用的是该报告的固定版本，Rust 为 1.96。输入原始失败日志是可选的。汇总最后一行的两个短横线可分别换为原来的 da-196.log 及 da-sync.log。时钟和通过次数可能随运行环境变化。

```bash
set -eu
python3 -B -m unittest test_public_bridge_directory
python3 -B public_bridge_directory.py "$main" "$bridge" "$hepta" "$work/instrumented"
python3 -B public_bridge_directory.py --controlled "$main" "$bridge" "$hepta" "$work/controlled"
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
for profile in instrumented controlled; do
  (
    cd "$work/$profile/qualified"
    export CARGO_TARGET_DIR="$work/target"
    cargo test --no-run --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib > build.log 2>&1
    cp "$(sed -nE 's/^ +Executable .* \((.+)\)$/\1/p' build.log)" test-executable
    mkdir probe
    lookup=tcp_higher_sequence_cannot_hide_observed_earlier_sequence_equivocation
    budget=authenticated_v3_all_withholding_sources_refuse_with_original_deadline_and_counters
    if [[ "$profile" = instrumented ]]; then
      for i in {1..24}; do
        ./test-executable --test-threads=1 --nocapture "$lookup" > "probe/$i.log" 2>&1 || echo 'failure logged'
      done
    else
      for i in {1..12}; do
        for pause in 0 150 225; do
          TRNM_TEST_LOOKUP_HOLD="$pause" ./test-executable --test-threads=1 --nocapture "$lookup" > "probe/$pause-$i.log" 2>&1 || echo 'failure logged'
        done
        ./test-executable --test-threads=1 --nocapture "$budget" > "probe/budget-$i.log" 2>&1 || echo 'failure logged'
      done
    fi
  )
done
python3 -B public_bridge_directory_report.py - "$work/instrumented/qualified/probe" "$work/controlled/qualified/probe" -
```
