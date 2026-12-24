# 自适应 target 与精确整数信用：独立条件推导

日期：2026-12-19（America/New_York）。基线：`358568c4b1c409bb6aea861235f0a465dca8cc5d`。本文件是仓库外的审阅材料，没有修改原生源码、工作规则、联合合同、参数、准入或生产开关。证据等级：**条件数学证明及固定源码核对**；没有新增网络、原生或资源实验。

## 1. 这一步具体推进什么

现有 `TIME_UNIFORM_CREDIT_BOUND_V1.md` 已证明一般条件指数矩到时间统一尾界的接口；`STATEFUL_RESOURCE_TAIL_V1.md` 已保留初始帮助和量子残余状态。这里不重新宣称这些一般工具为新结果，而是把其中一个未实例化的矩条件，专门化为 **经典首次票据揭示模型中的 native inclusive-target 整数信用**，给出随 target 变化的精确补偿项及其全 target 上界。

该特例可以支持 `time-target-credit` 和 `adversarial-credit-tail` 的一个窄子问题。它没有证明 W1 满足经典均匀票据、完整独立计数、资源预算或理想/真实耦合前提，也没有覆盖量子查询策略、完整投递或原生 common-prefix 归约。因此，**13 项义务继续 OPEN、18 个参数继续 null，实际终身失败界继续 null，HOLD_NO_GO 保持**。

## 2. 已核对的源码事实

以下链接固定到上述 commit，行号仅用于精确审阅定位：

