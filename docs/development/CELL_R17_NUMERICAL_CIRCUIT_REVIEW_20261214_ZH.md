# Cell R17：原生数值接入、Circuit 收益与 Chain 有用性接口

日期：2026-12-14。本文是 [Chain PR 1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103) 对 [Hepta PR 8569](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8569) 的固定证据复核，不替代[唯一开发计划](TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。本次 Chain 变更仅涉及研究文档；下文区分 Hepta 的实际原生执行、Kaggle 数值实验和条件数学推导。

## 结论与固定来源

27 类 Q24 读出已通过两个实际原生 head 的 16+11 分块接入，并与严格岭参考解决策连接。证书实现显著快于原 R16 实现，但完整在线路径仍慢于同机浮点重解；这不是 BP 优势。Circuit 研究增加了未知耦合、总体抽样误差和在线事件证据的明确边界，尚未把历史面板转换成新用户的净收益测量。

|范围|固定身份|解释|
|---|---|---|
|Chain 文档起点|[012bc4a49e38ecf83785ff8f90bdd0f8e4d86d33](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/012bc4a49e38ecf83785ff8f90bdd0f8e4d86d33)|保留父提交 `432b52fa…`、原 R15 复核及既有 V2 接口说明|
|实际编译的 Hepta 原生源码|[4740b5d39213ee9e807586de92b5119c446a5e18](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4740b5d39213ee9e807586de92b5119c446a5e18)|沿用 CellHeadV1、SharedEncoderOwnerV1 和 HeadLearningContractV1|
|本次 Hepta 结果包|[c2db50cdf1cd898301887508dd268daba06c5bcd](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214)|本文 native、fast、circuit、population、event_process 与联合数值核验来源|

R17 新重建的快照不等于当时已保存的 R16 checkpoint；后继提交也不能自动继承原二进制或原实验的执行身份。

## 1. 真实原生读出与严格参考解已连接

快照使用既有数据的全部 15,607 行、61 个二值特征、27 个动作、最后一行 bias 和 ridge=16。R16 原量化器产生 62×27 的 Q24 系数；254 个固定种子抽取的不同原数据行加全零、全一角点构成 256 个查询。这是暴露过的数据上的固定数值核验。

两个 head 共享同一个实际 SharedEncoderOwnerV1 特征批次，逐行复制同一快照，保留全局动作顺序。实际调用两次 HeadLearningContractV1.require_head 后，分别执行 16 和 11 个原生动作，拼接原始 logits，并按全局首次最大值选动作。完整结果见 [native/RESULTS.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/native/RESULTS.zh-CN.md)、[推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/native/DERIVATION.zh-CN.md)和[联合核验结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/joint_native_verified.json)。

|实际核验|结果|适用范围|
|---|---:|---|
|项目快照|256/256 查询、6,912 个整数 logits 完全一致|实际两块输出与同一 Q24 全局读出相同|
|严格岭证书|256/256 通过|独立重建 Gram/RHS、精确整数 residual 及严格裕量条件；这些查询的原生动作等于固定特征理想岭解|
|附加控制|12 个精确通过，1 个预期范围拒绝|跨块平局、负分数、bias/截断顺序、路由反例及全结果拒绝|
|全部实际调用|269 个案例、538 次 CellHeadV1.evaluate|268 个完整精确结果；1 个拒绝案例不产生全局赢家|
|原 owner 定向测试|28 passed、266 skipped|head、shared encoder、learning contract、generation、reset、deletion 的既有测试|

范围拒绝案例中，一个 head 返回 OutputRangeViolation，另一个仍正常完成；消费者拒绝整个全局结果，没有从幸存分块挑选赢家。全部执行使用保留的特征，没有新增 encoder forward 或老师调用。value/uncertainty 为零和阈值零是本次数值约定，不是已校准的风险估计。

对二值输入，每个原生分数等于整数 `bias + Σ active weights`。逐动作精确极值给出全 61 位输入立方体的输出范围在原生 ±8Q 内；这是输出范围证明，不是对全部 2^61 个输入完成分类执行或严格岭决策认证。原生 first-argmax 等价与理想岭解等价是两条分别核验的命题；[joint_numerical_check.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/joint_numerical_check.py)把两条链连接到实际 receipt。

|关键材料|SHA-256|
|---|---|
|实际编译的 native_blocks.rs|685fe161155f453a5bdb00b91d9702aac4fc23de16fc5963c0c480e6d0cbdffb|
|真实项目 profile|2704c3ce0f40cb3ca79315f64b2c53a5ec667d732d09f4098b796e98409e76d2|
|真实项目 JSONL receipt|6eb2054bb060e0c7b5018a49083ffb9d44f929dd5c953151bbefcc4f53b0c5ea|
|独立联合核验脚本|61d58302caf03e5094f700498bf5e8a8724010046a9580164f92b8dc7206f3c4|

真实 Rust 构建发生在隔离 Mac 环境，绑定固定源码、实际 rlib 与可执行文件哈希；原始格式化、构建、输出和测试日志保留在 native/evidence。定向测试走仓库原入口：

~~~bash
just test -p codex-hepta-neuron -E 'test(cell_head) | test(shared_encoder) | test(head_learning_contract) | test(generation) | test(reset) | test(deletion)'
~~~

## 2. 分块合并不等于现有生产路由

分块等价要求相同特征、快照、generation、量纲、正则化目标及动作身份，全部分块成功，并合并可比较的原始分数。局部 softmax、局部重标定、遗漏动作或失败后选择幸存块都会破坏这个保证。相同训练设计矩阵和 ridge 目标的列可分性允许共享 Gram/factorization 后切分 RHS；分别使用不同样本或归一化不能套用此结论。

已有 [CellCircuitRoutePolicyV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-intelligence/src/cell_circuit_route.rs) 要求子 head 动作宽度一致，而且先由 router 选分支、再计算被选中的子 head。它没有实现本轮的 16+11 全分数合并消费者。R17 保留了实际三点反例：子 head 的全局赢家块为 A、B、A，单个两动作仿射 router 在相同一维特征上无法实现该顺序。

更强的解析反例用 17 个整数点构造 A/B 交替：相同单层仿射 router 即使允许多个动作映射同一块，16 个动作仍不足以表示 17 个连续获胜区间。此界限于该共享特征与单层 router，不排除更丰富 encoder 或深层 circuit。17 点加强例是推导及独立复核，实际原生控制执行的是三点版本。

## 3. 证书加速确有改善，但尚无训练时间优势

[fast/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/fast/README.md)和[完整原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/fast/results/results.json)记录 Kaggle 上同一 AMD EPYC 7B12、单线程 BLAS 设置的 8 次语义回放及 24 次随机顺序计时。下表是同机每臂三次 CPU 中位数，计时边界沿用原 R16 完整在线路径：

|宽度|原 R16 Q24|Engine A 整数路径|Engine B 条件路径|浮点重解|
|---|---:|---:|---:|---:|
|8|13.356991 s|2.924217 s|2.624797 s|0.314406 s|
|256|1.846192 s|0.563072 s|0.511832 s|0.030107 s|

Engine A 相对同机原 R16 快 4.568×、3.279×，仍为浮点重解成本的 9.301×、18.702×。计入的工作包括状态与成员维护、RLS、witness、证书判断、实际 fallback 和其他在线开销；没有只摘取变快的 kernel。分布式采样、真实老师调用和后续服务成本没有在本次计时中获得完整测量资格。

独立核验检查了 84 个保存数组、2,621,976 个元素；两个 Q24 引擎的预测、候选与状态完全保留原 R16 结果。宽度 1/8/64/256 的拒绝数仍为 8/15/7/6。Engine B 还依赖普通 binary64 dot/FMA、无降精度及无跨 dot 代数重组的假设；观察到 OpenBLAS 版本本身不能证明这些前提。主算术结论使用不走该条件 BLAS 分支的 Engine A。

这些结果闭合原证书的一项实现效率缺口，没有建立比浮点求解更快的训练方案，也没有进行新的 BP 对照。R15 的小网络解析初始化/BP 实验及其原失败继续保留在[原复核](CELL_R15_INTEGRATION_REVIEW_20261213_ZH.md)。

## 4. Circuit 的正条件界、负例与总体误差

[circuit/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/circuit/README.zh-CN.md)使用已暴露的 τ² 档案边际：278 任务×4 配置×4 试次；本轮没有执行双配置重试。87 个带 owner 标识的用户组按整户留出选择策略，在正确失败门、有效 reset/draft 契约及截断轮数成本代理下，经验最坏耦合下界从单次 0.657550 提高到 0.753808，差为 +0.096258。该数值没有覆盖总体抽样误差，也不是实测新用户收益。

有限经验边际的上下界覆盖所有合法耦合，不把同 trial 索引当作真实配对。相同单配置边际可以对应 −1/32 或 +15/32 的相反重试增益。同配置复制的最坏耦合不给严格正收益。开销增大到 ρ=v=1/16 后，总体下界差为 −0.004386；retail 相对单次的区间为 [−0.021123,−0.006624]，连有利耦合也负。新增候选不降低训练内最优目标，仍不能保证留出用户不退化。

[population/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/population/README.zh-CN.md)进一步覆盖前瞻 IID 边际抽样误差。绝对价值对 A 失败率 q 单调，但相对 A 的重试增益是 q 的凸函数，必须在置信区间上求最小值；直接代入上端点的反例会把真实 −1/8 写成 +3/8。给定完整成本界 C=1/4、δ=0.05、零额外重试成本，其保守固定样本规划对预先声明的 0.05 间隔要求每配置 6,661 次；四配置同时覆盖为 8,760 次。这是充分规划数，未证明最低样本量、未来必达该间隔或回收采样费用。

四次样本下某个矩形置信程序失败，不等于所有四次检验都没有信息。新推导给出额外批间独立及事前冻结的稀有事件反例；旧面板、同一 owner 相关轨迹或反复选择后的历史事件均不能追认这些前提。

## 5. 在线事件证据不能冒充实际净收益记录

[event_process/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/event_process/README.zh-CN.md)将同任务重试的保守增益 `g=max(0,q+p−1)−Kq−v`，转换为两次条件独立新任务抽样事件 `Z=1{A失败且B成功}` 的紧概率上界。每个 Z 用两次新执行；它不是同一任务上的实际 A→B 重试收益。可预测下注在逐条件时点的 null 下形成非负超鞅，允许持续查看。

例如 K=1/4、v=0 时事件概率的 null 上界为 1/3。事前采用满额下注，三次事件连续成功可在 α=0.05 下越界，共六次新任务调用；任何一次失败会把这条资本永久归零。这只是额外前提下的数学检验，不能给观察失败后的免费重开、多个候选取最大或事后补选下注提供权限。

拒绝“每个条件时点都无保守增益”不证明时间平均增益、最后发布版本或未来版本为正。只观察 Z 还有严格识别障碍：两套系统的 Z 均为 IID Bernoulli(3/10)，实际重试增益却分别为 +1/20 和 −1/20。在仅保留这一位事件的观察模型中，即使无限样本也不能区分两者。应保留双方各自结果、来源、状态及完整成本。

Chain 已有 [V2 精确混合账本](CLUSTERED_NET_USEFULNESS_V2.md)、[MixtureEvidenceLedger](../../scripts/dev_clustered_usefulness.py)和显式 V2 [retained-panel 接口](../../scripts/dev_retained_panel_ledger.py)。本轮没有把它们写成待实现功能。纯数学上的归一化事件 score 可以满足有界均值条件，但现有 Measurement 的 loss/cost 区间应包围真实 parent/candidate 净增益；跨两次任务的 Z 不具备这个逐样本语义。现有下注上限也不等于上述满额事件例子的下注上限。

因此，经验耦合边界、总体置信下界和事件资本不能直接编造为 V2 Measurement。真实接入仍要绑定冻结候选、有效采样、完整成本与区间、独占且可求和的风险额度，以及原成员消费历史。另建文件、重启过程或更换字符串 ID 不产生新样本或第二份免费风险预算。

## 6. 原 owner 已有采用、撤回和 currentness 能力

[原生采用边界复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2db50cdf1cd898301887508dd268daba06c5bcd/qualification/decentralized-cell-learning-r17-20261214/native/ADOPTION_BOUNDARY.zh-CN.md)确认既有 CellParameterBundleOwnerV1 提供 publish/current/rollback_to_old_bundle，LearningArtifactOwnerService 提供发布、当前 registry view、再验证和 withdrawal frontier，ArtifactOwnerCurrentReaderV1 保留 floor、CURRENT 发现、持久 snapshot 及再发现。这些能力已存在；本文没有建立第二套 owner，也不把历史本地回执等同于未来使用时的授权。

尚需完成的是本轮双 head 载荷到原采用 owner/真实消费者的具体连接：共同快照、动作映射与分块、特征/量纲/目标语义、数据及撤回 lineage、实际 admission 材料、storage/trust/lease 绑定，以及最终使用前的当前性复核。原 [Chain Hepta handoff](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)继续消费原 owner 的有界承诺。

原 update 是候选 proposal；reset/delete 的 writer frontier、generation 与 checkpoint 测试不能替代去除被撤回样本影响的重训练证明。旧 head 与同代旧 batch 的历史离线计算仍合法，不应误报为撤回失败。真正的当前消费资格必须从现有当前性 owner 获取，不能只靠 head 内的 generation 比较。

HIA 可表达确定的算子、布局、状态和资源契约，并帮助实现可核验 kernel。编译成功、张量同形或语言名称不会证明失败门正确、外部副作用可撤销、分布不漂移或全成本净收益为正。27 类有限线性读出与两槽任务重试，也不构成统一 latent foundation model 已经形成的证据。
