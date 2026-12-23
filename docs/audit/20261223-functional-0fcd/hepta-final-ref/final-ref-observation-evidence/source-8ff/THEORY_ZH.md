# 全局 NDU 控制联合生成：主干接续的数学约束

日期：2026-12-23。审计起点为 `17568f4011b1947a3731dbc764689244b6ef0ac5`。
本文件服务于联合经验律和 entropic backup 的原生接续；它不是全模态模型训练完成或一般 NDU 最优性的声明。

本仓此前已有完整的有限状态控制、Merton 类比边界、递归效用与梯度研究：

- [12/19 研究快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control)。
- [12/23 连续值与实际小模型实验快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223)。

下文将这些研究中的必要区分落实到本次主干 API，并推导检验它的有限模型误差与梯度条件。不把既有分支成果重新计为新研究。

## 1. 问题应当如何定义

给定输入集合 `x`、观测模态 mask、必须交付的输出集合和固定任务目标 `J`，先编码得到条件表示：

\[
c=E_\phi(x,\mathrm{observed\_mask}),\qquad
S_0=I_\theta(c,\xi,B_0,J,\mathrm{required\_mask}).
\]

`xi` 是生成随机性。输入也可以以不可变条件坐标或 cross-attention memory 贯穿后续过程。仅把输入压缩为一个确定初值，需要另外验证该状态对控制和生成是充分的；确定性初值与确定性动力学本身不会产生条件多样性。

状态至少包含：Hepta Neuron 的时序状态，各模态 latent，已有文字前缀或媒体片段，各模态进度，缓存，剩余物理预算，必要的 belief，固定任务目标，以及本次运行冻结的模型身份。若使用仓内 NDU 的内生 preference 过程，其状态也必须保留。生成状态不是 preference 的重命名。

与 `docs/learning/NDU_FBSDE_SPEC.md` 的对应是：新增受控生成状态 X，保留原有
preference P，构成增广状态 S=(X,H,P,B,...)。该规范用 U 表示递归效用、Y_T
表示独立观察的终端 outcome；本文下一节的 BSDE 变量 Y 表示效用，最终输出另记
joint outputs，两套记号不可混用。原规范的 M^P 与 M^U 是逻辑上不同的驱动，
联合约定和 martingale representation 需要明确。下面的 Brownian/标量 HJB 只在
相应合格模型中使用，不能自动覆盖任意双 martingale 或向量偏好系统。

离散 Z 回归也必须继承原规范的条件协方差约定：`Z_k Sigma_k=B_k`，其中 Sigma
是条件增量协方差，B 是效用与增量的条件交叉矩。仅在 `Sigma=dt I` 时才能写成
`Z=B/dt`。完整联合输出训练需匹配这个噪声坐标和缩放，而不是把 Z 当作参数梯度。

控制可包括各模态 refinement 的计算份额、激活的 cell、潜变量更新、生成顺序、采样参数和合法停止。最终输出由各 decoder 共同交付。固定任务要求的音频或视频不能因成本较高被任意丢弃；每一步必须保留完成所有必需输出的可执行预算。

需要区分三个时间：生成过程的进度、机器实际运行时间、参数训练迭代。改变采样步数并不等于同比改变 wall time；不同模态的一步也不具有相同成本。

## 2. 一般递归控制形式与条件

在连续、标量 BSDE、充分 Markov 状态的模型中，可写为：

\[
\begin{aligned}
dS_t &= b_\theta(t,S_t,a_t)\,dt+
        \sigma_\theta(t,S_t,a_t)\,dW_t,\\
dY_t &= -f_\eta(t,S_t,a_t,Y_t,Z_t)\,dt+Z_t^\top dW_t,\\
Y_T &= G_J(\mathrm{joint\ outputs}),\\
\sup_{\pi\in\mathcal A(B_0,J)}\;&Y_0^{\theta,\pi}.
\end{aligned}
\]

`A` 包含非预见性、可测性、预算、输出完整性以及运行授权约束。全局 NDU 是目标；portfolio choice 是被优化的控制变量。先假设 portfolio 已最优，再把它作为 NDU 的约束，会形成循环定义。

在满足解的适定性、比较原理、必要正则性和可实现控制的前提下，光滑值函数的候选 HJB 为：

\[
\partial_t V+\sup_{a\in\mathcal A(t,s)}
\left\{b\cdot\nabla V+\tfrac12
\operatorname{tr}(\sigma\sigma^\top D^2V)
+f_\eta(t,s,a,V,\sigma^\top\nabla V)\right\}=0.
\]

这条式子是上述明确模型的条件性动态规划形式。一般向量递归偏好、非 Markov 信息、非光滑边界或非比较型 driver 不能直接套用同一验证结论。仓内尚未实现这个一般求解器。

