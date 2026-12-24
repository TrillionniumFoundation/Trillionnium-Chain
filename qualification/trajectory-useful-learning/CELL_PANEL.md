# 从 Hepta 动作序列复算独立任务组的效用

2026-12-24，归入[现行开发计划](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)的研究验证。未更改共识、费用、奖励、签名域或持久格式。

## 本次观察

[复算器](replay_cell_panel.py)接收已脱敏的目标动作和三个模型的逐步预测。它重算每个任务的损失，再调用[现有 V2 门](useful_learning_gate.py)。本次输入来自 [τ²-bench 固定历史归档](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa/data/tau2/results/final)的模拟客户互动。Hepta 用 GPT-4.1 和 Claude 3.7 Sonnet 的历史成功轨迹学习，在留出任务上比较对 o4-mini 动作的模仿。每次只预测回复或首个工具名。一个任务的全部重复与步骤合并计一次，用户独立性和新鲜性未经认证。

| 任务域 | 独立单位的声明数 | 对照 | 组均准确率增益，百分点 | V2 单侧下界，百分点 | 预设要求，百分点 |
| --- | ---: | --- | ---: | ---: | ---: |
| 航空 | 17 | 单教师父版本 | +1.9121 | −75.3588 | > 0 |
| 航空 | 17 | 双教师合并读出 | +0.5764 | −76.6945 | > 0 |
| 零售 | 38 | 单教师父版本 | +4.1167 | −47.5664 | > −5 |
| 零售 | 38 | 双教师合并读出 | +3.1684 | −48.5147 | > −5 |

候选按上一个事件属于用户还是工具，在两个读出头之间选择。四个均值都为正，四个下界都没有越过要求。下文的辅助统计量也全部未通过。六类成本均缺测，未收到预先锁定的成本上限，因此实际走 `abort_trial`，结论为 **Aborted**。这次工作没有提交持久试验、装载新模型或授予任何奖励。模仿其他智能体的动作与完成用户任务是两个不同指标。

四项输入摘要从独立文件传给 CLI 并全部比对成功。它们只校验数据一致性。同一实验方保存的文件无法证明事先冻结时序、受试者许可、真实执行或防止重复试验。

| 输入 | SHA-256 |
| --- | --- |
| models | `4b80c090e2237b287b06bf222c3b55e0189851b91c419989148b77eb8e4925c9` |
| exposure | `48e02d3ba88491437515056bc61bd5b3fcafd6255617a42675ce6224be92a541` |
| groups | `4a3749f8c24c3ea7d43f643f0807f89977a9ff90942bb029bd87d8bd6b652909` |
| panel | `06c71ef75ca75dd7593a7263d5c3db45caa6656e292266ab6dffaed77cbe8128` |

## 输入与退出条件

输入 `hepta.cell-panel.v1` 是最多 32 MiB 的 UTF-8 JSON。顶层字段完全固定。不得提供原文、工具参数、账号或真实用户标识。真实部署中应由有权限的所有者签发不可直接反查的来源标识，低熵私人文本的普通哈希不足以保护隐私。

| 字段 | 约束 |
| --- | --- |
| schema | 固定为 `hepta.cell-panel.v1` |
| models | candidate、parent、reference 的三个不同的非零小写十六进制 64 字符摘要，完整性由外部模型所有者负责 |
| training、calibration | 已接触来源的摘要列表，内部无重复、两者互斥，任何一个都不能进入评价集 |
| groups | 每组恰有 source、stratum、target、candidate、parent、reference。source 全局唯一，stratum 为 gain 或 retain，每组四个等长数组含 1 至 4,096 个整数动作，取值 0 至 15 |
| costs | training_cpu_ns、evaluation_cpu_ns、serving_p95_ns、transferred_bytes、resident_bytes、retained_byte_seconds 全部出现。每项为非负有符号 64 位整数或明确缺测的 null |

外部摘要采用键排序、无多余空格的规范 JSON 编码，定义见 `sha256_json`。models 绑定候选和两个对照。exposure 绑定两个分别排序的来源列表组成的对象。groups 绑定按 source 排序的 source、stratum、target 对象列表。panel 绑定包含顺序、所有输出和成本的完整文件内容。前三项分别由模型、来源和挑战所有者保管，最后一项用于事后归档核对。跨端比对应由独立来源提供预期值。

