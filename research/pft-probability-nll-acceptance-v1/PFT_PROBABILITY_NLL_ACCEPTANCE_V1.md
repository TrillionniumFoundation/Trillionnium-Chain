# 概率场严格 reference conditional-NLL 验收报告 v1

状态：新增源码与静态规格，尚未导入目标模块、运行新六组、计算新数值或推进 Git 分支。
本文件描述新的验收报告层，不修改原 Stage1 的 13 个文件、原 profile 或历史执行状态。

## 1. 与 Stage1 的接口

固定 Stage1 来源是 Trillionnium-Chain commit 29abf1dd04347cf14b2c665a765fbdd72a2a1ebd，
SOURCE_FREEZE SHA256 为 31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491，
profile SHA256 为 cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c。
后续首次 runner 的发布不改变上述 13 个固定输入文件。

新增 API：
```python
accept_conditional_nll(
    manifest_raw, expected_manifest_sha256, payloads, result_raw,
    stage1_root=...,
    interval_module=...,
    expected_acceptance_freeze_sha256=...,
)
```

输入是原 task 的全部 manifest/payload/result 原始字节。
不接受调用方传入的 readback、count error、epsilon、校验通过标志或替代计数。
重新加载固定 Stage1 reader，在完整 dataset 与 partition 上重新验证全部原行。
绑定数据摘要、class ordering、同一 parent、分片覆盖、实际 Ctilde、实际量化 B、query 和 producer report。

Stage1 原入口的 acceptance_policy 仍是 source-counts-rne-update-query-retention-no-nll-stage1-v1，
strict_log_nll_gate_implemented 仍为 false。
新增 acceptance_profile/report 是并列命名空间；成功不会把 Stage1 自己的声明改为严格 NLL 已通过。
FieldUpdate 可进入训练门；FieldEvaluate 返回 not-applicable，不产生训练改进结论。
不新增 FieldSolve、feedback/head/ridge/encoder 混合入口。

每次调用核验自身追加 SOURCE_FREEZE、原 Stage1 全 13 文件、固定 interval engine 源码字节。
原 reader 用私有 module alias 与受限 import 图载入；不加载 producer、NumPy 或 SciPy。
所有 alias 在调用结束后清理，只在本次调用缓存 log(2)；不跨请求缓存 counts、gates 或验收上下文。
这些源码绑定不是外部数据真实性、物理执行真实性或平台所有行为的认证。

## 2. reference 的精确定义

Stage1 对固定输入调用独立 stdlib math.log / math.exp / math.fsum 得到 binary64 gate 向量 p_i。
本层随后把这些实际浮点值解释为精确有理数，定义：

- 原始 readout U_v(x) = sum_j p_j(x) B_jv。
- 诊断归一 readout q_v(x) = U_v(x) / sum_w U_w(x)。
- 条件 NLL 使用原 bound dataset 的标签、非负权重及全局权重 W。

这不是理想实数 Gaussian exp 的误差证明。
math.exp 的跨平台/libm 误差没有在该 profile 内被向外包络，平台可能生成不同 p。
报告保存实际 Stage1 gate 行、gate 摘要、运行平台及 readback 摘要，结论只对这一次明确的 reference 成立。
归一诊断输出不宣称仍是未变换的同一个 BSDE/driver，也不改变实际原始 field artifact。

## 3. 来源误差与实际更新顺序分离

Stage1 的 source-count 检查：
以 parent B0 和实际 scalar p 重新计算所有 responsibility，按全局 W 归一；
每个贡献以 128-bit dyadic 向外取整，形成每 shard 和 global 的 reference count 区间。

Stage1 的 producer-operation 检查：
用保存的原始 binary64 Ctilde 与声明 row total，
检查非负加法树的 row-total 包络，以及实际 RN(c*B0)、RN(1-c)、
RN(Ctilde/n)、RN(complement*empirical)、RN(retained+increment) 顺序。
reference count 区间从未代替 Ctilde 形成这条运算顺序包络。

本层只在 Stage1 numerical_task=verified 后继续。
从该次新计算的 intervals、保存的 Ctilde 与精确 W，逐项重新推出可信误差。
令 shard s 的 reference 区间为 [L_s,jv,H_s,jv]，保存 raw counts 为 Ctilde_s,jv：

```
epsilon_s,jv = max(abs(Ctilde_s,jv/W - L_s,jv),
                  abs(Ctilde_s,jv/W - H_s,jv))
aggregation_jv = abs(Ctilde_global,jv - sum_s Ctilde_s,jv) / W
delta_jv = max(sum_s epsilon_s,jv + aggregation_jv,
              abs(Ctilde_global,jv/W - L_global,jv),
              abs(Ctilde_global,jv/W - H_global,jv))
```

