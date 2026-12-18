# Witness current V2：独立当前图执行入口

新增三个文件，旧 V1、V25 及所有原始验证器保持不变。
V2 明确要求 `inputs.v7` 与 `generation-payment-producer-graph.v41`；
每个合法的历史 V33/V37/V39/V40 pair 在这个新入口都被拒绝。
实际输入仍由冻结字节的 V41 reader 完整核验 Git head、source、graph、
原始 metadata、编译器和 registry。局部 metadata 控制不产生执行资格。

原 V1 中 `qualify`、`retained_driver`、`main` 三个函数的 AST 在 V2
完全保留。实际原始 qualifier、普通 Unix 场景、14 类原始 Unix 错误、
所有原始 receipt refusal、真实 process 顺序、独立 original checkout、
native/source/lineage 执行区间检查均沿原合同执行。

新工作流 checkout 当前触发提交，另行 checkout 原始
`44741f8fbd3315f1a2abdc567d715149cbdac898`，核对原始 Rust tree
`590c080d68b458b7cfc574ed368bb7bfc271a63c`；Hepta 编译器仍是固定的
`f33d8da316de8fdf27b504371f1a5310997ff548`。工作流只拥有 contents read，
保存成功和失败原始产物，保持原 60 分钟预算，不自动激活任何服务。

当前本地结果是 9 项控制通过，YAML 可解析。它们证明新入口的命名空间、
原始 execution/checker 源码保留和 workflow 接线；**尚未执行新的原生
Witness qualification**。新 runner 的实际执行必须在已提交的相同
HEAD 上，以完整原始工具链、registry、原始 source 和新编译 native
objects 完成。不能复用历史 V25 PASS 为当前图授予资格。

这一路补齐原有 Witness 传输基础组件的当前图执行入口，和 M12/Node
15 个 feature/backend context 的完整 suite 平行验收。它不替代
完整矩阵，不授予全链 PQ、独立密钥托管、WAN 或生产资格。

原始 ordinary 观察器使用真实 UnixStream::pair，普通与14类错误域均
保持原进程/服务比较；它不依赖为模型分发/命名 socket 推导吞吐结论。
