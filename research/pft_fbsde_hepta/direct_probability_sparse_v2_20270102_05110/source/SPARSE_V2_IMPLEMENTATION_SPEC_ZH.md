# Sparse direct probability field v2：生产与查询源码规格

状态：新 namespace 的源码与固定合成检查；仅静态/AST，科学调用、模块导入和测试执行均为0。
根节点管理引用更新、独立全文审阅、首次执行封装和唯一科学首跑。
旧 dense v1 producer、reader、inference 与已执行结果全部保持原字节。

## 1. 已闭合的接口

生产：direct_probability_sparse_v2.sparse_producer.produce_sparse_field_bytes(task,data,vocabulary)。
独立接受由另一作者实现：direct_probability_sparse_reader_v2.sparse_independent_reader.
verify_sparse_field_bytes(task,data,vocabulary,candidate,*,budget=None)。
加载：direct_probability_sparse_v2.sparse_load.prepare_sparse_field_bytes(
task,data,vocabulary,candidate,*,budget=None)。
只有独立reader的status=accepted才返回PreparedSparseField，否则返回None和完整报告。
查询：direct_probability_sparse_v2.sparse_query_api.query_sparse_field_bytes(context,query,*,budget=None)。

完整键、范围、计划门和风险式见SPARSE_V2_WIRE_ZH.md。
查询测试用预先手算候选，不依赖生产器输出；根节点可另预声明真实落盘集成。

## 2. 与旧v1的边界

完整词表V可到50304，活跃正权标签C最多32；不同状态N最多16。
只存N*C的目标和读出，未观测列共用beta。
这减少了递推列数，没有证明任意词表语义或encoder已经学会。
原始有理encoder状态、硬标签、整数权重都是输入bytes；本包不执行encoder。
测试词表让所有ID的token bytes同为AA==。
这是允许的合成重复映射，用于完整ID覆盖核验，不是实际tokenizer。

QB=V*2^p，p<=53。V含奇因子时，概率分母不是纯dyadic，
不能称为binary64精确保存，也不能无转换交给旧v1。
底层使用Python精确整数/Fraction；没有native u256、HIA或共识实现。

## 3. 原件与完整词表读取

task/data/candidate帽分别64KiB/256KiB/256KiB，并受任务声明帽限制。
vocabulary用单独4MiB帽和20M类别工作预算。
JSON入口先扫描bytes/深度，解析拒绝重复键、浮点数和非有限值。
规范整数、约分有理数、非负整数权重独立检查。

manifest所有V个条目必须真实提供，依序覆盖0..V-1。
base64解码后再编码核对规范形式；不同ID的重复token bytes允许。
只给摘要不等于读取完整映射；byte验证也不认证tokenizer行为或encoder语义。

生产、reader与加载复查分别收费。accepted后加载器再次解析实际三份小原件，
也再次完整解析manifest，重复成本记录于extraction及vocabulary_extraction。
这是本次冻结实现的真实开销，未使用全局缓存。
上下文只保留manifest摘要和长度，多query不重复装入完整映射。

verify_vocabulary_bytes只返回小报告；decode_inputs保存原bytes但不保留完整entries。
底层通用load_object会暂时返回完整JSON对象，不能把它误称为只返回摘要。
观测器可在上层manifest边界捕获原bytes/报告；若额外包裹底层JSON，
必须预先支付完整解析对象的capture成本，不可悄然省掉或丢失正常记录。
原bytes内容去重不减少科学函数实际读取/解析次数。

## 4. 精确目标和列消元

同状态按有理相等聚合，顺序为首次正权出现。
零权行验证且计费，不扩展状态/标签支持。
KKT只排序C个频率，阈值始终使用完整V和V-C个零频率。
完整最优目标是max(delta,q/lambda)，并非C维归一化替代品。

