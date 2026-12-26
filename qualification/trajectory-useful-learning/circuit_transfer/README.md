# 有用工作独立复算

**这些公开基准暂不获得正式采用或结算资格。** 即便验证了全部模型调用，也仍需验证独立用户实际获益。下面的程序只在本地复算公开证据。分支起点为 [a274332](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a274332bda924f0296b45383e1a2964884ecf5d7)，主线未改动。

| 复核问题 | 证据 | 实际结论 |
|---|---|---|
| 选边后，整段动作更准吗 | [分组比较](report.json)及下文 | 三个主要比较均未通过 |
| 加入者平均值和当前贡献同号吗 | [四来源外留实验](COALITIONS.md) | 全动作有 4/24 个正平均与负末次，工具子集是 11/24 |
| 可否反复看结果直到通过 | [序贯审计](SEQUENTIAL.md) | 在协议假设下控制总体误报，旧面板不足以通过 |
| 旧仓库够不够独立文件 | [427 分支匹配证明](SLOTS.md) | 60 个位置最多填 31 个，排除既有曝光后没有新位置 |
| 换一个查询单价，能否使四来源学生最优 | [64 个标签的定价](PRICE.md) | 同样正确数的校准对照少 568 次模拟读取 |
| 四端训练能验算，是否带来净收益 | [七项原件复核](PEERS.md) | 八个阶段均未超过全部质量对照，压缩后同路径集中方案也更省 |
| 增加 Cell 是否单调改善 | [224 条合并记录](GROWTH.md) | 固定数据仅 2/8 折逐级不降，增加数据为 3/8 |
| 何时转发来源统计 | [通信与可见性](DELIVERY.md) | 按复算和读取成本比较实测方案，价格不能代替授权 |
| 轮换复算设备能否保护来源 | [四端设备回执](FLEET.md) | 平衡安排会使每端都见到其余三方的统计 |
| 反馈和连接各值多少 | [电信读出代价](TELE.md) | 更新系数合计多命中 1,226.5 次，同样更新的随机分组也多 1,224.65 次 |
| 能否按整体蒸馏收益奖励每位教师 | [逐同伴记账](DISTILL.md) | 全动作平均贡献为正的 84 项中，26 项在最后加入时使成绩下降 |
| 路由错误能否共用一个容忍度 | [保持和回退](RETENTION.md) | 新任务误用旧头 10% 仍可通过 10 折，旧任务也误用新头 1% 时只剩 4 折 |
| 只改调用费能否让跨域软保持胜出 | [工作流价格](WORKFLOW_PRICE.md)显示工作流 128 行存在支配它的基线组合 |
| Q24 严格编辑是否真为最小改动 | [独立有理数下界](EXACT_EDITS.md)验证 72 个可行请求，不能把无冲突的小样本通过当成整批训练受益 |
| 选路收益能否单独结算 | [两类触发输入与共同价格](ROLE.md)验证 432 个相加关系。四组中自动选路都无法严格胜过全部固定分派 |

配套的[Hepta 研究索引](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/cell-circuit-utility-20261226-e175/research/cell_utility/circuit_transfer)保留了训练、校准、执行、撤回与局限。每次复算按对应章节指定的提交取原件，避免引用后续变化的分支作为固定输入。

## 公开工具轨迹的独立统计复算

[事前范围](PROTOCOL.md) · [计数验证](reconcile.py) · [实算](report.json) · [回归测试](test_reconcile.py)

从 GitHub 回读 [Hepta 四个原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b454845e9fe4f1263f4f304e6e2e31a00a6dbc87/research/cell_utility/circuit_transfer)，按原始文件固定摘要。选择时 BP 为七个对照中组平均最高者。评分组不能反向替换这个选择。当前候选在按对话等权时仅 653/2400。独立程序与[已有评测](../../../formal/pon-nakamoto-v1/evaluation.py)复算的 40 个组的平均差和胜负数一致。

| 对照 | 胜 / 负 / 平 | 组平均差 | 单侧精确符号尾 |
|---|---:|---:|---:|
| 两层 BP | 2 / 14 / 24 | −81/800 | 65519/65536 |
| 入口单头 | 5 / 4 / 31 | −1/480 | 1/2 |
| 同度随机图 | 7 / 3 / 30 | +19/600 | 11/64 |

本题的三项研究门与已有评测的四比较门全部失败。两者分别按自己的规定计算。在 40 组中，若非平局组为 n、胜 w，符号尾是二项式系数从 w 到 n 的和除以 2ⁿ。全胜 5 组为 1/32，仍过不了 1/60，6 组全胜才有可能。胜的数量也不能确定平均增益的正负。程序构造每组相同命中数的二元向量，仅用于把组均值送入现有计算器，不还原真实逐轮对应关系。不能用这些向量计算逐轮配对统计。

按轮数直接合并会得到候选 43/142、单入口 42/142，恰好反转按组比较的方向。两次总计时含训练、校准和本地评分，不含真实服务。首次本地导入缺既有 devnet-v1 配置而中止，取回固定提交原件后才运行验证。无源数据回放、机构独立性、用户授权或新鲜挑战的证明。只有对公开汇总的算术复算。没有调用正式验收状态机，没有安装或支付。

在 Chain 根目录运行，HEPTA_TRANSFER 指向上述提交的 circuit_transfer 目录。

~~~bash
set -eu
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_useful_learning_gate
cd circuit_transfer
python3 -B -m unittest test_reconcile
python3 -B reconcile.py "$HEPTA_TRANSFER" | cmp - report.json
~~~