```sh
cd qualification/trajectory-useful-learning
python3 replay_cell_panel.py "$PANEL" \
  --models-root "$MODELS" --groups-root "$GROUPS" \
  --exposure-root "$EXPOSURE" --panel-root "$REPORT"
```

- 解析失败、未知字段、非整数动作、重复 JSON 键、重复来源、信任摘要不符、分组缺失或不满足 V2 容量时以状态码 2 拒绝，标准输出无成功结果。
- 仅复算时可以省略摘要。缺少任意摘要、任一测量或独立上限时输出 `Aborted` 和具体原因，仍可查看诊断统计。调用方须读取 JSON 中的决定，退出码 0 只表示复算正常返回。
- 如需重现完整的内存门，另传 `--caps FILE`，文件为与 costs 同键的预先固定非负整数上限对象。任一上限超出或统计不通过，返回 `NoUpdate`。全部通过只返回 `EligibleForOwnerReview`。没有实际所有者的持久提交，所有权限保持关闭。
- 程序从内存初始状态复算一次。不能用它在多次重试中重新取得错误预算。在线接入必须先经[持久所有者](DURABLE_OWNER.md)完成候选冻结、挑战登记及读回，再披露标签，保留跨试验的[暴露记录](EXPOSURE_HISTORY_V2.md)、撤回和预算。离线文件中动作缺失时不得删去困难任务后提交。

## 统计推导和实验边界

每组等权。候选错率向上取整至 ppm，对照向下取整。报告的每组优势至多保守 2 ppm，不能因量化增加。V2 总预算 0.05，首轮按两个层、两个对照和试验序号分得每项 1/160。对取值在 [−1, 1] 的配对优势，单侧半径为 √(2 ln(160) / n)。若所有保留任务上恰好零差异，严格超过 −0.05 的下界要求 n > 4060.139，因此至少需要 4,061 组。同一任务增加步数不能填补组数。

辅助检验在固定样本数下使用八个预定的乘积项。对门槛 θ 和配对优势 D，令 b 取 1、2、4、8、16、32、64、128，单组因子为

\[
F_b(D)=1+\frac{D-\theta}{b(1+\theta)},\qquad
E=\frac18\sum_b\prod_i F_b(D_i).
\]

若候选、分组、样本数和评价方法事先固定，各组在给定过去后相互独立，且平均条件期望优势不超过 θ，则各因子非负，平均期望至多为 1。独立性将乘积期望分解，算术几何平均值不等式使每个乘积的期望至多为 1。混合后由 Markov 不等式得到 Pr(E > 160) ≤ 1/160。程序对阈值作整数交叉乘法。[测试](test_replay_cell_panel.py)另用有理数逐项复算，并覆盖精确相等拒绝。若样本量随结果调整、来源相关或历史面板已用于模型选择，这个论证不能自动沿用。

零差异保留样本的辅助阈值为 139 组，现有 V2 仍需 4,061 组。对 512 个零差异保留组和 512 个全优势目标组，辅助诊断全部通过，V2 仍为 `NoUpdate`。严禁事后在两个检验间择优放行。历史任务不足以验证真实独立抽样，辅助统计量不改变任何准入判断。

## 固定经验分布下的条件情景

**实际观测仍为 55 组，新增独立组为零。** 下面只问一个条件问题。若将来每层都精确保持这次的整组优势频数和数值，各统计量会在何处越过阈值？[复算脚本](panel_scenarios.py)只接受上表固定的面板摘要。它以原数据做一次校验，从逐步命中数独立重算各组优势。此后只计算标量的幂和阈值，不生成、提交或重命名任何组。运行 `python3 panel_scenarios.py "$PANEL"` 可重建[结果](panel_scenarios.json)。

胜、平、负按未取整的任务准确率计算。其他列使用 V2 保守取整后的优势。航空每个整块含 17 组，零售每个整块含 38 组。“最少组数”只固定均值，未要求经验分布可以由这个数量精确实现。两个倍数列进一步要求完整保留该层的频数比例。

