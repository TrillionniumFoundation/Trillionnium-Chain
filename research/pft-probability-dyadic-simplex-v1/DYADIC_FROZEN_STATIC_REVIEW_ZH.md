# Dyadic simplex 最终冻结源码独立静态复核

## 1. 结论与实际范围

对下列固定源码和规格的完整静读未发现实质数学阻塞。
本次没有导入目标模块，没有调用 quantize_row、verify_row 或任何测试，
也没有把静态复核表述为功能首跑通过。
本报告不修改被审源码、不移动 Git ref。

三份实现和 SPEC 已从 TrillionniumFoundation/Trillionnium-Chain 的 immutable blob
实际 fetch，并与本地文件逐字比较，四项全部相等。
本地目录：
/workspace/scratch/05110bb45cdf/pft_continuation/probability_dyadic_simplex_v1

| 文件 | 行数 | Git blob |
| --- | ---: | --- |
| dyadic_simplex_common.py | 335 | f14be706e5b3bbadfd3490c220383c8095057bee |
| dyadic_simplex_writer.py | 171 | 7efec4bf04f0acb08ea6aace18fc6580b7171c89 |
| dyadic_simplex_verifier.py | 239 | d0e91e115fa0649200f0bba39ca4ebd3a85765ee |
| SPEC.md | 159 | 96fb76f11a9492a2d0cdef7ddf9de99c8293ac4b |

对应实际读回字节的 SHA256：

- common：390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194
- writer：ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82
- verifier：6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383
- SPEC：3d34a57dc1b452539a1c5ffe0834cce9178f85b43407cb1460f947b078e11214

另完整静读本地 test_dyadic_simplex_v1.py、BRIDGE_INTERFACE.md 和 SOURCE_FREEZE.json。
其实际 SHA256 分别为：

- tests：324e290e653b309645997080d59775fa23bb717f368485dcea583d71e9b7c4c9
- interface：2d8a251fc075b10cf7fcdb250142f08f963289f3316f95639df3c42219ceff16
- freeze：06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2

该 freeze 清单给出的相应 blob 为 cb3f3ce4be260632804839d475589037d4ba7084、
7e7adb8965b3dffb1322aa211edc7e39c030a2f0；
freeze 自身的作者固定 blob 为 4be550a6866a763075f0183fbe464b376da976fe。
未把这些补充清单身份与前述四项实际远端逐字比对混为同一验证步骤。

## 2. 输入、下界与 exact z

prepare 要求显式 Fraction、1≤V≤32、1≤p≤53、网格 anchor，
并精确检查 anchor/candidate 的 simplex 及共同 lower。
因此对 D=2^p，ceil(D lower) 不超过可行网格 anchor 的各坐标，
其整数总和不会超过 D。

S=0 分支要求 anchor=candidate=lower、舍入误差 e=0。
S>0 使用 z=rounded_lower+(S'/S)(candidate−lower)，
S'=0 明确支持。两种边界均与原定理一致。
可选概率合同要求 lower=max(delta,c*anchor)，
而不是仅核验一个比该下界更弱的向量。

## 3. 分配与独立 reader

writer 通过精确余量排序分配剩余整数单位，相等时选择较小坐标索引。
verifier 不调用 writer 的排序或分配，而是重新求 floor(D z)，
检查各增量为0或1、总增量正确，
再对全部 selected/unselected 对验证余量及索引顺序。

这些条件足以确定同一个最大余量选择集合。
S=0、S'=0、R=0、V=1 与允许零坐标的纯分配分支均一致。
保存的误差界针对实际保存值，不是未保存的理想 candidate。

## 4. 保存对象的 inner gap

writer 使用
\[
\eta=\sum_v(x_v-\ell_v)(g_v-\min g),\qquad g_v=-a_v/x_v.
\]
verifier 使用
\[
\eta=\langle g,x\rangle-\langle g,\ell\rangle
-(1-\sum_v\ell_v)\min g.
\]
因 sum x=1，两式严格相等，且为相同移动可行域的凸线性最小化 gap。
即使上游 candidate 未被证明最优，该实际保存点的 gap 仍有效。

请求 gap 时保存坐标必须全部严格为正；即使 a_v=0，
此 profile 也明确拒绝0/0，而没有静默使用未声明的边界导数。
给定 coefficients 的数学含义、counts 来源和统计误差由上游另行负责。
桥接需传入同一个精确构造的 a，不能单独舍入 a 后仍只支付旧 counts 误差。

## 5. 数值表示与预算

p≤53 的非负整数单位表示使保存值可精确表示为 binary64。
writer 与 verifier 都执行精确 Fraction 身份读回；
reader 还检查保存的 canonical hex、范围和正反两种行求和。
程序的两次求和检查没有被规格称为穷举所有顺序；
任意非负顺序的结论另来自整数单位定理。

每个工作 Fraction 的约分后分子/分母最多8192 bits。
已校验操作数的乘积和加减分子至多约16385 bits；
p≤53 的缩放及固定维数下的整数单位运算也受声明临时界覆盖。
16386-bit临时上限与8192-bit工作结果上限分开，
公分母增长可以导致有记录的预算拒绝，未被改写为成功或数学不可行。

## 6. 最终 common 的 JSON 预检变更

最终 common 相比先前静读版本增加了精确编码长度预检。
字典计入花括号、逗号、键的 ensure_ascii 编码和冒号；
序列计入方括号和逗号；字符串、整数、bool、null 逐项计入准确 token 长度。
排序键不会改变编码总长，tuple 的 JSON 编码与对应 list 相同。

累计值超过1MiB即在整份编码之前拒绝；
最终 compact JSON 的实际长度还要与预检长度完全相等。
单 token 已有独立大小限制，因此这里没有先分配任意大 token 再检查的问题。
此变更不改变数值 prepare、z、分配或 gap 算法。
本项结论来自源码静算，不是预算路径的实际测试结果。

## 7. 六组合成 fixture 的静读

固定的两类/三类余量、tie-break、p2停滞/p4精确保存、
p53整数单位和32维边界与相应数学预期一致。
输入位数与工作分母增长的拒绝例，按源码执行顺序对应所声明的拒绝码。
输出篡改、实际保存 gap、换 coefficients 的绑定检查与目标 reader 分支一致。
未执行这些 fixture，因此不报告通过数、用时或实际调用数。

## 8. 复核不覆盖的结论

writer 和 verifier 共享 Fraction、输入校验、有界算术和 exact z；
本复核不把它们说成完全异构证明系统。
writer receipt 的历史真实性没有被 reader 认证，
coefficients 的来源、当前 Gaussian counts 和训练目标也没有因此被认证。

固定53-bit保存与固定输入预算不保证任意 epsilon。
本报告不宣称模型质量、native PoN、经济 credit 或现有消费者兼容性。
Gaussian/solver/bridge 的其他预算与来源条件仍需独立满足。

本次交付时，另一个 fixed-gates finite-precision bridge 实现尚未向本审阅者
提供最终冻结源码身份。此前设计稿的静读结论不是该未交付实现的通过结论；
其最终源码应另作带 SHA 的独立报告。