若允许停止，还需要合法停止收益与继续区间的 obstacle 条件。Hepta 的 first-passage/reset 若是边界触发，应加入对应边界重置关系；若采用强度跳跃模型，则需在生成元和递归效用中保留对应跳跃项。不能只在普通扩散 HJB 末尾加一个 reset 标签。

## 3. Merton 类比的准确范围

Merton 给出的是动态随机控制的组织方式：状态、可行控制、价值函数、局部 Hamiltonian 和反馈策略。输出模态本身不需要被当成可相加的金融资产。

三种不同的“权重”有不同动力学：

1. 若同一时刻真实混合兼容的随机收益，噪声为 `Sigma a dW`，方差确实是关于 `a` 的二次型。
2. 若控制是计算时间分配 `d tau_m = a_m dt`，且各模态噪声独立，则时间变换后的噪声为 `sqrt(a_m) sigma_m dW_m`；其生成元通常对分配份额线性。
3. 若权重是随机选择单个动作的概率，得到的是 categorical policy 的混合分布，不能直接代入同时持有资产的协方差公式。

只有局部收益、风险、约束和状态依赖满足相应凹性等条件时，Hamiltonian 才能化为可解 QP。经典常机会集和幂效用下的逆协方差比例解，不是多模态生成器的通用最优权重公式。文字、图像、音频和视频的原始输出也没有共同的线性加法空间。

## 4. 本轮原生实现的精确子问题

固定正风险参数 `eta`，对同一个已观测 `(state, action)`，联合模型保留原子：

