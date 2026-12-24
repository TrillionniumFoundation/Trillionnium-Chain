# 新助手来源没有带来新任务

[独立核对](public_inputs_check_overlap.py)从 τ² 固定版本的 Git 对象读取 GPT-4.1 mini 三份公开模拟归档。先核对版本和每任务四个不同试次，再重算任务集合。航空 50 个、零售 114 个、电信 114 个任务**全部命中原排除表**。原始标识使用 Hepta 的 cell-v1 域和任务号。排序后面板摘要使用紧凑 JSON，检查既有排除表时使用 Chain 带架构前缀的摘要，两处编码不同。

[新增清单](public_inputs_v3.json)与 [Hepta 独立生成的清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/655504fc6a6740e8c4ed1f9a28cde7af1d002cb3/research/cell_utility/recheck/transfer.json)相同。三份原始文件版本需要排除，278 个原任务只在原先的计数里出现，无新独立任务可用于授信。此次研究只能检验[另一助手来源上的预测差异](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bf31510891b0ee69c1ce1e0fb874313ad650df42/research/cell_utility/neuro_joint/peers/gossip/transfer)。

[单独注册的第三版配置](public_inputs_v3.py)保留[前一版](public_inputs_v2.md)的 420 项，加上这 3 个版本共 423 项。追加与重启复核均检查身份、单位、资产与挑战组。最多再容纳 32,662 个最小平衡轮次，仅为容量上界。命令行由固定入口选择版本，调用方消息不能覆盖来源册或验证器。没有改变现有试验、迁移、授信、签发或重置预算。使用旧的独立研究配置不会自动获得此项新检查。内容不同而身份虚报的来源仍需外部查证。

[两次独立运行](public_inputs_v3_results.json)的固定顺序、无放回两种配置各完成 6 项原生事务。相同请求重传没有重复记账。写入意图后中断按原请求重试，导出后中断只确认目标。V1、V2 端点均不能读取或推进新账本。SLURP 文件及意图和三份新增归档的别名都在落盘前拒绝。临时数据最终各有 488 个身份，含 423 个原排除项、32 组、32 来源与一份共享材料。第二版原生结果逐字节不变。

在本仓使用[探针构建说明](capacity_v3_owner.md)和本地 τ² 仓库。Git 需已包含三份资料，不在运行时补取文件。

~~~bash
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
cmp public_inputs_v3.json "$HEPTA_CI/research/cell_utility/recheck/transfer.json"
python3 -B public_inputs_check_overlap.py "$TAU_REPO"
python3 -B -m unittest test_public_inputs_v3 test_public_inputs_v2
python3 -B test_public_inputs_v3.py "$PROBE" | cmp - public_inputs_v3_results.json
python3 -B test_public_inputs_v2.py "$PROBE" | cmp - public_inputs_v2_results.json
~~~
