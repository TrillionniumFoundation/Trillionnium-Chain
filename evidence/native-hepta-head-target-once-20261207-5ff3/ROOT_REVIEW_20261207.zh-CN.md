# 根审计 agent 对 Stage 4 的后续复核

本记录按照根审计 agent 在本轮协作中的实际审阅消息转记。根 agent
完整阅读了 target 实现、原生测试、RESULT 和实际测试日志；没有独立重跑
Stage 4 的测试。本文件是后续审阅补充，不属于先前 54 文件原始归档
MANIFEST 的快照。

受验源码为 193664cd8c9838efbc7baae804b3eae3c25f073f，原归档提交为
e40ea8da9fd1ee83d8c886fdbbd2ad6f4433e16d。根 agent 在所声明范围内没有
发现需要阻断的实现问题，依据是：

- IMMEDIATE 事务中的目标 Intent 先于原 Node/M12 调用提交；Running
  先于固定 evaluate_panel；Complete 先于返回不允许反序列化构造的
  fresh prediction。
- 冷恢复只返回 opaque 历史数据，不能重新构造 fresh prediction。
- 完整 TSC1 条款根据真实 observation 的 payer、network 和上下文重算，
  不是仅接受调用者填入的合同摘要。
- 两库回滚负控保留目标日志，并确实证明恢复后的原 Node/M12 begin
  可以重新返回 New；目标端仍拒绝再次进入 worker。
- 实际日志是 30 通过、0 失败，以及父测试显式启动的五个子进程各自
  exit 77；顶层 ignored helper 不代表这五个退出点未执行。

结论仅覆盖目标日志独立于 Node/M12 回滚而被保留的本地模型。精确
operation/task/claim/worker 字节限制不能扩展为语义贡献去重、Sybil
抵抗或全局去重。同一主机三个目录也不是独立管理者，更不构成整个主机
或目标日志一同回滚时的保护。CPU cap 在 Stage 4 仍只是声明；当前
Evaluation 授权、独立效用、FinalUse、采用与结算均未被本审阅升级。