\[
(r_i,s'_i,n_i),\qquad N=\sum_i n_i,\quad p_i=n_i/N.
\]

给定冻结 continuation `V`，定义：

\[
x_i=r_i+V(s'_i),\qquad
\mathcal C_\eta(x;p)=-\eta^{-1}
\log\sum_i p_i\exp(-\eta x_i).
\]

本 V1 的 `r` 已经是所选 profile 的净即时 outcome。没有隐式折扣、动作时长或额外成本惩罚。若需要 `exp(-rho dt)`、状态依赖 risk aversion 或不同 driver，必须另行定义 profile，不能由调用者猜测。

计算使用整数计数形成的 `n_i/N`，不用导出的 Q32 概率替代真实经验质量。Q32 投影仍可用于检查和兼容消费；它的 largest-remainder 归一化不应改变 entropic profile 的权重定义。

模型输入是不可变 `JointWorldModelV1`；公开预测对象仅用于检查。冻结目标绑定 continuation、eta 和声明的 reward contract；本次估值的 output digest 再绑定 model identity、dataset identity、state/action 和该目标。绑定保留输入身份，不自动证明其语义相容。未提供某个后继状态的值时拒绝计算，不默认为零。

`fit_joint_transition_model_verified_v1` 复用既有冻结 receipt 的 evidence membership 检查。这证明 rows 引用的 evidence 集合与被接纳的数据集一致；它没有独立认证调用者写入的 outcome 数值或 state 含义。

## 5. 为什么两个边际不够

考虑两套各含两个等质量原子的经验律。即时 outcome 的边际都是 `{-0.5,+0.5}`，后继 continuation 的边际也都是 `{-0.5,+0.5}`。

| 联合配对 | 总 payoff | eta=1 的 certainty equivalent |
|---|---|---|
| `(-0.5,-0.5)`、`(+0.5,+0.5)` | `{-1,+1}` | `-log(cosh(1)) ≈ -0.4337808305` |
| `(-0.5,+0.5)`、`(+0.5,-0.5)` | `{0,0}` | `0` |

若 STOP 的值为 `-0.2`，第一种律应停止，第二种应继续。只保留 mean outcome 和后继边际无法区分它们。

这不是旧加性 mean-outcome API 的实现错误：在线性期望的限定目标下，均值足够。它说明该 API 的信息量不足以承载本次非线性 backup；因此新增联合接口，同时保留原有 API 的语义。

## 6. 梯度与数值检验

对固定质量 `p` 和固定 eta，定义 tilted weights：

\[
w_i=\frac{p_i e^{-\eta x_i}}{\sum_jp_j e^{-\eta x_j}},
\qquad \frac{\partial\mathcal C_\eta}{\partial x_i}=w_i.
\]

同一 successor 可能对应多个不同 outcome 原子，因此：

\[
\frac{\partial\mathcal C_\eta}{\partial V(s')}
=\sum_{i:s'_i=s'}w_i.
\]

原生回归测试使用中心有限差分，特意覆盖一个后继状态被多个原子共享的情形。只验证每个原子的 tilted weight 和为一，不足以验证 continuation 的梯度聚合。

若训练参数也改变转移质量，在可微且正质量的固定支持条件下还存在：

\[
\frac{d\mathcal C_\eta}{d\theta}
=\sum_iw_i\frac{dx_i}{d\theta}
-\frac1\eta\sum_iw_i\frac{d\log p_i}{d\theta}.
\]

因此，仅有 frozen-law continuation 梯度不能声称完成 encoder、动力学和 decoder 的全模型训练。离散采样、停止和边界重置还需要对应的 score、路径或事件敏感度处理。BSDE 的 martingale integrand 也不能直接解释为神经网络权重梯度。

实现采用数值稳定计算，并拒绝不能可靠表达的有限值、指数质量或工作量。正 eta 是此接口的显式域；风险中性极限可以单独验证，不通过静默改写 eta 获得。浮点近似不构成实数算术的精确证明。

## 7. 可检查的误差界

以下是有限分布的直接推导，不依赖神经网络结构，也不构成自然任务泛化界。

### 7.1 冻结 continuation 误差

若逐原子 `|x_i-y_i|≤epsilon`，单调性和常数平移关系给出：

\[
|\mathcal C_\eta(x;p)-\mathcal C_\eta(y;p)|\leq\epsilon.
\]

证明：`y-epsilon≤x≤y+epsilon`，且 `C(y+c)=C(y)+c`。有限动作上的 `max` 同样保持该上界。因此一个已知有限时域模型的逐层一致误差可以沿递归相加。

### 7.2 联合律误差

固定同一有限支持和 payoff 范围 `[lower,upper]`，令 `delta` 为两套质量的 total variation distance，定义为最大事件概率差，亦即半个 l1 距离。指数随机变量的值域和期望下界分别是：

\[
e^{-\eta\,lower}-e^{-\eta\,upper},\qquad
e^{-\eta\,upper}.
\]

使用有界函数的 TV 不等式和 `log` 在该正区间的导数上界可得：

\[
|\mathcal C_\eta(x;p)-\mathcal C_\eta(x;\widehat p)|
\leq \frac{e^{\eta(upper-lower)}-1}{\eta}\,\delta.
\]

再由 certainty equivalent 位于 payoff 的最小值与最大值之间，可将右端与 `upper-lower` 取较小值。该界揭示风险强度或 payoff 范围增大时，模型质量误差会被显著放大；单纯降低 Bellman 拟合残差并不足够。

上述界需要一个有依据的真实律误差 `delta`。仅用经验样本估计出的 support、非零 digest 或训练损失，不能证明未观测稀有事件不存在。

### 7.3 动作排序和有限时域策略误差

若某状态所有合法动作的近似值满足 `|Qhat-Q|≤epsilon`，真实最优动作领先第二名超过 `2 epsilon` 时，排序保持。否则继续增加计算精度不一定能解决统计不可辨识性。

若一个有限时域经验模型与真实模型具有同一可行动作集合、同一停止语义，且对每个相关状态、每个合法动作及两模型所需值域内的每个 continuation，逐动作 Bellman operator 满足统一误差 `|T_t^a v - That_t^a v| ≤ delta_t`，则可对任意固定策略以及最优值分别递归使用 1-Lipschitz 性。经验模型最优策略在真实模型的损失由两边比较界定为至多 `2 sum_t delta_t`。终端值若也存在误差，须将终端误差计入该和。仅控制动作取最大值之后的算子误差，不足以得出这个策略损失界。

这项结论需要所有相关可达状态上的统一误差与可行性条件。有限实验中的平均误差、只在已选动作上的残差或单条轨迹误差，不足以满足前提。预算状态错误或遗漏 decoder cost 也不是这个数值误差界能够补救的问题。

### 7.4 从独立有界样本到条件性区间

若目标和 continuation 在采样前固定，且同一 state/action 的 payoff 是独立同分布、取值于已知 `[lower,upper]`，可对 `M = E[exp(-eta X)]` 使用有界均值集中界。设同时检查 `K` 个固定 state/action，每组各有预先确定的 `N` 个样本，`K,N≥1` 且 `0<delta_conf<1`，并令：

\[
\begin{aligned}
A &= e^{-\eta\,upper},\quad B=e^{-\eta\,lower},\\
\widehat M &= N^{-1}\sum_{j=1}^N e^{-\eta X_j},\\
\epsilon_M &=(B-A)\sqrt{\frac{\log(2K/\delta_{\mathrm{conf}})}{2N}}.
\end{aligned}
\]

有界均值不等式与 union bound 给出同时覆盖概率至少 `1-delta_conf`。令 `L_M=max(A,Mhat-epsilon_M)`、`U_M=min(B,Mhat+epsilon_M)`，则条件性效用区间为 `[-log(U_M)/eta,-log(L_M)/eta]`；实数算术中 `L_M≥A>0`。各组样本量不同时分别代入 `N_k`。每组内部需要上述独立同分布条件，组与组之间不必独立。该过程不是用单个样本均值假冒总体值。

同一数据拟合 continuation 后再直接套此界，会破坏上述冻结条件；相关轨迹、按结果挑选数据、任意自适应停止采样也不满足这里的简单固定样本前提。需要另行处理样本拆分、依赖性或同时覆盖。主干 V1 因未持有这些条件的证据，仍返回 `population_error_bound=None`。

[有限时域分阶段数据附录](FINITE_HORIZON_SPLIT_ZH.md) 给出一种具体处理：让
`Vhat[t+1]` 仅依赖未来阶段的独立数据，对本层样本条件化后推导全动作残差事件，
再分别控制最优值与学得贪心策略的真实价值。它用明确的采样/训练结构处理随机
continuation，不要求对所有 continuation 建立统一集中界；完整覆盖、总体范围、
阶段独立和精确表格回扫仍是不可省略的假设。

## 8. 全局初值效用不能换成条件效用的平均

在本固定正 eta 的 entropic profile 下，若初始 context 在动作控制前可见，则可以逐 context 求合法最优动作。但是在 context 揭示之前评价初始混合分布的 root 值时，应使用：

\[
V^\pi(c)=-\eta^{-1}\log\mathbb E[e^{-\eta X^\pi}\mid C=c],
\qquad
Y_{\mathrm{root}}^\pi=-\eta^{-1}\log\mathbb E_C[e^{-\eta V^\pi(C)}].
\]

条件效用的算术平均 `E_C[V^pi(C)]` 是另一个评价目标。

若策略类允许按 context 拼接、没有跨 context 的共享资源约束，则对每个 context 最大化条件 CE 等价于最小化该 context 的指数矩；逐项最小化也最小化总体指数矩。因此两者的逐 context 最优动作一致。但总体数值、参数共享下的训练梯度及跨 context 的折中一般不同，特殊情形可以重合；训练方案必须先选定要优化的初始条件和目标。

本目录的小实验应同时报告逐 context regret 和真实初始混合律下的 root certainty equivalent。训练数据用于动作选择；已知真律仅供 oracle 和独立解析评价。有限样本、随机种子和所有 baseline 共用相同条件，不能把训练拟合或获知真律的动作选择当成独立增益。

## 9. 训练与推理的实现顺序

1. 固定任务、跨模态一致性评价、必需输出和可计量成本。保留 frozen generator 与最强 validation-selected 固定 schedule。
2. 收集实际 `(state, action, outcome, successor, duration, resource)` 联合轨迹，明确 episode、模型版本与数据拆分。训练世界模型和 continuation，并分别检验校准与递归误差。
3. 先做生成器内部的有预算反馈控制：观察当前 latent，计算合法动作值，执行一个真实 refinement，读取真实后继，再决定下一步或停止。
4. 联合训练 encoder、Hepta 动力学和 decoder 时，重新处理动力学改变、目标版本、梯度路径与独立评价。固定一轮模型版本后才运行对应推理资格检查。
5. 比较质量、联合一致性、完整交付、diversity、实际延迟、能耗和训练成本。控制器、评价器、decoder 与失败重试必须计入总成本。

HIA 的直接机器码能力适合经过资格验证的控制内核。当前观测到的 direct Linux x86-64 profile 以整数、布尔和受检查字节缓冲为主；这不等于已具备浮点 tensor、GPU、autodiff 或完整训练 runtime。要采用定点 entropic 近似，需要单独的数值误差、范围和排序分析。

## 10. 相关原始资料

- Merton, 1971, *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*: <https://www.sfu.ca/~kkasa/Merton_71.pdf>。
- Duffie and Epstein, 1992, *Stochastic Differential Utility*: <https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf>。
- UniDiffuser, ICML 2023: <https://proceedings.mlr.press/v202/bao23a.html>。
- OmniFlow, CVPR 2025: <https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf>。
- MUNI, 作者项目页标注 NeurIPS 2026: <https://muni-proj.github.io/>。
- MPC-Flow, ICML 2026: <https://proceedings.mlr.press/v306/webber26a.html>。

这些工作分别支持递归随机控制、联合生成或推理时控制的技术基础。它们不会自动证明本仓 Hepta/NDU 的质量优势、训练优势或四模态生产完成。研究贡献应由明确的新控制结构、条件性理论与严格等成本实验共同建立。
