# 从六项本机测量到消费回执，哪些事实能够复核

**原生路由与独立读出在同一公开面板上逐项一致。三轮本机计量均低于既有演示预算，四项效果检验仍全部未通过。** 无预算时 V2 返回 `Aborted`，演示预算下返回 `NoUpdate`。两种情况下接入层均返回 `Refused`，没有产生采纳、安装、授权、消费收益、授信、支付或共识资格。

[预案](public_readback_protocol.md)引用的是本地 Hepta 提交 `86e4a5879c919439d6a83f80d860f0c80129e750`。可复验的远端提交为
[`b1fc655aa2f0371196f6ce69c39ca9456bae032e`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility)，共同 Git 树为 `3854755a404e966fd20cb74f3993aa2122d23724`。复验按树内对象和每个输入文件的 SHA-256 双重核对，无需取得本地提交。同步检查两个仓的相关入口和三个已用二进制摘要。原预案不改写。

## 三轮原始测量

[原有本机测量程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/meter.py)
此前已给出一组本机数值。新[测量进程](public_readback_worker.py)保留其范围，额外采集原程序实际读取的 Linux 资源计数。每轮使用新进程、单线程 BLAS、新临时目录，重新训练两域八个读出，按六个策略与域的组合分别调用原生 Rust 路由。以下是预登记的连续三轮，未依速度筛选。

| 字段与单位 | 第一轮 | 第二轮 | 第三轮 | 中位数 | 演示上限 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `training_cpu_ns` | 2,498,694,000 | 2,593,147,000 | 3,661,074,000 | 2,593,147,000 | 10,000,000,000 |
| `evaluation_cpu_ns` | 632,330,000 | 713,512,000 | 605,018,000 | 632,330,000 | 10,000,000,000 |
| `serving_p95_ns` | 9,794 | 9,995 | 8,663 | 9,794 | 2,000,000 |
| `transferred_bytes` | 8,095,025 | 8,095,024 | 8,095,024 | 8,095,024 | 33,554,432 |
| `resident_bytes` | 468,443,136 | 468,508,672 | 468,008,960 | 468,443,136 | 536,870,912 |
| `retained_byte_seconds` | 45,626 | 49,837 | 38,424 | 45,626 | 1,048,576 |

[结果文件](public_readback_results.json)保留全部测量明细、各项范围、方法与覆盖、原始计数、消耗量、读回结果及负对照。中位数只描述此次波动，不能把不同轮的六项中位数拼成一次合格的执行。另做从零运行命令的三轮回归，判定一致，回归计时没有并入上表。

### 计量契约

- 两个 CPU 段均使用当前进程和已回收子进程的用户与系统 CPU 之和。分别在开始、写完并释放训练结果、重新读回评价完成后取样。每个进程组以原调用的浮点秒四舍五入到纳秒，再取相邻差。标示纳秒不意味着底层有纳秒精度。
- [原生路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/native_route.rs)
  逐步计时，含特征展开、共享编码、路由、写入并同步决策日志、计算选中头和求最大分数动作。每域按升序取第 $\lceil0.95n\rceil$ 个耗时，再取双头两个域的较大值。只核对路由程序报告的域分位数及取大规则。没有逐步计时记录供外部重算，也不涵盖用户端到端延迟。
- 流量相加八次原生统计、六次路由的 JSON 请求与响应字节。耗时字段的十进制长度会使回复大小变化。未测网络包、重传或跨节点带宽。RSS 计两个 Linux 峰值之和乘 1,024，包括此前进程启动等造成的峰值，可能重复计算共享页面。它是串行运行的保守计量，无法还原同时驻留曲线。
- 保留量为 $\lceil\sum_i b_i\Delta t_i/10^9\rceil$ 字节秒。七项分别为六份日志和一份序列化权重。以最终文件载荷乘创建前到删除后的单调时钟时长，对渐进写入采取保守计法。公开归档、软件、已发布证据、元数据、操作系统缓存与外部保留均未计入。下游 Chain 复算和独立读回也在原计量范围之外。
- [删除核验开销](public_cost.md)对应同一面板上的反事实研究，工作对象和阶段边界均不同，不能相加作为一次训练。六项也没有统一的货币或效果换算率，故净收益为空。

## 如何绑定并拒绝错用

[读回程序](public_readback_run.py)没有接收计量进程的权重或逐行动结果。它在另一个进程读取原公开模拟归档，以 `head_contract_merge` 和 `replay` 重建八个头，对 17 个航空及 38 个零售任务的全部 2,530 步比较三个策略。原模型、任务、已暴露清单和未计量面板摘要均须等于旧值。原始 `06c71ef7` 面板的六项仍为空。358 项历史排除不变，无新增独立组、试验或风险预算。每轮只在内存副本加入本轮六项计量值，故副本面板摘要有别于历史摘要，另三项绑定保持一致。

