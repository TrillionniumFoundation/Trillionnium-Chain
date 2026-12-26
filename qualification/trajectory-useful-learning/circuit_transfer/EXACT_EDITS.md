# 整数编辑的独立最小代价证明

[Hepta 的 72 个证书](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd144b96d5b457be18cc000c1a712e29fef4daa0/research/cell_utility/circuit_transfer/INTEGER.md) · [标准库复核器](exact_edits.py) · [测试](test_exact_edits.py) · [结果](exact_edits.json)

**独立证明 72 项最优整数改动。** 其中 33 项原本通过，39 项从逐系数舍入失败恢复。影响到的五种训练预算中，没有一种在旧任务和新任务上同时严格提高均值。复核器拒绝把参数编辑成功直接计为可结算有用工作。

### 不用列分组搜索的证明

读取固定的 40,324 字节训练包。以 2⁻²⁴ 为刻度，用分数精确运算。将每个约束行依次减去它在旧正交方向上的投影，右侧同步更新。相同输入的不同右侧直接冲突，归零行与非零右侧说明更一般的线性矛盾。其余约束得到两两正交的方向 q 和右侧 b。最小范数解为 u = Σ bq/‖q‖²，逐行检验原始方程。

若 z 为任意可行整数改动，z−u 正交于行空间。因此

**‖z‖² ≥ ⌈‖u‖² + Σᵢ min{(uᵢ−⌊uᵢ⌋)², (⌈uᵢ⌉−uᵢ)²}⌉。**

验证每个提交的整数向量本身可行，包括所有原约束、旧头保护、半径与整个二元域取值范围。右侧恰好等于所提交改动的成本，给出了最优性。这里分别取最近整数只是下界，最近整数拼成的向量不一定满足耦合方程。

49 项仅凭连续成本向上取整已足够。剩余 23 项也被坐标下界排除所有更便宜的方案，额外搜索没有进入叶节点。最紧的一项中，未经取整的下界仍高于比提交成本小 1 的整数 1/7 个刻度平方。该证明依赖每项证书达到下界，对一般编辑系统可能留有间隙，本程序在范围之外不会给出最优判定。

### 核对范围

用本侧的正交化重算全部 960 项。840 项同输入直接冲突，9 项额外线性冲突，39 项连续最小改动已经超半径。两个原生端对 9 项线性冲突先报半径失败，放宽后报告数值未解。最终应用的权重摘要与 72 项修复后的摘要分别匹配其来源。严格主配置没有可用更新。新旧均值仅从固定分折汇总复核差值，未重新生成测试轨迹或证明数据来自独立用户。

### 本地运行

先按上方固定 Hepta 提交的 [训练程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd144b96d5b457be18cc000c1a712e29fef4daa0/research/cell_utility/circuit_transfer/hard_train.py) 生成 hard.dat。令 PKT 指向该包，INTE 指向该提交的 circuit_transfer 目录。复核器仅使用包和固定的五份 JSON，不导入 Hepta 实现。

~~~sh
python3 -m unittest test_exact_edits
python3 exact_edits.py "$INTE" "$PKT" | cmp - exact_edits.json
~~~
