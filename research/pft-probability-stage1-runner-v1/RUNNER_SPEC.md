# Stage 1 六组首次运行：完整审计规格 v1

状态：源码与规格准备；未导入目标模块，未运行六组、producer、reader 或任何新数值。
目标是已发布 Chain candidate 29abf1dd04347cf14b2c665a765fbdd72a2a1ebd 的固定 Stage 1。
原 13 个文件保持原字节，source freeze SHA256 31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491。
本 runner 不加入新的 fixture、质量数据、接受门或故障注入用例；新严格 NLL 层是另一个未执行增量。

## 原套件与调用计划

精确六个方法：
1. test_01_evaluate_and_independent_cold_reader
2. test_02_global_raw_counts_and_exact_retention
3. test_03_contract_partition_parent_and_discriminants
4. test_04_false_local_normalization_and_false_counts
5. test_05_zero_weight_zero_mass_and_unobserved_column
6. test_06_rounding_budget_json_and_effect_separation

按冻结源码，完整通过路径计划 execute_task 8 次（1 Evaluate、7 Update），verify_result 12 次（含冷子进程 1 次）。
真实 producer responsibility_counts 14 次、merge_counts 7 次、update_from_counts 7 次、probability_outputs 8 次。
计划不替代观测；提前失败、拒绝、超时或中断必须记录实际次数，不能补跑遗漏来伪造完整运行。
每组由 unittest 原样调用一次，无自动重试；缺依赖直接失败，不跳过用例。
只有六组原断言全部通过、无 skip/expected-failure/audit fault/incomplete call、冷子进程完整且计划 API 次数实际满足，runner 才返回 passed。
这是功能与拒绝路径证据，不是质量、端到端 encoder、原生采用或费用结算证据。

## 字节与载入

调用方提供 RUNNER_SOURCE_FREEZE.json 的独立 expected SHA256。
supervisor、worker、cold bootstrap 都核验新增 runner 文件、原 Stage 1 的 13 文件与两份 producer source pins。
源码从核验后的内存字节 compile/exec；拒绝预装同名目标模块，目标模块路径用于 trace 和原测试的脚本目录绑定。
生产源码 base a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad、
probability b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67。
producer 模块通过原冻结 adapter 再次核验原文件并载入；只安装运行观察器，不改源码、数组、参数、返回值或原断言。

原 cold 程序 SHA256 为 5eb7d9712cd7af6c1266345c0146b0dc31805799f7ba50d72557e87afe02cea2。
原测试的 subprocess.run 通过观察 bootstrap 启动 fresh Python，原程序源码字节保持不变，原 30 秒 timeout/check/capture/text 参数保持不变。
bootstrap 先从已核验字节载入独立 Stage1 reader 并安装观察器，再执行原程序；因此 cold import 成本在 bootstrap 阶段记录，不藏在父进程。
它在 fresh process 中仍禁止 NumPy/SciPy/producer import，运行后再次确认未出现这些模块。
原临时 manifest/result/field/query 在原 TemporaryDirectory 删除之前逐字复制到 cold evidence 目录；不修改原输入。
实际 bootstrap 命令与原命令都保留，不声称执行的外层启动命令未变化。

## 调用审计层次

对所有被载入 Stage1 / producer 自有 Python 函数安装观察器；导入的共享 stdlib/NumPy/SciPy 实现不改写。
明确安装 GaussianField 的实际数值与序列化方法、ProbabilityCounts.__post_init__，以及 Arithmetic / OperationLedger 自有方法；不把 dataclass 自动生成的通用 dunder 当数学 API。
原测试只观察 fixture/bind 模块函数；unittest 方法由 start/stop/subtest 事件跟踪，断言实现不改写。
未调用但已安装的函数在目录内以零计数保留；未载入/未安装函数不能据缺项声称零调用。

完整记录模式用于 task、contract 的核心入口、scalar 数值入口、RNE/更新/保留界、生产模型/统计/更新/输出 API 与 cold process。
每次保留尝试、父调用、输入、原始返回/异常、返回值或原始拒绝、异常 traceback、wall/CPU，以及捕获材料的字节 hash。
纯字段/有限性/结构校验、细粒度 Fraction 辅助和少数报告辅助使用聚合模式：每次真实调用仍累计尝试/进入/成功/异常/耗时及调用边。
聚合计数在每个外层完整调用完成时 fsync 检查点，并在最终回执保存；避免把每个布尔 guard 的 I/O 误当数值工作。
突然丢失后，最后检查点以后的 helper 计数只能标 unknown，不能记零；完整调用仍有 entered/returned/raised 账本。
原始函数完成事件在后置观察器、结果序列化和存盘之前持久化；编码失败不会抹去已经发生的数值调用。
BudgetError/ContractError 的 code/details、producer receipt 及 subprocess stdout/stderr/returncode 在原异常包中保留。
观察器故障后阻止新的原始函数进入；已有结果、拒绝、partial 文件保留，整次运行失败。
这些计数不是模型收益、物理执行认证、服务费或共识权重。

## 成本边界

原函数时间包含它调用的嵌套观察器成本，排除本函数自己的返回值序列化；另记录包含返回证据处理的包络时间。
序列化、event I/O、持久写入分别累计。父子调用时间相互包含，不相加当作总计算成本。
主 worker 记录自己的 wall/CPU、reaped cold 子进程 CPU、进程 RSS；cold 独立记录自己的完整运行和阶段成本。
supervisor 记录从实际启动 worker 到退出的完整 wall，以及 Linux RUSAGE_CHILDREN 的实际增量。
OS child 总量与 worker/cold 嵌套 CPU 观察不能重复相加；launcher 自身 CPU 另列。
最终 receipt 自身编码与解释器最初启动的排除边界明确写出；supervisor 的子进程观察覆盖子进程最终 receipt 与退出。
producer source import 的 NumPy/SciPy 内部初始化包含在 import 时间中；不声称对依赖库内部所有 Python/C 调用逐项认证。
观察 profile 固定常见 BLAS/OpenMP 线程环境为 1；这是首次受控运行条件，不作此前不同环境耗时的比较。

## 固定资源与失败

Linux；整个 worker 最大 wall 600 秒、CPU 360 秒、虚拟地址空间 2 GiB、单文件 32 MiB。
每进程审计调用上限 100,000；每进程 managed evidence 上限 256 MiB，单次值捕获 8 MiB，emergency 1 MiB。
启动前输出盘至少 512 MiB 可用；cold 仍保持原测试的 30 秒 timeout，不为了通过更改原 fixture。
所有运行目录须全新绝对路径且在 Stage1/runner 源目录之外；文件 exclusive create，已有结果不覆盖。
超时 supervisor 终止整个 worker process group，保留 stdout/stderr 与缺失/未完成状态，不自动重跑。
部分完成的 suite、调用计数、冷进程回执、故障和原始 unittest 日志均保留；序列化失败不改写成零工作。
这些故障保留路径当前仅静态审阅，未执行故障演练。

## 未来运行命令

python -I -B run_stage1_once.py --stage1-root <固定Stage1根目录> --base-module <精确base源码> --probability-module <精确概率源码> --output <新绝对目录> --freeze-sha256 <追加freeze的SHA256>

运行由根节点在静态审阅与发布之后安排。本次不运行、不推进 branch、不修改 Stage1 的历史未执行描述。
