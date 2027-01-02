# Dyadic simplex 精确保存器 v1：冻结功能规格

## 状态与范围

本包是 source/static 交付。仅执行文件写入、源码字节身份和 AST 语法解析；
没有导入四个新模块，没有执行 quantize_row、verify_row、to_record 或六组测试。
后续首次执行须由根节点在固定源码身份和独立运行封装下安排；本包不包含成功运行记录。
旧 Chain 九个产品文件和 Stage1 十三个文件不在本包修改范围。

理论来源是 PROBABILITY_FIELD_DYADIC_SIMPLEX_TRANSFER_ZH.md，原文 SHA256：
c01627cafc60bc73c7185ad023998059afe8754a4965b3fc6566f88ad16ee135。
包内 THEOREM_SOURCE.md 是该原文的逐字副本。

## 1. 公共接口

quantize_row(anchor, candidate, lower, p, *,
             coefficients=None, delta=None, retention=None) -> Allocation

to_record(allocation) -> JSON-safe dict

verify_row(anchor, candidate, lower, p, record, *,
           coefficients=None, delta=None, retention=None) -> dict

writer 在数学输入无效、宿主不符或预算超限时抛出 DyadicError；
BudgetError 是其子类，保留 code/detail/category/status/原始 receipt。
reader 返回 status=verified/refused/budget_exhausted；意外实现异常继续抛出。
不得把 budget_exhausted 改写成已验证、零工作或数学不可行。

Allocation 保存 values: tuple[Fraction]、units: tuple[int]、
binary64_values、binary64_hex、inner_gap: Fraction|None 及序列化记录。
它的 record 是普通字典；冻结 dataclass 不保证字典不可变。
to_record 只做有界、隔离的 JSON 序列化，不能替代独立 reader。

## 2. 精确输入域

每个数值输入均须 type(x) is fractions.Fraction；不接收 float、int、bool、
Fraction 子类或字符串自动转换。向量必须是 list/tuple。
p 必须是 exact int（不接受 bool），1<=p<=53；1<=V<=32。

令 D=2^p：
anchor b>=0，sum b=1，且每个 D*b 是整数。
lower ell>=0 且 ell<=b。
candidate q>=ell 且 sum q=1。
candidate 不要求已经位于网格，也不要求本模块认证其最优性。
coefficients 若给出，必须同维、非负；请求 gap 时实际保存的每个值须严格正。

delta 与 retention 两者同时缺省或同时给出，retention 就是 c。
给出时精确验证 0<delta<1/V、0<c<1、b>=delta、
ell_v=max(delta,c*b_v)。这是单行概率更新合同；不认证 C 或数据来源。

## 3. 分配算法与边界

L_v=ceil(D*ell_v)，l_v=L_v/D，e=sum(l-ell)，
S=1-sum ell，S'=1-sum l。