| 层与对照 | 实际胜 / 平 / 负 | 均值固定时 V2 最少组数 | V2 最小整块倍数 | 辅助混合最小整块倍数 |
| --- | ---: | ---: | ---: | ---: |
| 航空对父版本 | 7 / 3 / 7 | 27,763 | 1,634 | 27 |
| 航空对合并读出 | 5 / 8 / 4 | 305,559 | 17,975 | 83 |
| 零售对父版本 | 27 / 5 / 6 | 1,222 | 33 | 3 |
| 零售对合并读出 | 27 / 6 / 5 | 1,522 | 41 | 3 |

对候选和对照的正确数 c、r 及组内步数 m，令 S = 1,000,000。按正确率重算的优势为 ⌊Sc/m⌋ − ⌈Sr/m⌉，与错率向外取整的原式相同。程序将逐组真实分数和整数分数之差限制在 [0, 2) ppm，并复核两种算法的均值。航空对合并读出的精确均值约 5,764.320 ppm，门使用 97,981 / 17 ppm，约 5,763.588 ppm。接近阈值时不可先将均值四舍五入到百分数。

设归一化均值比门槛高 Δ > 0。V2 要求 n > 2 ln(160) / Δ²。脚本用 80 位精度对数相邻浮点数给出上下界，再以有理数核对两端向下取整一致后加一。若 Δ ≤ 0，增加数量也无法越过阈值。辅助混合对各个 b 先计算一个完整经验块的有理数乘积 A，再寻找使八个 A 的 k 次幂的均值严格大于 160 的最小 k。每个非负 A 都满足二阶差分 Aᵏ(A−1)² ≥ 0。序列从 1 开始，故首次上穿阈值后不会回落。用整数倍增与二分搜索，复核 k 和 k−1，严格相等时拒绝。

每层取两个对照所需倍数的较大者。若两层比例可单独设定，V2 共需 17 × 17,975 + 38 × 41 = 307,133 组，辅助混合为 17 × 83 + 38 × 3 = 1,525 组。若维持 17 比 38，分别为 988,625 和 4,565 组。这些数值没有给出新任务上的成功概率，不能用于宣称实测样本量、功效或准入。特别是辅助混合仅在这份观察后的描述性比较中使用。

V2 单轮所有层合计上限 65,536 组，暴露集合上限 131,072。此面板已有 109 个训练来源，无校准来源，假设没有其他历史，每组占两个不同的新标识，挑战前最多容纳 min(65,536, ⌊(131,072−109)/2⌋) = **65,481 组**。持久对象大小、其他历史记录和资源限制可能进一步压低上限。按当前航空对合并读出的优势，仅这一项就超过可容纳量。当效应量保持不变时，仅靠扩大用户数不足以解决这个问题。不得通过重复任务、拆分步骤或重置跨轮预算改变结论。

## 准入性能

原 V2 对每个新组重新计算一次“历史来源 ∪ 训练来源 ∪ 校准来源”。三个集合在扫描期间不变，本次在循环外取一次并集。每步对已知来源的交集判定与原来相同，仍逐步更新本轮已见来源。由归纳可知每次拒绝位置和成功后继状态保持一致。减少的集合构建工作从随来源数与组数乘积增长降为一次按来源数增长。状态校验、排序、复制和持久写入成本仍存在。

在同一 Linux 环境用 Python 3.12.16，固定 1,024 个组，先测原版再测修改版，各 5 次。计时包含 `admit_challenge` 的状态检查、复制及排序，排除夹具构造、训练、网络和持久化。每组前后状态摘要相同。[原始样本](panel_admission_results.json)保留全部耗时。小样本并未加速。并发负载和测试顺序会影响结果。

| 训练来源数 | 旧中位数，ms | 新中位数，ms | 旧耗时 / 新耗时 |
| ---: | ---: | ---: | ---: |
| 16 | 10.035 | 10.224 | 0.98 |
| 512 | 27.613 | 16.884 | 1.64 |
| 4,096 | 256.829 | 38.079 | 6.74 |
| 16,384 | 1777.114 | 187.645 | 9.47 |

