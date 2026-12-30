# 完整交付延迟与状态增长：可执行的条件上界

日期：2026-12-30。研究对象：Trillionnium-Chain 的 `complete-delivery`、时钟覆盖和状态增长义务。

本增量给出三项确定性结论：有界 FIFO 阶段的物理时间上界；完整依赖 DAG 的交付上界；随状态规模变化、允许关键路径切换的最大可接纳状态量。证明独立于工作函数、密码难度和模型收益。实现使用精确有理数，有限检查已实际执行。

## 1. 当前源码与问题定位

读取的当前 Rust 集成候选是 [PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)，固定提交为 `0073ecd7a54b91f8135fdf4f25be1e5a9dcd134a`，分支 `feature/chain-native-cluster-review-20261227-f83`。它的 base 为 `7036395693dc3d8512d6fe15b41281c0254c8afe`。这些是本次实际 GitHub 读取的对象，不是按分支名称推测的版本。

该提交的 [joint-consensus-qualification-v1.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0073ecd7a54b91f8135fdf4f25be1e5a9dcd134a/config/pon/joint-consensus-qualification-v1.json) 的 Git blob 为 `96ce001f29a6f3028b8d50a3517c28c8346d2beb`：18 个未知参数仍为 `null`，13 项义务仍为 `open`，资格仍为 `HOLD_NO_GO`。这个候选没有 `joint-consensus-current-source-v5.json`；v5 位于独立 HIA 分支 `ef8b3d4c758e222b0cc156601f94078e5a90ef65`，不能用它替代当前 Rust 候选的权威账本。

当前 [NATIVE_FORK_MAPPING_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0073ecd7a54b91f8135fdf4f25be1e5a9dcd134a/formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md) 的 Git blob 为 `42ec28c4bf6fb6f3723d6844360e4a550848e495`。其第 3.1 节要求 Δ_pub 覆盖从真实可提供的完整对象到相关接收者取得完整 ancestry、body、proof、应用依赖，完成排队、验证、状态恢复、时间资格等待和选链的全过程。该条件还要求相关节点能持续保有可采用候选或不低于它的合格候选。

因此本增量的接口是 Δ_pub 的服务前提。网络 RTT、过去观测的最大延迟、超时拒绝和每条记录的静态尺寸，都不能单独填入这个参数。

## 2. 单阶段 FIFO 引理

固定一个请求、一个阶段 i 和同一完整依赖版本。该阶段的资格时刻是全部前驱阶段已成功完成的时刻。所有后续启动、队列进入和调度延迟均在本阶段记账。

作如下明确假设：

1. 资格时刻至多有 q_i 个前序任务，包括正在服务任务的剩余部分。后来的任务不能超车。若有不同优先级队列，应先把其可干扰工作计入 q_i 或单独的干扰预算。
2. 前序任务和本任务各自的累计服务消耗至多 S_i(N)=a_i+b_iN 个本地单调时钟 tick，其中 a_i>0、b_i≥0，N 是已承诺且在该请求生命周期内不会超出的状态量。
3. 从资格时刻到本任务完成，所有不推进上述 FIFO 服务的暂停、抢占、恢复、锁等待和调度间隙合计至多 B_i 个本地 tick。B_i 是整个等待区间的总预算，不是可以反复使用的单次预算。
4. 此时钟在整个区间内属于同一个覆盖过的 epoch，且对任意物理时间 u≤v，c_i(v)−c_i(u)≥v_i(v−u)，其中已声明的速率下界 v_i>0。时钟重启不能直接拼接。
5. 上述服务确实成功处理所有必要内容。超过预算后返回 timeout 只证明拒绝及时；它不满足成功交付前提。

则物理时间驻留满足

\[
D_i(N)\le d_i(N):=\frac{B_i+(q_i+1)(a_i+b_iN)}{v_i}.
\]

**证明。** FIFO 使本请求完成前至多需要处理 q_i 个前序任务和本任务。每个任务的服务消耗受 S_i(N) 约束，全部服务最多 (q_i+1)S_i(N) tick。非服务时间总量最多 B_i tick，故资格时刻至完成的总本地时钟差不超过两者之和。时钟速率下界给出物理驻留时间不超过该时钟差除以 v_i。证毕。

允许前序任务已部分完成；以完整 S_i(N) 计入只会保守。允许任务服务被暂停，只要暂停总量已经计入同一个 B_i。无须假定独立、Poisson 到达或任何概率分布。

## 3. 完整依赖 DAG 的组合定理

