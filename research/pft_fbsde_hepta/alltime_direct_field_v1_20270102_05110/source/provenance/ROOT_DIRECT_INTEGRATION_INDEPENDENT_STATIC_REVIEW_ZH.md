# Direct probability root integration：首次执行前独立静态审阅

## 1. 对象与结论

审阅对象：/tmp/pft_direct_once_05110/source/direct_probability_root_v1/test_root_direct_integration.py。
先完整读过的原件为 114 行、6391 B，SHA256：
6987068b7abb60b2b0688c2774fa077724bc8c9a45a53343bdeea70b559c076a。
随后完整复核四处路径类型差异：调用参数改为 str(directory)，函数内部以 Path(directory) 还原；数学与字节语义未变。
最终审阅版本 114 行、6412 B，SHA256：
3a44b11305f75ee28036f0a966c6750454955d6bc863c4424868cccee6a5fe77。

结论：三组固定数学预期与冻结 producer/reader 合同相符，未发现需要修改科学源码或这些断言的实质阻塞。
本记录是纸面推导、源码静读和 AST 解析；没有导入目标包或调用 fixture、producer、reader、exp、Neumann、测试。
没有修改原件或 Git ref。下列预期不是运行结果。
另静读原冻结 direct_fixtures.py、direct_plan.py、direct_gate.py、direct_neumann.py、direct_arithmetic.py、reader_origin.py、origin_rational_exp.py，核对接口、舍入规则和分支。

## 2. three_tie 的精确目标、保存行与残差

正权原行为同状态的类别 0、1，各权重 1；V=3，δ=1/8。
聚合 q=(1/2,1/2,0)，δ-simplex 条件 NLL 最优行 p*=(7/16,7/16,1/8)。
τ=1/8，与 uniform 混合得到 Qτ=(163,163,58)/384。
因此 target_denominator="384" 和对应整数矩阵正确。

单状态分支 k=L=0、scale=1、A=Qg，来源误差 e_phi=0。
QB=1024 时，目标乘 QB 为 (434+2/3,434+2/3,154+2/3)。
最大余量法按 index 升序处理三项相同余数，给 Z=(435,435,154)。
所以 Bs−Qτ=(1,1,−2)/3072，r=1/1536。
reader 对原标签目标使用线性风险界：
2τ+r/δ=1/4+8/1536=49/192。
这不是实际 NLL 差的精确值，也不是把 Qτ 当真值后的二次 KL 误差。

## 3. tight 两例的固定准入

共同 δ=1/8，V=2，ε=1/1024，τ=1/8192，t=1/262144，
k=16，exp_bits=gate_bits=32，readout_bits=20，L=12，temporary_bits=65536。
正权不同状态均为 0、1，Δ²=1，所以 scale=16。

逐项有：

- τ≤ε/4=1/4096。
- m=τ(1/V−δ)=3/65536，t≤m/2=3/131072。
- t≤δε/2=1/16384。
- QBδ=2^20/8 为整数，2^-20≤t/3。
- 2τ+t/δ=9/32768<1/1024。

two_hard 的目标是 ((57341,8195),(8195,57341))/65536。
列跨度 C=49146/65536，m/(2C+m)=1/32765。
barM=1/65536≤1/32765 且≤1/7。

collision 第一组 q=(3/4,1/4)，第二组是 hard 类别 1。
其目标是 ((49150,16386),(8195,57341))/65536。
列跨度 C=40955/65536，m/(2C+m)=3/81913，也大于 barM。

共同 eta0=2/65537，g0=65535/65537>1/2。
producer 充分来源界 3/2^32 小于 g0/2、g0t/6 和 1/12。
3^(L+1)=3^13=1594323≥3/t=786432。
所以代数准入成立，不需要运行后调参。

Qt=65536 位长 17，Neumann 主幅度预分配界为
max(32+4,17+12·32+20+3)=424<65536。
该项不冒充指数和全部有理中间运算的完整实测预算。
固定 exp 分支采用 192 项 Taylor；实际工作量、临时位数、预算拒绝仍须首跑原样记录。