用 [benchmark_panel_admission.py](benchmark_panel_admission.py) 比较当前代码和原 `f1c354e86cd016b27ef607189ad21142ce8a0ef1` 的 `useful_learning_gate.py`。每版将脚本与该版的门、`test_useful_learning_gate.py` 同置，运行 `python3 benchmark_panel_admission.py`。仅计算单步准入，不能推断 BP、模型训练或 WAN 提速。

## 两条开发线与剩余门槛

- 本次固定关注主线 `821b87f24c26478a6a29614a90dbbebe47647d22` 与 [PR 1107](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1107) 的 `f1c354e8`。审计时另观察到主线继续清理历史路径。[共识状态](../../config/consensus-mainline.json)仍未启用生产共识、发布或公开测试网。[原生 Cell](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)限制为 257 维、三类和批量不超过 64。[Hepta 交接](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)约束所有者、版本、撤回和许可。此次仅对离线动作复算，没有执行原生模型交接。
- [PR 1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103) 的 R17 有限数值复核和 [PR 1089](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1089) 的持久混合统计属于独立候选。当前辅助检验不调用这些账本。[HIA 候选 V5](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/37a69c71be77a5c253ab2247f7b4fa1f84b97aab/hia/platform/node_initialization_successor_v5/README.md)将部分日志、调度、套接字及 Worker 消费者接入验证，仍要求单独的普通运行时资格。HIA 可复用在固定精度读出与可复算约束中，尚不能解决评价独立性、数据授权或训练收益。
- 一条候选若要进入实际有用功评价，还需要可撤回的授权来源、模型与对照版本、先冻结后抽样的外部挑战、独立任务结果、计量上限、跨重试的持久所有者、独立消费与回滚验证。重复执行同一计算不能自动获得模型增益、经济信用或 PoN 共识权重。

## 本次检查与 Linux 复验

```sh
bash scripts/project-preflight.sh
(cd scripts/ci && python3 -m unittest test_ci_source_integrity test_project_boundary)
(cd trillionnium && cargo fmt --all --check)
(cd trillionnium && cargo build --locked -p trnm-checkpoint-store)
(cd trillionnium && cargo clippy --locked --all-targets --all-features \
  -p trnm-checkpoint-store -p trnm-checkpoint-types -- -D warnings)
(cd trillionnium && cargo test --locked --no-fail-fast \
  -p trnm-checkpoint-store -p trnm-checkpoint-types)
export TRNM_CHECKPOINT_BIN="$PWD/trillionnium/target/debug/trnm-external-node-checkpoint-v2"
(cd qualification/trajectory-useful-learning && python3 -m unittest discover)
(cd formal/pon-nakamoto-v1 && python3 -m unittest discover -p 'test_useful_cell*.py')
```

本次 Rust 1.95 构建限于锁定的本地缓存，关闭增量与开发调试信息。实际运行的 checkpoint 二进制 SHA-256 为 `b243f7379919acb4a3094436f31bedfe9f4af5f18823752aba7765308a0ef642`。26 包边界检查、59 项来源完整性与项目边界测试、全工作区 Rust 格式、两个 checkpoint 包的严格 Clippy 通过。两个包 77 个 Rust 测试通过 61 个，其余 16 个报告套接字权限错误、服务退出或端点未出现。Python 轨迹目录 111 项中 73 项通过，包括新增的 15 项复算测试和 [6 项情景测试](test_panel_scenarios.py)。其余 38 项在真实守护进程绑定 Unix 套接字时收到 EPERM。未使用替代守护进程。接收协议的独立 Rust 测试因离线缓存缺少 `serde 1.0.230` 未启动。没有全 Rust 工作区测试结论。

早期稀疏检出缺少部分历史 V1 输入、Rust examples、fuzz 模块和 CI 辅助代码，补齐原文件后复测。首轮跨仓 CLI 将面板路径与摘要写入同一参数，已分离并新增跨进程回归，覆盖无摘要、四摘要、完整上限及篡改后非零退出。历史 Cell 关系复验另需保留 Git 源 `9fedf7ecbbe07177069c030592b4e03dcffebb81` 的配置与 Rust 对象，缺少时会拒绝重放。补齐该提交的原始对象和固定模型材料后，八个 useful_cell 测试模块的 202 项均通过，耗时 145.392 秒。
