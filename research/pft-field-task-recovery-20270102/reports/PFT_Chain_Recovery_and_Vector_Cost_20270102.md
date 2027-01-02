# Chain FieldTask 恢复验收与独立 NumPy 读回成本研究

## 已完成的结果

全部 9 个经审阅产品文件已按原字节发布到 Trillionnium-Chain 的既有候选分支。14 项 Python 测试恢复重放通过；4 个真实数据任务恢复重放通过。独立 NumPy 研究读回完成了同一新进程内的 72 次预登记完整操作，四类任务相对标量读回的中位数比值为 7.16–9.01 倍。两种 Update 的研究读回仍分别为生产端耗时的 1.51 倍和 1.44 倍，因此不能声称已获得普遍低于生产成本的验证机制。

该研究没有替换冻结标量 profile，没有新增质量评估、模型选型、native/HIA 认证、实际消费、付款或共识 credit。

## 远端身份与发布范围

- 仓库：[TrillionniumFoundation/Trillionnium-Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain)。
- 候选分支：`dot/pft-raw-statistics-synthetic-relation-20261226`。
- 原父提交：`ee05baf402d81619965e53445aac02d212a9b2b1`。
- 核心实现：`34dcceb80775f9ddaab6720c6c48ba501ee3ee34`。
- 原测试：`0b451da4203b2b2355c90430b8d27477df7ce73e`。
- 原文档及唯一计划追加：[881370f8639256a27357b2073c1869d9abf5a7cd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/881370f8639256a27357b2073c1869d9abf5a7cd)。
- fresh ref 读回一致；base-to-head compare 为 ahead 3，恰好 9 文件，无删除；原唯一计划仅追加 27 行。
- 实际使用已获授权的 ProfHepta GitHub connector；HeptaRuntime owner 已停止。API 配额曾拒绝请求，恢复正常额度后原账号续推；每次使用 expected-SHA lease，未 force、未 merge main、未执行资金操作。
- `project-preflight --dev` 在实际 workspace 路径通过，26 packages；未运行完整 Rust/Clippy/HIA 认证。

## 原件恢复与真实数据闭环

冻结产品 profile SHA256 为 `d7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9`。所有 9 文件 SHA256 仍与先前独立审阅身份相同。恢复测试日志为真实新运行，14 tests passed，4.220 秒；没有重造原已丢失的 `/tmp` 日志。

真实数据任务使用冻结的 K=128、state=32、semantic output=10 Gaussian 场。编码器完全按 `((pixels / 16) - mean) @ components.T` 应用；1000 行训练标签转 one-hot；验证集仅取原前 4 行像素，验证和 test 标签均未解析。固定反馈 H 仅前 10 行对角为 0.05，其余为零。

1000 行训练对从同一 basis/scalars/masses 的零读出父场执行 mean-ridge 更新，ridge=1e-8。生成候选与冻结 selected field 的整个 canonical artifact 逐字一致，SHA256 为 `078fb6766e2df6e7a36b81dbeab1b6d432b3c0b1a4343d796144571eb59ff40d`；readout 与 4 点 semantic 最大差均为 0。受保护更新只验证 64 行训练对和 2 个指定锚点的功能，不评价新 candidate 质量。

四个恢复 manifest SHA 与原已观察任务完全一致。恢复 wall 为 8.116111260 秒（含编码、任务文件写入/压缩，imports 与最终 receipt 写入除外），全 subprocess 为 8.902583366 秒。它们与原 VM 的 6.305200319 秒是不同观察，不能替换或混算。

## 同一环境内的完整操作成本

以下均为 attempt 02：同一个 Python 进程、NumPy 2.3.5、SciPy 1.17.0、OpenBLAS 0.3.30，native pools 各限 1 thread。每个任务/引擎记录 1 warmup 和 5 timed 样本；warmup 成本与次数保留，但不进入五样本统计。没有剔除最慢样本。

计时包含 immutable-byte 重验。生产端包含每次 pinned source 加载、拟合/评估与结果 JSON 序列化；读回包含结果 JSON 解码、独立数值检查和 receipt 序列化。payload 磁盘读取、初始化导入、报告文件写入不在 warm timer 内。计数包装器只记录调用，额外开销计入。

