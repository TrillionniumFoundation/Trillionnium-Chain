# BEP52 完整 release CLI：候选与固定提交验证

当前源包含实验性 `fetch-bep52-release`，依托原 complete-release owner 进行显式 peer 获取及完整内容回读。其目标是补齐普通获取入口；持久 CURRENT、FinalUse、跨进程预算/取消、资金权限及长期 provider 验收仍有各自 owner 和验收出口。

## 独立候选的实际结果

固定 B `4fc999640173c949c2bacf8e6544b8982c9047bb` 加三份 Rust 候选，在独立 checkout/target 上取得 V4 PASS：七项真实 CLI/loopback TCP 方法，0 失败、0 忽略；libtest 6.10 秒。实际 edition 2021、严格 scoped Clippy 与 workspace fmt 均通过。14/14 阶段完整结束；原 B、2,254 项必需来源、工具/环境/配置及两份 ELF 在相应观察区间保持不变。

- [准确候选来源及七项名单](tested-candidate-manifest.json)
- [完整三文件 patch](candidate.patch)
- [V4 原汇总](v4-review/summary.json)
- [V4 真实功能输出](v4-review/stages/19-functional-tests/stdout)
- [V4 严格 Clippy 原输出](v4-review/stages/20-strict-clippy/stderr)
- [十四项 Python 来源控制](../evidence/cli-source-controls-v1/summary.json)及[原逐名输出](../evidence/cli-source-controls-v1/stderr)

七项方法包含源码声明的 27 个拒绝输入 subcase；这些 subcase 不与方法数相加。V1 在准备阶段停止，V2 的外部测试私有构造器编译失败，V3 的七项实际通过但严格 Clippy 拒绝 owned 路径分配，均保留为原阶段结果。V3 的 formatter 使用 2024 样式而 Cargo 实际按 2021 编译；V4 已按真实 2021 格式重新冻结和验证。最终比较使用借用 Path，保留原 Path component equality。

## 新整合提交的验证归属

上述候选结果不等于新整合 HEAD 验证。新固定提交上的 Node、CLI、来源门禁、双域 source carrier 和发布读回分别留证；取得终态后追加实际结果。任何阶段的未终态、失败或跳过都不登记为通过。

marker 是完整内容回读后的 exact TCV1 元数据，仍需原 loader/CURRENT/FinalUse 完成实际采用。该入口按规范成员顺序选择显式 peers，没有启用已有 parallel/window API，也没有 throughput、WAN 或独立长期保管验收。link 后 fsync/cleanup/late deadline 分支目前只有源码审阅，七项测试不覆盖其全部动态故障情况。
