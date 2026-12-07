# 共同交付的 pacer 进度：去掉全局单块上界的条件归约

状态：数学上的条件充分归约；没有新增链执行、模型调用、训练或数值实验。本文不修改任何 Chain 资格字段。13 项义务仍为 open，HOLD_NO_GO 保留。

## 固定来源与它已经证明了什么

本说明只依赖 Trillionnium-Chain @ f8b0bdc8d51aed373884e3d4656b55c000efd3c2 的以下原合同：

- formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md，blob 42ec28c4bf6fb6f3723d6844360e4a550848e495；
- formal/pon-nakamoto-v1/STATEFUL_RESOURCE_TAIL_V1.md，blob a8db0e1571bee5a77df9d4d7445a0e8ca26f3888；
- formal/pon-nakamoto-v1/WORK_SCALE_SECURITY_CONTRACT_V1.md；
- formal/pon-nakamoto-v1/NATIVE_RISK_LEDGER_V1.md，blob c07c4872b1ff2c3af251228697a20344c61826b6；
- config/pon/joint-consensus-qualification-v1.json。

原 NATIVE_FORK_MAPPING 的本地 cut lemma、共同 pacer 的 score 归纳和 first-competition 归约继续使用。它把 ready pacer 总进度 J 与共同可用进度之间至多一块的差额放宽成全局 w_max，从而得到

A - J >= K_b - B_0 - B_H - w_max。

当前原生全部合法 target 只给出 w_max <= 2^255。这个数是已知有限上界，却可能使正常小权重确认的充分界平凡。不能为了得到好数字，事后把声明的合法分支域缩成此次见到的几个 target。

这里直接保留带交付延迟的进度过程，在事件归约里不减全局 w_max。它不减少实际交付或诚实生产的证明义务，而是把需要的假设放在可以准确声明的过程上。

## 1. 与原合同完全相同的范围

固定原生确认 (b, tau, C_0)，K_b = S(C_0)-S(parent(b))。原原生 u=1 语义给出 K_b >= 7 w(b)，并不表示存在七单位的概率安全间隙。

沿用原合同的全序因果切面、非递减物理分析时间、局部有限事件、固定有限相关诚实节点集、完整 ancestry/body/proof/state/time eligibility、maximum eligible score 的矿工父选择与观察/activation 合同。只检查 candidate > incumbent 的局部比较不替代全候选最大化。

Delta >= 0 是完整共同可用及选链处理界；Gamma >= 0 是最终父绑定到完整 ready 的界，或已证明的旧父取消合同。二者须是 tau 时已固定或可测的有限量。令 L=Delta+Gamma，t_0=time(tau)、s_time=t_0+L。初始窗口精确定义为：因果上严格晚于 tau、物理时间 <= s_time 的所有完成事件，包括与 tau 或 s_time 同时间的有序批次；第一个 pacer 的时间则严格 > s_time。这样即使 L=0，也不把同 timestamp、在 tau 后才完成的旧父任务漏出初始窗口。下文的 rho<=s / rho>s 按此物理边界分段，rho 本身仍是完整因果切面。

A(tau,c) 是 tau 后所有相关分支中首次祖先完备 ready 的攻击者唯一 credit。tau 前的相对 ready 库存对所有 b-free 分支上确界 <= B_0。尚未 ready 的部分计算和量子/经典相关残态由资源证书初态势能承担，不能又重置成零。上述精确定义的初始窗口内全部诚实 ready credit <= B_H。

pacer 的定义不变：时间严格大于 s_time 的第一个诚实 ready 为 h_1，之后 h_{j+1} 的完成时间 T_{j+1} 严格大于 T_j+L。权重可变、为正、逐块有限；这里不要求一个有用的共同 w_max。

本结论覆盖原合同已覆盖的失败：确认后同节点首次移除 b，或 tau+Delta 之后完成规则选链的相关节点采用 b-free 链。它仍不覆盖 tau+Delta 前的一般跨节点前缀不一致。

### 1.1 过滤、起点与测量者知道什么

这里的 F_c 是同一个理论上的经典信息过滤：包含实际控制/调度所能使用的相关历史、分析所需的 ready/交付/验证/父选择/选链事件及其因果次序、资源账户与登记起点。它不等于某个本地日志，也不声称所有这些量在公开链上都可观测。选择一个足够大的过滤之后，必须在这个过滤下重新成立条件超鞅和条件失败界；在较粗公开历史下成立的平均界不能直接换过来。

