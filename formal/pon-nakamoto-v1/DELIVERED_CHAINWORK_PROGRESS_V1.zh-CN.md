# 已共同交付 pacer 的实际 chainwork：保留被旧下界丢弃的祖先进度

状态：delayed fully-delivered pacer 条件归约的独立数学附录。没有执行新的模型、链、训练、LP 或 toy 实验；不修改任何 Chain 资格字段。基础报告为 Git blob c02f650474fef2e567a562b2a6a163591d77e6e9。其完整交付、保留、初态库存、旧父窗口、同过滤资源证书、适应性起点及 13 HOLD 边界全部保留。

## 1. 更强的观测量

保留基础报告的同一实际 pacer 序列 h_j、同一完整共同交付前缀 q(c)、同一确认基准 C0。令 W_j=sum_{i<=j} w(h_i)。原进度是 J_del(c)=W_{q(c)}，q=0 时为零。

定义另一个理论上的已交付 score 进度：

G_del(c) = max({0} union {S(h_j)-S(C0) : 1<=j<=q(c)})。

G_del 使用每个已经实际共同交付的 pacer 的完整 chainwork；它不把不同分叉的 chainwork 相加。特别地，它不能等同于各节点 active_score 的和，不能跨分叉重复累计公共祖先。这个过程由原 pacer/实际交付事件和完整链权重定义；不是从公开 JSON 恢复新的 native authority。

在首次竞争之前，原 score 归纳已经给出 S(h_j)>=S(C0)+W_j。因此

G_del(c) >= J_del(c)

在该归约实际使用的切面成立。无需新增一个有用的共同单块最大权重。G_del 还可能包括 pacer 之间继承的非 pacer 祖先进度；原 W_j 下界把这部分丢弃了。某些祖先可能由攻击者产生，这不妨碍作为已交付屏障使用，也不意味着这些祖先被改标为诚实或独立 useful work。

q(c) 仍是完整前缀，仍不能跳过一个缺失接收者后选择更有利的后续块。使用 max 而非假定全域严格单调，也使定义在首次竞争后的历史上仍有意义；定理对含 b 屏障的解释只在原证明保证的首次竞争切面及其之前使用。

## 2. 确定性 first-competition 归约

与基础报告 D0 完全相同，只有当 C0 已经实际向全部相关接收者完成交付，并按保留合同仍可用于比较时，才使用共同含 b 屏障 P_b。time(c)>t0+Delta 只在真实共同交付好事件上足以建立这个条件；早期 J_del=G_del=0 不能建立它。

对于满足该范围、尚未越过首次竞争的切面 c，每个计入 max 的 h_j 都已向全部相关节点交付，并且其完整合格含 b 链或不低 score 的含 b 替代链仍可供比较。因此

P_b(c) >= S(C0)+G_del(c)。

令 rho 为原合同的首次竞争切面。若 time(rho)<=t0+Delta+Gamma，则尚无 pacer，G_del(rho)=0；沿用固定 S(C0) 门槛的早期分支，不使用上述共同屏障。

若 time(rho)>t0+Delta+Gamma，则原父绑定与最大合格父选择证明保证，竞争链的 tau 后诚实部分仍受初窗 B_H 上界控制。竞争链的旧 ready 前缀至多 S(parent(b))+B0，全部新攻击 credit 至多全分支 A(tau,rho)，而竞争 score 至少 S(C0)+G_del(rho)。相减得到

F_covered => exists c:
A(tau,c)-G_del(c) >= K_b-B0-B_H。                     (S1)

这与基础报告的阈值相同，但左侧使用更强的共同进度。没有把新进度的概率规律同时假定为已经证明。攻击者给含 b 链提供的有益工作仍计入原全分支 A；该记账可能保守，却没有省掉实际资源。

## 3. 资源桥与概率部分如何接入

使用同一个原概率律、同一个经典过滤、同一个实际非负超鞅 M、同一个条件残态资本 V_tau。若好事件 E 上有

kappa dot R(tau,c)-theta*G_del(c) <= theta*m_G

覆盖所需见证切面，且 P(E^c|F_tau)<=epsilon_tau，则基础报告同一条件 Ville 论证给出

