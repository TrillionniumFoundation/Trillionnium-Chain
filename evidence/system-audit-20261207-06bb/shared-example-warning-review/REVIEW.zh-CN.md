# Hepta shared example warnings：只读预审与最小候选

## 状态

输入固定在 `34890752f3a6ca87af7b3f571e6143dec72ff093`。父任务原 `--all-targets --all-features` 编译阶段已经观察到 8 项 warning；**本预审没有观察到原 Clippy lane 终态，不能把它报告为已失败或已修复通过。** 下文候选只在独立目录生成，没有编辑 root；最终仍须原完整目标、原 toolchain、原 `-D warnings` 验收。

候选为 [shared-example-warning-candidate.patch](shared-example-warning-candidate.patch)，1,432 字节，SHA-256 `35760e5fea917451ae84cc6362ef2fd41231bcd812d81429afeb170b0d46bf46`。改动两个文件：

- `examples/hepta_head_grade.rs`：仅把共享 grading 模块声明改为 `pub mod hepta_head_grading`，与已存在的 process / target / owned_target 三个入口的模块可达性一致。
- `examples/support/hepta_head_grading.rs`：仅对 `validate_retained_labels` 函数和 `GradeObservation::retained_counts` 方法分别加一个带明确 reason 的 `allow(dead_code)`。两个接口继续保持 `pub(crate)`，没有把 helper 权限扩大为 `pub`，没有 module/crate/command 级 `allow(warnings)`，没有改变任何函数体、数据字段、预算、验证、I/O、CLI、cfg 或测试。

这是针对**同一 helper 源在不同 example crate 中并不总被使用**的两个精确例外；其余六项由一致的公共 example 模块可达性消除。这里的 `pub mod` 只是 binary example 的 Rust 模块组织，不新增运行中的服务或对外 CLI。新例外不覆盖 helper 内部的其他 lint，也不覆盖其他函数。

## 实际调用与配置边界

| warning | 实际使用点与原因 | 最小处理 |
|---|---|---|
| `ProcessLimits/ProcessObservation` re-export unused，grading:583 | Linux `support/hepta_head_target_owned.rs:3–6,13–24,105`；owned target CLI:185；纯 grade 入口没有 target 模块 | grading 模块与其他入口同为 pub；不删 re-export |
| `RetainedGradeCounts` never constructed，grading:497 | retained panel 的公开观测类型:392；由 `GradeObservation::retained_counts` 构造 | 公共模块内保留原 public struct；不改字段/构造行为 |
| `validate_retained_labels` unused，grading:479 | `support/hepta_head_retained_panel.rs:231`，在 target Intent 之前验证标签/暴露集合；只经 Linux owned route 编译 | 只对本 `pub(crate)` 函数精确允许 unused 情形；保留实际调用与可见性 |
| `retained_counts` unused，grading:504 | `support/hepta_head_retained_panel.rs:423–430`，在 retained owner 持有的私有事务路径使用真实计算结果 | 只对本 `pub(crate)` 方法精确允许 unused；不暴露私有 labels、hash 或新增调用 |
| `process_cpu_ns` / `pin` / `ProcessOutput` / `run` unused，process_entry:67/87/92/100 | 真实 `hepta_head_process.rs:7` 与 `hepta_head_owned_target.rs:504` 调用 `process_entry::run`；`run` 内使用其余三项 | 公共 grading→process_entry→run 的可达性保留；不删真实 CPU 限制和输入验证 |

`hepta_head_grade.rs` 是四个入口中唯一把 grading 声明为私有 `mod` 的入口。另三个本来就使用 `pub mod hepta_head_grading`。两个 retained helper 为 `pub(crate)`，仅把父 module 改为 pub 仍不足以消除其 unused 警告；这也是为什么候选没有声称“一行 pub 就解决全部”。

`support/hepta_head_target.rs:813–821` 只在 Linux 编译 owned target / retained panel；`support/hepta_head_process_entry.rs:20–84` 保留 Linux 的真实安全读取/CPU clock 与非 Linux 的明确 unsupported 分支。候选不改变这些配置。在非 Linux 或纯 process/grade crate 中，两个 retained helper 无消费者是预期；在 Linux target crate 中仍有上表的真实消费者。使用精确 `allow` 而非 `expect`，避免它们在本来就有真实使用的目标中触发 `unfulfilled_lint_expectations`。

## 真实微型编译验证的范围

为确认 Rust 可达性规则，在 rog 自有新目录使用实际 Rust **1.95.0**、edition 2024、`-Dwarnings`，运行了三份极小独立源：

| 源形态 | 实际退出 |
|---|---:|
| 私有 module，包含 unused `pub(crate)` helper 与 public Count | 1：两个 dead-code 错误 |
| 仅把 module 改为 pub | 1：仍有 `pub(crate)` helper dead-code |
| public module，仅那个 crate-private helper 加具名 `allow(dead_code)` | 0 |

原始源、stderr、编译器 version/hash 与收据已回收校验，见 [visibility-probe-result.json](visibility-probe-result.json) 和 `visibility-probe/`。远端 job 为 `1a253ef6569-e37d-1a74d`，自身已成功终止；1 CPU、1 GiB、nice 10，无服务、无 cargo target 改动。**这只是语义微探针，不是本仓库代码的 compile/Clippy PASS，不替代最终原 lane。**

## 验收与来源传播

候选保持所有现有测试文件、`#[cfg(test)]` module、Linux / 非 Linux 分支与真实进程入口。没有为了消警告给 main 增加虚假引用，也没有把任何功能从 test build 中裁掉。`hepta_head_grading_tests.rs`、`hepta_head_process_entry.rs` 内的真实输入/CPU参数测试、process-owner 与 target/retained tests 应继续由原 all-targets lane 执行；`cargo clippy --workspace --all-targets --all-features --locked -- -D warnings` 和原 fmt gate 必须在最终 source 上运行后才能验收。

这两个 Rust 路径**不在当前 frozen / current PQ corpus 的选定 roster 中**。不要给它们虚构旧 frozen blob replacement，或为一个有明确 scope 的 source map 自动扩大资格范围。它们已被 `examples/support/distributed_source_inventory.rs` 的既有 `include_bytes` 路径纳入开发实验来源记录，路径无需增加；新 ELF 必须绑定新实际嵌入字节。`scripts/qualify_hepta_retained_panel.py:126–134` 运行时记录 grading helper 与 binary 的真实 hash，没有待更新的硬编码旧 pin；旧 campaign 的 source/ELF 身份不可回填。

最终 source 仍应由 root 的 whole-checkout / 原 native lane 收据绑定。候选函数体按字节完全保留的核验及两文件前后身份见 [candidate-identities.json](candidate-identities.json)。
