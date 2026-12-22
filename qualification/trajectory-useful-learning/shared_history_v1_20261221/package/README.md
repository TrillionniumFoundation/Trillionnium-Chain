# Chain shared history V1：显式启用的共享历史存储

## 本次实际结果

固定 V4 源码在一个独立事件中完成 **90/90，0 跳过**：原有 69 项加本片 21 项。desktop 作业 `1a29f45d56a-d253-c683` 的权威终态为 exit 0，未取消、未超时、无自动重试。完整逐项状态在 [CASE_STATUS.csv](CASE_STATUS.csv)，原始 stdout/stderr、结果和外层 authority 位于 [native-gate-v1](native-gate-v1/)。

本片提供 **opt-in** 的物理表示策略。默认 raw writer、原逻辑事件/状态/terminal canonical bytes、原 native 672-byte checkpoint 及 CAS 合同保持。没有执行生产迁移、激活运行账户或修改当前生产 head；本说明生成时仍待根代理发布。

逻辑比较点为 Chain `961a67c380841b82f90af3824a0f7a157fae578f`，固定 tree `3512ffe81ccd9a72623295750efcae177e7e8cb5`。实际源码准备是在 HEAD `7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f` 上材料化的 53 文件执行闭包，不能称为完整或干净的 961a checkout。

## 改动和复核入口

生产安装增量共四个路径，均位于 `qualification/trajectory-useful-learning/`：

| 文件 | 作用 |
|---|---|
| checkpoint_history_codec.py | 严格的 state-delta / terminal-view 编解码和逐代逻辑身份验证 |
| checkpoint_history_objects.py | 共享表示读取、新写准入、全闭包预检和物化 |
| checkpoint_owner.py | 仅增加可选实际 objects 绑定与整批写前 preflight |
| test_checkpoint_shared_history.py | 10 个本地文件/计划控制及 11 个真实 native owner 用例 |

[INSTALL.patch](INSTALL.patch) 是相对于上述固定原 owner 的唯一安装补丁。原 owner 为 24,952 B，SHA256 `3b2bdb65eaf6f0ec1e70bc456c3b48b52bd752a2848a72a1f1fc24ab3e0c4906`，原件在 [before](before/)；新三个文件在该比较基线中不存在。最终四变化的完整 SHA/Git blob 见 [CORE_V4_MANIFEST.json](CORE_V4_MANIFEST.json)，完整执行输入在 [source](source/) 与 [EXECUTION_SOURCE_MANIFEST.json](EXECUTION_SOURCE_MANIFEST.json)。

调用方需显式构造 `SharedHistoryObjectsV1`、`SharedHistoryMaterializerV1(objects)`，再传入 `TrialOwner(..., materializer=...)`。策略与 owner 必须使用同一真实 objects 实例。物理对象或预先生成的退出路径不构成采用、披露、奖励、支付、共识或独立学习效用的授权。

## 存储合同与修订历史

新 state-delta 只包含一个前驱、原事件引用和本次新增字段；terminal-view 只引用一个已经验证、无 pending 的 current。每代不再复制完整 requests 或全历史引用数组。现有 raw 文件继续可读且不被重写。公开 get 返回独立 JSON 容器。

整个主计划与其确定 abort/close 的已存在叶，必须在任何新写之前完成传递依赖和 canonical 字节校验；每个计划还保留局部预检。所有终止依赖在原 native CAS 前物化、验证并耐久化。之后执行原 reserved exact 请求时，可以在 objects 配额已满的条件下不新增对象文件或字节；native journal/CAS 仍可能写入。

本次源码审阅实际修正了三个问题，原版本均保留在 [revisions](revisions/)：

1. V1 单 plan 先写 event，可能补回已有 delta 的缺失依赖；V2 增加逐 plan 写前检查。
2. 只预留 R 字节不覆盖 link 后、unlink 前退出留下的两个名称；V3 对 opt-in 的全部新对象统一预留 2R 条目字节，已存在同字对象仍先复用。默认 raw writer 未改。
3. V2 仍可能先补 primary，再验证已有 future close；V4 在首次物化之前检查 primary 与所有 completions 的整体集合，并增加真实跨 plan 负例。

这里的配额是所有目录项的 Σst_size，硬链接的两个名称会重复计费；它不代表两份已分配磁盘块。所有旧 raw、未来闭包、败选分支、孤儿和退出遗留 temporary 都保留并计额，不做 GC、提高 cap 或退还 trial/exposure/alpha。

