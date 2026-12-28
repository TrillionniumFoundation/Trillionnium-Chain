# C19 原始 CI 功能与进程成本回读

## 结论

原测试源码为 `9ba0a3103fa9459869c774d0821e5491d46ab20d`，树为 `5fb615f6b6ae78308bea843fc8f8318c76342fd9`。同次 CI 矩阵两个任务使用同一原生二进制，五个命名功能测试及格式检查均通过。四秒确认目标仍有真实失败：关闭进程成本观测的任务在压力阶段超时；开启观测的任务完成确认。任务运行在不同 CI 虚拟机，不能推出开启观测使系统加速，四秒截止期稳定性仍未闭合。

本目录回读既有功能、来源身份和资源观测，没有重跑实验。新文档提交不能代替原测试源码。项目唯一开发计划仍为 [TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。

## 原始运行与身份

- [CI run 52236864154](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52236864154)。
- [关闭观测任务 161537073003](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52236864154/job/161537073003)：控制器 exit 1。
- [开启观测任务 161537073214](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52236864154/job/161537073214)：控制器 exit 0。

两份 ZIP 各有 88 个唯一安全成员，CRC 均通过。原下载的 300 秒超时和部分文件保留，之后从原字节偏移 HTTP Range 续传，补齐同一原件并核对上传摘要。没有通过重跑替换失败。[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 绑定原件大小、摘要及测试源码。

四个源快照均匹配上述源码与树。二进制在构建记录及执行前后清单一致：13,141,552 字节，SHA-256 `163d5cfd24f9396c68bd9f39cca24a93f3611a93097650a6b87727f783aac925`。身份一致本身不证明任务质量或去中心化共识。

## 原四秒目标

| 观测配置 | 阶段 | 确认数 | 确认延迟 | 窗内成功 head | 最长 head 间隔 | 完整状态一致 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| disabled | baseline | 1 | 3.287209054 s | 55 | 0.111818920 s | 是 |
| disabled | pressure | 0 | 未观测到 | 29 | 0.295484442 s | 否 |
| enabled | baseline | 1 | 1.301607293 s | 82 | 0.103424056 s | 是 |
| enabled | pressure | 1 | 3.205164005 s | 63 | 0.105083573 s | 是 |

disabled 压力阶段保留 `PUBLIC_REQUEST_DEADLINE`。四阶段 accounting 均闭合，接收端均匹配有效 honest prefix；这不能代替截止前确认或完整状态一致。[functional_readback.json](functional_readback.json) 保留原值及原阶段名。

## 实际进程成本

开启观测的原件有四个真实边界样本和三个相邻区间，CPU 使用本测试进程的 `CLOCK_PROCESS_CPUTIME_ID`。CPU 与墙钟区间分别精确相加到整个阶段。

| 阶段 | 整阶段进程 CPU | 整阶段墙钟 | 留存常规文件 | 逻辑字节 |
| --- | ---: | ---: | ---: | ---: |
| baseline | 0.365064449 s | 4.087898818 s | 8 | 1,907,192 |
| pressure | 0.947964021 s | 4.275343368 s | 8 | 1,907,192 |

范围包括本进程所有线程、准备、失败/取消/重试调用、独立回放、已 join 工作线程、服务关闭及状态回读；嵌套 actor/dispatch/Host 计时已包含，不能重复相加。它排除子进程、本成本记录序列化和最终报告写入。

原始四秒窗口的精确 CPU、能耗和物理网络字节仍为 null。关闭观测任务没有这些阶段成本，不能补零。逻辑文件大小不是实际磁盘写入或网络成本。[process_cost_readback.json](process_cost_readback.json) 保留边界、区间、范围及缺失值。

## 对学习链的含义

原始功能回执已能绑定准确源码与二进制，并保留失败、截止期和成本范围。训练收益、跨机器资源公平、生产激活及奖励权仍未由此建立。真实任务来源、独立前瞻结果、完整学习/推理/调度成本和 Hepta 学习 owner 调用闭环仍须单独验证。

本回读仅覆盖列明任务及字段，不代表全 CI 变绿。已登记接受门与历史失败继续保留，后续改动需要自己的实际执行证据。
