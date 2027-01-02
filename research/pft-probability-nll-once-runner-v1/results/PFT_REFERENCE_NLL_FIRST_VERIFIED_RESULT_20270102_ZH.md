# PFT 严格参考 NLL 验收：首次运行与原始证据复核

## 1. 本轮闭合结果

2027-01-02，冻结的六组新增 NLL 验收用例在 HeptaRuntime 的 ROG CPU 上首次运行通过。
原始用例、被验收代码和数值依赖均未改变；科学启动一次，自动重试零次。
根节点随后仅检查保留下来的原始字节、源码身份、调用记录和检查点，未重新运行数值函数。

这补齐了 Stage1 数值任务之外的一项具体能力：
接收原始 manifest、完整 payload、实际保存结果，重新检查其来源绑定与计算关系，
再对**固定独立 binary64 gates 作精确解释后的归一化读出**给出训练条件 NLL 非增的充分界。
caller 不能提交一个任意 count error 数字来替代独立重算。

它没有把普通 math.exp 的结果证明为理想 Gaussian 指数；
也没有声称任意平台 libm 的所有输入、泛化质量、原生 Chain 消费或付款已经通过。

## 2. 不可变来源与执行身份

- 科学源码提交：[d3caf2eb39e1e09df8f710f568c1a792fd548788](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/d3caf2eb39e1e09df8f710f568c1a792fd548788)。
- 一次执行包与 launcher 提交：[07bdf1077b84377d8867c2eda056c5d5a4d1a6d4](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/07bdf1077b84377d8867c2eda056c5d5a4d1a6d4)。
- 原始科学 source freeze：eb026077d18342cf988bcdd0a9651c8da423d1327795cfe1ca275c22418d98ba。
- Runner freeze：35534583eb379dee9f720ed2010aca5ea449b33b84b09241ee0360878c31063e。
- 执行源码 ZIP：105027 bytes；SHA256 8816a52811c3b91e8cbc8ded663862dd94eadd047f732fbb9cb931624b977d66。
- HeptaRuntime 主机与 durable job：rog / 1a2d60aa358-2493-1523。
- 幂等键：pft-reference-nll-first-20270102-05110-v1。
- 终态：succeeded，exit_code=0，日志完整，未超时，未截断。
- 原始结果：PFT_NLL_ACCEPTANCE_FIRST_TASK_RESULT_V1.json，75131 bytes，SHA256 88d7ef7e04478f44c09e2f5be3eebd7217a7ab86ee3bdb6e6589a9c80f33457f。
- 原始 ZIP：PFT_NLL_ACCEPTANCE_FIRST_EVIDENCE_V1.zip，312881 bytes，57 members，SHA256 26d3f200adc11c0c8b04c37bfea32b9b880b41c7e63d345887678ef6f9e4feb4。

ZIP 保留执行的30个来源文件、完整 worker/supervisor 结果、六组测试日志、
主进程 trace、八个检查点，以及原始冷进程程序、命令、输入字节、stdout 和资源观察。
这是一套新的 NLL 用例；没有借此重跑或替换已通过的旧 Stage1 六组用例。

Colab/Kaggle 的优先请求此前已执行：Kaggle 账户检查返回401；
Colab 的既有申请仍处于结果不确定、需要 reconciliation 的状态。
本轮实际科学运行只有上述 ROG fallback，不能计为云端运行；未重放不确定的资源申请。

## 3. 六组用例实际结果

| 冻结用例 | 实际行为 |
|---|---|
| 完整来源与严格改善 | 两个实际 producer 候选获得正的充分下降下界 |
| 参数恒等与不通过的充分条件 | 完全相同的系数确认精确零变化；独立坏候选 helper 不获得改善判定 |
| 零总权重与纯求值 | W=0 的 mean 目标未定义；FieldEvaluate 没有训练目标，均为 not-applicable |
| 伪造 counts、保存操作次序、变更 payload | 独立 Stage1 来源/关系检查拒绝；额外 caller error 参数触发 TypeError |
| 舍入行质量与近零下降 | 原始 surrogate 项为正，但实际行质量修正后跨零，正确为 inconclusive |
| 预算、冻结身份、数值依赖与冷读者 | 预算不足不产生改善；冻结或依赖变更拒绝；原样冷进程独立验收成功 |

主进程验收 API 的13次调用产生12份报告与1个预期 TypeError：

| 状态 | 次数 | 含义 |
|---|---:|---|
| certified，严格正下界 | 2 | 固定参考读出的该次训练 NLL 严格改善 |
| certified，参数恒等 | 1 | 精确零变化，不是新增学习收益 |
| not-applicable | 2 | 零权重或非训练任务 |
| inconclusive | 2 | 近零界跨零、或原来源读者预算不足 |
| refused | 5 | 来源/实际保存关系/代码身份不满足 |
| TypeError | 1 | 不允许 caller 自述误差参数 |

两个严格正下界的近似十进制值分别为 **0.25174245058249256** 和 **0.08938046892442479** nats/weighted sample。
原始报告保存的是精确有理上下界；这里的十进制只用于阅读。
这两个小型合成用例没有给出真实语言模型 benchmark 或测试集收益。

临界用例的候选第一坐标确实变化，其实际保存行和为
1 + 2^-82，而不是代数上的精确1。
因此不能把未归一化 raw pB 的改善直接当成归一化概率的改善。
该用例保留正的 raw surrogate 区间、负的行质量修正项及最终跨零区间，判为无法确定。
负的充分下界或负的充分函数上界也不自动证明真实 NLL 变差。

