# 抽查教师后续能证明剩余收益吗

[试验设计](ORDER_SAMPLE_PLAN.md) · [原始接手分组](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef65ab6962ec27bcd372f67beb8963b1a51a3ef3/research/cell_utility/circuit_transfer/ORDER_CENSOR.md) · [提议长度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef65ab6962ec27bcd372f67beb8963b1a51a3ef3/research/cell_utility/circuit_transfer/ORDER_LENGTHS.md) · [计算](order_sample.py) · [精确概率](order_sample.json) · [测试](test_order_sample.py)

**四分之一抽查时，剩下的任务有正净分的概率为 99.88%，为它们给出正下界的概率仅 4.85%。** 原顺序 0123 的固定共享学生没达到事先希望的 80%。接手 55 次，完整成功 27 次，替代 97 个工具动作，失败 28 次，原始净分 +41。下表的随机性仅来自独立抽查选择，这批任务和答案都固定。没有实际抽查用户、发起支付或获得网络共识。

| 每项抽查率 | 平均抽查条数 | 未抽查期望净分 | 实际净正概率 | 下界为正概率 | 通过且实际不正 | 通过后实际不正的条件比例 |
|---|---:|---:|---:|---:|---:|---:|
| 1/8 | 6.875 | 35.875 | 99.9989% | 3.3460% | 0.00114% | 0.0340% |
| 1/4 | 13.75 | 30.75 | 99.8835% | 4.8544% | 0.11233% | 2.3139% |
| 1/2 | 27.5 | 20.5 | 96.6363% | 0.5414% | 0.43785% | 80.8774% |

继续运行教师做对照的请求从节省量中扣掉。期望净分为原始净分乘未抽概率。一次抽查按一条继续演示计，缺少每条实际时间与资费，未换算成货币或机器秒。完整真值被隔离在设计复算中。若把已核查结果反馈给未来模型，下面的固定总体条件可能不再成立。

## 统计含义

给定已经承诺的 N 条非空提议，各自长度为正。每个真实成败都固定。抽查必须在提议之后决定，并独立于参数、答案与其他选择。给定抽查数 k，每个 k 子集等可能。设总体成功 M 条，抽查命中 h 条。令

$$
L=\min\left\{m:\quad 20\sum_{j=h}^{\min(m,k)} {m\choose j}{N-m\choose k-j}>{N\choose k}\right\}.
$$

将一个失败标为成功不会降低任何子集的命中数，故右尾概率对 m 单调，可二分。若 L>M，真实 M 下的右尾概率不超过 1/20。这些观测值构成一个上尾事件，其概率不超过 1/20。对每个 k 都成立，故对随机 k 也成立。

在覆盖时，未抽查的成功数至少 q=L−h。按从短到长排列全部提议，未抽查的真实净分至少为前 q 个长度之和减去 2(N−k−q)。选择全部提议中最短者会偏保守。这个下界可由长度和两个抽查计数计算，无需访问其余真实标签。下界为正才算通过。该规则约束一次试验的误放概率，没有承诺在筛选后的通过集合中仍有 95% 正确。

特别地，抽查率 1/2 时，抽走大量成功请求会使观察结果显得很强，实际节省却留在另一边。通过时的平均净分为 −5.33。只在通过时计分、否则记零，其无条件期望为 −0.02885。抽查比例提高不保证证据对剩余任务更有用。

## 精确复算

按真实成功提议的长度分组。长度 d 的成功有 n 条，保留其中 j 条为未抽查时，在成功数和总长度两维分别加 j 与 dj，方案数乘组合数。随后枚举未抽查失败数并乘对应组合数。每个抽查数 k 的方案数恰好为 N 选 k。独立抽查率 1/D 下，各具体子集概率为 (D−1) 的 N−k 次方除以 D 的 N 次方。累加全用整数和有理数。程序对每个 k 单独检验覆盖率，另在最多七条的所有成败模式上穷举抽查子集，比对六个量。

结果 rates 的键为 D。各行依次记录正下界概率、实际净正概率、误放联合概率、下界超出真值概率、期望净分、只在通过时计分的期望。三个方案和 24 种顺序均用同一批模拟材料。216 组计算没有一组达到 80%，最高约 14.93%。不能把事后挑选的最高值当成新证据。当前限制首先在于小面板和判据，未证明所有抽查机制都无效。

将 [order_lengths.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef65ab6962ec27bcd372f67beb8963b1a51a3ef3/research/cell_utility/circuit_transfer/order_lengths.json) 和 [order_censor.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef65ab6962ec27bcd372f67beb8963b1a51a3ef3/research/cell_utility/circuit_transfer/order_censor.json) 放在 HANDOFF_DIR 指向的目录。

```sh
python3 -B order_sample.py "$HANDOFF_DIR" | cmp - order_sample.json
python3 -B -m unittest test_order_sample
```
