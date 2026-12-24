# 对话来源登记必须带上拆分身份

[原始评测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/668696166f04c95ac0508f7ec74e4123d0d8a86e/research/cell_utility/transfer_domain/dialogue/README.md)使用了 16,142 段训练和 4,201 段测试服务对话。测试中 4,191 个印刷编号与训练中同名，按字符串直接去重会漏掉不同的记录。采用版本、train 或 test 与文件内原编号共同标识一项材料。它不表明对话来自不同用户，也不能划分真实受益主体。

[清单](public_inputs_v4.json)只含版本、文件摘要、印刷编号的闭区间及展开后承诺。来源为 [Rastogi 等，SGD](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)，[CC BY-SA 4.0](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt)。不保存对话、用户词项、参数或逐步预测。

[新配置](public_inputs_v4.py)沿用[前三版累计排除](public_inputs_v3.md)，再增加 161 个档案和 20,343 项对话材料，合计 20,927 项。逐个文件读取时重验清单摘要，内存仅按完全相同的原始字节复用展开结果。每项检查来源、单位、材料和组标识四个位置，禁止用换名的新来源引入相同材料。新版本的登记、请求和所有者身份各锁定前代与新增清单，各自的注册来源册另行固定。调用者不能用请求换掉本地注册清单。原有试验仍按各自的记录复算，不能将旧配置当作覆盖新资料的验收器。

固定顺序和无放回两种独立[本地探针复核](public_inputs_v4_results.json)中，各登记 32 组、32 个来源和一份共享材料，临时账本共 20,992 项。强制中断后重试同一个意图或确认已经导出的结果。6 次操作各重传一次，原生计数仍为 6。每种顺序各检查 4 次别名提交，在写入前拒绝，V3 所有者也不能接管本次历史。没有迁移活动账本，也没有增加风险预算、启动尝试或签发信用。整库回退、隐瞒来源、重述内容和更名后重采样均需要外部控制。

复核需要 [探针](capacity_v3_owner.md)。运行脚本会创建独立临时夹具。它不测试生产节点套接字。

~~~bash
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
cmp public_inputs_v4.json "$HEPTA_CI/research/cell_utility/recheck/dialogue.json"
python3 -B -m unittest test_public_inputs_v3 test_public_inputs_v4
python3 -B test_public_inputs_v4.py "$PROBE" | cmp - public_inputs_v4_results.json
~~~
