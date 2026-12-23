# V2 单次实时观察

此目录仅保存一次只读构建进度观察，**不构成 V2 的终态或资格结果**。

2026-12-23 12:09:39 UTC（纽约时间 07:09:39），原生 controller job `1a2a2c5fd37-d253-12c9f` 的权威状态为 `running`。default 与 selected 的最新目录分别为 `002-default-unit-build` 和 `002-selected-unit-build`；两处尚未写出完成命令记录，stderr 末尾均正在编译 `trnm-pon-node`。

[snapshot.raw.json](snapshot.raw.json) 是只读快照进程的完整原始 stdout，共 19,802 字节；其中的 stdout/stderr 仅是当时末尾片段，明确标记仍可能改变。[runtime-receipt.json](runtime-receipt.json) 保存 controller 单次状态、快照进程的终态和完整日志读取凭据。快照进程 job `1a2a2ce9909-d253-12d7a` exit 0 仅表示读取成功；它不表示被观察的编译或测试成功。

本次没有启动 compiler/test，没有循环监控，没有修改源码、索引、缓存或 V2 输出。V2 正式结果需在原 controller 终态后另外归档。

后续 V2 已进入取消终态，原始取消请求及部分完成结果见 [V2 正式归档](../native-final-v2/README.md)。本目录仍保留较早时刻的单次观察，原始快照与读取凭据不变。

## 后续 V3 终态

同一固定提交的 V3 随后完成 18/18 阶段 PASS；原 summary、来源前后和六份 ELF 身份已独立核对，见 [V3 最终归档](../native-final-v3/README.md)。这一增量不改写本目录保留的原运行或实时快照状态，也不代表整链验收。
