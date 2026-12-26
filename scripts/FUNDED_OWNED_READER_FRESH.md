# Funded owned read-only cost controls / Funded owned 只读成本验证

The current module is the original donor's exact policy validation, local wire
binding, measurement-profile construction, and retained cost reader with the
live freeze/dispatch functions intentionally excluded until circuit execution
integration. It grants no evaluation, settlement, payment or production
authority. The earlier epoch remains read-only.

当前模块仅整合原 donor 的 policy 校验、本地 wire 绑定、measurement
profile 构造、保留成本读取；实时 freeze/dispatch 函数暂未接入，待
circuit 执行集成完成。不会授予执行、结算、付款或生产权限；旧 epoch
仅允许只读校验。

From the repository root, on a Linux x86_64 glibc development host:

```sh
python3 -m unittest discover -s scripts -p test_dev_funded_owned_reader_fresh.py -v
```

The tests construct entirely new synthetic JSON, locally framed PNX1 reservation
bytes with an intentionally zero (unverified) signature, independent pins, and a
bounded synthetic process. The positive cost test genuinely calls the installed
owned collector using the original user/network namespace command and integer
wait4; it does not synthesize a physical CPU result. The new intent and attempt
records bind that actual measurement and are explicitly not native payment
observations. Rehashed policy/cap/path/command/source/reservation/receipt changes,
late handoff, or authority claims must refuse. No historical research files are
required.

测试生成全新合成 JSON、明确为零且未经验证的 PNX1 签名字段、独立 pin，
并真实测量一个有界合成进程。成本正例使用原 user/network namespace
命令、实际 owned collector 和整数 wait4，不伪造物理 CPU 结果。intent
和 attempt 绑定真实测量，不属于原生付款观察。篡改 policy、cap、路径、
命令、源文件、reservation、成本 receipt、晚到 handoff 或权限声明应拒绝。
无需任何历史研究原件。

If the host refuses the required namespace or process primitive, retain the
actual failure and do not relax the gate. Do not supply a real owner's funds or
credentials to this development test.