[校验器](public_readback.py)先锁定方案、输入、二进制、既有演示预算文件与轮次，再对本次完整观测取摘要。每项回执覆盖整包观测及字段名，复算数值后调用原
[G4 测量接口](hepta_g4_trial_bridge.py)的 `checked_measurement_schema` 与 `measured_costs`，检查单位、阶段、方法、覆盖、回执和工作上下文。这里仅复用测量接口，未构造 G4 的原生候选或试验所有者状态。随后调用原
[面板复算](replay_cell_panel.py)和[V2 门](useful_learning_gate.py)。每轮两个诊断回执摘要都与计量进程原先独立调用的结果相等。

- 默认缺少观测锚、轮次或实时视图时直接拒绝。字段损坏、摘要不符或任一读回视图过期、撤回时抛出错误，调用方不得将错误当作有效结果。每轮校验前后各读一次本地模拟视图。版本变化和读回结束前撤回均已拒绝。该检查没有和任何外部动作原子提交，无法解决读后再撤回、共同回滚、时钟或跨主机授权问题。
- 预算由读回端另外取得并绑定。没有默认放宽。测试使用 [Hepta 既有演示上限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/local_limits.json)，没有来自真实出资方的预算。三轮各把一个字段降到对应实测值减一，18 次均仅报告该项超限。还拒绝预算变更、缺少回执、跨轮替换和单位等错误。V2 的比较条件为实测量大于上限才超限，所有统计下界也必须严格超过门槛才可能供所有者复核。
- 摘要检测既定输入的改变。采集者、观测锚、两个本机进程和执行环境属于同一信任域。观察者共同伪报或替换根值时，数据自洽无法证明物理执行和独立利益。使用 `--captured` 仅复核输入的本机历史记录，锚来自所给文件，不能验证其外部出处或新鲜性。

## 成本记录与自主消费之间还缺什么

1. [节点本地采纳命令](../../trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs)需要操作员提供策略、批准的锚和独立保留的恢复下界。观察候选不会采纳它。选择需要当前快照和本地复核。受守卫保护的字节验证仍不授予 FinalUse。[模型更新边界](../../trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs)固定执行环境及允许变化的模型角色，实际执行者仍需在产生效果处校验当前权限、撤回与最终用途。
2. [Hepta 的 FinalUse 合约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/codex-rs/hepta-contracts/FINAL_USE.md)要求可信执行入口核对精确用途和当前授权，执行持久化单次使用与撤回检查。生产控制还需要受保护的时钟、外部耐久前沿、注册消费者及[独立的批准与撤回角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/codex-rs/hepta-contracts/FINAL_USE_CONTROL.md)。这是现有消费者路径的边界。本研究没有接通授权、调用签发者或产生真实外部效果。
3. [原消费关系](../../formal/pon-nakamoto-v1/model_window_history.py)需要三代已完成的前瞻窗口、明确谱系、各代不同的消费者、控制方、任务和输入，且使用时间晚于该窗口。采纳要有更低的整数损失和不同输出。V2 允许因撤回、安全或资源原因保持前代，但需绑定决策与理由。[上下文补充检查](../../formal/pon-nakamoto-v1/model_consumer_context.py)进一步绑定窗口、计划、评估和回执，要求对应双方证明，并在前两代检查使用早于下一代登记。即使结构关系成立，仍需另证独立控制、实际安装和新增收益。
4. 原上下文程序逐一拒绝三份测量包充当消费声明，缺少三代消费上下文也拒绝。已有[联邦模拟消费程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/federation/consumer.py)使用 A 组 2,156 个模拟任务及不同的模型注册表。本次只核对其冻结资料与结果，不能把它的消费记录移植到此处的 55 个任务。

## 复验

仅凭本仓即可复核记录中的计量算术、跨轮绑定和拒绝条件。若持有原始脱敏面板 `PANEL`，可进一步复算三轮门回执与所有对照。Linux 从头计量还需要按[本机复验说明](public_cost.md)准备上游代码 `SRC`、原始公开归档 `TAU` 和含三个指定原生程序的 `CELL_BIN`。程序对照结果文件中的二进制摘要，独立重编可能导致摘要不同，此时本配置拒绝。重新运行的计时无需与既有数值完全相等。所有路径使用可信的本机代码与输入，禁止把接口暴露为任意远程命令。

```bash
set -eu
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_readback test_hepta_g4_trial_bridge test_replay_cell_panel
python3 -B test_public_readback.py "$PANEL"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B public_readback_run.py "$SRC" "$TAU" "$CELL_BIN" > /tmp/public-readback.json
```
