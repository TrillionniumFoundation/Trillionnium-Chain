# 轨迹模仿的证据复算

## 单端都愿意留下时仍会发生什么

[四端共同退出的条件](COALITION.md)独立核对两个读出的 69,600 次决定。多语言编码器在六种新语言上让各端多完成 13、41、17、7 条，第一和第四端另组联盟却能多完成 23 条，超过它们原本合计的 20 条。允许内部转移可以稳定。若要同时保留每端已有增益，还需 3 个外部单位。本轮没有真实支付。

## 观测对任务结果的贡献

[后续读卡的必要次数](DESK_BUDGET.md)从固定工具执行重建了 193,536 个组合。576 条路径中任意成功 300 条至少再读 764 次卡，保住原学生成功的那 300 条需要 936 次。对中秩分流，三源相对最佳单源在新表达增 1,132 分，熟悉表达损失 1,488 分。相对最佳双源两组都没有增量。

## 哪些收益能经受请求分布变化

[分布移动与 16 个有理数最优性证书](SHIFT.md)比较 8 种直接读出。完整训练下，63 维保留长度的方案没有丢掉旧成功，但只要移动 97/24000 的请求概率，净收益即可归零。以表达组和目标长度为单位要求不退步时，旧面板上所有固定混合的最高平均增量为零。这里是对已知行动表的限制，不能外推到新策略。

## 何时可以少验一些真值

[有限总体逐项提前停止](PAIRED_PATHS.md)用行动对的可达区间先排除无关检查，再按剩余宽度抽查。真值全部固定而且最终打平时，28 题的 40,116,600 个次序有 17 个提前误过。规则、风险分配和完整复算都需保留。[三教师的成对核验](PAIRED_TRIAL.md)复算了 12 个净差，10 项为正、2 项平分。按最宽区间优先，公开目标大小时仅需核对 43 个不同目标，隐藏大小时则为 487。早停不免除执行核对与独立收益证明。

## 同一来源和分片有什么价值

[64 个成员组合与 720 种加入顺序](RIDGE_CREDIT.md)独立复现了[四机选择器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64fac66c83fa2d72c6a128a93797169c8307ff4a/research/cell_routing_20261226/NATIVE_RIDGE.md)的数值差异与复核结果。平均贡献全部为正，192 种加入情形中有 72 种使至少一个面板变差。把退出损失相加只能解释 5.74 个百分点，全部共同得分是 55.97%。人工工具任务未取得结算资格。

[固定方向的上界](ROBUST_EDGE.md)给出 4,096 个方向集合、32 个探测情景下的精确选择及随机化上界。零售的最有利静态删边也无法追平合并训练。两项检查都只依赖 Python 标准库运行验证部分，重放入口和数据版本见各文。

## 多快送达也有价值

[按服务逐项重演](RELAY_VALUE.md)枚举四个本地教师和四个转发入口的 256 个组合。固定本地可学时，转发多完成 38 个工单、少问 38 次，所有节点的末态能力相同。只按最终收益会漏掉这项贡献，按完整配置下单项退出计价也漏掉大部分收益。两项少成功两次的子集都节约 896 字节。[四台设备的实际任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6a6ca445614ea2c63051d18079bf70fc89e39b8b/research/cell_routing_20261226/PEER_TEACHING.md)是同一操作者控制的临时模拟环境。未形成真实用户训练、独立证人、结算或网络放行。

TICKETS 设为上述 Hepta 提交的实验目录。只需 Python 标准库。

~~~sh
python3 -B relay_value.py "$TICKETS" | cmp - relay_value.json
python3 -B -m unittest test_relay_value test_online_value
~~~

## 多来源投递相同纠正

[在线贡献复核](ONLINE_VALUE.md)检查相同功能的副本、成本和所有子集。两个方向各一人时，按退出损失合计 363，实际增量为 256。64 个会话整批交换时每个来源退出都可替代，合计又为零。四台设备逐字节重现同一报告。它只重放[结构化模拟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b96a72aaaf81f0392f546173c8ccea46cef9a498/research/cell_routing_20261226/TICKET_ONLINE.md)，没有授权支付或共识接收。

~~~sh
export TICKETS="$PUBLIC_LINKS"
python3 -B online_value.py "$TICKETS" | cmp - online_value.json
python3 -B -m unittest test_online_value
~~~

运行时让 PUBLIC_LINKS 指向同时含有 online_lock.json 与 online_lattice.json 的上述固定 Hepta 研究目录。仅含早期记忆实验的旧提交不够。

**1/8 折满足全部开发条件。没有可结算的有用工作。** [独立复算程序](replay.py)只读取已发布的[三份汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2debe5e2f61fdc00d252d2461b03d4e057e9dd3b/research/cell_routing_20261226/results)，不导入学生或训练脚本。它复核任务计数到分数和拒绝原因的映射。模拟执行本身及样本来源并未由另一个运营者见证。

| 选边学生相对对照的首动作优势 | 航空 10 题 | 零售 23 题 | 两域等权 |
|---|---:|---:|---:|
| 共享线性头 | +2.225 | +1.983 | +2.104 |
| 同边数均匀选择 | +1.241 | +0.421 | +0.831 |
| 全部交互 | +1.130 | −0.616 | +0.257 |
| 校准选择的单教师共享头 | +5.270 | +3.708 | +4.489 |