P(F_covered|F_tau)
 <= min(1, epsilon_tau
           + V_tau exp[-theta*(K_b-B0-B_H-m_G)])。         (S2)

任何原来对 J_del 有效的桥仍可在首次竞争见证范围用于 G_del，因为 G_del>=J_del。反方向不成立。若希望得到更小 m_G，必须独立证明 G_del 的全程条件下界，不能把 G_del 的定义当作服务保证。

原 service-curve 代数可直接复用：kappa R<=b+a u，G_del>=[h(u-ell)-D]_+，b,a,ell,D>=0，h>0，0<=a<=theta h，则 m_G=[b+a(ell+D/h)]/theta。所有参数必须在登记时有效；无条件、事后平均 throughput 不替代条件全程保证。适应性 lifetime allowance 与向上认证舍入仍按原报告处理。

## 4. 为什么 aggregate honest throughput 还不足够

仅知道所有 honest-ready 块的总信用 H，并不能无条件推出按 greedy 间隔选中的 J_del 与 H 有一个有用的固定比例。greedy 选择会跳过间隔 L 内的其他完成，即使那些块随后被下一个 pacer 继承。

一个纯事件模型的说明是：每个周期先产生一个小权重 pacer，紧接着在 L 内产生更大信用的若干块，下一 pacer 在严格超过 L 后才完成。原 J 只累计选中块自己的权重，而完整 chainwork 可以包含被跳过的祖先。没有额外权重、到达 burst、并行度、资源或谱系约束时，这两种记账的比例可以差很多。

这不是一条已经构造并通过验证的 W1/native trace，也不是对真实目标调整规则的攻击声明。当前原生目标必须通过 target_from_recent 等实际检查；若用更具体的目标/资源合同排除某些抽象事件序列，必须把该证明接入，而不是凭平均吞吐作转换。G_del 的作用仅是保留已经处于实际共同交付链中的真实进度，减少一处分析损失。它不自动证明 honest-progress-tail。

## 5. 固定 f8 源码能绑定什么

固定 Trillionnium-Chain commit f8b0bdc8d51aed373884e3d4656b55c000efd3c2，文件：

trillionnium/crates/trnm-pon-node/src/store/native_owner_observation.rs

Git blob 13f6e5c4914a5e69fb8d6c783ed9255df4746bdf 已再次亲读。OwnerCensusBlock 的字段是 private 且只有 Serialize，没有 Deserialize。真实构造中执行：

- 取同一 packet/header 与 admitted record；
- weight=consensus::required_work(h.target)；
- 要求 record.work==parent_work.checked_add(weight)，并检查 parent height、network、parameters；
- 对实际 recent ancestry 调用 target_from_recent 并要求 header target 相符；
- 重放 PoN work relation、原执行状态、receipts/state root 与状态差分；
- 最后写 chainwork_hex=hex::encode(record.work.bytes())、required_work_hex=hex::encode(weight.bytes())、parent、target、packet_sha256 等字段。

因此真实已验证 census 与完整原 packet 可以绑定 S(h_j)、w(h_j) 与谱系；计算 G_del 应使用原 Work 的精确有界整数含义与 overflow 拒绝，不能以 FP64 或字符串排序替代，也不能绕过 checked_add 改成任意大整数继续接受本来非法的 native chain。

但单个 census 仍只证明本地 snapshot；上述字段没有证明 h_j 是全网首次 honest-ready、没有全部接收者的实际交付/当前保留记录，也没有共同物理时间或全分支资源账本。旧 PNOJ1/OwnerCensus 的 PNP1 legacy-task-v1 作用域仍不覆盖全部 PGH2/PNP2 owner。没有这些关系，就不能从一个本地 chainwork 数字造出 q(c) 或宣称 G_del 已经获得 native 数值资格。

## 结论范围

(S1) 是在基础报告全部原假设下的更紧确定性归约；(S2) 是同一未资格条件资源桥的后果。当前新增的是解析选择和精确源码字段对应，不是新增数据、完成交付证明、随机资源证书或生产风险承诺。13 HOLD、HOLD_NO_GO、actual_lifetime_failure_bound=null 与 production=false 均不变。