量子私有寄存器不被当成一个已观测经典随机变量塞进 F_c。它仍按 STATEFUL_RESOURCE_TAIL 中的条件联合密度算符 rho_h 进入每个可达经典历史 h 的操作证书。M 与 V_tau 的定义或已证明上界需要覆盖这些条件残态，而不是由日志导出任意 V_tau=1。

tau 必须是真实确认/风险登记的停止时刻；b、C_0、参数与节点作用域在 tau 时确定。不能观察未来分叉后挑一个更方便的 tau、Delta、theta、h 或库存上界，再声称同一个条件概率。对 theta/kappa 的适应性选择也需要证书对实际选择规则在该历史下有效；事后优化许多界需单独的 mixture/并集或其他有效构造。

若完整 F_tau 已使初始库存 I_tau 可测，事件 I_tau>B_0 的条件概率就是0或1。不能把某个无条件库存分位数当成每个攻击者可择起点的 epsilon_init。需要对所有允许起点给实际可达状态约束，或证明覆盖起点选择的联合坏事件/残态势能控制。V_tau 和 B_0 分别覆盖尚未 ready 的潜在进度与已 ready 的相对库存，按原记账口径不得遗漏，也不把二者随重启清零。

F_c 中的物理分析时间与矿工 header.timestamp、调用者 observed_now、单进程 Instant 都有区别。把现有记录映射到这个共同时间需要独立的时钟/事件顺序假设和失效预算；这里没有从字段名称获得该映射。

## 2. 定义实际完整交付前缀，并区分期限推论

对每个 pacer h_i 和相关诚实节点 v，采用模型中的真实 complete-delivery 事件：同一 packet/祖先/profile 已完全接收、验证、应用/状态及当前时间资格满足，并已可供该节点按规则选链。网络 header 到达、写入队列、一个未执行 verifier 的自报 ACK 都不是这个事件。

在切面 c，令 q(c) 为最大的非负整数，使每个 i<=q(c)、每个 v 都已有上述真实事件，且该事件因果上在 c 之前。定义

J_del(c) = sum_{i=1}^{q(c)} w(h_i)。

这是完整 prefix：不跳过一项缺失交付后挑较有利的后续 pacer；重复发送/重复验证不再增 credit。局部有限事件及固定有限接收集合使每个有限切面上的 q 有定义。实际交付按同一因果序列判断，完全不把同 timestamp 但位于 c 之后的完成算入。没有完整交付则 q=0；这个定义不自动保证任何正的 honest progress。

历史 ACK 不证明候选一直可用。我们仍单独沿用原视图保留合同：在首次竞争之前，已交付基准/pacer 的完整合格链保持可用于比较，或有 score 不低、仍含 b 的完整合格替代链。只留下一个分数，或许诺未来恢复，不满足这个条件。

原 first-competition 证明在首次竞争之前给出

S(h_j) >= S(C_0) + sum_{i<=j} w(h_i)。

以下 (D0) 显式限于基准 C_0 已向全部相关接收者完成实际完整交付、且按保留合同仍可用于比较的切面；在共同交付事件 E 上，time(c)>t_0+Delta 足以保证这一点，或由该切面前已实际完成的基准交付建立。tau 早期的 J_del=0 本身不保证所有节点的含 b 候选集合非空，也不推出 P_b>=S(C_0)。

在这个适用域内，真实共同可用含 b score 的下界满足

P_b(c) >= S(C_0) + J_del(c)。                             (D0)

(D1) 的早期分支只使用首次竞争的固定门槛 S(C_0)，不用 (D0)；其晚期分支 time(rho)>s_time>=t_0+Delta 已在上述适用域内。

不要求所有 pacer 在同一物理 ancestry 上；原父选择 score 归纳足以成立。这里的完整交付是实际模型事件，而不是新 manifest 中的 claimed=true。

为了与已声明的时间界连接，可另定义可观测性仍待落实的理论期限过程

J_Delta(c) = sum_{j: T_j + Delta < time(c)} w(h_j)。

在真正的共同交付合同成立的事件上，严格小于确保被计入的整个时间前缀都已在 c 前交付，所以 J_Delta(c)<=J_del(c)。这只是由交付合同推出的保守下界。没有该合同时，J_Delta 仅是按期限平移的 ready-credit，绝不凭命名成为实际交付证据。后文主定理使用实际 J_del；如果只证明了 J_Delta 的进度下界，需要同时支付上述完整交付合同。