## 4. 非零 Gaussian 门控与镜像行

四个 Gaussian 参数为 0、16、16、0。
故预期 reader 分支计数为 zero_anchor=2、proved_tail=0、finite_taylor=2。
16<32，off-diagonal 不能归入尾部直接截零分支。

设 Taylor 区间中点 r 逼近 exp(−16)，区间宽度≤2^-32。
量化前两行是 (1,r)/(1+r) 及其倒序。
e<3 给 exp(−16)>3^-16，而 Qg/3^16>99；
扣除区间半宽并归一化后 Qg·r/(1+r)>49，LR 不会把 off-diagonal 置零。
又 e>2 给 r<2^-16+2^-33，所以 0<A01<A00<Qg。

二项 LR 在恰好半格平手时可能破坏倒序对称，因此“输入互为倒序”本身不足。
本固定参数可以代数排除平手：
S=Σ_{j=0}^{191}16^j/j!，T=2·16^192/192!。
在分母为奇数的有理数环中，S≡1 mod16，而 T 中 2 的因子次数为 579。
中点 r=(1/S+1/(S+T))/2=(S+T/2)/(S(S+T))。
约分后 r=a/b，a、b 为奇数且 a≡b mod16，故 a+b 中 2 的因子次数恰为 1。
Qg·a/(a+b) 约分后的分母为奇数，不可能是半整数。
因此本例没有半格平手，实际 LR 保存行镜像断言成立。

## 5. reader 的实际来源界足以接受

reader 独立从实际 A 重算来源界，不采信 producer 的充分误差自报。
令 off-diagonal 指数区间为 [l,u]，宽度 ζ≤2^-32。
其对角概率区间宽度≤ζ，reader 对 off-diagonal 使用的商区间宽度≤2ζ。
中点归一化值位于这些区间内，每个保存坐标再偏移至多 1/Qg。
所以 reader 行 L1 上界满足 e_phi≤2/Qg+3ζ≤5·2^-32。

producer 实际核验 ||I−A/Qg||∞≤1/3。
Neumann 残差满足 ||(A/Qg)B[L]−Qτ||max≤3^-13。
保存误差≤2^-20，且 A/Qg 非负行随机，所以 r≤3^-13+2^-20。
合并得 r+e_phi≤3^-13+2^-20+5·2^-32<t：
3^13>2^20，5·2^-32<2^-20，而 t=4·2^-20。
reader 较保守的实际来源区间仍可使原标签风险界≤9/32768<ε。

L=12、N=2、V=2 给完成稠密乘积数 L N²V=96，完成层数 12。
这是首跑前预期；异常退出时不能回填为已完成。

## 6. 碰撞、零权与真实字节

collision 的两个正权组质量为 4、1，总权重 5，raw_to_group=[0,0,1,None]。
零权 x=9 仍绑定在原 dataset bytes，但不增加插值状态或 Gaussian 行。

save_read_bytes 以 xb 创建文件，核写入长度、flush、fsync，再读回逐字比较。
reader 收到真实读回 bytes。
外层 actual_create_fsync_readback=True 与 reader 自身
disk_readback_performed_by_this_function=False、producer_execution_history_verified=False 不冲突。
check_common 正确保留两层区别，没有把数学验收升级为生产历史或经济权利认证。

固定三组的文件名是独立 bare filename，实际目录由 root 外层提供。
同目录重复会在 xb 处拒绝；本文件本身不是包级 once 锁，首次执行仍由 root 外层统一控制。
本记录不等于待编排 outer 的完整锁/事件账本审计。

## 7. 首跑限制

先固定本源码及所有依赖字节，再由 root 唯一首次执行。
预算拒绝、文件异常、inconclusive 或断言失败必须保留原返回/异常和已耗成本。
本审阅没有运行科学程序，没有虚构实际耗时、预算或测试通过结果。
也没有新增模型质量、原始数据真实性、native 执行或 PoN 经济权益结论。
