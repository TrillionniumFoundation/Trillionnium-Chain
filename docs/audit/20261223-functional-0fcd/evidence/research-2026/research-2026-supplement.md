### 2026 年服务架构研究补充

本轮另检索并阅读三项 2026 年正式会议的主办方／论文集页面。以下比较针对服务组织、调度和资源分工；没有复现这些论文的实验，也没有将其性能数字移植为本项目的结果。

| 研究 | 官方页面所述机制 | 对 Hepta 的工程启发与适用边界 |
|---|---|---|
| [OpenTela，OSDI 2026](https://www.usenix.org/conference/osdi26/presentation/yao) | 面向跨机构异构 HPC 资源的用户态服务编排；CRDT gossip 发现、统一 API、异构感知调度 | 可比较长期 provider 发现、临时计算分配和服务调度；发现信息仍须由本项目的原任务、版本与资源 owner 验收 |
| [PlanetServe，NSDI 2026](https://www.usenix.org/conference/nsdi26/presentation/fang) | 利用分散贡献节点构建 LLM serving overlay，研究网络组织、转发和服务质量验证 | 可将 provider 路径选择与 overlay 转发列为实验变量；它不提供本项目模型版本、链共识或 CURRENT/FinalUse 的现成资格 |
| [HexGen-3，ICML 2026](https://proceedings.mlr.press/v306/jiang26z.html) | 按不同推理阶段和操作分拆资源，联合调整资源分配、并行配置与异构自动扩缩容 | 可比较同一任务分布下的推理阶段调度及单位成本吞吐；公开互联网的带宽、延迟和模型边界仍须本地证据验证 |

据此提出的架构判断是：Hepta 可以独立建设 provider 发现与服务调度平面，让原版本 owner 决定授权模型，让内容网络交付不可变权重，再由原执行 owner 安排计算。能力、健康和负载的观察允许独立更新；付款、撤销和持久版本选择继续遵守各自原状态机。服务发现的收敛不能代替模型采用事务，链上有序记录也不能代替跨节点推理的实时调度。上述对应关系属于本次工程分析，尚未在 Trillionnium-Chain 中实现或测量。