## 3. 不含 w_max 的确定性归约

记 rho 为原合同中的首次竞争切面。若 time(rho)<=s_time，则尚无 pacer 完成，J_del(rho)=0。竞争链至少达到 S(C_0)，它的旧 ready 前缀、新攻击 credit、新诚实竞争 credit 分别受 S(parent(b))+B_0、A、B_H 控制，故

A(tau,rho)-J_del(rho) >= K_b-B_0-B_H。

若 time(rho)>s_time，原来的 first-competition 父选择证明表明：rho 前、s_time 后完成的诚实块必含 b。因此竞争链上的 tau 后诚实部分仍全部受 B_H 控制。同时该竞争链达到共同含 b score P_b(rho)，后者由 (D0) 至少为 S(C_0)+J_del(rho)。相减得到同一个式子：

F covered by original mapping =>
exists c: A(tau,c)-J_del(c) >= d_0,
d_0 = K_b-B_0-B_H.                                      (D1)

全过程使用一个全分支 A、一个 pacer、同一个相对库存上界；这里不另乘事后选中的分支数。它没有声称所有可能确认起点已覆盖。

为何没有 w_max：不是证明了在途块很小，而是没有把未共同交付的 ready credit 算入 J_del。原证明中 J-J_delivered<=w_max 的放宽不再使用。如果后续仍从原 J 的证明估算 J_del，转换可能重新产生在途成本，不能在估算阶段丢掉。即使整体延迟短，任意诚实批量和潜在库存仍需原合同处理。

## 4. 与真实资源势能连接

沿用原 STATEFUL_RESOURCE_TAIL 的完整合法策略证书。固定 theta>0、非负资源价格向量 kappa。在同一个联合过滤及原概率律下，假设实际非负超鞅 M 满足

M(c) >= exp(theta*A(tau,c)-kappa dot R(tau,c)),
M(tau) <= V_tau。

V_tau 是 F_tau 可测、已证明的实际残态条件资本上界，至少为1。资源 R 包含所有分支、失败、取消、未公开工作和合法重用的相应记账；不能仅监测诚实宿主的 CPU。对真实 W1，这个全策略前提仍未得到证明。

若操作与资源/进度好事件 E 上，对所有所用首次见证切面，

kappa dot R(tau,c)-theta*J_del(c) <= theta*m_del,           (D2)

其中 m_del 是事前固定或 tau 时可测的非负有限量，那么 (D1) 在 E 上推出

theta*A-kappa dot R >= theta*(d_0-m_del)。

若 P(E^c | F_tau)<=epsilon_tau，条件 Ville 与并集界给出

P(F | F_tau)
 <= min{1, epsilon_tau
           + V_tau*exp[-theta*(d_0-m_del)]}.               (D3)

这里右侧可能是 F_tau 可测随机变量，它是条件概率上界。无条件声明必须对整个右侧取期望，或先证明一个确定的统一上界；不能从一次观察到的 V_tau/参数直接给世界无条件概率。若使用 E[M_tau] 的确定上界而不是 F_tau 可测路径上界，则需要相应无条件版本，不能混用二者。

停时细节：本报告在同一个可数离散因果事件序列上陈述，tau 是其中有限的登记停止时刻。在每个 tau=k 分支固定后，对后续至多 N 个事件的首次 crossing 停时应用非负超鞅的条件最大不等式，再令 N 增大用事件单调收敛。无需额外把任意未证的无界停时等式 E[M_stop]=E[M_tau] 当成立。若改用连续时间而非该事件序列，需要另给适当的过程/过滤正则性和相应版本，不能静默换模型。

M 的超鞅性质必须在原过程成立，不能在知道未来 E 成功后才声称成立。epsilon_tau 要支付整个覆盖范围的交付、旧父流水线、最大候选选择、库存、诚实窗口、资源/进度和密码学等必要失败，不能只取某个请求的测量错误率。

d_0-m_del<=0 或 V_tau 太大时，该界仍平凡。删除 w_max 没有消除隐库存、量子帮助或可供攻击者使用的公开辅助信息。

## 5. 一个明确而可复核的 service-curve 充分条件

这里给出 (D2) 的具体充分输入，便于知道后续究竟需要证明什么，而不是给未知 native 参数塞一个数。

令 u=time(c)-time(tau)>=0。假设在 E 上、同一起点全部切面都有

