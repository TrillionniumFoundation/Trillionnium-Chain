# MM3 全量重放成本与小矩阵证明合并实验

## 本次结果

在当前仓库的 **2,551 参数、固定三模态 MM3 Python 研究模型**上，实现了一个独立 namespace 的 block-diagonal packing 组件。它保留每个算子的真实输入与输出，把多个小矩阵放入同一份原始 64×64 W1 关系；逐一检查全部输入、所有 4,096 个输出 field、cross-block 零值与 signed bounds。

同输入、完整模型语义重放的成对实验得到以下中位 wall time。每组重复三次，执行顺序为 original/packed、packed/original、original/packed；不是挑选最快一次。

| 固定算术 fixture | W1 数量 | 原 prove → packed prove | 原 verify → packed verify | prove / verify 倍率 |
|---|---:|---:|---:|---:|
| 单行 forward | 12 → 2 | 1.468517 → 0.374166 s | 1.463514 → 0.410656 s | 3.925× / 3.564× |
| 单行非零整数训练 | 12 → 2 | 1.481547 → 0.413383 s | 1.520784 → 0.425872 s | 3.584× / 3.571× |
| 四行非零整数训练 | 12 → 4 | 1.442568 → 0.673028 s | 1.554311 → 0.703024 s | 2.143× / 2.211× |

完整 witness 包含同样的 model、原始 inputs、完整 segments 和 after-model，并分别包含各自证明表达。单行训练 witness 从 **1,294,549 bytes 降到 310,198 bytes**；四行训练从 1,358,025 bytes 降到 570,504 bytes。此处比较完整 witness，不把小型 proof-only bundle 与旧的完整 witness 混作相同内容。

全部九组成对观察的 `output`、`after_state`、`after_model` 都逐字节一致。两种训练 fixture 均产生真实权重变化。原 MM3 verifier 仍以 `MM3_WITNESS_FIELDS` 拒绝新 witness；原协议没有被替换。**原四秒/16-worker Host 确认 gate 仍失败，本实验没有执行或豁免该 gate，也没有授予 reward、chainwork、Node admission 或 model-quality 资格。**

## 原始瓶颈与零更新观察

当前 MM3 的实际实现不是任意多模态基础模型。其隐藏维度为 8，MLP expansion 为 12，三个 adapter 的 rank 为 2，类别为 3；输入是有限 UTF-8 字节、RGB8 与 PCM16LE。训练使用显式整数 surrogate adjoints，router 与 recurrent memory 保留 stop-gradient。相关实现为：

- [`useful_cell_multimodal_execution_v3.py`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/36827a4cc7a36c8202de453a3b849f44d10e6f35/formal/pon-nakamoto-v1/useful_cell_multimodal_execution_v3.py)
- [`useful_cell_multimodal_relation_v3.py`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/36827a4cc7a36c8202de453a3b849f44d10e6f35/formal/pon-nakamoto-v1/useful_cell_multimodal_relation_v3.py)

原始关系为每个 forward dense 单独构造一份 W1，其他 encoder lookup、nonlinearity、backward、update、state 和 output 做完整 scalar replay。此次单行 fixture 的 12 个 dense 合计只有 2,384 个有用标量乘积，却对应 12 个 64×64×64 padded product，即 3,145,728 个位置。后一个数只是矩阵乘积位置计数，不包括 W1 noise、transcript、hash 与资源检查，也不是任何算法的计算复杂度下界。

独立保留的初始测量 [reference_report.json](reference_report.json) 显示：直接 forward 中位 6.113 ms，完整 prove 1.420 s、verify 1.465 s；直接训练调用 13.013 ms，完整 prove/verify 各约 1.46 s。该训练 policy 使用原 fixture 默认 learning rate 1/256，**整数截断使权重完全没有变化**，但 `training_step_verified=true`。优化器 state 和执行过程存在，并不意味着得到了可归因的模型收益。

后续仅把 learning rate 改为 1/32，得到实际 head bias `[-1, 4, 0]`；完整记录在 [nonzero_reference_report.json](nonzero_reference_report.json)。这证明该算术 fixture 的更新确实执行，不证明它在独立任务上更好。原零更新观察没有被覆盖、删除或替换为成功学习。

## 合并为何保持矩阵语义