Q_tau=(1-tau)*p_star+tau/V；beta=(1-tau)*delta+tau/V。
active行质量M=1-(V-C)*beta。
Qt为active目标分母的LCM，仅C<V时再纳入beta分母。
A是实际N*N整数行随机gate，行和Qg；F=Qg*I-A满足F*1=0。
因此inactive常数列能精确消去，固定L阶仍照实执行，不因F=0跳步。
每步检查部分和、幅值、active行质量与实际完成乘积数。

active LR按整数R0=QB-(V-C)z0分配，
余数降序、完整标签ID升序打破并列。
inactive的QB*beta整数使余数为0，因此等价于同QB的完整V列LR。
本包不会为这一等价性分配完整N*V目标矩阵。

## 5. 两个审阅修订

纸面C的L由4改17；Qt/Z不变，因为该纸面实际A=I。
继续使用3^(L+1)>=3/t，不混入实际F更紧门。
3^18=387420489 >= 3*2^26=201326592；L4不满足。

solver_plan.log_terms严格32。接受层按固定项数输出有符号log区间。
不会失败后增加项数、临时位帽或工作预算。
8192位保存值可能使严格log的中间操作超过65536位而拒绝。
拒绝保留调用、已耗成本与异常，不称为学习成功。

## 6. 结果和接受

生产返回candidate_bytes、原件、计划、阶段对象及三类真实预算。
阶段快照为累计值，不可相加。
生产状态是candidate_produced_requires_independent_reader；
没有独立验收原标签风险的声明。

Reader从原行独立重建支持、计数、KKT、Qt，
从真实A独立严格包围Gaussian误差，不信任e_suff或生成报告。
观测标签用保存列span和来源行L1构造概率下界，
再用32项有符号log求相对原floor最优风险上界。
只有upper<=epsilon接受；不能分离则inconclusive。
可行但低质量候选不会因格式正确而获准。

双方共享冻结预算、Fraction、严格exp/log基础，
不共享生产KKT、Neumann求解或生产历史假设。
算法独立不表示底层算术完全无共同故障。

## 7. t=0查询

计算a*||x-xi||^2后减最小值，保留至少一个精确exp(0)=1；
远离全部中心也不丢正锚点。
严格exp包络、中点归一化、实际LR gate和实际Z直接给有理概率，
不积分轨迹，不做梯度。

来源行L1乘实际列span/2给理想Gaussian概率向外区间。
实际有理结果与理想概率包络分开；完整simplex/floor由保存读出传递。
inactive token精确返回beta，请求绑定和预算仍收费，exp调用为0。
active token请求当前计算全部C列后筛选输出，C列成本如实计入。

argmax用unique/proved_tie/inconclusive；
max_active P>=beta+(1-V*beta)/C>beta只排除inactive胜者，
不解决active之间重叠或并列。
PreparedSparseField及payload为tuple/Fraction/bytes/int/str。
seal为冻结模块plain object身份，是可信进程类型门，不是授权令牌。

API wall/process CPU计时不含冷导入、外层capture、磁盘读回或provider总时长。
输出编码用请求数值预算，独立codec预算负责请求原bytes解码。
加载与多次query费用分别记录。

## 8. 异常保全和首次执行边界

格式/身份拒绝抛OracleRefusal；数值预算失败不重试。
生产附带阶段、已完成对象、三预算和累计数值快照。
递推异常额外保留完成阶、活跃阶、完成乘积和trace。
序列化拒绝保留已执行数值工作，输出缺失不等于零计算。
查询语义完成标志在序列化前设置；加载记录reader完成状态和复查费用。
原异常继续抛出。

本包6producer组、6query/load组；独立reader另有自己的冻结组。
期望来自纸面常数和解析关系，未运行目标函数产生goldens。
仅ast.parse、文本审阅、文件hash与不可变Git回读；未做测试发现或科学导入。
未来once须预先绑定完整原件、实际保存/读回、全部边界尝试/拒绝、OS成本。
大manifest重复capture须预先给证据/IO预算；不可事后扩帽或删原输入。
类别计数不是学习收益；真实采用、付款、native、credit和共识权仍未观察/0。