kappa dot R(tau,c) <= b + a*u,
J_del(c) >= max{0, h*(u-ell)-D},

其中 b,a,ell,D>=0、h>0 均事前固定或 F_tau 可测，且 0<=a<=theta*h。b 是已加权资源 burst；它不替代初态势能 V_tau。ell 包含共同交付、旧父阶段、pacer 生产等待等在该进度下界中确实需要的时间。D 是进度 deficit，不是遗漏来源的免责项。

令 u_0=ell+D/h，则下界等于 h*(u-u_0)_+。对 u<=u_0，有

b+a*u-theta*h*(u-u_0)_+ <= b+a*u_0。

对 u>=u_0，表达式的斜率 a-theta*h<=0，最大值仍在 u_0。因此

m_del = [b+a*(ell+D/h)]/theta                             (D4)

是全程有效的桥上界。a=0 时仍成立；h=0 且 a>0 则此式不可用，并且一个仅凭固定 burst 的有限上界一般不存在。若删除 a>=0，则峰值可能在u=0，b+a*u_0反而小于b，故非负参数不能省略。

该式不使用单块最大权重，也不要求诚实输出独立、Poisson 或固定 block weight。它要求的是全程**实际完整交付**的进度下界；这个前提不由 J_del 的定义成立，更不能由一份短 trace 或平均吞吐替代。若另能证明期限过程 J_Delta 满足同一下界，且完整交付 E 使 J_del>=J_Delta，也可推出此式。只证明 ready 过程时，还须证明其到严格期限/实际交付过程的延迟转换及相同 timestamp 的因果边界，才能使用相应 ell 和 D。

与原桥相比，资源/诚实服务不足或失去同步时会直接导致 E 失败或 m_del 不有限。它不会从一个快的矩阵内核或几条正常延迟回执自动获得成立。

## 6. 最小反例仍保留

1. 任意隐藏 ready 库存：tau 前已有更重竞争链，tau 后0新资源即可发布。因此 B_0 未限定时不可能有统一非平凡确认界。
2. 未限定 residual state：已算好但未计入 ready 的产物，在祖先补齐时转为新 A；没有 V_tau/carry-in 会把旧工作错误当成免费新优势。
3. 不保证完整共同交付：两个纯诚实分区可各自确认互斥链。A 可为0，不能由攻击者资源尾推出跨节点一致。
4. 父选择/activation 队列不取最大 eligible chain：已知100分含b链却从7分切到8分b-free，局部严格大于成立，所需的共同屏障映射不成立。
5. 只有平均 honest rate：持续慢模式的条件概率可以使 service-curve 失败概率形成正的下界，不能拿一次吞吐均值当 h。
6. 无限重复声明：即使每个有条件失败界有效，独立重开不保留风险预算也不会产生 lifetime 小风险。PNRL1 的声明支出记录仍需要真实外部当前历史与同一过滤下的条件界、完整总体覆盖。

## 7. 对13项 HOLD 的实际影响

这份推导只收紧 native-to-model / common-prefix / complete-delivery / honest-progress-tail 之间的一处充分接口，不把其中任何一项改为 closed。当前还必须提供：

- 真实 native 两套 owner 与所有恢复/时间/选择入口对声明事件模型的完整映射；
- 有实际含义的 B_0、B_H、完整交付与父选择参数及其全程条件失败预算；
- 真实 W1 全合法经典/量子策略资源势能证书与 carry-in；
- 可认证的 a,b,h,ell,D 与同一分析时间/过滤；
- 早期跨节点前缀比较的额外归约；
- 所有适应性确认起点的风险编排、不可回填历史与全总体覆盖。

动态参与、time-target-credit、all-legal-resource-cost、mixed-resource-calibration、chain-growth、chain-quality 和 lifetime-composition 的其他部分没有因此消失。普通 Hepta typed publication、CURRENT shadow、成功训练或用户增长都不能替这些概率与资源前提背书。

没有执行新的 toy 来把条件假设伪装成 native 实证；这是一份可以逐式检查的解析改进，等待独立数学审阅。

## 8. 哪些预算可以求和，哪些不是统计预算

资源 burst b、进度 deficit D、初态库存 B_0、诚实初窗 B_H、时间 lag ell 都是各自量纲中的界，不是可直接相加的失败概率。V_tau 是残态指数势能因子，也不是一次“额外调用”的计数。只有经过同一条件模型证明的失败概率才能按下面的方法合并。