| 固定任务 | producer 中位数 s | scalar 中位数 s | vector 中位数 s | scalar/vector | vector/producer |
|---|---:|---:|---:|---:|---:|
| 冻结场：4点 Evaluate | 0.024607 | 0.178525 | 0.023777 | 7.51 | 0.97 |
| 1000训练对：零读出父场 Update | 0.220822 | 3.012055 | 0.334431 | 9.01 | 1.51 |
| 固定反馈 H：4点 Evaluate | 0.083732 | 0.468500 | 0.064965 | 7.21 | 0.78 |
| 64训练对 + 2锚点：Update | 0.111809 | 1.151116 | 0.160879 | 7.16 | 1.44 |

五次重复的 wall time 波动明显。例如 1000-row scalar 为 1.792–6.268 秒、vector 为 0.209–0.865 秒、producer 为 0.193–0.860 秒。这里只有五次样本，未建立硬件隔离下的延迟保证；不能把中位数比值推广为所有数据/机器的固定加速。

### 全部五个计时样本

| 固定任务 | 引擎 | 五次秒数（按执行轮次） |
|---|---|---|
| 冻结场：4点 Evaluate | producer | 0.024148, 0.023235, 0.046806, 0.031754, 0.024607 |
| 冻结场：4点 Evaluate | scalar | 0.139499, 0.205176, 0.220049, 0.141969, 0.178525 |
| 冻结场：4点 Evaluate | vector | 0.021295, 0.023119, 0.023777, 0.029054, 0.024849 |
| 1000训练对：零读出父场 Update | producer | 0.859896, 0.194026, 0.193290, 0.233739, 0.220822 |
| 1000训练对：零读出父场 Update | scalar | 6.267684, 1.792220, 3.012055, 4.938301, 2.490706 |
| 1000训练对：零读出父场 Update | vector | 0.209248, 0.549034, 0.864532, 0.334431, 0.284279 |
| 固定反馈 H：4点 Evaluate | producer | 0.083732, 0.091544, 0.161873, 0.059292, 0.071563 |
| 固定反馈 H：4点 Evaluate | scalar | 0.418497, 0.325586, 0.692108, 0.468500, 0.693658 |
| 固定反馈 H：4点 Evaluate | vector | 0.062114, 0.064965, 0.078004, 0.047031, 0.307706 |
| 64训练对 + 2锚点：Update | producer | 0.111809, 0.072417, 0.147770, 0.193113, 0.096490 |
| 64训练对 + 2锚点：Update | scalar | 0.759899, 0.578126, 1.151116, 1.170609, 1.375723 |
| 64训练对 + 2锚点：Update | vector | 0.188832, 0.102148, 0.160879, 0.252662, 0.098342 |

各组件中位数相加后，1000-row producer+scalar 为 3.232877 秒，producer+vector 为 0.555253 秒，推导比值 5.82。它是两个中位数的算术和，不是额外测得的 native 端到端流水线延迟。

## 独立性、科学检查与兼容边界

研究模块不导入生产 `GaussianField`、`fit_readout`、SciPy logsumexp 或 scalar 数值实现；只复用既有 contract helpers。它用参考中心 logits、NumPy max/exp/sum、后验中心矩，重新计算 u、Z、drift、补偿 driver、归一化加权 mean-ridge 梯度和保护 nullspace 投影。NumPy/底层数值库与生产端共享，故独立性限于算法与源码，不是数值基础设施的独立实现。

小数学控制最终 7 组通过；首次 6 组和随后 7 组日志均保留。覆盖 base/feedback Solve/Evaluate、weighted mean ridge、非方阵 Z、终点时刻、零质量分量，以及错误点值/非平稳候选/变 basis/变 H/破保护/伪付款拒绝。无真实数据选型或标签参与这些控制。