令 G=(V,E) 是一次完整交付的有限有向无环图。每个阶段 i 的全部前驱均必须成功完成。所有节点都是目标阶段 t 的祖先或 t 本身；无关节点不能冒充完整闭包。根节点的资格时刻为基准时刻 0；数据发现、完整源取得以及从基准时刻起的等待，必须作为根阶段或其前驱的工作计入。

各阶段的上述服务承诺须能同时实现：共享接收带宽、磁盘、CPU、RAM、锁、同行任务及重试预算已经在 q_i、S_i、B_i 中计入，或由可验证的资源预留保证。不能把分别独占设备得到的阶段速度直接当作并行承诺。

定义

\[
F_i(N)=d_i(N)+\max_{j\in\operatorname{pred}(i)}F_j(N),
\qquad \max\varnothing=0.
\]

则阶段 i 的完成物理时间不超过 F_i(N)，完整交付满足

\[
\Delta_{\mathrm{complete}}(N)\le F_t(N)
=\max_{P:\,\mathrm{root}\leadsto t}\sum_{i\in P}d_i(N).
\]

**证明。** 按拓扑顺序归纳。根节点在时刻 0 有资格，单阶段引理给出结论。非根节点的资格时刻等于其最晚前驱的完成时刻，不超过前驱 F 的最大值；资格后的全部驻留由 d_i 约束，因此得到递推。将递推展开得到根至目标的最长路径和。证毕。

即使并行分支的完成次序变化，归纳仍成立。某个阶段必须等待原图未列出的事务、权限或模型依赖时，原图没有覆盖真实过程；应修正完整闭包，而不是把等待算成 0。

## 4. 状态增长与接纳上限

对每条根至目标路径 P，可写成

\[
\sum_{i\in P}d_i(N)=A_P+B_PN,
\]

其中

\[
A_P=\sum_{i\in P}\frac{B_i+(q_i+1)a_i}{v_i},
\qquad
B_P=\sum_{i\in P}\frac{(q_i+1)b_i}{v_i}\ge0.
\]

于是 F_t(N) 是有限个非减仿射函数的上包络。对固定 deadline D，允许整数状态量 N 满足所有路径约束 A_P+B_PN≤D。若 F_t(0)>D，即使空状态也不能在这些预算下接纳。

当基准可行时，若对某条路径 B_P>0，其约束为

\[
N\le\left\lfloor\frac{D-A_P}{B_P}\right\rfloor.
\]

最大接纳量等于所有有增长路径的这些上限之最小值，并与外部声明的状态上限相交。零增长路径只要求 A_P≤D。无需枚举指数条路径：由于 F_t(N) 单调，在整数区间 [0,N_limit] 上二分，每次以 DAG 动态规划精确计算 F_t(N)，即得到相同结果。

这里必须在每个 N 重新计算最长路径。固定 N=0 时的关键路径再线性外推，可能遗漏增长更快的另一条路径。

### 可复算的路径切换例子

以下全部数值是合成输入，以微秒为 tick，用来检验计算规则，不是机器性能测量。各阶段时钟下界均为 999/1000。

| 阶段 | 前驱 | q | a | b | B |
| --- | --- | ---: | ---: | ---: | ---: |
| fetch | 无 | 1 | 20000 | 0 | 5000 |
| verify | fetch | 2 | 3000 | 2 | 1000 |
| state | fetch | 0 | 2000 | 20 | 500 |
| select | verify、state | 0 | 1000 | 0 | 0 |

因此

\[
F_{select}(N)=\frac{46000+\max(10000+6N,2500+20N)}{0.999}.
\]

N=0 时 verify 是关键分支；N≥536 时 state 成为关键分支。令 deadline 为 100000 微秒，则精确最大接纳量为 N=2570，恰好在边界完成。只沿起始 verify 分支外推会给出 7316；代回真实上包络约为 195015 微秒，超过原 deadline。

这是状态增长 blocker 的具体计算要求：生产版本必须把接纳时刻的状态量、完整扫描/验证范围、队列干扰和所有增长路径绑定在同一次预算判断中。更快拒绝、换成较小测试状态或扩大 deadline，都不等于原目标完成。

## 5. 跨主机观测和恢复时钟

若发送者真实时间 s 位于 [ŝ−ε_s,ŝ+ε_s]，接收者真实时间 r 位于 [r̂−ε_r,r̂+ε_r]，且已知 r≥s，则这一对事件的真实延迟位于