任一 logical key 同时存在两个已知表示时拒绝，即使内容等价。运行所有 writer 必须遵守新协议；构造器不证明旧 writer 已停止。混合旧 writer、已满旧目录的自动迁移、任意外部文件破坏下的可用性均未由本片证明。

## 实际验收范围和成本

| 模块 | 实际通过 |
|---|---:|
| test_useful_learning_gate | 22 |
| test_checkpoint_transport | 7 |
| test_checkpoint_owner | 13 |
| test_hepta_g4_trial_bridge | 13 |
| test_hepta_g4_trial_native_owner | 2 |
| test_checkpoint_completion | 12 |
| test_checkpoint_shared_history | 21 |
| 合计 | 90 |

新用例实际覆盖 raw/shared 两个真实 owner 的逻辑对象及 672-byte 值对照、原历史重放、容量拒绝、满配额 reserved cancel/close、非空 raw 接续、服务重开与 stale pin、真实 CAS 竞争、ACK 丢失、预 CAS 失败、选定子进程退出点、缺 event 和跨 plan 缺 base 的拒绝。

子进程退出是指定调用边界的控制，不是机器断电或所有 fsync 故障覆盖。测试中的合成分数/成本不证明模型训练收益；小规模表示大小断言不等于 2,831 代或 512 MiB 压力实测。

| 成本口径 | 实际值 |
|---|---:|
| unittest 原始报告时间 | 45.695 s |
| launcher 结果采样墙钟 | 46.205691528040916 s |
| cgroup CPU，**since admission** | 31.657369 s |
| 已等待子进程 user / system | 29.796119 / 1.588923 s |
| cgroup memory.peak | 53,653,504 B |
| 已等待子进程 maxrss | 31,560 KiB |
| OOM / OOM kill | 0 / 0 |

CPU1、nice15、cpu.max=100000/100000、memory.max=536870912 均实际读回。CPU 240 s 的 guard 从 admission 后计，不能称为包含前置哈希的完整 job CPU 上限。墙钟 guard 为 360 s，H 的 390 s 包含最多 30 s 收尾。结果成本在最终 RESULT/manifest fsync 前采样，外层权威终态另行保留。

功能门槛之后没有修改或重新格式化源码，也没有再跑 gate。源码和同一 native 二进制的前后身份一致；两份源码快照各完整核了 53 个文件。

## 复现输入与原件

包内 [native/trnm-external-node-checkpoint-v2](native/trnm-external-node-checkpoint-v2) 是本次实际使用的原 Linux ELF，1,192,208 B，SHA256 `e8fd925bb8a71ff0c5d37e78f606bff8b55157fc7ffe7feda19e7405f1a9ea14`。它不再只由临时绝对路径指代。本轮没有编译该 ELF，也没有重新认证其原始构建工具链；[native/NATIVE_ARTIFACT_V1.json](native/NATIVE_ARTIFACT_V1.json) 明确这一范围。

原正常命令保存在 [controls/EXECUTION_PLAN_V1.json](controls/EXECUTION_PLAN_V1.json)。在兼容 Linux 环境中，可把包内 native 的绝对路径设为 `TRNM_CHECKPOINT_BIN`，在 `source/qualification/trajectory-useful-learning/` 运行该七模块 unittest 命令。原 once launcher/H_REQUEST 保留了此次具体主机与路径，供审计原事件，不应无说明复用其一次性事件目录。重放属于新事件，应保留自己的资源准入和原始结果。

原 preflight 的两次稀疏文档准备失败、后续真实 26-package preflight，以及各版源码/差分/独立审阅都保留。冻结协议和审阅内的“0 执行”是它们生成时的历史状态，不改写成事后通过。

c48d Library 两文件的原文已只读核对，其范围是另一组 TCV/BEP52/TCA3、Node SQLite/模型传输工作，不替代此 TrialOwner 结果。未复制其无关正文到本公开候选包，也未修改 Library 原件。

## 尚未关闭的成本边界

本片关闭的是累计完整历史重复落盘的物理表示与相应功能合同。空间界按所有物化尝试及其本地新增 payload 计数，包含失败重试和未来分支；调用方反复传入大 payload 或显式写全量 raw 时仍可能增长很快。

当前 reader 仍逐代重构并校验 canonical 状态。若第 i 代逻辑状态大小随 i 增长，普通 get/apply 单次可为 O(N²)，连续 N 次追加可为 O(N³)。恢复还使用一个工作状态、O(depth) 元数据以及若干 O(max_state_size) 编解码/复制缓冲。因此本结果不声称常数时间追加、端到端加速、无限寿命或完整训练系统已闭合。