设算子 i 的权重为 `W_i`（m_i×k_i），输入矩阵为 `X_i`（n_i×k_i），原输出为 `W_i X_i^T`。为同一组算子划分互不重叠的 row、inner、column 区间 `R_i`、`K_i`、`C_i`，并构造：

```text
A[R_i, K_i] = W_i
B[K_i, C_i] = X_i^T
其余 A、B 字段为零
```

对输出 block `(i,j)`，乘积求和只会使用 `K_i ∩ K_j`。不同算子的 inner 区间不相交，因此 cross block 为零；相同算子的 diagonal block 恰好是原来的 dense product。关键条件是 A 和 B 使用**同一组 inner offsets**，不能各自独立安排。

实现按照原始算子顺序做确定性 greedy grouping。只有 row、inner、column 三个维度的累计值都不超过 64，才继续加入当前组。offsets 由 verifier 重算，producer 不能选择它们。当前单行 12 个算子占两组；四行上限 fixture 的 image/audio 各占满 64 列，共需四组。该 greedy 方法没有全局最优 packing 宣称。

对每个输出 row，独立计算保守界：

`B_i,r = Σ_k |W_i[r,k]| · max_n |X_i[n,k]|`

要求 `2*B_i,r < q`，其中原始 field prime 为 `q = 4294967291`。所有中间界使用 Python 无限精度整数。于是原始整数结果在 `(-q/2, q/2)` 中有唯一 centered residue；field 输出必须在范围内并等于独立重放生成的 signed 输出。

全量 W1 verify 仍对每个合并 tile 执行；全部 A/B 字段必须与 verifier 的 canonical packing 一致。C 的每个字段都检查，没有只比对被选中的输出区域。算子顺序、ID、shape、输入、输出、分组、target、namespace、source program 和外部 owner context 都进入 statement/challenge。外部 context 在实验中绑定原 owner-frozen MM3 contract、完整 before-state、独立 expected context 及 driver source；其中原 contract 已绑定全部原始输入、模型、policy 和 consumer scope。

这给出矩阵语义等价关系，没有给出新的 W1 密码学安全证明。合并改变了独立 proof/ticket 的数量，不能据此声称原来的 aggregate mining hardness 或 chainwork 单位保持不变。

## 实现、验证与成本范围

[packed_dense.py](packed_dense.py) 使用 `pon-mm3-block-diagonal-dense-research-v1` 新 namespace；[compare_packing.py](compare_packing.py) 的外层 witness 使用另一个明确的 research namespace。原 MM3/W1 实现保持原样，现有 Node 和 consensus 没有调用这个实验路径。

两种计时 arm 都执行完整的原 MM3 preprocessing、forward、整数 backward/update、memory、output 与 segment 构造/重放。packed arm 的计时还包含 grouping、packing、full input comparisons、cross-padding 检查、source checks 和 witness serialization。独立 contract freeze 另行计时并保留。所有次数都用 target `ff…ff`、第一次合法 attempt；这不是实网难度下的挖矿成本测量。

原始 V2/MM3 execution suites 执行了 68 tests，1.541 s，通过；两项真实 full-W1 MM3 relation controls 执行了 2 tests，7.471 s，通过。它们只说明该次本地参考实现和算术关系被实际执行，不授予数据质量或公开网络资格。

新增组件控制 [test_packed_dense.py](test_packed_dense.py) 执行 12 tests，3.719 s，通过，覆盖：

- 独立 signed integer matrix oracle、完整真实 W1 transcript/product 检查、接近 half-prime 的正负结果。
- row/inner/column 三个容量维度的独立边界、恰好 64 的组合、i64 值域和宽整数 bound。
- 重复/遗漏/重排算子，改变 expected source inputs/outputs/context/program/target，closed schema 与 canonical JSON。
- 构造一份**真正通过 W1 的错误跨区输入证明**，验证新组件仍拒绝其 `PACK_INPUT_MATERIAL`，并拒绝非零 cross/unused C 字段。
- 原始 MM3 单行和四行 graph 的全部 12 个算子，分别通过两份和四份完整 W1。

外层完整重放控制 [test_packed_comparison.py](test_packed_comparison.py) 执行 3 tests，3.081 s，通过，覆盖真实非零训练、state/model/output/segments 篡改拒绝、原始 source-model binding 和原 MM3 namespace 分离。完整 stdout/stderr 与 source SHA 在对应 controls 文件中。

