# 从分块计数独立复算每个发布边界

[上游试验与输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/84adb21f031e5de470ab45e24aab3aff5d866a5f/research/cell_utility/circuit_transfer/CALIBRATE.md) · [复算程序](feedback_check.py) · [结果](feedback_check.json) · [测试](test_feedback_check.py)

锁定两份上游记录，重建所有六组来源、每组 64 次前缀、每个前缀的两个符号。768 个下界全部通过，包括剔除来源 0 后的 128 个下界。16 来源的少数类有 524,116 条，最终公共下界为 3624/4096，剔除后为 3623/4096。两组均低于按经验频率直接取值的结果。

## 双侧核对边界

给定正确次数 k、总数 n、备择整数 q∈{85,…,90}，下界分子为 b。需有 b/4096≤k/n、b/4096<q/100 和

~~~text
(4096q)ᵏ [4096(100−q)]ⁿ⁻ᵏ ≥ 1440 (100b)ᵏ [100(4096−b)]ⁿ⁻ᵏ.
~~~

零始终可用。b 增加到经验频率以前，右边不减。只需证明至少一个 q 支持 b，全部 q 都不支持 b+1。上游用对数级数。本程序独立采用整数幂，二进制逐次平方时保留 112 位上下界和公共移位。每次乘法后下端向下、上端向上，归纳即包住真实乘积。区间交叠时再算完整大整数。测试加入越过和未到边界的错误值、修改已发布计数结果的反例。

每个固定来源集合与符号若有稳定的条件成功概率，各备择的真参数似然比是非负鞅。六集合、两符号、六备择对应的总误报上界是 72/1440。该保证不能验证数据来源、缺失反馈、跨设备可迁移性或参与者真实贡献。公开计数由同一模拟器生成，复算不向任何来源授权支付。

在 Chain 根目录运行，CPACK 指向上游链接版本的 circuit_transfer 目录。

~~~bash
set -eu
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning/circuit_transfer
python3 -B -m unittest test_feedback_check
python3 -B feedback_check.py "$CPACK" | cmp - feedback_check.json
~~~
