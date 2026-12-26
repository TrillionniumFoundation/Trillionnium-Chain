# 区分半帧超时与提前关闭

原测试要求完整两块读回、拒绝一个端和保留线上的流量计数。这些条件也可被提前关闭写端满足。[第二个测试补丁](public_bridge_half_frame.patch)在[同步补丁](public_bridge_sync_tests.patch)之上只增三行断言，要求拒绝表恰有一项、对应发送半帧的端、原因含原库已经使用的 BEP52 original deadline。保留客户端 80 毫秒、脚本端暂停 250 毫秒及全部原断言。对固定 V3 源码的两个测试文件复制件直接应用两份补丁，与隔离实验使用的两份测试源码逐字节一致。未修改主线、生产传输或共识。

## 故障对照

[测试生成器](public_bridge_half_frame.py)在一次性副本中另加两个对照。二者都保留真实 TCP 握手，发出长度及 10 字节正文，随后主动关闭流的写端，替换原来的 250 毫秒暂停。两个对照都检查拒绝数量及对象。仅严格版再检查原因。没有将对照添加到交付的补丁内。

[汇总](public_bridge_half_results.json)保留首轮 60 次及轮换顺序的 72 次。每次新开一个进程，并将实际报错和预期断言失败分开。

| 场景 | 首轮 | 轮换顺序复测 |
| --- | --- | --- |
| 发送半帧后停发，要求原限时拒绝 | 20 次通过 | 12 次通过 |
| 提前关闭，仅查拒绝数量和端 | 20 次均通过，实际都未因限时拒绝 | 12 次出现相同现象 |
| 提前关闭，额外核对限时原因 | 19 次准确拒绝，另 1 次在原因检查前发生 BrokenPipe | 12 次准确拒绝 |
| 两端均实际取消，要求两次 | 见[独立取消对照](public_bridge_faults.md) | 12 次通过 |
| 只有一端取消，仅要求正数 | 同上 | 12 次通过 |
| 只有一端取消，要求两次 | 同上 | 12 次准确拒绝 |

[轮换程序](public_bridge_half_run.py)对六组依次做六次循环移位，再反向六次。每组在每一位置出现两次。输入仅有本地测试数据。一个 BrokenPipe 不能证明触发了期望的拒绝条件。补丁依赖现有错误说明字符串，修改该说明时应重新核查。现有证明限于此场景，并不保证所有调度和系统负载均稳定。

## 重放

在仓根运行项目预检后进入本目录。沿用[第一份补丁](public_bridge_faults.md)中已生成的 control 可执行文件、绝对路径和 Rust 1.96 环境。work 下此次新目录应不存在。常规候选不使用 negative-controls 选项，保留原本的 1,024 个库测试。

```bash
set -eu
python3 -B -m unittest test_public_bridge_half
python3 -B public_bridge_half_frame.py "$main" "$bridge" "$hepta" "$work/strict"
python3 -B public_bridge_half_frame.py --negative-controls "$main" "$bridge" "$hepta" "$work/half"
(
  cd "$work/half/qualified"
  export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_TARGET_DIR="$work/half-target"
  cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --no-run > build.log 2>&1
  cp "$(sed -nE 's/^ +Executable .* \((.+)\)$/\1/p' build.log)" test-executable
  mkdir probe
  for i in {1..20}; do
    for name in parallel_partial_body_peer_times_out_without_losing_other_verified_chunks early_eof_count early_eof_strict; do
      ./test-executable --test-threads=1 --nocapture "$name" > "probe/$name-$i.log" 2>&1 || echo 'Failure retained'
    done
  done
)
python3 -B public_bridge_half_run.py "$work/control/qualified" "$work/half/qualified" "$work/balanced"
python3 -B public_bridge_half_report.py "$work/half/qualified/probe" "$work/balanced"
```
