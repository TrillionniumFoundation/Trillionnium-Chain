# Cell release loader metadata-cache native validation

## 结论

在共享 cloud checkout 上使用官方 Rust 1.95.0 原生 Linux x86_64 工具链完成验证。四文件候选在格式化后通过默认 profile 的新缓存回归、完整 release 测试模块、strict Clippy 和既有固定矩阵完整 release 普通路径观察。未改 Cargo profile、编译器优化/断言/溢出检查配置或原实验 deadline；未提交、推送、部署。

- 基线 HEAD：`a5ddf8550c82248b027ba2ab20128adf86131e28`。候选是此 HEAD 加 `source_snapshot/` 四个文件。
- Native 验证窗口（UTC）：`2026-12-19T00:54:23.854278+00:00` 至 `2026-12-19T01:03:44.528633+00:00`；不表示持续 20 小时工作。
- `cargo fmt --all -- --check` 初次 exit 1，仅新测试文件存在排版差异；只对该文件运行 Rust 1.95 rustfmt 后，完整 workspace fmt exit 0。初始失败与修复后输出全部保留。
- 新缓存 filter：2 passed / 0 failed。完整 release 模块：15 passed / 0 failed，包含前述 2 项，因此是 15 个独立测试、13 个既有测试；其他 988 项没有执行。
- `cargo clippy --locked -p trnm-data-availability --all-targets -- -D warnings` exit 0。
- `partial_release_observer` 原始固定矩阵：6 cases / 12 phases，全部 PASS。四个 release 成员；张量 payload 为 8 MiB + 252 bytes 或 16 MiB + 252 bytes；完整 release 分别为 8,388,980 / 16,777,588 bytes。
- 所有观察保留，包含最后一项显著较慢的 16 MiB case；没有剔除慢样本、重复试到更快、放宽 deadline 或把观察标记为 qualification。

## 执行条件与源码身份

官方 rustup-init 从 static.rust-lang.org 下载并用同源 .sha256 校验，SHA-256 为 `dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13`。隔离安装于 `validation-rust195/`，不改变全局 PATH。实际查询 rustc 为 `1.95.0 (59807616e 2026-04-14)`，cargo 为 `1.95.0 (f2d3ce0bd 2026-03-21)`；工具原始输出见 initial-1/2。

使用独立 `validation-target195/`，`CARGO_BUILD_JOBS=2` 只限制构建并发。日志确认 test/dev 均为 `[unoptimized + debuginfo]`。未添加 RUSTFLAGS/CARGO_PROFILE 覆盖。依赖使用 `--locked`，Cargo.lock、Cargo.toml、四候选文件在前后检查中全部一致。`native-environment.json` 记录共享执行环境，不能声称独占硬件。

| 文件（相对 bep52_peer/） | 格式后 SHA-256 |
|---|---|
| `release.rs` | `b9057ad6ab1b05c8866b963940738c142cf7c166c5885f2002a26d149e901d61` |
| `release/loader_inputs.rs` | `5dec94429e77d4ec68b394eec35af91d96986bcd611a62e835f53b58117d7c28` |
| `release/tests.rs` | `4deab1b78f606b220a7b2a8a030df815e17c7c89f42ca0127512ebbdac48ac73` |
| `release/tests/loader_inputs.rs` | `8d00291ad532d78cc4c3758b8a55f4db623d02dcad7acddda25087f49ceb75d2` |

格式化只改变 `release/tests/loader_inputs.rs` 的排版。原 SHA-256 为 `ceda92bfd31ae8529b00d84cd3f14756f25ac3850f42dbb923bb6c382e15b61b`；其余三文件保持冻结 hash。代码直接位于共享 checkout，验证字节与待审候选一致。

## 命令与原始记录

每次构建/格式化前的 `scripts/project-preflight.sh` 均 PASS。完整命令、exit、起止时间、stdout/stderr 路径及 SHA-256 见 `initial-commands.json`、`format-commands.json`、`native-commands.json`、`observer-commands.json`。

| 阶段 | Exit | 墙钟秒（含该命令的构建） | 原始 stdout / stderr 前缀 |
|---|---:|---:|---|
| native-preflight | 0 | 1.009 | `native-preflight` |
| native-cache-tests | 0 | 197.566 | `native-cache-tests` |
| native-release-tests | 0 | 2.008 | `native-release-tests` |
| native-clippy | 0 | 48.048 | `native-clippy` |
| observer-preflight | 0 | 1.007 | `observer-preflight` |
| native-normal-observer | 0 | 292.609 | `native-normal-observer` |

实际 Cargo 参数：

```text
cargo test --manifest-path trillionnium/Cargo.toml --locked -p trnm-data-availability --lib release_loader_input_cache -- --nocapture
```

