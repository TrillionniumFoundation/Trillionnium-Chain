# 原 ARM64 正式验收入口核查

本记录只读取固定源码与原工件；没有派发远程运行，没有执行本机压力测试。

## 固定身份

- 仓库：TrillionniumFoundation/Trillionnium-Chain。
- 原提交：`9c1d9e310caf7ce859b374965f4debcd83d78938`；原树：`ae7a7d3148f32920c6b9e470925b0c0b364b4863`。
- 原工作流：`trnm-required-baseline`，workflow ID `345677268`，run `46270242208`，ARM64 job `141369317657`。
- 原 artifact `15314595435`，ZIP SHA256 `fd2782d3062accb8ec455f81e940677883df6bd0aa01c4277e5902a4819259dc`。
- 原 `from-zero-manifest.json` SHA256 `031c41192e7d395bc48865a8a999d0c4a930f28b930e922491ea428567194ecc`。

## 源码对应

| 源码 | Git blob | 与入口的关系 |
| --- | --- | --- |
| [.github/workflows/trnm-required-baseline.yml](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9c1d9e310caf7ce859b374965f4debcd83d78938/.github/workflows/trnm-required-baseline.yml) | `7837ff18f48b3cb9b0d38f161fc8f27a9fdbf919` | 顶层 `on: pull_request` 无路径或分支过滤；`cross-arch-cost` job 无条件 `if`，ARM64 使用 `ubuntu-24.04-arm`。 |
| [scripts/ci/run_from_zero_host.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9c1d9e310caf7ce859b374965f4debcd83d78938/scripts/ci/run_from_zero_host.py) | `df0643a36ab7110d0b5af9d13cd9e291bbf022f0` | 仅允许原 GitHub hosted、非 root runner；核验源码、原 unit 字节及实际 systemd/cgroup Host。 |
| [scripts/ci/run_from_zero_native.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9c1d9e310caf7ce859b374965f4debcd83d78938/scripts/ci/run_from_zero_native.py) | `e62ddc1279e165af0a5313dbd6474fd69a898ce4` | 执行原 release 构建、五个完整 named tests、原报告业务验收与终态记录。 |
| [rust-toolchain.toml](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9c1d9e310caf7ce859b374965f4debcd83d78938/rust-toolchain.toml) | `8770b1d875864c5356dc4abad904b69ec484817f` | 固定 Rust 1.95.0、minimal、clippy/rustfmt。工作流也安装 1.95.0 与该版本 rustfmt。 |
| [config/systemd/trnmponpublic.slice](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9c1d9e310caf7ce859b374965f4debcd83d78938/config/systemd/trnmponpublic.slice) | `8981b6aeed4c08c21679664940366b36a991444a` | 原固定资源父级；文件 SHA256 `74eb36a63559bf8603c15ddd3753a1db143684a2cefd84cce5aff10a76bbd622`。 |

## 可审阅的既有命令

下面是原 workflow 第 12 步的精确入口，适用范围是该原 hosted job；不应通过伪造 CI 环境变量在本机运行 Host provisioning。

```sh
python3 scripts/ci/run_from_zero_host.py -- python3 scripts/ci/run_from_zero_native.py --out "$TRNM_CI_RECEIPT_DIR/from-zero-native"
```

原 native 构建入口保持为：

```sh
cargo test --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test public_v3_from_zero --no-run --message-format=json
```

Host wrapper 先在服务配额外执行同一源码、同一构建命令的 build-only preparation。进入原固定服务后，native runner 再调用原构建入口，解析其唯一 test executable，核验并保存执行前后二进制摘要与源码身份；不是接收任意历史二进制。原构建 preparation 不被算作业务确认。

原五个 named tests 顺序保留，每个通过原 binary `--exact --nocapture --test-threads=1` 执行：

1. `caller_cpu_clock_keeps_missing_overflow_and_wrong_owner_distinct`
2. `from_zero_search_preserves_misses_exhaustion_and_full_replay_rejection`
3. `four_from_zero_w1_traces_keep_native_state_and_chainwork_unchanged`
4. `from_zero_service_shares_cpu_with_honest_work_and_reopened_owner`
5. `from_zero_signed_business_reports_confirmation_in_original_pressure_window_against_same_packet_baseline`

原脚本的构建 900 秒、每个 named native invocation 90 秒以及 job 155 分钟是不同层的执行上限；都不能替代测试内部的原四秒业务窗口。

## 原工件确认的实际环境与失败

原 `inside-before.json`（SHA256 `4dc709e356007355640125794a1a431c40ad2587b81042e8714be6168665bd21`）记录：

- `cpu.max = 25000 100000`，即共享父级 0.25 核；`cpu.max.burst = 0`。
- `memory.max = 2147483648`，`memory.swap.max = 0`，`pids.max = 256`。
- 原 runner UID/GID 1001，实际父级为 `/sys/fs/cgroup/trnmponpublic.slice`，root-owned。
- `NoNewPrivs = 1`，`CapBnd = 0000000000000000`。

原 `child-result.json` SHA256 `b624dd8f68fd721f45d9a3242294d04b80982ba4d060d61d55eaf1125394a321`，`host_errors = []`、`native_child_exit = 1`。原 prepare-build stderr 记录 release 构建成功，耗时 3m52s，没有 `UNQUALIFIED` 行；该旁证不应扩写为所有 NativeIoOwner API 已被此任务覆盖。

原 manifest 实际 Rust 为 1.95.0 / commit `59807616e1fa2540724bfbac14d7976d7e4a3860` / `aarch64-unknown-linux-gnu` / LLVM 22.1.2。其执行前后二进制 SHA256 均为 `75e3189994b7322764a47ed3f5623c274a30f91676a77199a9862333f876675d`。

原 `all_named_tests_passed = true`、`format_passed = true`，但 `failures = ["CONFIRMATION_TARGET"]`、`passed = false`、`execution_finished = false`。因此原 Rust 进程返回成功与最终业务门通过必须分开记录。pressure 原 confirmed = 0，旧失败保留。

## 新候选应如何接入

在 root 审核源文件和证据、通过原项目 preflight 后，以 exact 9c 为 parent 准备仅含本窄候选的独立提交/PR；不带 #1036 的性能研究变更。原 `on: pull_request` 会使用 PR head SHA 作为 `TRNM_EXPECTED_SOURCE_SHA`，`cross-arch-cost` matrix 会走既有完整入口。

新候选必须在其新 SHA 对应的 run/job 上验收。重跑旧 run 46270242208 仍然测试旧 9c，不能验证新代码。源文件、锁文件、测试构造、同组七包对照、六深确认、原四秒窗口、16 个客户端 worker、全部 Host 检查与原失败优先级都保持原合同；16 workers 不等于 16 个 CPU 核。

本地普通 Legacy Node 组件回归即使通过，仍带 standalone Cargo 的 SQLite I/O `UNQUALIFIED` 诊断，不能包装成上述 hosted Host/完整 NativeIoOwner/四秒业务门已过。若新 CI 此次过门，只声明该 SHA/该次原门结果；不能把跨 host 的历史耗时差异当成配对性能证据。

此记录没有修改工作流、脚本、Host unit、阈值或资源配置，没有派发运行。