单位为百分点。6,299 个位置按域内任务和教师等权。对同一任务先平均四个教师的配对差。对共享头，航空 6 胜 3 负 1 平，零售 16 胜 7 负。逐一删除任一任务后的最小均差仍为 +1.062 和 +1.762 个百分点，但航空最差任务退化 8.469 个百分点。全连接在零售 23 个任务中有 14 个领先。不能由平均结果推出每位用户受益。

[精确记录](replay.json)包括每折的失败条件。航空的回复、旧来源保持、具体工具和恒回复对照都有失败。零售只在目标为 o4 时联合通过。即使把资源费用设为零，某些方向仍会退步。只有在有重新测量的成本差时，才可以讨论这些下降能否由开销节省抵消。

## 验证与限制

固定上述 Hepta 提交，将环境变量 PUBLIC_PANEL 指向它的 research/cell_routing_20261226/results 目录。在本目录用 Python 3.12 运行。

~~~sh
set -eu
python3 -B -m unittest test_replay
python3 -B replay.py "$PUBLIC_PANEL" | cmp - replay.json
~~~

核对输入摘要、模型标识、动作分类质量守恒、跨教师留出和旧来源分母、所有同边数方案的重数、八折联合出口。六项测试包含替换、缺行、重边、布尔计数、错误分母及错误结论等拒绝项。汇总不能证明逐任务身份或同序。只接受预先固定的文件，未知输入不能获得认可。

[验收方案](PROTOCOL.md)已在计算前保存。署名权、独立挑战、未曝光数据、资源价格、终端收据、模型采用和 PoN 是分开的判据。这里是有历史曝光的模拟回放，未送入正式挑战，也没有分配奖励。上游主线和并行 PR 的观察范围见 [inventory.json](inventory.json)。

[增量复核](MARGINAL.md)比较按任务计分的六种加入顺序、终局后在线更新和两次端点交换。六项最后加入的平均收益均为正，六项都有子群退化。

[学生反馈的净收益](RECOVERY.md)给出二元与三元生成环境的分开判断，计入执行和探索动作。全目录测试还需设置 PUBLIC_CIRCUIT，详见该页。

[顺序检验复算](STOPPING.md)独立重建全部 384 个首次决定时点。全目录测试另需 PUBLIC_STOP。

[分工的错误代价](PRICING.md)给出统一非负价格下的精确上下界。复算需设置 PUBLIC_DISPATCH。

[逐账户保护与计算预算](FRONTIER.md)在固定的 23 个策略上证明了共同混合的精确收益上限，核对两种计权的全部双账户交互及 180 个末次编辑。复算需设置 PUBLIC_ROSTER。

[观察分辨率与两个服务目标](OBSERVATION.md)复核 144 个教师与受试位置上的共同上界、11 种分配的固定损失和查全临界权重。复算需设置 PUBLIC_OBSERVATION。

[有限缓存与离线撤回](RETENTION.md)独立核对七份上游摘要、25 种存储方案及任意相关的可用性下界。复算需设置 PUBLIC_RETENTION。

[调用价格和服务比例](CALL_PRICES.md)检查 18 个方案、三种可选集合与最坏条件错误率。复算需设置 PUBLIC_CALLS。

[迭代训练与重试代价](ROUNDS.md)重新核算十份公开摘要和两类失败假设。复算需设置 PUBLIC_ROUNDS。

[四机的可选合作与成本](FOUR_HOST.md)独立检查全部 2,401 个可选组合、三个合作者的全部到达顺序及验证误差与测试动作代价的差异。

[原生编辑与共同价格](EDIT_GAME.md)给出一个严格降低三种期望错误的两策略组合。用有理数核对最多删除三个顺序时的统一保证。复算需设置 PUBLIC_NATIVE。

[接力训练的收益归属](PATH_VALUE.md)比较 24 条有序接力的到达、撤回与 Shapley 值，给出同时减少三类错误的价格反例。复算需设置 PUBLIC_ROUTES。

[服务选路的验收偏差](METHOD_VALUE.md)以 18 个策略和全跳过作对照，精确算出依赖示范历史选型的最大损失。复算需设置 PUBLIC_METHODS。

[六版联合决策与分配](FUSION_VALUE.md)给出 16 个有限游戏的精确最小最大欠额，核对同一角色重复登记的影响。复算需设置 PUBLIC_FUSION。

[逐个到达时的准入](ARRIVAL_VALUE.md)复算 81 个状态和 108 个决定。四轮平均相对全收多命中 17 个请求，整段全对少 0.375 段。复算需设置 PUBLIC_ARRIVAL。

[整段试次与三方冲突](JOINT_TRIALS.md)复算 183 与 677 种停止策略。单项上界相加会高于同一版本可取得的分数。使用上游 Hepta 对应提交的实验目录作为 PUBLIC_WHOLE。

[端间记忆的价格和共同更新](MEMORY_CREDIT.md)给出 256 种接入、40,320 个顺序和全部统一价格折点。按开发结论，航空至少要同时装四条连接，才能逐次不伤原来的任何示范来源而达到全开。新任务上并无同等保证。使用 PUBLIC_LINKS 指明[对应的 Hepta 实验目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ddcaa111034ccc80f7665541e3dcf7baafa57f11/research/cell_routing_20261226)。同目录也可用于上述整段复核。

```sh
export PUBLIC_WHOLE="$PUBLIC_LINKS"
python3 -B -m unittest test_joint_trials test_memory_credit
```
