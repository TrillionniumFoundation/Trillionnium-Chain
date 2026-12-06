# 原四秒 Host gate 的实际执行环境与 CI 观察

本次固定源为 PR #1069 的 `d63b9b934fcf8034a2bb249a44ae242849777634`，tree `543f5736ecb9b16c2fb8108ec52edc0ea2d33936`。没有新的四秒 native 通过结果。本目录记录继续执行时遇到的真实环境阻塞；不改变截止时间、worker 数、固定 Host、源协议、验证不变量或奖励资格。

## 实际执行

在对应的干净本地提交 `02c9ffe94c1738762b5d08c9d8294e2a68f518d0` 上实际调用原 `run_from_zero_host.py` → `run_from_zero_native.py` 入口，0.212 秒退出 1：

```json
{"passed":false,"failure":"HOSTED_CI_ONLY_NO_LOCAL_PROVISION","host_readiness_only":true}
```

这是进入 native 构建/测试之前的环境拒绝，不是一次新的四秒性能测量。本地 checkout 仍是 sparse，未取得完整 native qualification。没有补造 `CI` 或 `GITHUB_ACTIONS`。

## 五台 Linux 主机的只读观察

`desktop`、`ai395`、`rog`、`pocket4`、`x230` 全部缺少 `/sys/fs/cgroup/trnmponpublic.slice`。systemd 报告 inactive implicit slice，`FragmentPath` / `ControlGroup` 为空。普通 process job 的 user-slice 配额不满足原 gate 的固定 parent 身份。

| 原始限额 | 要求 |
| --- | --- |
| `cpu.max` | `25000 100000` |
| `cpu.max.burst` | `0` |
| `memory.max` | `2147483648` |
| `memory.swap.max` | `0` |
| `pids.max` | `256` |

六个只读进程（五台主机与一次 cache inventory）均已终止，权威状态为 succeeded / exit 0 / output complete。发现的旧 Chain checkout 与 cache 没有当前 release gate 的已确认资格或可复用的原 owner lease；没有触碰其他工作的源码、锁或缓存。

## 已存在的原 hosted CI

精确提交上的 `.github/workflows/trnm-required-baseline.yml` 保留原命令和 Rust 1.95.0，并支持 workflow_dispatch。已有 [run 47613984900](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47613984900)：x64 job `145969808609`、arm64 job `145969808559`。封存观察时两者为 queued，`steps=null`、`logs_url=null`，尚未执行。队列状态不能说明其原因是 billing、权限或 runner 容量。

当前启用的 GitHub 工具没有 workflow dispatch 或任意 Actions write 能力；failed-run/job rerun 不能替代尚未开始执行的 job。没有另建重复运行，也没有把诊断工作计为通过。

## 可复核证据

[observations.zip](observations.zip) 包含原始 Host probes、终态读回、CI 与固定 workflow 观察、完整实际入口 stdout/stderr、执行 metadata，以及逐文件 SHA-256 manifest。外层 [archive_manifest.json](archive_manifest.json) 记录归档大小、摘要、成员数和固定 source tree。内部 `remote_write_performed=false` 描述本次观察过程；后续发布这份证据不改写该历史记录。

原 main 压力执行中的 deadline failure 仍保留在相邻 [chain_main_pressure 报告](../chain_main_pressure/README.zh-CN.md)。取得这份环境观察没有修复那个失败，也不构成新的不可实现性证明。原 gate 仍需在真实固定 Host 上完成全部原生步骤；独立攻击 Host 的诊断对照不能替代它。
