# 全时刻解析参数场查询：独立静态审阅

## 结论与范围

本次完整静读新 namespace 的 8 个核心模块、2 个测试支持文件、16 个实际调用依赖，并完整读取测试修复差分。
没有导入或执行仓内科学模块，没有运行测试、拟合、求解器或模型调用。
核心公式、依赖接口与闭合输入域未见实质数学阻塞。
初始测试中发现一项确定的异常类型预期错误；根代理已仅修改新测试，本代理核对完整差分后确认消除该静态阻塞。
最终测试源 SHA256 为 8a174b8005ca86826bf3862bc423e8b9c8e6be6bce50155a0b9de2ccb56d9c38，244 行。
这是静态审阅，不能写成“九组测试已经通过”，也不增加此前 941 对象或 688 分支来源队列的覆盖计数。

核心源目录：direct_probability_alltime_v1/；逐文件字节身份和阅读等级见 FINAL_SOURCE_IDENTITY.json 与 READ_RECEIPT.json。
原始 18 个固定 JSON 的字节数、SHA256 均与 INPUT_MANIFEST.json 一致；这是身份核验，不是重新计算原科学结果。
one-state-d2 的 3 个 JSON 明确属于手写预置输入，不能记作此前真实求解器的输出。

## 1. 完成平方与物理场身份

记已保存状态为 z_j，正比例 a，正物理参数 ell、sigma、T、nu，且 0<=t<=T。
令 w0=ell²+sigma²T，w=ell²+sigma²(T-t)，lambda=sigma²/nu。
旧 reader_origin.derive_heat_model 从原保存参数导出 c_j=2aw0 z_j、log_mass_j=(2a²w0-a)||z_j||²。
当前模块使用的物理中心与此一致；没有重新选择一个仅在 t=0 概率相同、控制场却不同的 gauge。

heat 分量的 j 相关指数为：
  2aw0 x·z_j/w - a(w+2aw0 sigma²t)||z_j||²/w。
令 D=w+2aw0 sigma²t，则与 -a_t||r_t x-z_j||² 仅相差一个与 j 无关的项，其中
  a_t=aD/w，r_t=w0/D。
因此 alltime_geometry.py 中两个比例正确。
全闭区间内 w>=ell²>0、D>=w>0；t=0 时 D=w0、a_t=a、r_t=1，与旧查询使用完全相同的门控算术入口。

KernelGeometry 仅持 states/scale，ShiftedQuery 仅持 inputs/exp_bits/gate_bits；实际 shifted_gate 只访问这些属性，接口相容。
源码通过新不可变视图复用门控，不改变 PreparedField 的 states、scale 或来源身份。
控制场继续使用原 x 和物理 c_j，没有将映射后的 r_t x 错当物理坐标；因此保留了 h 的公共空间因子对控制场的影响。

## 2. Y 与 Z 的公式

对于理想门控 p(t,x)，令 mu_c=sum p_j c_j，mu_B=sum p_j B_j。
控制场与语义场分别为：
  Y_c=lambda(x-mu_c)/w，Y_s=mu_B。
由 partial_x p_j=p_j(c_j-mu_c)/w 得：
  Z_c=sigma*lambda*(I/w-Cov_p(c,c)/w²)，
  Z_s=sigma*Cov_p(B,c)/w。
alltime_fields.py 中的符号、因子与矩阵方向相符：Z_c 是 d×d，Z_s 是 V×d。
B 来自保存的 dyadic 整数除以固定分母；原 reader 已检查每行精确和为 1、各分量不低于 delta。

模块再次检查查询门控整数非负、长度匹配、总和严格等于 qg，没有依赖浮点近似 simplex。
返回近似值使用这个精确 dyadic 门控 q；理想场另给包含区间。
Z 明确表示理想解析场的空间 Jacobian 乘 sigma，源码否认这是“对舍入查询程序求导”。
scope.gradient_used=false 应解释为没有训练梯度、自动微分或反向传播调用；解析导数 Z 确实由公式计算，不能据此宣传完全没有导数运算。

## 3. 协方差误差半径的独立核对

设 ||p-q||_1<=E，函数 f、g 的振幅分别为 A、B。
均值误差不超过 EA/2，协方差误差满足：
  |Cov_p(f,g)-Cov_q(f,g)|<=EAB/2。
