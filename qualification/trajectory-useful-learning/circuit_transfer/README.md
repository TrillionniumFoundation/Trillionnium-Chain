# 公开工具轨迹的独立统计复算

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
