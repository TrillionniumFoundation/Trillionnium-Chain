# Sparse v2：固定功能规格与静态调用计数

状态：测试源码已写，未导入、未执行；下表不是stdout或测得成本。
禁止重算goldens、缩小原件或事后改精度使预期通过。
根节点独立审阅并另冻结唯一首跑封装。

## 1. 固定纸面构造

A/B/C：V=50304、delta=1/65536、tau=1/8、epsilon=1/2，
p=19、QB=26373783552、z0=417664、beta=3263/206045184，
t=2^-26、exp_bits=gate_bits=32、log_terms=32。
A/B为N1且k=L=0；C为N2、k=32、L=17。
C的A=QgI是实际LR保存值，理想Gaussian非对角从未宣称为0。
D：V=C=2、delta=tau=1/8、t=1/1024、p=16、k=L=0。
默认temporary_bits=65536、work_units=2000000、document_bytes=65536。
拒绝例只按预声明修改相应字段。
manifest完整条目在fixture内生成，准备阶段未调用fixture。

## 2. Producer 六组

| 方法 | 操作 | 验收 |
|---|---|---|
| test_01_single_active_and_zero_weight | A一次produce | 完整映射；零权标签不扩支持；Qt/Z/z0纸面值 |
| test_02_collision_full_V_kkt | B一次produce | 同x聚合为4；全V KKT；两active列纸面值 |
| test_03_two_hard_states_fixed_L17 | C一次produce | A=QgI；L17实际执行；136完成乘积、18项trace |
| test_04_complete_active_support | D一次produce | C=V；无inactive目标列；Qt2、Z各65536 |
| test_05_invalid_source_contracts | 7次拒绝 | 未知键、错family、log_terms31、W0、data摘要、重复ID、非规范base64 |
| test_06_budget_precision_support_and_serialization | 6次拒绝 | work1、输出1024B、p5、L4、exp_bits1、C33 |

Producer API静态17次：4次返回candidate、13次原异常。
fixture8次；拒绝不算成功学习。
decode_inputs17次，其中任务/原行早拒绝5次，未进入manifest核验。
verify_vocabulary_bytes12次，其中重复ID及非规范base64各异常一次。
admit_basic10次；build_targets8次；floor_kkt_sparse10次；
admit_matrix_plan7次；build_gate_matrix5次；build_readout5次；
neumann_integer_matrix5次；candidate_object5次。
科学exp8次：6个zero_anchor、2个proved_tail、0个finite_taylor。
预算/有理基础函数的嵌套调用不在这些函数级总数中，实际trace须另计。
唯一N2成功生成执行17*2*2*2=136个有符号整数乘积，F=0也不跳过。
输出失败例已完成N1 gate/readout，不能把它记成没有计算。

## 3. Query/load 六组

| 方法 | 操作 | 验收 |
|---|---|---|
| test_01_constant_inactive_and_immutable_load | A加载；inactive7和active42各查一次 | 精确beta；inactive不算gate；context不可改 |
| test_02_collision_constant_argmax | B加载；x=-3 argmax | token2唯一，inactive排除 |
| test_03_symmetric_unseen_point_exact_tie | C加载；x=1/2 argmax | 2/50000精确并列20954879/206045184 |
| test_04_far_shift_and_unresolved_active_winner | C加载；x=10^9；x=32769/65536且bits=1 | 远点有锚；粗gate使active区间未决 |
| test_05_query_binding_budget_and_serialization | D加载；8次query拒绝 | 时间、身份、ID、精度、work、budget/context类型、输出大小 |
| test_06_invalid_candidate_and_inconclusive_load | D四种候选损坏+映射损坏；B差候选 | 前5异常，最后None/inconclusive |

prepare静态11次：5 accepted context、1 inconclusive None、5原异常。
每次均调用独立reader，内部来源/log/KKT边界由其规格单列。
accepted的5次额外调用本包decode_inputs和完整manifest解析，重复收费。
hand_candidate7次，嵌套fixture7次；不调用producer。

query静态14次：6返回bytes、8原异常。
decode_query_bytes14次，5异常、9返回。
随后1次budget=object拒绝、1次work1拒绝、1次序列化拒绝。
shifted_gate6次；semantic_probabilities6次；_wire_result7次。
query专属exp9次：7 zero_anchor、1 proved_tail、1 finite_taylor；
后者固定6项，未运行计算实际值。
唯一inactive fastpath仍检查请求身份和限额，不调用exp。

若真实trace与静态预期不符，保留原始记录并判断计划未满足，
不改变分母、截断失败或修改计数口径。

## 4. 查询纸面理由

单行readout对全部x恒定，所以A/B的实际列span=0。
C在x=1/2两距离相等，exp(0)各1，Qg偶数，实际gate也严格各1/2。
远点只有一项零shift，另一项处于严格tail分支。
C在32769/65536时距离差为1/1024，gate_bits=1使LR保存各1/2。
非零来源误差使两个列区间同中心重叠，所以结论是inconclusive，
不是理想函数真的并列。

B坏候选只将Z改为(402432,5364046592)，完整simplex/floor仍成立。
第一原标签概率降为delta，而其原权重3/4，风险超过epsilon。
不假设它来自Neumann；reader按真实概率风险判inconclusive。

## 5. 原bytes与执行外层

当前无实际测试stdout、wall/CPU或模型质量结果。
未来once绑定20新py、5旧依赖以及独立reader全部实际冻结源。
observer支持Fraction、dataclass、bytes、tuple和_CONTEXT_SEAL的有界object身份。
应捕获函数级边界，避免逐一包装qadd等标量造成记录淹没。

本包固定suite中的完整manifest有5种内容：
A/B/C共享一个V50304映射；D正常V2；D重复ID；D非规范base64；D尾空格。
运行可有多份不同bytes对象，即使内容相同；所有实际调用/身份关系须保留。
content-addressed对象表可完整保存原bytes并引用，不能只留摘要或少记解析次数。
若包装底层load_object，manifest返回的完整解析dict也需计费；
上层verify_vocabulary_bytes只返回摘要/长度/覆盖的小报告。
独立reader suite自身额外manifest另计，不能把本表当整个首跑总数。

once claim、超时、partial、完整捕获、实际保存/读回由根节点另外冻结。
本规格未授权远端科学提交、资金操作或共识权变化。
