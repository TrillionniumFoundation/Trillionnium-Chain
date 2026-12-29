# PenDigits 成本与数值比较口径勘误 V1

日期：2026-12-29，America/New_York。本文更正已发布方法文档的解释范围，不修改原始脚本、数据、执行回执、实验结果、归档或采用判定，也不代表新实验。

## 1. 对应原记录

原方法文档与索引位于提交 `8e224e99318a87ae4d51fc0ff77a823da7e1e3b6`。原 `METHOD_ZH.md` SHA-256 为 `9c3c64fa8799710e862a78a56ed329cbbd8cc3972dfd6efb751b16bbe8dfcdb6`，原 `ARTIFACTS_SHA256.json` SHA-256 为 `1eb352bafa1cef6c1b5ff6402fe4f09fb9a67cf1bf564ea788432f0856277aca`；均可从原提交恢复。新索引 V2 保留这些前序身份。

原实验执行的 Chain 源仍为 `15e3a72ce4e84a7940a307abb69a6e4441e26bfa`，本次文档提交不替代该源码身份。原 CPU fitter SHA-256 `75b84bb1a9288d9b1750304b87979dbbde273f5ddcf2b598be1747063ca6a2d6`、native pair driver SHA-256 `6912406c2e907afe44a1a87e583398ce7ef0dc0e86af73e5cb1234ddcd22588f` 均保持原字节。

## 2. 内部 fitter 计时不是整个进程计时

已记录的 CPU **49.461158 ms** 和 wall **56.538644 ms** 是 `pendigits_cpu_reference_fit.py` 的内部区间：在参数解析后、NumPy 导入前开始，在构造训练回执的 CPU/wall 字段时结束。它包括数据读取、拟合、独立求解控制与 fitted-heads 写出；排除 Python 启动、此前标准库导入和参数解析、训练回执写出、最后 stdout 与进程退出。

原 `training-receipt.json` 中 `training_cost_scope` 的“fitter process”措辞偏宽。为保留可追溯的原始测量，回执原字节不改，以本文解释其准确计时边界。

独立外层 `cpu-fit-request-01/OPERATOR_RESULT.json` wall 为 **96.098289 ms**，文件 SHA-256 `2be430e47ed33dd656b811326d9c18b5f973602aa3c91eade29c05d34f5d2d27`。它没有单独给出完整 fitter 进程 CPU，不能用内部 CPU 值补成该观测。

原生四臂实验外层 operator wall **10,824.335338 ms** 与 benchmark 内部 `driver_wall_ns=10740699998`（**10,740.699998 ms**）也是不同区间；两者分别保留，不能混用。所有嵌套阶段仍不能重复相加。

## 3. Q24 理论界的对象与实际检查

方法文档中的 `s` 应定义为：将已存系数视作精确数值，在同一已量化输入上计算的**精确实数仿射评分**。`s_Q` 是 Q24 整数实现的评分。原系数舍入与末次缩放推导给出的界

\[
|s_Q-s|\leq (1+\sum_j |x_j|)/(2Q)+1/Q
\]

不包括 binary64 点积与求和舍入。`2ε` 的严格最大值间隔条件也针对上述精确实数评分。

实际有限控制使用 Python binary64，原断言为 `error <= bound + 1e-12`；代码中的变量名 `exact` 不会改变数值类型。这是 3,498 行上的兼容性检查，不是全部浮点操作的形式化误差证明。原最大评分误差、行动一致计数、101 坐标有限控制和整数累加范围推导保持不变。

## 4. 不变的结论与证据

候选 future 正确率提高但出现 19 个父对候错行，retention 出现 **26 个父对候错行**，违反冻结的零 retention regression 门槛，故真实选择仍是 **NoUpdate**。实际原生计数仍为 **6,996 次 query / 3,498 个不同测试行**；candidate next-use 全集的数值兼容回放不会增加原生执行分母。

两份已存归档保持原身份：

| 归档 | 字节数 | SHA-256 |
|---|---:|---|
| `Trillionnium_Chain_R2_Native_Evidence_20261229_a053.zip` | 2,631,214 | `bfde67f0fabbfbdc34c2359baffd46661c12d00ea5030d228921ac0ba246d7d1` |
| `Trillionnium_Chain_R2_PenDigits_Evidence_20261229_a053.tar.xz` | 4,009,332 | `5756d4fcda8c3f0533023ae256e2995371db90d3e2a2d24f2e380e52bbece4e5` |

这是文档口径修正；没有重新拟合、重新选择、生产激活或资格升级。