sole plan 的追加文字已通过现有 current-source map 重新绑定，仅更新其 plan blob/hash 与两个独立 snapshot 常量，不改变既有 roster 或 qualification。原 current-source 18 项正负控制通过；恢复稀疏 checkout 中原已跟踪的 1,206 个输入后，原检查器读取全部 2,650 个 declared paths 并 exit 0，状态仍为 `HOLD`。执行记录在 [source_correspondence_execution.json](../source_correspondence_execution.json)；这项 declared-path 检查不等于整个项目的 native/CI qualification。

保留了三次初始失败：第一组测试的溢出输出先被 i64 grammar 拒绝，测试最初错误地期待晚一步 signed-bound 错误；外层测试同样最初错误地期待晚于已有 model-artifact mismatch 的错误；第一次成本运行最终报告中的浮点 ratio 被原 canonical serializer 正确拒绝。前两项修正精确预期与 fixture，保留更早拒绝；第三项把 ratio 保存为整数 numerator/denominator，并按 case 立即落盘。**这些修正没有更改 packed runtime、原 MM3 runtime 或原 canonical serializer。** 原始测试源码、失败文本和未完成报告的全部材料仍保留。

## 可复算材料

三组正式 paired 结果见 [paired_report.json](paired_report.json)。[raw_observations.zip](raw_observations.zip) 保存 137 个完整原始成员，解压后为 14,645,337 bytes，包括模型、原始输入、独立 expected context、policy、before/after state、全部 original/packed witnesses、完整验证结果、driver snapshots，以及失败运行。

ZIP 为 240,161 bytes，SHA-256：`680ebcdaeda10fc8125c37e09b1e37d77631c0339ede76192609309a0cc37518`。归档写入后，逐一重新读取所有 137 个成员并核对原始 bytes/hash。每个成员的完整摘要与长度见 [raw_observations_manifest.json](raw_observations_manifest.json)。表格中的值来自正式 `packed_observed_complete/report.json`；失败的 `packed_observed` 不贡献任何速度数字。

复算命令从本仓库 root 执行：

```sh
python -m unittest -v \
  qualification.decentralized_learning_20261205.cell_relation_cost.test_packed_dense \
  qualification.decentralized_learning_20261205.cell_relation_cost.test_packed_comparison

python qualification/decentralized_learning_20261205/cell_relation_cost/run.py \
  --output /tmp/mm3-original-cost-new

python qualification/decentralized_learning_20261205/cell_relation_cost/run.py \
  --case head_bias_training --training-denominator 32 \
  --output /tmp/mm3-nonzero-cost-new

python qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py \
  /tmp/mm3-packed-paired-new
```

输出目录必须是新的。程序身份包含精确 Python version 和 source hashes；换 runtime 或源代码必须产生自己的新 context 与观察，不能继承这里的执行结果。计时来自一个本地 CPU 环境、生成算术 fixture、三次重复；没有 GPU/native 实现对照或系统负载控制，不能外推生产吞吐倍率。

## 这项改进闭合了什么，仍缺什么

本次提供了可检查、可复算的**小矩阵重复 padding 与重复完整证明成本的具体改进**。即使包含完整原 MM3 语义重放和新增检查，当前 Python 研究路径仍获得约 2.1–3.9 倍的完整 prove/verify 成本下降，而不是把工作转移到未计时部分。

它没有把 verifier 变为 succinct verifier：单行真实训练直接执行约 12 ms，优化后 prove/verify 仍分别约 0.41/0.43 s。也没有解决训练样本 origin、用户许可、held-out 增益、FinalUse、同一 request 一次消费、anti-Sybil、模型 adoption、跨 Cell credit assignment、原生去中心化执行或 foundation-model 涌现。HIA 可作为未来明确执行和布局表达的载体，但不会自动提供这些学习或协议性质。

如果后续把此组件接入实际 PoUW，必须为新 proof aggregation 建立独立协议/经济计量和安全论证，再做 native owner、原 Host gate 与真实任务收益验证；不能把这次 proof 数下降当成等价 chainwork。相关原 main Host 失败的保留与因果范围见 [另一个审计目录](../chain_main_pressure/README.zh-CN.md)。
