# v2 观察器静态复核

仅静态源码审阅，未运行 6 个 observer controls、原六组或任何目标数值函数。

- v1 真实 timeout/SIGKILL 与 partial 证据继续独立保留，不补跑、不补齐原调用数。
- 原 13 文件、原 fixtures、冷程序、producer pins、30/600 秒及 CPU/AS/文件预算未改。
- stage1_run_support.py 逐字复用原 v1，所有 hook catalog 与 full/aggregate 作用域不变。
- 每个 API 原始 return/raise 在返回值编码之前进入内存账本；预算/序列化故障保留原计数。
- event/capture 合并为带连续 sequence 的 trace 流，未抽样/截断值，不再逐个创建并同步 capture 文件。
- 1 MiB buffer、16 MiB segment、8 MiB capture、256 MiB managed 总量均有显式边界。
- segment rollover 不 fsync；少量指定 checkpoint 才同步 dirty segments 与新 marker。
- 捕获 locator 绑定 segment 路径/offset/全局 offset/长度/hash，可恢复完整正常参数、返回与异常。
- marker 绑定逻辑 prefix 和逐 segment hash；终态 readback 验证顺序/数量/长度/内容身份。
- buffered/written/checkpointed/terminal-verified 状态分离；硬终止后未知 suffix 不填零。
- partial append 标志阻止重 append 不确定批，不用重复原数值工作修补 trace。
- 主 worker 与 cold 在 close 完成后才保存最终 audit snapshot；passed 额外要求 terminal trace 完整。
- 每个正常 cold 只设最终 checkpoint；无定时器、后台写线程或延长原 timeout。
- checkpoint/fsync/append/encode/readback 成本保留，嵌套时间不求和当作费用。
- 6 个独立 observer controls 使用 mocked fsync；它们不是实际持久性测试，也不进入原六组。
- IO 的语义变化使用新 v2 schema/目录；没有把 v1 每事件已同步承诺照搬到 v2。
- fsync returned 与物理存储/掉电存活证明严格区分；原生采用、支付、共识权仍未授权。

待根节点决定的必要验证：先核对冻结源码；若执行 controls，单独记账；
随后原六组的新尝试须保留自身独立结果与实际成本，不能覆盖 v1 的失败归档。

根节点静态修订：原函数进入前的 AuditFault 现在增加 blocked_before_original 并清除该已知阻断的 active 项；
original_invocations 保持 0，evidence_failure 与完整 fault 保留。早期调用预算拒绝不进入这段 catch，避免 double count。
独立 control06 对无法编码的 arguments 冻结 expected attempt1/blocked1/evidence_failure1/original0；尚未运行。