核对所得逐项误差最大值、L1 总和和聚合误差与固定 Stage1 readback 完全一致；
另检查 interval 合并、exact global W、interval 总质量覆盖 1 与保存 normalized counts 的质量误差。
因此没有未验证的外部 epsilon 进入 NLL 门。
同一 parent、完整行覆盖、partition 重算仍是必要成本；通过元数据或另一个验收布尔值不能省略它们。

## 4. 严格接受不等式

W>0 时，Cref_jv 是精确解释 reference 的全局归一责任计数，sum Cref=1。
Cbar_jv=Ctilde_global,jv/W，且 abs(Cref_jv-Cbar_jv)<=delta_jv。

对实际保存的正系数 B0、B1，构造 log(B1_jv/B0_jv) 的有理向外区间 [l_jv,h_jv]。
令 M_jv=max(abs(l_jv),abs(h_jv))：

```
G_low  = sum_jv Cbar_jv*l_jv - sum_jv delta_jv*M_jv
G_high = sum_jv Cbar_jv*h_jv + sum_jv delta_jv*M_jv
s0min  = min_j sum_v B0_jv
s1max  = max_j sum_v B1_jv
[Lmass,Hmass] encloses log(s0min/s1max)
S_low  = G_low  + Lmass
S_high = G_high + Hmass
```

这里的 row sums 是保存 binary64 系数的精确有理和。
容许原 artifact 的 simplex tolerance，绝不把所有 row mass 静默设成 1。
Jensen/EM 责任界与公共非负 gates 给出真实 reference 的归一 NLL 改善
NLL_ref(B0)-NLL_ref(B1) >= S_ref，其中 S_ref 属于 [S_low,S_high]。

S_high 只上界这个充分条件的 functional，不是实际 NLL 改善的上界。
因此处理规则为：

| 条件 | 新报告状态 | 允许结论 |
| --- | --- | --- |
| S_low >= 0 | certified | reference conditional-NLL 非增 |
| S_low > 0 | certified | 该 reference 目标严格改善 |
| S_low < 0 <= S_high | inconclusive | 区间跨零，不能授予非增结论 |
| S_high < 0 | inconclusive | 此充分门未证明非增；不能据此声称实际 NLL 上升 |
| B1 与 B0 每项精确相同 | certified | 由恒等性直接证明目标相等，不宣称严格改善 |
| W=0 且 Stage1 验证原样更新 | not-applicable | 加权均值未定义；仅 field identity |
| Stage1 refused | refused | 无新严格证书 |
| Stage1 indeterminate / 新预算耗尽 | inconclusive | 保留预算拒绝与已完成操作 |

恒等性分支是独立的精确等式证明，不声称一般 S functional 的区间为零。
区间跨零不会通过提高精度、调整质量门或重复运行来自动变成成功。

## 5. 固定 log engine 与新层预算

固定依赖 probability_interval_acceptance.py：
SHA256 15ad7b27cfd70838770e2fe47c38624948d0c035b7ca2eb452f4b5903c3e33ba，
Git blob b0d0af450d39d53fd73b3233874b15e5e3fc9b27。
保持原文件的 MAX_PAIRS=256、MAX_INPUT_BITS=512、TERMS=32、PRECISION=128。
本层只调用其公共 log_interval，不调用/扩大原 check_update 的 256 项矩阵接口。

Stage1 可有 2048 个系数，实际 ratio 超过 512 bit 时用新的精确外层步骤：
先将 z 精确分解为 2^e*r，1<=r<2；
将 r 向外夹入固定 128-bit dyadic endpoints，单 endpoint 不超过 130 bit；
分别调用原 log_interval，并按 e 正负正确组合 log(2) 区间。
端点量化由 log 单调性包络；不把量化端点误当原值。
相同端点在一次 enclosure 内复用，log(2) 只在本次调用缓存。
零 log(1) 用精确 0，不需要 series 调用。

固定外层预算：
2048 coefficient pairs；2049 ratio 请求；
最多 4099 次公共 log_interval 调用；
2,000,000 个外层辅助 checkpoints；规范化有理 numerator/denominator 各 <=8192 bit；
decimal integer token <=2500 字符；最终报告 <=16 MiB。
单个 exact operation 的暂时整数增长有 2*8192+130 bit 的推导上限。
未修改的 log engine 内部大整数不作运行时逐项 hook；
由输入 endpoint<=130 bit 和固定 32 项推导保守临时上限 32768 bit，不能把它标作实测 peak。

engine 在 import 时已经计算一次 log(2) 的 32 项 series。
这笔导入算术包含在 import phase，不能声称未请求 log_interval 就没有执行任何 log 算术。
endpoint request、调用前 admission/budget refusal、原 log_interval invocation/return/raise、
返回后的格式检查失败与 outer checkpoints 分别计数；原函数已返回后检查失败不能改记为原函数 raise。
计数并非全部机器操作、FLOPs、支付工作量或模型收益。

