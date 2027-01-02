# 稀疏词表概率场 v2：独立读取验收规格

状态：源码与静态准备；没有科学导入、函数执行、测试或拟合结果。
根代理审阅并冻结以后，才安排一次受账功能执行。
本包不修改 dense v1、producer 或共同 budget/log/exp 原件，不移动 Git ref。

## 1. 固定接口

依据 Chain immutable wire 49587827c01c1378a2a3e668d03557465036a1df；
共同 type 说明 49a12f2a731ee260f8f466bde0044c78e3f70037。
namespace 为 direct_probability_sparse_reader_v2。
入口 sparse_independent_reader.py::verify_sparse_field_bytes：
(task_bytes,dataset_bytes,vocabulary_bytes,candidate_bytes,*,budget=None)。
reader 不导入 producer 的 types、codec、KKT、Neumann、posterior 或保存器。
四个输入必须是实际 bytes；成功返回 accepted/inconclusive。
错误抛 OracleRefusal，保留原异常及各独立预算已消耗会计。
最上层五个身份为 task_sha256、dataset_sha256、candidate_sha256、
encoder_sha256、vocabulary_manifest_sha256。
SHA 身份不证明外部数据真实、encoder 执行或 tokenizer 行为。

## 2. 物理表示

family=fixed-encoder-rbf-sparse-probability-neumann-v2。
numeric_profile=exact-rational-neumann-vocabulary-scaled-grid-v2。
原状态 xi 与 scale a，以及正有理 ell/sigma/T/nu 绑定实际 artifact。
w0=ell^2+sigma^2*T，c_j=2*a*w0*xi_j，
log_mass_j=(2*a^2*w0-a)*||xi_j||^2。
在 t=0：
log_mass_j-||x-c_j||^2/(2*w0)
=(a-1/(2*w0))*||x||^2-a*||x-xi_j||^2。
公共第一项消去后，归一化 gate 恰为 exp(-a||x-xi_j||^2)。
这里没有把 log-mass 舍入成正有理 mass，也没有调用浮点 exp。
reader 仅验训练状态 t=0 的风险，不执行轨迹、全时域查询或 encoder。

## 3. Grammar 与有限帽

JSON 闭合 keys、拒绝重复键/float/nonfinite，深度<=24。
小 JSON integer 字面量<=16字符且拒绝 bool。
大整数为规范十进制字符串；有理数约分为 {n,d}，零恰为 0/1。
task<=65536 bytes；data/candidate<=task.document_bytes<=262144。
完整 vocabulary 独立上限 4194304 bytes。
原行<=128；正权不同状态<=16；维度1..8。
V=2..50304；正权标签支持 C=1..min(V,32)。
input_bits=8..256；artifact 整数/有理数<=8192 bits。
temporary_bits=512..65536；work_units<=20000000。
普通 codec 独立预算为65536-bit/2000000-work；
vocabulary codec 独立为20000000-work。
JSON/base64/hash 是有界调用单位，同时受原字节帽限制，不冒称 CPU 指令。
最大 shape、bit 和 byte 帽不保证同时可达到；实际越界即拒绝。

## 4. 完整词表和原数据

manifest 精确覆盖按顺序排列的 0..V-1；不能只提交活跃 C 项。
每项只有 id、token_bytes_base64、role；role=ordinary/special。
base64 规范且<=4096字符；不同 ID 可以映射同一字节串。
全映射逐项解析和绑定，tokenizer_behavior_authenticated=false。
顶层解析与验收只返回小 vocabulary 报告，不保留完整 entries 返回值。
通用 codec.decode 若被单独包裹则会返回完整解析对象，应单独考虑其审计成本。

每条 raw row 都验证唯一 ID、exact Fraction 状态、完整标签 ID、非负整数权重。
零权行仍解析/计费，但不扩展支持/状态，raw_to_group=null。
W=0 拒绝，不把除零变成成功 no-op。
正权碰撞按首次出现顺序聚合；活跃标签按完整 ID 升序。
这些统计全部由 reader 重建，不读取 producer 中间统计作可信事实。

## 5. 独立 floor KKT 与计划

组内 q=原整数类别计数/组权重。
free 初始为正频率坐标；其余完整 V 坐标占 delta。
反复令 lambda=sum(q_free)/(1-(V-|free|)*delta)，
移除 q_v<=lambda*delta 的 free 项；至多 C 次真删除。
得到 p*=max(delta,q/lambda) 后，再验 full-V 行和、floor 和 KKT 条件。
V-|free| 包括未观测词表坐标，不能换成 C-|free|。

beta=(1-tau)*delta+tau/V；
active target=(1-tau)*p*+tau/V。
Qt 为所有 active target 的约分分母 LCM，仅 C<V 时再加入 beta 分母。
C=V 时不加入不存在的 inactive target；z0 仍按共同 wire 定义。
独立重算 dyadic、margin、tau/t、QB=V*2^p、p 对齐、QBdelta/QBbeta 整数、
1/QB<=t/3、2tau+t/delta<=epsilon。
N>1 从原状态重算 Delta^2、a=k/Delta^2、h、barM、g0、
e_suff 以及 3^(L+1)>=3/t；不相信 producer 自报这些量。
N=1 要求 k=L=0、a=1、separation=null，唯一 gate 恰为1。
纸面大词表例的 L=17 不变。本包另一小手算例参数不同、L=6，
它满足自己的固定准入，不替换或调低原纸面例阶数。

## 6. 实际保存对象与来源

