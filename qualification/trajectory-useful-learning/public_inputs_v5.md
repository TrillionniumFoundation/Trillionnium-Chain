# 把开发对话及服务目录纳入排除清单

[服务选择实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17f02a6cbe5614b0d40174927c1abf9c6aaa9a92/research/cell_utility/transfer_domain/methods/README.md)使用了 train 和 dev 两份服务目录。20 个开发对话文件包含 2,482 个独立的拆分内 ID。沿用[前版标识](public_inputs_v4.md)和 [SGD 同一版本](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)，按[原许可](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt)记录衍生清单。未保存原文、激活、逐步预测或模型。

[本版](public_inputs_v5.py)在原来 20,927 个排除项上增加 2,504 个。逐次验证[清单](public_inputs_v5.json)及其父记录，展开区间复核单位摘要、数量、拆分、目录和无重复性。新增版本使登记、所有者、库存和请求均变化。既有版本没有被更新，不能把先前结果用作新资料的未暴露验证，也没有迁移已存在的账本。

[结果](public_inputs_v5_results.json)分别由两个全新临时进程组复算，两个 JSON 文件逐字节相同。每组按固定顺序和无放回顺序各自测试。临时增加的 65 项模拟标识使每本账的合计为 23,496。两类目录、一个对话文件、一个拆分内单位在替换来源名后仍被拒绝，每次都核对拒绝前后文件内容。V4 请求无法接管 V5 夹具。两处强制中断后分别重试原意图和核验已导出目标。每个正常操作再次发送得到相同回执，六次操作仍只记六次。测试仅覆盖单写者和独立保存进度记录的假设。隐藏或重写来源、跨清单的近重复、回退整套记录及真实受益身份仍需独立验证。信用保持禁用。

准备[一次性本地探针](capacity_v3_owner.md)，从仓库根目录执行。

~~~bash
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
cmp public_inputs_v5.json "$HEPTA_CI/research/cell_utility/recheck/methods.json"
python3 -B -m unittest test_public_inputs_v4 test_public_inputs_v5
python3 -B test_public_inputs_v4.py "$PROBE" | cmp - public_inputs_v4_results.json
python3 -B test_public_inputs_v5.py "$PROBE" | cmp - public_inputs_v5_results.json
~~~