这里的 1/2 常数并未漏掉必须另加的 E² 项。

证明：令 p_s=q+s(p-q)，mu_s、nu_s 为相应均值。
协方差沿线段的导数是 sum_j(p_j-q_j)(f_j-mu_s)(g_j-nu_s)。
将 f、g 平移到 [0,A]、[0,B]；任取区间内的两均值，四角乘积的最大值减最小值至多 AB。
p-q 的总质量为零，其有符号线性泛函的绝对值至多 E/2 乘振幅。
故导数绝对值不超过 EAB/2，积分后即得结论；允许 f、g 相关，也适用于方差。

代码中的三个半径因而分别为：
  Y_c,k：lambda E span(c_k)/(2w)；
  Z_c,kl：sigma lambda E span(c_k)span(c_l)/(2w²)；
  Z_s,vk：sigma E span(B_v)span(c_k)/(2w)。
它们与 alltime_fields.py 的分子、分母一致。

E 的来源已追溯到 shifted_gate：每个实际差指数重新取得有理 exp 包络；按本分量及其余分量质量形成概率区间，再累计实际 q 至各区间端点的最大偏差并截到 2。
精确最小距离保证至少一个 exp(0)=1，归一分母严格为正。
有限 Taylor 与已证明尾部两条路径均不用浮点 exp；预算不足直接拒绝，不能把固定预算宣传成任意精度保证。

## 4. H 耦合与区间乘法

本 heat family 的基础漂移为 b0=sigma² grad(log h)=-nu Y_c，Y_c/Y_s 在该基础生成元下均为零 driver 的解。
漂移增加 H Y_s 后，采用 dY=-f_H dt+Z dW 时必须取：
  b_H=-nu Y_c+H Y_s，f_H=-(Z H Y_s)/sigma。
alltime_coupling.py 与这两个符号一致；Z 的拼接顺序是 control 后 semantic。

H 的每项是请求原字节绑定的精确有理数，允许正负值。
区间乘法取四个端点乘积的最小和最大，求和逐端点相加；最后乘 -1/sigma 时交换上下端点。
sigma>0 已由父输入验证。忽略变量相关性可能使包络变宽，但不损害包含性。
改变 H 不重新训练 B，也不改变同一点的 Y/Z；它改变与该场相匹配的漂移和 driver。

这构造的是给定解析场的点态耦合系统，不是任意外部 terminal 条件下的通用 FBSDE 求解器。
返回 scope 明确没有完整轨道积分、encoder 执行认证、原生链资格或经济信用授权。

## 5. 闭合解析器与资源域

查询对象、limits、precision 均按精确键集合检查。重复键、浮点 JSON、非有限常量、非规范有理数及 bool 整数均拒绝。
t 是 [0,T] 内的精确有理数；x 是 d 维，H 是 d×V；四项身份分别绑定 task、dataset、candidate、encoder 原字节。
PreparedField 只从共享 reader 已验收的原字节构造，并明确属于受信进程内对象，不是外部授权凭据。

依赖域限定 d<=8、V<=32、保存状态数<=16；因此新增矩阵、协方差循环都有固定形状上界。
实际请求有 65536 字节硬上限，并且还须服从请求自己的 document_bytes。
输入位宽 8..256，exp_bits/gate_bits 1..128，临时位宽 512..65536，工作上限 1..20000000。
输出文档上限 1024..262144；每个输出精确整数另受 8192 bit artifact 上限约束。
分数乘加除、比较均通过预操作整数位宽和 helper 工作预算，不足时拒绝，不放大预算或回退浮点。

codec 与数值预算分别记账；load 成本单独报告，明确不计入单次 query 的数值计数。
这些是 Python helper 层计量，不是原生机器指令、完整 provider 时长或外层 I/O 成本。
当前 alltime_api.py 加入 alltime_numeric_budget stage，可准确记录数值预算对象构造/拒绝发生的位置。
异常处理只附加阶段、已完成标志、计量和时长，再原样重新抛出；没有吞掉真实失败。

## 6. 九组固定测试的预期

