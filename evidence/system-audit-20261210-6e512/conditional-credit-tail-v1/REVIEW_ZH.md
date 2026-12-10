# 条件性 PoN credit 期望与尾界审阅

日期：2026-12-10，America/New_York。研究推导，不是执行验收；13项联合门、生产资格及量子工作资格均不变。

本轮可严格推出的条件性信用引理

以下是一个实际可证明的中间结论，不是对当前 PoN 的无条件安全证明。令 F_(i−1) 表示第 i 次机会以前的全部经典历史；要求目标 T_i 在该历史中已确定，并且有效 ticket 在给定这段历史后仍均匀分布于 256-bit 空间。假设成功条件为 ticket ≤ T_i，定义：

p_i = (T_i + 1) / 2^256；W_i = floor(1 / p_i)；Y_i = W_i · 1{成功}。

由 floor 定义直接得到 1 − p_i < p_i W_i ≤ 1，因此 E[Y_i | F_(i−1)] = p_i W_i ≤ 1。对固定有限 n 逐次取条件期望，E[ΣY_i] ≤ n；过程 Σ_(i≤n)Y_i − n 是 supermartingale。这一推导允许目标按已发生历史自适应选择，不要求始终固定难度；关键前提是目标的可预测性和每次 ticket 的条件分布。

如果还能证明物理预算 B 对所有允许实现和调度给出几乎处处的机会数上界 N_max(B)，将停止后的增量置零，可得 E[总 credit] ≤ N_max(B)。当前最关键的缺口就是尚未证明这个“物理预算 → 新机会数”关系；量子策略也不能无条件等同为经典独立尝试。该引理因此不能关闭 all-legal-resource-cost 或 quantum-work 门。

仅有期望界，最多直接得到 Markov 型尾界 Pr[ΣY_i ≥ x] ≤ min(1, n/x)，通常远不足以支撑实际共识所需的低失败概率。更强的尾界需要可用的单次 credit 界、条件方差/预算及同一网络调度模型，并与诚实进度比较。如此得到的随机过程结论仍需再推到 chain growth、chain quality 和 common prefix，不能跳步。

这是本轮方法论的可复核推进：公式、条件、结论和未满足前提都已列明；没有把代数正确、有限模型或长时实验写成全网证明。


### 8.6 从条件期望推进到可检查的尾界

在上一节同一个经典过滤历史下，进一步假定每次 credit 有可预测、统一的上界 W_i ≤ b。记 μ_i = p_i W_i、M_n = Σ(Y_i − μ_i)，则 1/2 ≤ μ_i ≤ 1，M 是鞅，单次正增量不超过 b，其可预测二次变差为 V_n = Σ p_i(1 − p_i)W_i²。对事先固定的 x > 0、v ≥ 0，Freedman 不等式给出：

Pr(存在 k：M_k ≥ x 且 V_k ≤ v) ≤ exp[−x² / (2(v + bx/3))]。

这是“偏差大且方差预算未超”的交集概率，不是以 V_k ≤ v 为条件的条件概率；不能在观察结果后任意挑选 x、v 再把它当作原先失败预算。由于 ΣY_i − k ≤ M_k，同一上界也适用于 credit 超过机会数的事件。又有 V_n ≤ nb，因此对固定有限 n：

Pr[ΣY_i ≥ (1 + ε)n] ≤ exp[−ε²n / (2b(1 + ε/3))]。

例如仅作精确十进制算术，若 ε=0.1、目标上界 δ=2^−128，充分机会数 n ≥ 18,336.0534164124 × b；b=1 时至少 18,337 次，b=2^20 时至少 19,226,745,548 次。如果只使用所有合法 target 的极粗 b=2^255，该界极弱。应当证明实际 epoch 内的 credit/方差界，而不是只写一个数学上存在、工程上无用的上界。

这个推进明确了比 Markov 更强的可用条件，但仍没有证明物理预算如何限制机会数、实际 hash 的条件均匀性、量子策略下的同类游戏、诚实网络交付以及真实接受的 credit。它不关闭 13 项联合门，也没有直接推出 common prefix。有限样本模拟不能替代这些前提。

来源：Tropp, *Freedman's Inequality for Matrix Martingales* (2011)，其中 Theorem 1.1 回述标量 Freedman 界：[论文](https://arxiv.org/abs/1101.3039)、[期刊原文第 2 页](https://projecteuclid.org/journals/electronic-communications-in-probability/volume-16/issue-none/Freedmans-inequality-for-matrix-martingales/10.1214/ECP.v16-1624.pdf#page=2)。本轮 conditional_credit_tail_arithmetic.json（SHA-256 0a249d2ea08da58f39474b8911a1334ecc5f1b5344807a8cf11365b47b5dbb77）保存派生算术，明确不是共识实验或无条件安全证明。