网格 anchor 的可行性保证 sum L<=D。S=0 时 q=ell=b，直接保留原值。
S>0 时 z=l+(S'/S)*(q-ell)；S'=0 是明确支持的分支。
先取 floor(D*z)，剩余 R 个整数单位分配给最大的精确余量。
余量相同按原坐标的升序 index 决定；没有浮点排序或随机打破平局。
V=1、R=0、ell 中的零项均有明确行为。

输出 x=units/D，严格满足 sum x=1、x>=l>=ell。
S>0 时保存并核验精确误差：
||x-q||inf < e+1/D，||x-q||1 < 2e+V/D。
S=0 时两个误差均精确为零，strict_*_bound 为 null。
本模块没有代入更宽的误差界来冒充实测误差。

## 4. 独立验证的实际范围

reader 不导入也不调用 writer。
共享部分明示为：Python Fraction、有界整数/有理运算基础设施、
公共输入验证、输入身份、精确 z 构造。
因而它不是对所有底层有理算术和 z 构造的完全异构实现。

reader 重新计算 floor(D*z)，验证保存值只能比 floor 多 0 或 1，
且总增量为 R；对所有 selected/unselected 对检查余量和 index 顺序。
它使用该选择证书，不调用 writer 排序或分配函数。
额外检查精确下界、行和、单位数、所有声明字段、保存值与单位数一致，
以及 request_sha256 对 b/q/ell/a/p/delta/c 的绑定。
SHA 仅用于文件/请求身份，不是对统计真实性或经济资格的证明。

## 5. 实际保存后的 inner gap

显式 coefficients=a，定义 g_v=-a_v/x_v。writer 计算
eta_bar=sum (x_v-ell_v)*(g_v-min g)。
reader 用独立表达式重新算：
eta_bar=g dot x-[g dot ell+(1-sum ell)*min g]。

这是实际保存的 x 的精确有理 gap，不是原 q 的 gap。
对非负系数的凸目标 -sum a log x，它是该可行域的 Frank-Wolfe 上界；
即便 q 只是可行点，该保存值上界仍有定义。未请求 a 时 gap=null。
有零保存值时不定义本 profile 的梯度，即便对应 a=0 也明确拒绝。
纯分配（不请求 gap）仍允许零坐标。

桥接方必须精确构造同一组
a=Ctilde+c/(1-c)*sum(Ctilde)*b。
如果另行把 a 舍入，必须独立支付系数误差；现有 count 误差 tau 不能默认为已覆盖。
本保存器只绑定传入 a 的精确值，不验证 counts、Gaussian 指数或来源 partition。

## 6. binary64 保存与精度限制

p<=53、0<=units<=2^p，使每个 x=units/2^p 可精确表示为 binary64。
writer 转换后用 Fraction.from_float 作精确回查；reader 从 canonical float.hex
解码，再分别检查 exact Fraction 身份、有限性、范围与正向/逆向行求和。
宿主须匹配 radix=2、mant_dig=53、max_exp=1024、min_exp=-1021、double=8字节。

任意纯非负相加顺序的精确行和来自定理的整数单位论证；
程序只检查正向/逆向两个顺序，不把两次检查称为穷举所有顺序。
不包括额外乘法、混合精度存储、GPU 累加或外部 native ABI 的保证。

固定 p<=53 不是任意 epsilon 的达成证明。
若后续停止指标需要更小误差而当前 grid/count 区间不足，桥接层须明确报告精度不足。
使用 U=hatGamma+zeta 套有限步证明时，仍需 zeta<=epsilon/4；
宽松上界不能替代这个前提。

## 7. 精确预算与拒绝

| 项目 | 上限及含义 |
| --- | --- |
| 维数 | 每行 32；不是整个训练矩阵的总预算 |
| p | 1..53，固定 binary64 profile |
| 输入 Fraction | 约分后分子绝对值和分母各<=8192 bits |
| 工作 Fraction | 每次规范化后同样各<=8192 bits |
| 临时整数 | 原始乘积/加法分子等各<=16386 bits |
| 有界 helper 类别事件 | 每次 quantize 或 verify 最多 100000 |
| JSON 记录 | 最多 1048576 UTF-8 bytes |
| JSON 结构 | 最多4096个值节点，深度<=12；单字符串<=2500 chars |
| 有理记录 | canonical reduced n/d 十进制字符串；整数位数仍<=8192 |

每次公开调用新建预算，不跨请求缓存，不静默缩精度。
精确输入在域内仍可能因中间公分母增长而 budget_exhausted；这是有界 profile 的正常拒绝。
最大8192-bit输入不意味着所有此大小输入的组合都会在8192-bit工作预算内成功。
helper receipt 是明确覆盖的函数类别次数，不是完整 CPU 指令数、运行时间或成本单位。
Fraction 内部 gcd、测试 fixture 的构造和外部序列化调用不自动归入 writer receipt。
reader 只检查 writer receipt 的结构/加总，不声称其历史计数真实。
to_record 自己失败时保留本次预算 receipt，不把失败改成空结果。

## 8. 六组固定合成测试（尚未执行）

| 组 | 固定内容与预期 |
| --- | --- |
| 01 | 两类普通余量：q=(1/3,2/3),p2 ->(1/4,3/4)；q=(3/8,5/8)余量同值选index0；三类1/3同值选index0 |
| 02 | S=0保留(1/2,1/4,1/4)；V1/ell0；V1概率合同；纯分配含零坐标；请求零坐标gap拒绝 |
| 03 | 定理 b=(3/4,1/4), q=(5/8,3/8), ell=(9/16,3/16), a=(5/2,3/2)；p2返回b且eta=1/2，p4返回q且eta=0 |
| 04 | p53两类1/3余量输出精确整数单位；32维1/32行；binary64与Fraction严格往返 |
| 05 | 非Fraction/bool、越界p、非网格anchor、错误行和/下界/系数/概率合同；V33、8193-bit输入和合法输入产生>8192-bit工作分母拒绝 |
| 06 | 输出行和、bool单位、hex、request、非约分值、伪布尔、错误tie、超长记录、错误实际gap及换系数；writer被mock禁止调用时reader仍可验证原件 |

测试使用原生 Fraction 独立再查 sum/lower/grid/float roundtrip。
所有例子都是固定合成值；不访问 digits、标签、模型、训练 API 或支付接口。
仅在源码审阅和首次执行封装固定后可运行：
python -m unittest -v test_dyadic_simplex_v1

## 9. 输出不授予的结论

verified 仅表示此 exact-rational 分配记录在本 profile 内通过检查。
不认证 Gaussian192 reference、counts、数据来源、最优 q、全局训练收敛运行、
实际消费者、模型质量、native PoN、共识权重、服务付款或经济 credit。
读回报告固定 model_quality_evaluated=false、native_pon_eligible=false、economic_credit=0。