对第 j 个实际注册起点，令 I_j 表示该起点实际发生，tau_j 是停止时刻。固定该次全部参数并给一个在 F_tau_j 下有效的总 allowance alpha_j，使

epsilon_j + V_j exp[-theta_j*(d0_j-m_j)] <= alpha_j。

alpha_j 在注册时必须可测，且所有实际注册在每条执行路径上满足 sum_j I_j alpha_j <= alpha_total。假设该登记集合覆盖所声称的全部失败，则

P(union_j {I_j=1, F_j})
 <= E[sum_j I_j P(F_j | F_tau_j)]
 <= E[sum_j I_j alpha_j]
 <= alpha_total。

这不需要起点独立，但需要每一个已实际选定起点的条件有效性，以及全总体覆盖。不可只登记事后成功/满意的确认，不能从缺少 terminal 推断没执行，也不能重开同一风险银行获得新预算。

一个起点内部可能有多个交付、父绑定、验证、恢复、密码学事件。可在其实际启动 sigma_jk（本身为同一过滤的停止时刻）预分配条件失败上界 delta_jk，并证明所需全部事件的路径和不超过 epsilon_j；然后用塔式期望和并集界支付。不能以一次 RTT 的 p99 乘一个未经证明的事件数量，不可对重试、排队丢弃、取消、未公开分支或恢复区间免费跳过。共同跨起点的坏环境事件应按实际覆盖的联合界付一次或按明确分配付费，不能无说明重复条件化，也不能从每小时重置的独立实验预算推出 lifetime 声明。

如果把解析上界装入 PNRL1 的整数 allowance_units/unit_denominator，必须用已验证的向上界/向外取整覆盖该真实概率界；普通 FP64 近似后向下截断不满足这个要求。对未证明的概率写一个较大的整数也不是证书。

PNRL1 的单位支出可以记录一份这样的计划，但 existing law_scope_sha256 和 allowance_units 只承诺数值。源代码本身既不证明这些 delta/alpha 是真实条件风险，也不验证本地 journal 覆盖世界全部起点。独立最新 history pin 与 pre-dispatch 的外部保留仍是必要的 history trust 条件。

## 9. 当前真实代码能提供哪些字段

以下字段均从 f8b0bd 固定源码亲读；这是已有对象映射，不提出一个把未证事实写成 true 的新 manifest。

| 定理量或条件 | 当前真实字段/入口 | 当前能力与尚缺的关系 |
|---|---|---|
| b、C_0、后继深度/权重阈值 | growth/confirmation.rs 中 Observation 的 included_block、observed_tip、depth、work_delta、required_work_delta、active_generation、confirmed；返回 finalized=false、execution_authority=false | 完整 retained-transition/ancestry 检查、同快照 tip/generation 对应当前观察。用相应原 packet/父路径算 K_b，不能从 confirmed 单独推出跨节点共同可用 |
| S、w、parent、精确字节关系 | store/native_owner_observation.rs 的 OwnerCensusBlock：id、parent、chainwork_hex、required_work_hex、target、packet_sha256、proof_sha256、完整 replay flags | 私有字段且不 Deserialize；真实 bounded census 逐 admitted row 做完整 W1/M06 replay。相同 block ID 的错误 packet bytes 不能借另一 SHA 的有效性 |
| maximum eligible score | OwnerCensus 的 active_score_hex、active_time_eligible、eligible_max_score_hex、eligible_max_ids、raw_selection_deficit_hex | 能揭示当前真实本地 snapshot 的选择缺口；不能强迫普通 Node activation 选择全局/全候选最大链，也不能认证快照之间全部调度 |
| 真实调用因果与父输入 | JournaledNativeOwner::make 的 intent.input.parent、完整输入；intent/prepared/terminal 的 epoch、intent_sequence、elapsed_ns、terminal.result 与 census | 原 parent 在调用前记录，可界定一个包围调用的本地时间窗口。成功 make 的 terminal 不是全世界首次 ready 时间，不能证明没有既有库存/其他 producer/helper |
| 本地接收/可用材料 | 同 wrapper 的 admit 输入 exact artifact、prepared/terminal census；完整 packet files 与 native work binding | 支持实际本地接收及 relation 验证。不存在覆盖所有相关节点的完整 transport/queue/verify/state/readiness ack 集合，不能从单机 admit 推导 Delta |
| I_tau、残态与参与者来源 | PNOJ1 raw_artifact_sources/registry 保留 initial_carry_in、recorded_local_production、external_input、gap_or_recovery_discovery；unresolved_intents/outside_lease_intervals 永不消失 | 保留未知来源和恢复债务，避免错误重标。它们不是 adversarial/honest 身份标签，也不能上界远端隐藏库存、未 ready 计算、量子建议或全网首次输出 |
| 跨进程/跨节点的物理时间 | Journal 的 epoch+elapsed_ns 是本进程 Instant；observed_now 是实际传入的 validation 参数；OwnerCensus 明确 physical_clock_authenticated=false | 这三类字段均不能单独建立共同分析时间。跨 epoch 顺序、传输延迟与时钟失效概率尚需证明/受保护来源 |
| 起点和 allowance | NativeRiskOwner 的 Start：native_before、expected_native_intent_sequence、transaction/included、observed_now、statement_sha256、law_scope_sha256、allowance_units、spent_units；Outcome.native_after | 真实 pre-dispatch fsync、实际 native terminal 绑定、未完成 charge 不退。只覆盖该实际本地 PNOJ1；其他 journal/机器/直接 Node 调用不在默认全世界 census 内 |
| R 与 service curve | 原有 packet/record 上限、native count、上面的 elapsed 都可以保留观测成本 | 不是完整攻击资源向量，也不是所有合法算法最小成本或全程 honest delivered-progress 下尾。实际a,b,h,ell,D的资格仍未提供 |