| 源码 | 已核对事实 |
|---|---|
| [consensus.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-pon-node/src/consensus.rs#L141-L147) | `required_work` 拒绝 T=0，执行 `floor(2^256/(T+1))`。|
| [consensus.rs retarget](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-pon-node/src/consensus.rs#L188-L213) | 分支端点推导 target，经 span clamp 后最终 target 下限为 1。局部四倍 span clamp 不是固定的全历史信用上限。|
| [pon_work.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs#L744-L758) | ticket 由 challenge 与 trace claim 计算；`ticket > target` 拒绝。源码明确 passing filter 不能构造 VerifiedWork。|
| [pon_wire.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-protocol/src/pon_wire.rs#L170-L175) | PNH1 challenge 与 block identity 绑定 header encoding；两者域不同。|
| [pon_growth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-protocol/src/pon_growth.rs#L34-L41) | PGH2 使用各自的 challenge/block 域及完整 growth encoding。不能把两类已执行观察合并成同一 packet。|

哈希域和字节绑定是源码事实；随机预言机性质、碰撞失败预算与“每项新信用唯一对应首次揭示”仍是待证明的密码学及计数前提。

## 3. 前提必须完整陈述

令 N=2^256。在一个经典概率空间上，F_(i-1) 表示第 i 次首次票据揭示前的完整经典历史。允许任意适应性选择父分支、任务、target、停止和公开时机，但要求：

1. 第 i 个目标 T_i 在揭示前已固定且 F_(i-1) 可测，1≤T_i≤2^256−1。定义 p_i=(T_i+1)/N、w_i=floor(N/(T_i+1))。
2. X_i∈{0,1} 表示这一次新票据是否通过 inclusive-target filter，满足 `P(X_i=1 | F_(i-1)) ≤ p_i`。这里是显式条件假设；不能由哈希位数或观察到的通过频率直接推出。
3. 所有可能贡献新信用的首次揭示都进入同一计数，包括失败、无效、被取消、尚未公布和其他分支上的查询。反复读取同一个已知票据不算 fresh；已知赢家、预处理、公共帮助及没有先查询就提交给验证者的猜测，必须在初态或相应揭示计数中覆盖，不能免费遗漏。
4. 完整有效且唯一的新信用，被某个首次成功揭示唯一覆盖，其权重就是该揭示已承诺 target 的 w_i；同一个成功揭示不能支付多个信用身份。若将此解释到实际协议，完整证明、有效父历史和绑定约化仍需单独证明。

定义 `S_n = sum_(i≤n) w_i X_i`。这是所有成功 **过滤票据** 的保守累计信用上界，不是全部都已通过 W1 完整验证的信用。若初始可释放库存为 I_0，则完整有效信用至多 I_0+S_n；只有在上述计数覆盖成立时才能使用这个比较。

“一次揭示”不是一次完整矩阵计算、一个 CPU 秒、一枚量子门，也不是一个已经接受的区块。把揭示数量接到任何实际资源上限，仍需单独的全算法资源约化。该条件模型没有提供它。

## 4. 精确的自适应 target 补偿项

固定 θ>0，必须在观察本项结果前选定。取

\[
\psi_i(\theta)=\log\{1+p_i[\exp(\theta w_i)-1]\},\qquad
\Psi_n(\theta)=\sum_{i=1}^n\psi_i(\theta).
\]

这里的 ψ_i 是把条件通过率上限 p_i 代入得到的 Bernoulli 上补偿项；实际条件通过率严格小于 p_i 时，它不一定等于真实 log-MGF。“精确”指保留 inclusive-target 和整数 floor 后的明确上包络公式，没有以连续 difficulty 近似替换。

则

\[
M_n=\exp\{\theta S_n-\Psi_n(\theta)\},\qquad M_0=1
\]

是非负 supermartingale。证明不要求不同票据独立：若 q_i=P(X_i=1|F_(i-1))，则 q_i≤p_i 且 exp(θw_i)≥1，所以

\[
\mathbb E[e^{\theta w_iX_i}\mid F_{i-1}]
=1+q_i(e^{\theta w_i}-1)
\le e^{\psi_i(\theta)}.
\]

乘以前一步的 M_(i-1) 并取条件期望即可。所有项有限且非负，逐步可积。于是对任意 α∈(0,1)，Ville 不等式给出

\[
\Pr[\exists n\ge0:\ \theta S_n-\Psi_n(\theta)
\ge\log(1/\alpha)]\le\alpha.
\]

这允许 target 和父分支依赖此前结果，也允许随机停止。不能把 target 变化后才选出的有利 θ 直接代入同一未分配风险的随时边界；需预先固定、合法混合或明确的 union budget。

完整有效信用的比较若只在事件 G 上成立，且 `P(G^c)≤η`，则相应实际越界概率至多 α+η。矩条件本身仍必须在原概率空间成立；不能条件化于未来“所有验证都正常”来获得它。初态库存不能因观察窗、重启、换父或 epoch 免费归零。

## 5. 跨所有 native target 的精确最坏矩包络

对每个 target，`p_i w_i≤1`。由于 native 拒绝 T=0，统一有

\[
1\le w_i\le b,\qquad b=2^{255}.
\]

对任意 θ>0，函数 `g(w)=(exp(θw)−1)/w` 在 w>0 单调增加。这可由凸函数 exp(θw) 在 0 与 b 之间的弦线不等式直接得到。因此

\[
\begin{aligned}
p_i(e^{\theta w_i}-1)
&=(p_iw_i)\frac{e^{\theta w_i}-1}{w_i}\\
&\le\frac{e^{\theta b}-1}{b}.
\end{aligned}
\]

所以

\[
\psi_i(\theta)\le
\kappa_b(\theta):=
\log\left(1+\frac{e^{\theta b}-1}{b}\right).
\]

这个 **仅依赖 target 数值域和条件均匀性的包络是 sharp 的**：在理想模型的 T=1，p=1/b、w=b，恰好取等。此处的 sharp 不宣称从当前 genesis 在某个真实资源/时间预算内可达 T=1；若要利用可达性缩小包络，必须把那个约束作为新的已证明前提。

以数学单步 Y=b·Bernoulli(1/b) 为例，E[Y]=1，而 Var(Y)=b−1。其中心化 log-mgf 在零附近为 `(b−1)θ²/2+O(θ³)`。因此，仅凭 `pW≤1`，不能在全部 target 上推出方差代理小于 b−1 的统一局部 sub-Gaussian 矩界。平均信用中性没有排除稀少但大幅度的信用跳跃。

这并不说明高难度区块可以免费获得，或存在一个已实现的攻击。它说明：局部 retarget clamp、正确整数累加和一阶均值中性，本身不能提供小而实用的全 target 尾界参数。512-bit 加法保护算术，不能代替随机资源尾界。

## 6. 有限查询预算的推论及其限制

假定总 fresh 揭示数最多为确定整数 q≥1，且没有遗漏初态或公共帮助。因为 κ_b(θ)≥0，对固定 x>q 及任意预先选定 θ>0，

\[
\Pr[\exists n\le q:S_n\ge x]
\le\min\{1,\exp[q\kappa_b(\theta)-\theta x]\}.
\]

对这个固定 q、固定 x 的单个事件，可在 θ 上取下确界。令 r=x/(qb)，若 1/b<r<1，则直接微分得到

\[
\inf_{\theta>0}\exp[q\kappa_b(\theta)-\theta x]
=\exp[-qD(r\Vert1/b)],
\]

其中 `D(r||s)=r log(r/s)+(1−r)log[(1−r)/(1−s)]`。端点 x=qb 用极限，x>qb 是不可能事件。这个二项相对熵表达式来自凸对偶，并不假设实际适应性过程服从独立二项分布。

当允许的单次 b 极大时，这种仅使用全域上限的界通常没有实际确认参数价值；应用应保留实际逐步 ψ_i，或证明一个更紧的有限资源可达 target/credit 包络。不能把有限 q 变成真实 10 秒 cadence、节点数、诚实资源份额或量子预算，也不能把固定事件的 θ 优化冒充对所有随机 x、q 同时有效。

## 7. 与现有 13/18 研究责任的关系

本证明将“给定经典条件票据模型时怎样处理 parent-derived 自适应 target 和 floor credit”推进为显式公式；它没有把时钟规则当成工作持续时间。下列前提仍未解决：真实 SHA/W1 的条件票据约化及失败预算；全部合法预处理、复用、公共帮助及重复身份计数；混合经典/量子资源到全部首次揭示的上限；诚实可采用进展；完整投递和验证债务；实际可达历史；原生分叉失败到此累计事件的归约；终身自适应起点预算。

量子查询保留相干状态时，一次实际测量前后的条件成功率一般不能用 fresh classical Bernoulli 模型替代。上述证明对量子策略没有给出新的成本或概率保证，现有残余状态算子合同仍然必要。

本材料不填充任何 unknown 参数，不修改任何 OPEN 标志，不给出现有六后继确认的攻击概率，不声称新增实验、生产 bug、吞吐量或全网安全资格。它是可供下一轮独立数学审阅的窄条件证明。

## 8. 独立数学复核

同轮另一审阅者已独立复核第4至6节的条件supermartingale、凸弦统一包络、有限查询数Ville推论及固定q/x的KL优化；q<x<qb时最优θ>0，x=qb时极限为b^(-q)，未发现阻断。复核指出ψ应明确为Bernoulli上补偿项而非无条件声称真实log-MGF相等；第4节已据此补明。该复核没有执行节点或资源实验，也没有确认native或量子前提。

## 9. 后续推进：固定高度范围内的 native target 算术包络

本节直接对应固定 `consensus.rs` 的整数retarget规则。令固定interval为I≥16、spacing为s>0，且源码中的乘法均不溢出。定义 D=(I−1)s、l=ceil(D/4)。每个有效retarget实际使用的 observed≥l，因此对有效parent target T，后继target满足

\[
T'\ge\max\{1,\lfloor lT/D\rfloor\}. \tag{9.1}
\]

理由：源码先将实际span钳制到[l,4D]，再做精确整数乘除及下限1、上限pow_limit；因为有效parent≤pow_limit且l≤D，上限步骤不会使这个下界失效。非retarget高度保持parent target。

从固定且已验证的genesis target T_0出发，定义纯算术递推

\[
L_0=T_0,\qquad L_{m+1}=\max\{1,\lfloor lL_m/D\rfloor\}. \tag{9.2}
\]

单调性与归纳给出：经过至多m个retarget的有效分支，其target至少L_m。若一个独立成立的前提保证所有可能获得信用的分支高度都不超过H，并从height0的同一genesis及固定参数出发，则m≤floor(H/I)，所以

\[
w(T)\le B_H:=\left\lfloor\frac{2^{256}}{L_{\lfloor H/I\rfloor}+1}\right\rfloor. \tag{9.3}
\]

使用B_H时，H须在观察所研究结果前固定，或在初始历史可测并作相应条件化；不能看完所有分支再选择有利H。若第3节原S计数还包括T_i<L_floor(H/I)的过滤查询，不能直接给这些项套B_H。可以在查询结果揭示前定义g_i=1{T_i≥L_floor(H/I)}，改用统计权重v_i=g_iw_i及S_n^H=sum v_iX_i；所有查询仍计入资源和查询预算。上述全分支高度前提保证实际新增有效信用仍被I_0+S_n^H覆盖，且0≤v_i≤B_H、p_iv_i≤1。将第4节补偿项中的w_i换为v_i，同样得到非负超鞅及 \(\kappa_{B_H}(\theta)\) 上包络。因此可以对这个覆盖正确的统计过程使用第5、6节的界，不能事后删去失败或不利观测。

未声称B_H是可达分支的最优上界：每轮同时取最小span还必须满足MTP、future-skew、完整有效性、资源和历史条件，这些尚未在本节证明。

还有一个无需逐步计算L的粗界。由l/D≥1/4及源码上下限，有T'+1≥(T+1)/4，于是

\[
w(T')\le\left\lfloor4\frac{2^{256}}{T+1}\right\rfloor\le4w(T)+3.
\]

因此m个retarget后的信用上界为 \(\min\{2^{255},4^m(w(T_0)+1)-1\}\)。整数floor使“target span钳制四倍”不能直接被简化为整数信用必然精确四倍的递推。

开发参数I=16、s=10时D=150，源码下限采用向上取整，实际l=38而非37。从T_0=2^255−1出发，第一个下界target对应的整数信用上界为7；其后可用上述精确整数递推计算。配套 `finite_height_target_envelope.json` 保留源文件hash和指定H的算术值；这些是数学计算，不是挖矿、故障、时间或吞吐实验。

**最重要的适用限制：**当前公开链高度≤H并不能证明隐藏分支、未发布工作或初始库存所对应的高度也≤H；更不能把H直接乘以10秒当作真实时间界。应用(9.3)需要先建立覆盖这些对象的全资源/初态高度界，并与第3节的全部首次票据计数相容。新epoch、重启或重组不能免费重置m。若此条件未证明，只能保留逐步ψ或全目标域b，不能擅自填入较小B_H。

本节推进了给定合法高度范围时的确定性包络，未关闭资源范围、联合安全或量子义务。第8节已完成复核的范围仍为第4–6节；第9节的独立复核状态另行记录。