```text
cargo test --manifest-path trillionnium/Cargo.toml --locked -p trnm-data-availability --lib cell::bep52_peer::release::tests -- --nocapture
```

```text
cargo clippy --manifest-path trillionnium/Cargo.toml --locked -p trnm-data-availability --all-targets -- -D warnings
```

```text
cargo run --manifest-path trillionnium/Cargo.toml --locked -p trnm-data-availability --example partial_release_observer
```

## Metadata 微观观察

同一九成员、4,110 bytes metadata fixture，四轮 × 128 次 current() 调用，轮次交替 cached-first；focused 与 release 模块各执行一次，共八个描述性样本。uncached 路径使用改动前 current() 函数体作为 oracle；兼容的 owner 策略变化仍回到原 verifier。

- Cache 命中每次检查：min 197.945 ns，median 240.332 ns，max 909.742 ns。
- 原完整 metadata 验证每次检查：min 291.512 µs，median 554.591 µs，max 1078.723 µs。
- 八样本全部保留于 `metadata-timing-summary.json`，没有时延断言。此结果仅说明删除了重复的纯 metadata 验证成本；不能转换为 payload 下载、WAN、共识 TPS、训练吞吐或模型质量提升比例。

## 完整 release 普通路径观察

两个 loopback source 各自仅持有同一张量的互补片段。完整 producer CAS 和原始 payload 在传输前从 fixture 删除；消费者完整下载与 readback 后执行 typed tensor 遍历及 y=2*x+1 的全元素独立整数参考核对。warm 路径运行前来源线程已经关闭，使用同一 owner 和原 deadline，十二个 phase 均 PASS，所有 warm wire delta 为零，source/consumer 计数全部吻合。

| Cohort | 张量 bytes | Cold 秒 | Warm 秒 | Cold 综合 goodput MiB/s | Warm 综合 goodput MiB/s |
|---|---:|---:|---:|---:|---:|
| 0 | 8388860 | 7.286040 | 5.849706 | 1.098039 | 1.367651 |
| 0 | 16777468 | 12.313076 | 12.397335 | 1.299460 | 1.290629 |
| 1 | 16777468 | 10.144498 | 14.278734 | 1.577245 | 1.120572 |
| 1 | 8388860 | 8.526683 | 7.173215 | 0.938273 | 1.115309 |
| 2 | 8388860 | 8.641741 | 5.874234 | 0.925780 | 1.361940 |
| 2 | 16777468 | 48.001017 | 68.218408 | 0.333334 | 0.234546 |

这里的 goodput 分母包含完整获取、readback、resident admission 和 typed computation，因此不是 socket/network 独立带宽。最后 16 MiB case 的 cold 48.001 秒、warm 68.218 秒明显较慢；仍在原单 case 120 秒 deadline 内完成。共享环境与小样本不足以确定变慢原因或可靠容量边界；此记录不能用作生产 SLO。

## 静态核对与结论边界

独立核对了 version.rs 与 closure.rs：被 memoize 的 verify_for_loader 只读取不可变 manifest 和显式 owner 输入，不读取时钟、store、peer 或 revocation 状态。新缓存完整比较 commitment、closure/context、generation、profile、roles、payload/chunk budgets；字段使用穷尽解构。更换合法输入会回到原 verifier，而不是被缓存错误拒绝。

current() 的 deadline、取消标志及已锁定取消状态、plan pin 检查仍每次执行。verify_complete 的真实 payload readback、预算与尝试次数未被缓存。测试覆盖原 verifier 与缓存行为等价、合法策略调整、明确不兼容输入、取消 latch、预算和多成员共享 reservation；它不构成形式化等价证明。

本次没有执行完整 workspace 测试、所有 1,003 个 package tests、WAN/独立运营者实验、长期 DA/副本经济、Hepta FinalUse/CURRENT 集成或量子安全证明，也没有结清项目全部 blocker。此补丁关闭的是指定局部缓存优化的 native build/test/lint/普通路径复核门槛。

## 证据目录

- `source_snapshot/`：四个实际验证文件，`native-tracked.patch` 记录已跟踪文件 diff。
- `native-before/after-sources.json`、`observer-before/after-sources.json`：源码与 Cargo manifests/lockfile hashes。
- `*.stdout` / `*.stderr`：完整原始输出，包含初始 fmt 失败；`*-commands.json` 保存命令和退出状态。
- `metadata-timing-summary.json` 与 `normal-observer-summary.json`：从原始日志逐条解析，不丢弃样本。
- `native-artifact-hashes.json`：实际 unit test 和 observer ELF hashes。
- `validation-manifest.json`：打包文件的 SHA-256 清单。

HeptaRuntime read-only 探测未及时返回，未通过它启动远端 mutation/工作树/编译；本次验证改用上面的本地官方工具链。没有取消或修改其它远端作业。