## 4. 原始调用与工作计量

| 被观察 API | 调用 | 原函数返回 | 原函数抛出 |
|---|---:|---:|---:|
| stage1.execute_task | 9 | 9 | 0 |
| nll.accept_conditional_nll | 13 | 12 | 1 |
| nll.reference_count_error | 4 | 4 | 0 |
| nll.evaluate_bound | 5 | 5 | 0 |
| nll.acceptance_from_bound | 5 | 5 | 0 |
| nll.LogBounds.enclose | 14 | 14 | 0 |
| log_engine.log_interval | 23 | 23 | 0 |
| private_stage1.validate_task | 10 | 9 | 1 |
| private_stage1.verify_result | 9 | 9 | 0 |
| private_stage1.unpack | 15 | 15 | 0 |
| nll.Exact.check | 1314 | 1313 | 1 |
| 原始冷进程外层 subprocess | 1 | 1 | 0 |
| 合计 | 1422 | 1419 | 3 |

该合计只覆盖声明安装的观察器，不是所有 Python 调用、CPU 指令或 FLOPs。
Exact.check 与 private unpack 是 aggregate 观察；其余93个 full calls 保留完整输入与原函数终态。
拒绝检查中的预期异常保留在计数中，未作为“无成本”或成功任务消除。
三个原函数异常分别出现在预期输入/预算拒绝路径；六组 unittest 无失败、错误、跳过或 expected failure。

完整主 trace 为1218476 bytes、777 records，含591 events 与186 captures。
八个检查点都覆盖其声明前缀，最终检查点覆盖所有记录。
trace SHA256：54ea1b75a7eacda08b846acfe96d2b8287f5c9690afa9a0312c4ec5be176fd25。
观察器 blocked_before_original=0、evidence_failures=0，没有未完成调用。

## 5. 冷读者与独立性边界

原始冷进程代码942 bytes，SHA256
9bf56f5dbfd545079a7a950828204a7d81eee4d3760b0e57fccccf01d582db6f。
10项 argv、-I/-B、原始程序与30秒 timeout 均保留。
该原始程序拒绝导入 numpy、scipy、Gaussian producer 模块，并独立调用已冻结的接受层。
返回 certified；父进程没有将 observer 注入冷进程内部。

因此，冷进程的源码自述计数被完整保留，但其内部每一次调用没有单独 trace。
独立证据检查确认这些报告和原始 stdout 相同；没有把报告一致性描述成物理执行认证。
冷读者的调用与成本不应和嵌套的主进程统计再次叠加成一个新的科学任务。

## 6. 实际耗时

| 资源观测 | 实测值 |
|---|---:|
| 完整 supervisor 子进程 wall | 0.8698781700077234 s |
| 外层回收的子进程 user CPU | 0.503485 s |
| 外层回收的子进程 system CPU | 0.057756 s |
| 外层回收子进程 peak RSS | 65328 KiB |
| 外层最终结果编码之前的 wall | 0.8946628650010098 s |
| 六组测试被包围的 wall | 0.573336748 s |
| 六组测试被包围的 CPU | 0.351316523 s |
| 原始冷进程外层 wall | 0.051365794 s |
| 冷进程回收的 user + system CPU | 0.049756 s |

这些区间相互嵌套，不能相加当作独立计算时长。
源码校验、Python 导入、参考验证、区间计算、记录序列化和 IO 都包含在对应外围观测中。
observer 事件数、数学 work units 与 wall/CPU 是不同量，均未换算为共识权重或费用。

## 7. 根节点保留证据复核

check_nll_retained_evidence.py 仅使用标准库读取已有 JSON/ZIP，不导入或调用任何科学模块。
源码 SHA256：0593b813bbdfa8d4765a4554c677cbd361601b14b44b592f827765ef0e854202。
该次检查通过，输出 NLL_FIRST_INDEPENDENT_CHECK.json。

检查包括：ZIP CRC、57个成员完整身份、30个来源字节、29个受 freeze 约束的加载身份、
worker/supervisor/outer 的相等性、源文件运行前后一致、原用例名称顺序、
93个 full-call 输入输出与原始终态、全部 capture 地址与 payload 身份、
八个持久检查点、最终计数平衡、13次验收的实际终态、原始冷程序和输入。
aggregate 调用没有逐个重建；冷进程内部调用没有补造。
该检查 wall 0.328515534 s、CPU 0.328384862 s，独立于原科学运行计量。
本检查确认保留证据内部一致，未再次数值推导每一个区间。

## 8. 当前研究意义与下一接口

“任务运行正确”与“当前实际保存结果的条件 NLL 非增”现在已有分开的可执行检查。
来源重算、保存操作次序、count 误差以及归一化行质量项均参与验收，
旧 Stage1 的只检查数值关系状态没有被偷偷提升为训练收益状态。

后续 ideal Gaussian 训练链路需要把192-bit Gaussian 区间计数、
精确 water-filling、dyadic simplex 保存、实际保存 inner gap 和当前状态停止界接起来。
该桥接使用另一套明确的数值模型，不能拿本轮 binary64-gates 结论代替。
共同热算子下的解析 cell 合成和条件 gate MM 已形成独立数学结果；
它们同样需要实际保存表示和对应有限精度验收才能进入训练执行路径。

本轮没有原生 PoN 激活、消费者接入、付款或共识信用增加。
能否成为生产 PoN 工作单位仍取决于受认可的数据来源与完整覆盖、
跨任务质量、实际消费/授权/结算、实现语义一致和可承受的验证成本。

