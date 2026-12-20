# 完整 storage chunk 批量入口与 20 项功能验收

本增量增加 `CellBep52StorageBindingV2::store_complete_storage_chunks_v1`，并在相同 lib-test ELF 中实际执行原 14 项和新增 6 项：**20 passed、0 failed、0 ignored**。本次只验收声明的本地接口行为，没有执行模型、网络流量或完整版本发布。

## 实现及保留的职责

生产增量位于 [BEP52 storage binding](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs)，六项追加控制位于 [原测试模块](../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/tests.rs)。入口接受同一 binding 的 1–8 个完整 storage chunk，要求 index 严格递增；不同合法位置可以有相同 digest。

它先检查全部位置与长度，再复制为调用内私有 bytes，逐份执行原 TCM1 digest 与 BEP52 subtree 校验，最后把同一绝对 deadline 交给已有有界 cache batch transaction。额外私有 payload 最多 32 MiB；调用者 buffer、SQLite、读回和总 RSS 不包括在这个数内。部分 transport leaf 不由该入口接受，完整 payload、TCV2、版本闭包及 owner/FinalUse 责任仍由原上层承担。

原 COMMIT 后还可能在 sidecar 检查返回错误，因此任意 Err 不能泛称绝无已提交状态。deadline 保持原合作式检查；外部进程期限不把 SQLite COMMIT 变成硬墙钟返回保证。没有修改既有 wire、stored schema、签名域、Cargo.lock、profile 或特性。

## 真实验证范围

固定构建基线为 `7f8a1446177e9f39050548528f77f09feba1aec1`，原 Cargo.lock 为 `994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87`。普通隔离构建执行原 release/locked、2 jobs、`--lib --no-run`、`--lib --tests` strict Clippy 和 fmt check，全部返回 0。完整实际 Cargo 图、来源、输出流与 ELF 保留在原审计包；139 registry 身份和 3 local 的保守包络不冒充实际 compiler-unit 图或完全 hermetic 构建。

之后只有两个预登记的 ELF 调用：先对固定模块 `--list`，再 `--test-threads=1 --nocapture` 执行同 20 个名称。它们共用 120 秒绝对截止，每进程 CPU 90 秒、AS 512 MiB、FSIZE 32 MiB/单文件、FD 64、core 0；已观测两次 CPU 合计也必须不超过 90 秒。完整 worker 180 秒 / provider 240 秒覆盖收证、归档及退出，不刷新 native 截止。

本次实际使用明确的 Desktop 本地 CPU 回退，没有把结果记成 Colab。原目录、源和 ELF 前后身份相等，两个 native 子进程以及 worker 均正常退出并被回收，无残留、清理或重试。原测试输出另列 **989 filtered out**，这些没有执行，不能算整个 lib suite 已通过。六项新控制也没有覆盖 8×4 MiB 满批。

四份完整原始输出流均保留；三份直接公开原字节，测试 stdout 使用无损 gzip 封装：

- [原列名 stdout](native-list.stdout) 与 [原列名 stderr](native-list.stderr)。
- [原 20 项 stdout 的 gzip 封装](native-tests.stdout.gz) 与 [原 20 项 stderr](native-tests.stderr)。

测试 stdout 原件为 2,399 字节，SHA-256 `3a4cc844a907d5f30981f6e1842f7215b73908cebd295ada12d0bb09a516c39f`。原 staged whitespace gate 拒绝其末尾空行，失败日志保留；未删去、改写原输出或改变门槛。公开 gzip 为 810 字节，SHA-256 `63d00c381cea8029547e61ea2fa9646731d2a0089dc028632e743210952e6e8e`；解压后与完整原件逐字节相等，包括末尾空行。gzip 时间字段为 0，不含原文件名。此表示修订没有重新执行测试。

[观察与公开映射](OBSERVATION.json) 明确每份原 member 的 bytes/SHA、原包身份、选取的资源/结果字段与未授予资格；该 JSON 是声明过的摘要表示，不冒充包含私有调度/主机字段的原终态。完整 26 成员 native 包、695 成员 build 包以及 owner/provider 后置原件在原审计档案保留，可用相应 SHA 对照。

## 结论边界与下一步

本次结果支持该 API 在所列正常及有界拒绝条件下的功能行为。观察的列表/测试进程 CPU 和墙钟包含 exec shim、监管与测试集，不能用于单项 kernel 性能、TPS、WAN 或跨实验因果加速比较。没有新增网络或模型 benchmark。

此前完整模型通路的超时仍开放，不能从 20 PASS 推断已修复；那次尚未开始把大权重文件复制到 consumer 缓存，source 侧完整校验已经完成。将新入口接入真实 18 文件通路、保留同一 120 秒 native 截止和持久 phase 记录，需要单独冻结新观察器、来源与执行计划。普通 owner、FinalUse、生产激活、长期 DA、完整模型加载及吞吐增益资格均保持 false。唯一开发计划的原历史内容完整保留。