源码身份：
- trillionnium/crates/trnm-pon-node/src/store/native_owner_observation.rs：13f6e5c4914a5e69fb8d6c783ed9255df4746bdf。
- trillionnium/crates/trnm-pon-node/src/native_owner_journal.rs：03e0cf68efec72b2e3671f69602e2dffd620005c。
- trillionnium/crates/trnm-pon-node/src/native_risk_ledger.rs：dc77f1c2439f7cf32811ae8410e4c5667f72a3ac。
- trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs：6459b0e3bb71690aa7403007010d533cd910ee89。
- formal/pon-nakamoto-v1/NATIVE_OWNER_JOURNAL_V1.md：a868d9eaa2285e5617ac59ffc8f56049daacf3cc。

重要 profile 边界：当前 OwnerCensus/PNOJ1 明确是 PNP1 legacy-task-v1，支持 Legacy 或 AuthenticatedV1 后端，并拒绝若干其他 owner/profile。这两种 storage backend 不等于 qualification 中的 PNH1/PNP1 与 PGH2/PNP2 两套 native owner 都已覆盖。上表引用 growth confirmation 的真实语义，不声称这个增长 owner 已被 PNOJ1 全流程包装。

## 10. 下一份 native trace 的最低可检验意义

不必先造新 JSON 名称。应沿现有实际 owner、完整 packet、census、checkpoint 与风险 start 记录，对有限预冻结节点/时间/任务集合做真实源覆盖。首先可以检查：

1. 每个被声称的父绑定与完成确实有原 intent/terminal，全部失败、中断、未发布产物与 lease gap 保留；不能用输出成功事后补齐未记录的 start。
2. 每个相关接收节点针对完全相同 packet/ancestry/profile，实际完成验证、当前时间资格、状态就绪并可参与最大 score 比较。缺任何节点或来源，不能把它从 H 里事后移除。
3. 每个失败/父选择观察切面，真实当前 census 证明没有更高 eligible 候选被丢在处理队列；激活的局部 > 条件独自不够。
4. 单机时钟只能证明其自身区间顺序；多机 deadline 计算先明确可执行的 clock mapping 和误差边界。无法映射则保留 unknown，不用 header 时间补造。
5. 在这个**有限实际 trace**中可以重算一个描述性 pacer/deadline 过程、实际最低 slack 与观测到的服务缺口，保留所有输出来核对分析代码。它仍不认证未来 service curve、未观察私有资源/库存、全策略 M，或数值概率 epsilon。
6. 所有起点和预算需在实际调用前经原 PNRL1 路径登记，并保留独立当前 checkpoint；登记成功不升级为风险证书。

这些步骤能减少 native-to-model 的工程缺口，不能独自证明 (D2)/(D3) 的随机前提。真正有用的新结果是：可以把单块全域上界造成的纯分析损失换成明确的共同交付进度/资源桥；是否获得非平凡数值，取决于后续确实能证明的环境和完整资源模型。