按实际 candidate bytes 检验身份、参数、状态、分组、支持、Qt/Cq、baseline和scale。
A 为 N*N 非负整数且每行和=Qg。
Z 为 N*C，满足每项>=QBdelta 及 sum(active Z)+(V-C)z0=QB。
z0=QBbeta 省去 V-C 个重复列。
QB一般含V的奇因子，不能冒称这种保存格式是 binary64 精确 dyadic 行。
reader 不验证 Neumann/LR 运行历史；可报告 A 的 contraction 是否成立，
但实际风险门不依赖求逆、条件数或生成历史。

独立 strict exp 计算 exp(-a||xi-xj||^2) 的区间 [l_j,u_j]。
训练状态每行有对角 exp(0)=1，故 sum(l)>=1。
归一化区间为 [l_j/sum(u),u_j/sum(l)]。
e_i=min(2,sum_j max(|Aij/Qg-phi_lower_j|,|Aij/Qg-phi_upper_j|))
是真实 ideal Gaussian 与实际保存 gate 的 L1 差上界。
producer plan 的 e_suff 不代替这里实际重算的 e_i。
没有 self-reported TV 字段可绕过来源计算。

## 7. 原始标签风险与残差

以非负部分和独立计算 AZ，逐步查部分和<=Qg*QB。
残差 numerator=Qt*AZ-Qg*QB*Cq，denominator=Qt*Qg*QB。
inactive 残差由共同 beta 和 A 行和精确为零。
这只是实际保存矩阵的诊断，不验证执行过某次 Neumann 递推。

实际保存列跨度 s_v=(max_j Z_jv-min_j Z_jv)/QB。
两个精确概率 gate 的差之和为零，因此
|phi_i B_v-(A_i Z_v)/(Qg QB)|<=e_i*s_v/2。
令 l_iv=max(delta,(A_i Z_v)/(Qg QB)-e_i*s_v/2)。
保存行的 exact floor 保证 ideal probability>=delta，
故 l_iv 是严格正的实际模型概率下界。

设 L* 为相同固定状态、完整 V、delta-floor 的原标签最优经验 NLL。
0<=L(field)-L*<=sum_i,v count_iv/W * log(p*_iv/l_iv)。
分子是原标签 p*，不是 Q_tau；禁止偷用仅针对 Q_tau 的二次 KL 界。
log_terms 固定为32，使用共享 exact atanh/power-two 包络。
ratio<1 的负项完整保留；全部乘非负原计数，再统一除一次 global W。
只有 risk_upper<=epsilon 才 accepted；否则 inconclusive。
报告中 lower_bound_on_computed_comparison 只是比较式下界，
不是 actual model risk 或 population risk 下界。
位数或精度不足不能静默改参数、重复求解或伪装通过。

## 8. 会计和边界

caller Budget 必须与冻结共享原件是同一 class identity，且不比 task 更宽。
已消耗成本不清零；报告含 numeric_before 与累计 numeric。
失败 exception 附 reader_phase 和 numeric/codec/vocabulary_codec 会计。
65536-bit 不保证32项 log可完成；拒绝仍保留已有成本。
evidence reservation 是分项保守预算，不被称为完整编码字节证明。
reader 不做磁盘 I/O；disk_readback_performed_by_this_reader=false。
外层负责真实原字节保存/读回，并独立记账。
完整报告保留 source/error/risk；不能只保通过标签。

## 9. 固定七组、十五次公共调用

1. V=8、一个活跃标签、含零权新状态/标签：
   p*=25/32，beta=19/512，Qactive=379/512，QB=4096，Z=3032。
   risk=log(400/379)，source error和residual恰为0。
2. V=C=2、同状态计数2:1：
   p*=(2/3,1/3)，Q=(21/32,11/32)，Qt=32，不加入beta分母128。
   log arguments=64/63、32/33；第二项严格为负。
3. 两状态0/1，k=16、exp_bits=16、Qg=2^24、L=6、t=1/256：
   Q rows=(53,11)/64及镜像，A取单位网格，Z精确保存Q。
   exp(-16)走固定tail branch，e_i<2^-15，保存列span=21/32。
4. 同第三组，但两行 Z 都为(1/2,1/2)：
   span=0，比较式=log(7/4)，首个atanh项6/11>epsilon=1/2；
   应inconclusive，residual=21/64。
5. 五次拒绝：非最小Qt、错误baseline、实际floor失败、A行和失败、
   改变实际dataset bytes却不更新绑定。
6. 三次拒绝：完整manifest缺ID、非规范base64、4194305-byte超帽输入。
7. 三次拒绝：work=1、temporary=512、log_terms=31。
   对64/63，atanh的t=1/127；32项的某次乘积会超512bits，
   应在正消耗后拒绝，不是收敛或成功停点。

执行前计划为15 attempts、4returns（3accepted、1inconclusive）、11raises。
这不是实际观测；首次结果若不同，必须保留失败，不改 frozen counts。
不同 manifest 内容共5种：标准V8、标准V2、V8缺项、V8坏base64、
4194305个空格。两个V2正例共用相同完整映射。
最大单项负例为4MiB+1；外层应完整保存一次bytes对象并记录所有引用，
不能为了缩小账本只留hash而丢原件。

## 10. 成本与范围

完整manifest O(V)；bounded raw rows进行碰撞/支持统计。
KKT至多C次删除；未观测列只以数量进入，不分配N*V目标矩阵。
Gaussian来源为O(N^2*d)距离与N^2个有界exp；
残差O(N^2*C)，有观察计数的项最多N*C个固定log。
有限bit上界和operation上界可能导致合法数学模型被数值profile拒绝。
共享严格算术，不共享producer解法；不称完全无共同基础的双实现。

本验收仅针对原件给定的固定encoder状态和标签经验风险。
不证明encoder信息充分、数据真实/许可、泛化、LLM质量、多机吞吐、
生产者实际训练成本、native PoN、支付或共识权重。
