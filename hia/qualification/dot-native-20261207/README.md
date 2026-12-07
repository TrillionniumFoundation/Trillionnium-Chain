## 2026-12-07 — HIA 原生组件：检查点、入口判定与增量差异

[首批 239df6e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/239df6efc6dfb3790654b0f30905d8f740c4a63e)
交付 [M08 委员会顺序与 quorum](../../src/consensus/RELEASE_FINALITY_QUORUM.md)、
[M12 恢复检查点值](../../src/service_settlement/GENERATION_RECOVERY_CHECKPOINT_V3.md) 和
[M13 增量差异选择器](../../src/state_import/INCREMENTAL_DELTA_DERIVE_SELECTORS.md)。
同一发布源码树本地通过 6 项原 Rust 对照/原生测试、28 项项目边界控制和
仓库检查（9,528 个本地 Markdown 链接）。默认 Rust 全工作区测试构建因
Dot 验证磁盘耗尽而中止，不能当作通过；重新运行关闭 debug 符号和增量缓存，
不改变源码、锁文件、功能或测试断言。

本批增加 [M03 外部 journal 检查点解码](../../src/checkpoint_store/EXTERNAL_JOURNAL_CHECKPOINT_V1.md)、
[M04 proof ingress 只读判定](../../src/transport/PROOF_INGRESS_DECISION.md) 和
[M12 恢复上下文](../../src/service_settlement/GENERATION_RECOVERY_CONTEXT_V3.md)。
后者把真实原 Rust SQLite owner 提供的固定配置编码与 journal identity
送入原生上下文，再把原生输出送到首批检查点内核，分别与原 Rust 输出对照。
这些端到端**值计算**不授予 journal、permit、finality、Node 或生产 authority。
26 个原始 Rust 包保留、0 退役，9 项整链资格门维持 OPEN。