| 组 | 预置内容 | 静态核对结论 |
|---|---|---|
| 01 | 单状态，0/T/2/T，非零 control Z 和 H | 中心为零，Y_c=3/w、Z_c=1/w；B0=435/1024，driver=-B0/w |
| 02 | 两状态、随时刻移动的精确中点 | 中心为 0/64，p=1/2，control=-63/4；Z_c 三个值对应方差 1024 |
| 03 | t=0 与三个旧结果比较 | a_t=a、r_t=1，gate/semantic/argmax 及 wire 同名字段相同 |
| 04 | 非对称 t>0 Bernoulli 包络 | p(1-p) 最小在端点，最大在端点或 1/2；差指数为 8/1040，分支预期正确 |
| 05 | 二维、非单位 sigma、有正负 H | 下述有理算例全部手推一致 |
| 06 | 时间、身份、H、精度、重复键、非法 UTF-8 | 原 UTF-8 异常类预期已静态发现并修复，见下文 |
| 07 | work、512 bit、错误预算对象、超请求 cap | 拒绝方向及 stage 一致；exp(-8) 的 192 项精确 Taylor 中间数不能由 512 bit 完整承载 |
| 08 | 数值完成、编码超 1024 字节 | 输出逐片检查长度；fields/coupling 完成标志先置真，失败计数保留 |
| 09 | 两个上下文、三个真实文件写入/读回 | helper 为 create-only、flush/fsync、逐字读回；外层须提供专属空输出目录 |

组 05：ell=1/2、sigma=3/2、T=3/2、nu=2、z=(1,-2)、a=1。
由此 w0=29/8、c=(29/4,-29/2)；t=T、x=(0,0) 时 w=1/4、lambda=9/8。
Y_c=(-261/8,261/4)，Z_c=(27/4)I，Z_s=0。
B=(435,435,154)/1024，H 两行为 (1,-2,3)、(-1,4,-2)，故 H Y_s=(27,997)/1024。
最终 b_H=(66843,-132635)/1024、f_H=(-243,-8973,0,0,0)/2048，完全匹配测试。

原缺陷：d255093... 版 test_alltime_query.py 第 164–166 行要求 b'\xff' 抛 OracleRefusal。
reader_bytes.py 第 69 行的严格 UTF-8 解码实际会抛 UnicodeDecodeError，alltime_api 原样重新抛出。
这是一项阻塞测试预期的 P1；没有揭示解析器放行非法输入或数学错误。

根代理修复只拆开新测试的两个分支：duplicate 保持 OracleRefusal，非法 UTF-8 明确 UnicodeDecodeError。
同时要求异常 stage 为 alltime_query_decode、numeric accounting 为 None。
本代理读取完整差分，确认未改共享 parser，未改其余固定输入和预期；最终测试 SHA256 如本文开头。
这项修复仅经静态审阅，未由本代理运行。

静态调用数也与计划相符：9 组一共 40 次全时刻 API 调用，计划 15 次返回、25 次异常。
20 次解码阶段异常；其余 20 次解码返回，包括 15 次最终返回、4 次数值预算类异常和 1 次晚期编码异常。
这只是逐分支静态计数，不能替代实际 observer 回执或成本测量。

## 7. 证据等级和未覆盖部分

全文源审阅共 26 个文件，最终合计 2523 行：8 核心 413 行、2 测试支持 315 行、16 依赖 1795 行。
其中最终测试是已完整读过初版加完整修复差分；回执明确标注该方式，不伪称执行测试。
18 个 fixture 另按实际字节核对 manifest；仅与预期有关的候选/参数正文作人工读取，不把每个大整数结果都称作全文科学复算。
本轮没有重新全文审阅 reader_targets、reader_plan 等更深依赖；不把导入关系自动升级成覆盖。

尚须由根代理在最终冻结后首次实际运行九组功能检查，并记录真实成本、异常及原文件 I/O。
静态结论支持该受限 profile 的全时刻点态接线，不能直接推出大模型完整训练质量、域外泛化或 PoN 有用性/共识奖励。

Library 已发生真实配额拒绝；依根代理指示不重试配额、不删除他人文件。
本报告、回执和源文原件保存到本地与 Git 不可变对象；Git refs 由根代理统一处理，本代理未移动任何 ref。

