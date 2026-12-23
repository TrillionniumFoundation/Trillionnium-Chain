# 独立分阶段数据下的有限时域 entropic 规划

本附录接续 [THEORY_ZH.md](THEORY_ZH.md) 的有限模型误差讨论。结论针对给定有限模型、固定正 η、无隐式折扣的精确表格回扫；不证明自然生成任务效果，也不推广到一般 NDU driver。

## 1. 模型、停止与确定性范围

设决策阶段 \(t=0,\ldots,H-1\)，\(H\ge1\)，状态集 \(\mathcal S_t\) 和非空合法动作集 \(\mathcal A_t(s)\) 均有限、预先确定。联合核 \(P_t(dr,s'\mid s,a)\) 固定，后继属于完整的 \(\mathcal S_{t+1}\)。
状态须充分表示预算、输出义务和必要历史；允许的 Markov 反馈可按阶段与状态自由拼接，不附加共享参数限制。
跨 context 的共享硬预算必须纳入共同决策过程的有限状态，不能分别优化后再声称满足总预算；不存在有限充分扩充时，本定理不适用。
固定 \(\eta>0\)，即时净奖励有确定性界 \(r_t^-\le r\le r_t^+\)，真实终端值 \(g\in[g^-,g^+]\)。终端近似 \(\widehat g\) 先裁剪到该区间，暂设 \(\|\widehat g-g\|_\infty\le\varepsilon_H\) 逐样本成立。
合法 STOP 的收益 \(h_t(s)\) 已知且确定，直接取 \(Q_t(s,\mathrm{STOP})=h_t(s)\)，不采样、不付两次终端收益。可等价转入零价值吸收态，其所有后续奖励和终端值固定为零。
奖励界包含 STOP 收益和零，终端界包含零；真实和估计吸收态价值都固定为零。于是可采用保守范围：
\[
\ell_H=g^-,\quad u_H=g^+,\qquad
\ell_t=r_t^-+\ell_{t+1},\quad u_t=r_t^++u_{t+1},\qquad
L_t=\ell_t,\quad U_t=u_t,\quad D_t=U_t-L_t.
\]
这里 \(D_t\) 是范围宽度，数据集另记作 \(\mathcal D_t\)。这些界必须覆盖总体支持，不能用样本最小值/最大值代替。
有界 payoff 的 entropic 值位于其最小值和最大值之间，因此下述回扫的 \(\widehat V_t\in[\ell_t,u_t]\)；对每个随机动作，\(r+\widehat V_{t+1}(s')\in[L_t,U_t]\)。STOP 也落入所取的保守范围。

## 2. 分阶段数据与学习规则

每个需估计的单元 \((t,s,a)\) 有预先确定的 \(N_{t,s,a}\ge1\) 个 iid 联合样本 \((R_{t,s,a,j},S'_{t,s,a,j})\sim P_t(\cdot\mid s,a)\)。
所有合法单元均须覆盖，不能只覆盖已选动作或经验可达状态；任何缺失单元或后继 continuation 都使本结果不可用，不得补零或悄悄删动作。
阶段数据集 \(\mathcal D_0,\ldots,\mathcal D_{H-1}\) 相互独立；若学习终端值，其数据 \(\mathcal D_H\) 也独立。模型、奖励定义、状态映射、η、动作顺序及训练规则均事先冻结。
同一阶段不同单元可相关，只要求各单元内部 iid 以及上述阶段独立；独立的训练随机数可并入对应阶段数据。
令 \(\mathcal F_{t+1}=\sigma(\mathcal D_{t+1},\ldots,\mathcal D_H)\)，要求 \(\widehat V_{t+1}\) 仅依赖这些未来阶段数据。全部数据可以预先采集，但不得让 \(\mathcal D_t\) 或其派生统计进入该 continuation。
设 \(K=\sum_{t=0}^{H-1}\sum_{s\in\mathcal S_t}|\mathcal A_t(s)|\ge1\)，已知 STOP/吸收单元计入 \(K\) 只是保守处理。固定总体失败预算 \(0<\alpha<1\)。
对随机动作定义真实算子与经验回扫：
\[
T_t^a v(s)=-\eta^{-1}\log\mathbb E_{P_t(\cdot\mid s,a)}
 e^{-\eta(R+v(S'))},\qquad
\widehat Q_t(s,a)=-\eta^{-1}\log\frac1{N_{t,s,a}}\sum_j
 e^{-\eta(R_{t,s,a,j}+\widehat V_{t+1}(S'_{t,s,a,j}))},
\]
\[
\widehat V_H=\widehat g,\qquad
\widehat V_t(s)=\max_{a\in\mathcal A_t(s)}\widehat Q_t(s,a),\qquad
\widehat\pi_t(s)\in\arg\max_a\widehat Q_t(s,a).
\]
已知 STOP 直接用真实收益，吸收单元直接用零；并列动作按固定顺序选择。这里要求精确有限表 max，不包含另加的神经回归或优化残差。
同一 rollout 按时间拆行通常不产生独立阶段数据；不同 row ID、文件或 provenance 标签不能证明独立性。在线自适应采样、重用本层样本调未来 target/η，也不由本证明覆盖。

## 3. 随机冻结 target 处的同时残差界

条件于 \(\mathcal F_{t+1}\)，本层 payoff \(X_j=R_j+\widehat V_{t+1}(S'_j)\) 是 iid 有界变量，且真实条件核仍是 \(P_t\)。定义归一化矩：
\[
Z_j=e^{-\eta(X_j-L_t)}\in[e^{-\eta D_t},1],\quad
\mu=\mathbb E[Z_j\mid\mathcal F_{t+1}],\quad
\widehat\mu=N_{t,s,a}^{-1}\sum_j Z_j,\quad
b_{t,s,a}=\sqrt{\frac{\log(2K/\alpha)}{2N_{t,s,a}}}.
\]
条件 Hoeffding 给出
\[
\Pr\!\left(
|\widehat\mu-\mu|>(1-e^{-\eta D_t})b_{t,s,a}
\,\middle|\,\mathcal F_{t+1}\right)\le\alpha/K.
\]
其常数来自有界变量指数矩界 \(\mathbb E[e^{\lambda(Z-\mu)}\mid\mathcal F_{t+1}]\le e^{\lambda^2(1-e^{-\eta D_t})^2/8}\)，独立相乘后以 Markov 不等式优化 λ，并合并两侧尾部。\(D_t=0\) 时误差恒为零。
两矩均至少为 \(e^{-\eta D_t}\)，故 log 的导数界和两 CE 都在 \([L_t,U_t]\) 内给出：
\[
|\widehat Q_t(s,a)-T_t^a\widehat V_{t+1}(s)|
\le \delta_{t,s,a}:=
\min\!\left\{D_t,\frac{e^{\eta D_t}-1}{\eta}
\sqrt{\frac{\log(2K/\alpha)}{2N_{t,s,a}}}\right\}.
\]
已知 STOP/吸收单元设 \(\delta_{t,s,a}=0\)，并令 \(\delta_t=\max_{s,a}\delta_{t,s,a}\)。
逐单元对条件失败概率取期望，再对全部有限单元 union bound，得到概率至少 \(1-\alpha\) 的同一事件 \(\mathcal E\)，其上所有上述双侧残差同时成立。
各阶段成功事件不必独立；不能先条件于全部数据及已选策略，再声称样本仍 iid。全动作同时覆盖后，选择依赖本层数据的 \(\widehat\pi_t\) 才是合法的后续步骤。
这里没有假设对所有 continuation 一致的统计界：集中仅发生在与本层数据独立的随机 \(\widehat V_{t+1}\) 处。

## 4. 两个独立归纳与策略误差

对随机动作，单调性和常数平移性给出
\[
\|T_t^a v-T_t^a w\|_\infty\le\|v-w\|_\infty;
\]
证明是 \(w-\epsilon\le v\le w+\epsilon\) 且 entropic 值随常数平移同量变化。固定 STOP 不依赖 continuation，故为 0-Lipschitz；有限动作 max 仍为 1-Lipschitz。
对任意可行反馈 π，定义 \(V_t^\pi(s)=-\eta^{-1}\log\mathbb E^\pi[\exp\{-\eta(\sum_{k=t}^{H-1}R_k+g(S_H))\}\mid S_t=s]\)，STOP 按吸收约定处理。固定同一个 η 时，条件期望的 tower 性给出 \(V_H^\pi=g,\ V_t^\pi=T_t^{\pi_t}V_{t+1}^\pi\)。
真实最优值满足 \(V_H^*=g,\ V_t^*=\max_aT_t^aV_{t+1}^*\)：有限动作确保最大值取到，最优反馈可逐状态拼接，单调性倒推证明其支配所有可行反馈。
给定全部训练数据，冻结整张 \(\widehat\pi\)，用同一真实核定义 \(V^{\widehat\pi}\)。评价轨迹使用独立于训练数据的环境随机性，条件于训练数据后各步核仍为 \(P_t\)；不能用被选择的训练行代替该策略价值。
记 \(B_t=\varepsilon_H+\sum_{k=t}^{H-1}\delta_k\)。在 \(\mathcal E\) 上，首先按最优值归纳：
\[
\|\widehat V_t-V_t^*\|_\infty
\le \delta_t+\|\widehat V_{t+1}-V_{t+1}^*\|_\infty
\le B_t.
\]
再单独按已学策略归纳，利用精确贪心恒等式 \(\widehat V_t(s)=\widehat Q_t(s,\widehat\pi_t(s))\)：
\[
\|\widehat V_t-V_t^{\widehat\pi}\|_\infty
\le\delta_t+\|\widehat V_{t+1}-V_{t+1}^{\widehat\pi}\|_\infty
\le B_t.
\]
两条归纳的终点误差均至多 \(\varepsilon_H\)。第二条只在 \(\widehat V_{t+1}\) 处使用统计残差，其余比较使用真算子的解析 1-Lipschitz 性，并未在随机策略价值处再套集中界。
于是对每个状态，以概率至少 \(1-\alpha\) 同时有：
\[
|\widehat V_t(s)-V_t^*(s)|\le B_t,\qquad
0\le V_t^*(s)-V_t^{\widehat\pi}(s)\le2B_t.
\]
若记 \(\delta_H=\varepsilon_H\)，根策略损失即至多 \(2\sum_{t=0}^{H}\delta_t\)，价值估计误差有更强的一倍和界。策略须是同一数据回扫得到的完整可行贪心策略；只控制 max 后的算子或已选动作均不足以替代全动作事件。
若终端误差仅以概率 \(1-\alpha_H\) 成立，总成功概率至少 \(1-\alpha-\alpha_H\)；需要总失败率 \(\alpha_{\rm total}\) 时先分配 \(\alpha+\alpha_H\le\alpha_{\rm total}\)。终端裁剪和阶段独立仍须无条件保持。
同一预定初始 law ρ 下，\(J_\rho(v)=-\eta^{-1}\log\sum_s\rho(s)e^{-\eta v(s)}\) 是 root entropic 聚合，也单调且 1-Lipschitz，故继承这些界；不得换用不同初始 law 或用条件 CE 的算术平均代替 root 目标。

## 5. 可执行训练配方

先固定全状态/动作表、预算转移、真实采样核、奖励/终端界、各单元 N 和置信预算；用独立阶段生成数据，保持 reward-successor 配对。先拟合/冻结终端，再反向回扫；禁止用本层数据重调未来 continuation。
下面是标准库流程参考：actions 是各层 state 到有序动作列的映射，data 是各层 (state, action) 到样本对的映射；counts 按 (stage, state, action) 预声明 N；known 仅存已知 STOP/吸收收益。terminal 已裁剪且含全部终端状态，bounds 存确定的 (L_t,U_t)。
调用者须先验证正 η、合法置信预算、完整动作表及确定性范围等前提。独立性不能由此循环或样本 ID 自动检查；定理使用实数算术，参考代码不提供浮点误差界。
~~~python
from math import exp, expm1, fsum, log, sqrt

def backward_table(actions, data, terminal, bounds, counts, eta, alpha, known):
    horizon = len(actions)
    cell_count = sum(len(options) for layer in actions for options in layer.values())
    values = [{} for _ in range(horizon)] + [dict(terminal)]
    policies, radii = [{} for _ in range(horizon)], {}
    for stage in range(horizon - 1, -1, -1):
        continuation = values[stage + 1]
        lower, upper = bounds[stage]
        width = upper - lower
        for state, candidates in actions[stage].items():
            scores = {}
            for action in candidates:
                cell = (stage, state, action)
                if cell in known:
                    scores[action], radii[cell] = known[cell], 0.0
                    continue
                rows = data[stage][state, action]
                payoffs = [reward + continuation[successor] for reward, successor in rows]
                if len(rows) != counts[cell] or not rows or not all(lower <= value <= upper for value in payoffs):
                    raise ValueError("incomplete samples or invalid payoff range")
                moments = [exp(-eta * (value - lower)) for value in payoffs]
                if min(moments) <= 0.0:
                    raise ArithmeticError("positive moment underflow")
                scores[action] = lower - log(fsum(moments) / len(rows)) / eta
                radii[cell] = min(width, expm1(eta * width) / eta *
                    sqrt(log(2 * cell_count / alpha) / (2 * len(rows))))
            chosen = max(candidates, key=scores.__getitem__)
            policies[stage][state], values[stage][state] = chosen, scores[chosen]
    return values, policies, radii
~~~
回扫后逐层取最大半径、加入终端误差再报告两条界；额外网络拟合、近似 argmax、数值求解或数据自适应选择的误差不包含在上述统计半径内。独立评价采样必须遵循被冻结的真实核，不用训练行冒充独立回报评价。

## 6. 保守算例与适用边界

取 \(\eta=1\)、某需估计单元 \(D_t=2\)、全家族 \(K=41\)、\(\alpha=0.05\)、每该单元 \(N=512\)。标准库算术给出：
\[
\log(2K/\alpha)=\log(1640)=7.402451520818244,\qquad
b=\sqrt{\log(1640)/1024}=0.085023270716311,
\]
\[
e^{-2}=0.135335283236613,\quad
\epsilon_{\rm moment}=(1-e^{-2})b=0.073516622292216,\quad
\delta=\min\{2,(e^2-1)b\}=0.543218446321077.
\]
这是同时覆盖分配下的单元 Q 误差半径，不是观测到的实验误差。若只有一层存在该大小的阶段误差且终端精确，策略界为 \(2\delta=1.086436892642154\)；一般时域须累加实际各层半径，K 不是时域长度。
这里 \(K=41\) 是独立参数算例。若按第 2 节的定义统计本目录实验的 41 个 context、每个 CONTINUE/STOP 两个合法动作，则 \(K=82\)，对应 \(\delta=0.5680822361600052\)、\(2\delta=1.1361644723200104\)。参考代码也采用包含已知动作的保守全表计数。
已知 STOP 的残差恒为零，因此另行采用“仅需统计估计的单元数”的计数约定时可以得到较紧分配；必须明确声明该约定，不能在同一 K 定义下混用两个数字。
仅做了上述局部 CPU 算术，没有据此运行或声称自然模型训练收益。模型/预算状态映射、独立采样与终端误差前提均需另行核实。
本结果不写入未满足资格条件的原生 population_error_bound；其 None 语义保持不变，也不产生 production 数值误差界。它不覆盖一般 NDU、连续状态 HJB、未建模 reset、共享参数全局训练最优性或真实生成接通。