## 6. 合成六组固定规格

不访问 digits、真实新标签、held-out test，不改变原六组 Stage1 suite。
新增六组仅在根节点审阅/发布后首次运行，目前尚未运行。

1. 原单 basis 1:9 权重，以及原 two-basis active-mixture fixture：
   实际 producer 生成结果，完整 Stage1 重算后新门预期 certified，严格改善。
2. 平衡 1:1 fixture 产生精确恒等 B，预期 certified equality 且 strict improvement=false。
   另对独立数学 helper 的坏系数 (.9,.1)、原 (.5,.5)、等 counts 验证 negative sufficient bound；
   只报告 inconclusive，不把这个任意 helper candidate 当有效 Stage1 更新。
3. 全零权重返回 undefined-mean/no-op；FieldEvaluate 返回不适用，无训练非增结论。
4. 伪造局部归一 counts、违背保存 Ctilde 运算顺序的 B、修改 dataset 字节绑定：
   均在来源/顺序阶段拒绝；传入额外 count_l1_error 参数必须 TypeError。
5. 近零例：B0=(2^-30,1-2^-30)，两行 weight=(2^-30+2^-81,1-2^-30)，c=1/2。
   预期实际保存 B1 第一项恰为 2^-30+2^-82，其精确 row mass >1。
   raw surrogate 的下界为正，row-mass correction 为负；
   固定 outward interval 跨零，必须 inconclusive。
   本条是冻结预期，不是已运行观察。
6. 原 reference budget=1 的拒绝保留、错误新增 freeze pin、改写 interval source、
   8193-bit 外层精确数预算拒绝，以及 fresh subprocess 的严格验收。
   cold 子进程禁止 NumPy/SciPy/producer import，固定 30 秒 timeout，无 fallback/retry。

完整通过路径计划产生 9 个实际 producer task（8 Update、1 Evaluate）；
新 NLL API 有 14 次请求，其中 1 次因额外参数在函数体前 TypeError，另含 1 次 fresh cold 请求。
这只是冻结调用计划，不替代未来的实际尝试/返回/拒绝计数。
这些测试使用实际固定 producer 生成 synthetic result；测试本身需要原 producer 的 NumPy/SciPy。
验收模块的运行依赖仅 Python 标准库（含 Fraction / resource）和固定纯 Python sources。
Linux/Python>=3.9；NumPy/SciPy distribution 版本沿用实际执行环境并留存，不伪造原 Stage1 未有的版本 pin。

## 7. 证据、费用与未完成状态

返回完整新算 Stage1 readback 及摘要、输入 payload/result 摘要、外层误差重推、逐项 log 区间、
row-mass correction、严格证书状态与分阶段 wall/CPU。
主 API 对 Stage1 validation 的三次解析路径明确列出：
validate_task、verify_result 内部 unpack、通过后的显式 context unpack。
这没有省略来源重算，也没有把重复校验称作新增收益。

报告编码失败时撤销成功状态，保留已完成 readback、调用计数、阶段成本和原拒绝；
不把已经发生的工作改写为零。突然主机丢失仍需外部一次性 runner 的已落盘账本，
该 API 本身不承诺对进程被硬终止后的内存状态持久化。

CLI 使用全新绝对结果目录和 exclusive-create 文件，保存 REQUEST、ACCEPTANCE_REPORT/ERROR、RUN_RECEIPT。
最终 receipt 自身编码排除在自报时间外；caller 完整观察可覆盖这段成本。
嵌套时间不相加制造费用。新增证书不触发 model quality、实际消费、支付、原生采用或共识权；
additional_consensus_credit 固定为 0。

本次交付只完成静态代码/规格/源码持久化。
尚未首次执行新增六组，未测运行耗时，未声称与未来理想 Gaussian-exp interval profile 互换。

## 8. 未来首次执行入口（本次不运行）

根节点先审阅并固定 SOURCE_FREEZE，设置 PFT_STAGE1_ROOT、PFT_INTERVAL_MODULE、
PFT_ACCEPTANCE_FREEZE_SHA256、PFT_BASE_MODULE、PFT_PROBABILITY_MODULE 五个明确变量，
再使用 python -B <本层目录>/test_pft_probability_nll_acceptance_v1.py。
变量分别指向固定原13文件根目录、固定interval源码、本层freeze精确SHA、固定base源码、固定probability源码。

如需完整逐调用 durable 审计，应由独立一次性封装调用这些原新六组，源码/预算先于执行冻结。
以上只是测试入口说明，不代表已提供或运行该额外审计封装。
Library 源码包包含原13文件和三份固定依赖副本，均为原字节；副本不是新的研究结果。