点值保持 abs=1e-11、rel=1e-10；stationarity 保持 abs=1e-10、rel=1e-9；保护容差未放宽。研究保护秩采用独立 SVD admission，阈值 1e-12、十倍歧义区间拒绝；它与冻结 scalar 的两遍重正交 MGS 接受域不等价，不能直接替换现有 profile。

| 更新任务 | scalar stationarity max | vector stationarity max | scalar 锚点最大变化 | vector 锚点最大变化 |
|---|---:|---:|---:|---:|
| 1000训练对：零读出父场 Update | 3.997699e-17 | 4.224529e-17 | 0.000000e+00 | 0.000000e+00 |
| 64训练对 + 2锚点：Update | 9.943320e-18 | 1.197874e-17 | 2.325695e-15 | 2.726757e-15 |

4 点读回最大差：vector ≤5.107026e-15，scalar ≤3.941292e-15。受保护任务两种读回秩均为 2；vector 锚点奇异值约为 0.1297004 与 0.01376283。该结果仍只证明注册家族与给定输入点/更新目标的一致性，不证明全域模型效果、客户采用或链上消费。

## 冷导入、JSON 与实际重复成本

| fresh-process 导入边界 | 内部导入 s | 整个 subprocess s |
|---|---:|---:|
| scalar_api | 0.144478 | 0.341386 |
| vector_api | 0.266545 | 0.519771 |
| producer_api_and_pinned_sources | 0.734942 | 0.932166 |

未清空 OS page cache；上述是新 Python 进程导入，不是存储冷读。三个 probe 均没有 fit/query/readback。另作 96 次 JSON-only 诊断（每任务四边界，各 1 warmup+5 timed），无数值验证或 SVD。1000-row 全部 manifest/payload/result JSON 单次解码中位数为 0.093523 秒，producer result 序列化为 0.017807 秒，scalar/vector receipt 序列化约为 24/27 微秒。这些是另测诊断，不能再叠加进已经包含 JSON 的完整操作成本，也不应把不同循环的中位数相减当精确算术剖析。

成功 attempt 02 的实际计数：72 完整操作（12 warmup、60 timed），24 producer、48 数值读回，12 repeated fits，24 SVD（producer 18、vector 6、scalar 0），150 posterior blocks；内部总 wall 43.442024 秒，全 subprocess 44.214274 秒，峰值 RSS 101476 KiB。

此前 attempt 01 因 executor transport 中断而未完成：3 cold probes、20 已完成操作、13 已完成数值读回、1 fit、1 SVD；已记录完整操作耗时合计 10.190868 秒，是总成本下界，至多还有下一个未完成操作。它的源码、partial events 和中断 receipt 全保留，没有数值失败观察，没有把它的样本并入 attempt 02。两次成本研究合计至少 92 完整操作、61 数值读回、13 fit、25 SVD；模型选择次数依然为 0，新增 consensus credit 为 0。

## 文件与可追溯证据

- 远端发布：`publication_completion_20270102.json`，包含 9 个 SHA256/git blob、3 个 commit 与 fresh compare。
- 恢复测试：`recovery_replay_tests.log`、`recovery_replay_test_receipt.json`。
- 真实闭环：`integration_recovery_replay/artifacts_recovery_replay.zip`，SHA256 `8eddeb8b804cc2adef19d67aafc80412eba893e21c5359f4575a6cd38dd89c69`。
- 研究计划：`PLAN.md`、`TIMING_PLAN.md`、`attempt02_executor_recovery/RECOVERY_PLAN.md`，均早于各自真实计时。
- 研究源码 `vector_readback_v1.py` SHA256：`1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6`。研究源代码留在 workspace 自有目录，没有自动作为产品 profile 发布或激活。
- 完整计时原件：`attempt02_executor_recovery/TIMING_RESULT.json`、`timing_events.jsonl`、`benchmark_process_receipt.json`，记录全部样本、source pins、环境、计数和界限。
- 中断原件：`attempt01_executor_interrupted/INTERRUPTION_RECEIPT.json` 及该目录源代码和 partial events。

本轮没有进一步试调模型/数值容差、没有用测试集结果反向改模型、没有把服务参考账本当作真实付款，也没有声称原生 loader 已消费这些 artifacts。