\[
\left[\max(0,\hat r-\hat s-\epsilon_s-\epsilon_r),
\hat r-\hat s+\epsilon_s+\epsilon_r\right].
\]

**证明。** 真实差值的最小值由最早接收与最晚发送给出，最大值由最晚接收与最早发送给出；再与因果约束 r−s≥0 取交。若上界为负，输入区间与因果关系矛盾，应拒绝。证毕。

该结论只约束这一对实际观测；它不会把有限样本的最大值升级为全生命周期上界。程序拒绝负不确定度、非精确时钟输入及没有 bridge 的跨 epoch 单调时钟差。恢复所花的时间必须作为阶段预算或独立前驱进入同一个 DAG。

## 6. 已执行检查

`complete_delivery_budget.py` 实现精确有理数阶段上界、依赖闭包验证、DAG 最长路径、状态接纳上限、端点误差区间和同 epoch 时钟换算。它不导入生产代码。

`check_complete_delivery_budget.py` 实际运行结果为 PASS，退出码 0，耗时约 14.29 秒，源码运行前后 SHA-256 相同：

| 检查 | 实际数量 |
| --- | ---: |
| FIFO 工作/暂停顺序与可变时钟事件序列 | 8559 |
| 各阶段预算不同的完整 DAG | 2400 |
| 全路径枚举、状态范围与接纳上限精确比较 | 52800 |
| 被覆盖的关键路径切换 | 778 |
| 缺失依赖、环、无关阶段、负预算、布尔伪整数、无时钟下界、跨重启等拒绝 | 15 |
| 时钟区间正例 | 3 |

DAG 动态规划和二分结果与独立全路径枚举及逐个状态量枚举一致。FIFO 检查逐个推进实际服务/暂停事件，每个 tick 的物理持续时间按覆盖速率单独计算。有限检查支持实现正确性，普遍结论由前述证明给出。

本节为原始参考版本的实际运行记录，保留在本次交付证据中的 `complete_delivery_results.json`。仓库集成版仅增加可选 `--output` 参数，以避免运行时向源码目录写入；运行 `python3 scripts/check_complete_delivery_budget.py --output /tmp/complete-delivery-result.json` 可创建新的独立结果。原记录中其中 `network_executed`、`production_source_executed`、`service_guarantees_measured`、`unknown_parameter_closed` 和 `complete_delivery_obligation_closed` 全部为 false。

## 7. 与现有 18 个参数的接线

| 当前未知参数 | 本增量提供的数学接口 | 仍需取得的真实输入 |
| --- | --- | --- |
| availability_queue_verification_and_state_service_capacity | 每阶段的 q、a、b、B 与同时实现前提 | 原生队列、负载、完整验证/状态范围、资源预留和成功完成服务证据 |
| complete_validated_eligible_delivery_delay | F_t(N) 的明确组合公式 | 覆盖全部相关接收者、版本和故障集合的成功交付合同 |
| stale_parent_and_retention_bounds | 提供方保留及依赖取得须在图中连续覆盖 | 原生保留期限、旧父处理、撤回/重试对完整对象的影响 |
| wall_clock_skew_and_drift_bound | 端点误差与单调时钟速率下界的换算 | 跨主机校准范围、漂移上界、异常处理 |
| wall_to_monotonic_to_model_clock_mapping | 同一时间单位与 epoch 的显式映射 | 定义并验证物理时间到分析时间的映射 |
| activation_confirmation_and_recovery_clock_coverage | select/恢复均须纳入图，同 epoch 之外拒绝直接相减 | 完整生命周期的时钟与恢复记录 |

本增量不改变当前 18/13 账本。它实质完成的是服务、排队、时钟与状态量之间的一段条件推导和可执行算法；真实部署参数和 `complete-delivery` 全义务仍需原生证据。

## 8. 可直接实施的原生接线顺序

首先固定当前完整模型/状态版本与接收者集合，导出实际必经依赖。随后使每个阶段的队列接纳、完整成功完成、暂停和恢复都拥有同一请求身份及同 epoch 单调时间。利用原生资源上限和明确的状态上限构造可审计预算；把未知服务项保持为缺失，不能以 timeout 值填补成功服务时间。

接纳控制应在开始前检查整个目标闭包与所有阶段预算。若某些后续阶段无法预留，只能返回“尚未获得完整服务承诺”，并保留已经发生的成本。完成后观测可以验证该次是否满足承诺；跨机器和故障场景的概率/长期保证仍需单独建立。仅当全部真实前提覆盖后，F_t(N) 才能成为 PoN Δ_pub 的一个有条件实例。
