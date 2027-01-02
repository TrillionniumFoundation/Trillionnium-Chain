# NLL 首跑 runner：执行前独立静态审阅

结论：在下列固定字节与六组既定测试范围内，未发现阻塞首跑的实际缺陷。
这是一份静态审阅回执；没有导入目标模块、调用科学函数、执行 fixture、编译 runner 或运行测试。
唯一 AST 操作是解析测试源码，提取 cold program 的字符串常量并核验其字节身份。
本稿不预报六组必然通过，也不把作者声明的计划计数写成已观察的执行计数。

## 1. 已全文读取的范围

所有路径均相对于 /workspace/scratch/05110bb45cdf/pft_continuation/chain/.probability_stage1。

| 相对路径 | 物理行数 | SHA256 |
|---|---:|---|
| nll_runner_v1/run_nll_once.py | 332 | 2a53de7f5c4ef9422ae26515f2f4232c580d2c9860e7ff61b3e8bca3690d46c3 |
| nll_runner_v1/stage1_run_audit.py | 325 | 16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3 |
| nll_runner_v1/stage1_run_storage.py | 240 | 7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f |
| nll_acceptance_ready_v1/test_pft_probability_nll_acceptance_v1.py | 209 | 65487978c3407dd7990a34b70d1133b036df775a727c3e3bd747aba65d791a8f |
| nll_acceptance_ready_v1/pft_probability_nll_runtime_v1.py | 204 | e8d46d525cb8ced06d7d93c9c846d705f3b2ea6547c7d3cac93a50d646136db4 |
| nll_acceptance_ready_v1/pft_probability_nll_exact_v1.py | 315 | 4e04aaea87299ea5522f0b72630ec048b45e06fffa6f18de23295d23d9f3a1f7 |
| nll_acceptance_ready_v1/pft_probability_nll_acceptance_v1.py | 239 | bb2676829bb0be8132b2974b62b21b5b48e0f8d826542b2d716ba2498f51b60c |

Journal 与 Storage 逐字等于 runner_source_v2_review_fix1 的对应文件。
Journal 与未修复旧 runner_source_v2 不同，因此应以 review_fix1 为复用来源表述。
Storage 与两者均相同；未对相同字节重复计入新的源码覆盖。
NLL SOURCE_FREEZE.json 的 SHA256 为 eb026077d18342cf988bcdd0a9651c8da423d1327795cfe1ca275c22418d98ba。
本轮未全文读取212行 NLL 规格或所有 Stage1 科学依赖；不把根代理的阅读计入我的全文覆盖。

## 2. 原程序调用语义

runner 在导入 acceptance 与 tests 前安装 runtime/exact/API hooks。
因此原文件中的 from-import 获得同一被观察函数，不会因提前绑定漏掉主要调用。
私有 isolated_reference 包装仍进入原 context manager，在原 yield 后安装只读观察器，并在同一上下文退出时清理。
没有替换 parent、counts、权重、retention、label、数值容差或 source bytes。
原始 API 的成功值与异常继续向原测试传播；观察或证据失败会使首跑未通过。

exact.Exact.check 使用 aggregate 模式；原函数仍执行，返回/抛出仍计数。
LogBounds.enclose、log_interval、主要 NLL API 和私有验证入口采用完整参数/结果捕获。
既有 encode 支持这里经过完整捕获的 Fraction、LogBounds/Exact对象、dataclass task、module、bytes、tuple及 CompletedProcess。
私有 unpack 使用 aggregate 模式，不尝试把其上下文对象伪装成完整值快照。

## 3. 原六组的静态计划

| 测试组 | Stage1 producer | 主进程 NLL 入口尝试 | 说明 |
|---|---:|---:|---|
| 01 | 2 | 2 | 单分量及有效混合 |
| 02 | 1 | 1 | 另有一次直接 evaluate_bound，不是NLL入口 |
| 03 | 2 | 2 | zero-weight 与 FieldEvaluate |
| 04 | 1 | 4 | forged counts、错误保存更新、payload pin、额外参数TypeError |
| 05 | 1 | 1 | row-mass偏移与跨零充分界 |
| 06 | 2 | 3 | 预算、错误自身freeze、错误interval；另有cold一次 |
| 合计 | 9 | 13 | 其中12返回、1参数绑定TypeError；另有1次cold NLL |

runner 的最终 frozen_plan_observed 与这一计划一致。
TypeError 发生在带额外 count_l1_error 参数调用原函数时，原测试显式要求该异常。
它计入 wrapper 的原调用尝试/抛出，不意味着原函数体完成过数学运算。
unittest 成功与准确测试数量一起约束该计划，不能仅凭总计数替代测试断言。

## 4. cold 与结束记账

原 cold program 常量 SHA256 为 9bf56f5dbfd545079a7a950828204a7d81eee4d3760b0e57fccccf01d582db6f，与runner相等。
包装核对原10元素命令、-I/-B/-c、source身份及原 kwargs，仍把原 command 传给原 subprocess.run。
timeout=30、check=True、capture_output=True、text=True 均未改变，未在cold内部加观察代码。
先保存7份输入和原程序，再调用一次原cold；返回stdout报告和失败路径均保留。
cold内部操作数明确来自原报告，没有被写成逐调用trace观察值。

主循环后的 Journal.close 只执行checkpoint、文件关闭与字节读回，没有再调用科学 API。
counts 在 frozen_plan_observed 判定后不因收尾而增加科学调用；最终 audit 仍保存完整累计计数。
normal terminal trace 必须通过末尾前缀与文件读回；存在fault/active调用时runner不能通过。
嵌套计时和cold OS子进程成本分别保留，不能把重叠区间直接相加。
没有 native 激活、自动重试或额外共识信用。

## 5. 尚待根代理完成的冻结步骤

审阅时 nll_runner_v1/RUNNER_SOURCE_FREEZE.json 尚不存在；此时runner会在来源核验处拒绝启动。
这对应根代理尚在编制的执行前freeze，不是现有数学实现缺陷。
正式首跑必须补齐并固定该manifest，覆盖runner、原字节Journal/Storage以及依赖来源，使用准确的预期SHA256。
本回执仅支持上述固定源码的首跑准备；任何后续源码改动需单列身份与审阅范围。

