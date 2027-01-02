# 已保存概率场查询：独立静态审阅

## 阅读对象与结论

全文静读 root 新增测试：
/tmp/pft_direct_once_05110/source/direct_probability_root_v1/test_root_saved_field_query.py。
99 行、5875 B，SHA256：
c5a3787be45aa30c47b676daf28c24f01fda6f7374d50e27b43402dae058c90d。

结论：未发现阻塞本次预注册首跑的实质数学或测试接线错误。
本记录只含源代码阅读、纸面推导、文本身份核对与 AST 解析。
未导入科学模块，未执行 prepare/query/producer/reader、fixture、测试或训练。
实际运行是否通过、成本及预算仍必须由 root 首次执行回执决定。

为核对测试语义，另全文静读三个实现文件：

- inference_kernel.py：63 行，SHA256 9e94ec6b63e055cb99b9d8557495c16016460175f9c3812874d808a99be9f7b5。
- inference_semantic.py：67 行，SHA256 ae87fb13ab83609b5467baf61e9952b29699351d886f74a7bb1db5985638ced8。
- origin_rational_exp.py：86 行，SHA256 154128adfa5a1375433ee90cdb2351d395ab13b957087d13fb754b00bbea3576。

三个实现文件来自 /tmp/pft_direct_probability_inference_05110 内对应包。
本记录不扩张成整个 inference source capsule 的全文独审。

## 1. 加载、持久原件与次数

read_saved_training 读取 tight-two-hard 的 task、dataset、candidate 三份原 bytes。
prepare_field_bytes 在循环外恰调用一次；context 不可用时立即失败。
循环仅有 x=1/2、1/4、2 三个 t=0 查询，未调用训练入口。
各 query bytes 先经 save_read_bytes 实际落盘读回，再传 query_field_bytes；
result_bytes 同样落盘读回后用于断言。

测试核对原 candidate 实际读回 SHA 与 load_report/query result 的候选身份。
原始 reader/source 的自身来源字段没有被外层 IO 事实覆盖。
prepared_context_count=1 是函数写出的接线计数；真实调用账本仍由首次 outer 观测。
查询前加载会执行独立 reader，并非“无需来源验证的零成本加载”。
query 成本明确排除 load 成本，load_report 单列读取成本。
本组命名为 unseen queries，只表示不在这份训练状态表的查询，不能解释成泛化质量证据。

## 2. 已保存两行读出仍等于整数目标

承接 tight-two-hard 预注册参数：
Qg=2^32、QB=2^20，目标两行分别为
(57341,8195)/65536 及其镜像。
故乘 QB 后首行为 (917456,131120)，围绕 QB/2 的半差为 393168。

前一份 root integration 独审已经证明训练 Gaussian gate 的 LR 输出两行镜像，
包括不能略去的半格平局排除。
设其非对角整数为 A01，则 E=I−A/Qg 的反对称特征值 e=2A01/Qg。

这里还可直接对实际 Taylor 上界证明 A01<2048，而无需从理想 exp 误用到保存值：
训练指数 16 的正 Taylor 和为 S=sum_{j=0}^{191}16^j/j!。
系数逐项比较给
S >= (sum_{j=0}^{3}1/j!)^16 = (8/3)^16 > 2^22。
最后一步等价于 2^26>3^16，即 67108864>43046721。
因此区间上端 1/S<2^-22，中点和归一后的非对角值也小于 2^-22。
乘 Qg 后小于 1024，LR 改动不足一格，尤其 A01<2048。

所以 0<=e<2^-20。有限 Neumann 级数相对目标的读出整数增量满足
0<=d<393168*2^-20/(1−2^-20)=393168/1048575<1/2。
两类读出的一正一负增量保持精确行和。
若 d>0，两个余数为 d 与 1−d，LR 必把唯一补格给减小的那列；
若 d=0，原目标已整格。
故保存读出确实仍为上述两个镜像目标整数，不只“近似镜像”。

## 3. 中点 x=1/2：精确平局

scale=16，中心为 0、1。
两个未平移距离同为 4；减去最小距离后 arguments=(0,0)。
两次 exp 返回精确 [1,1]，中点归一为 (1/2,1/2)，Qg 可被 2 整除。
保存 gate 与理想 gate 相同，gate_row_l1_error_upper=0。
镜像读出被等权平均后两类都恰为 1/2。
semantic interval 为同一单点，_argmax 的 proved_tie 分支适用。
输出分母 Qg*QB 为偶数，测试的 q//2 不依赖截断近似。

## 4. x=1/4：Taylor、类别 0

未平移距离为 (1,9)，实际非负 arguments=(0,8)。
在 exp_bits=32 下，8 严格位于 (0,32)，因此分支恰为
zero_anchor:1、proved_tail:0、finite_taylor:1。
不是仅凭理想 exp 数值猜测分支。

Taylor 和至少 1+8=9，非锚点上界 <=1/9。
归一后的理想第一 gate >=9/10，第二 <=1/10。
保存 gate 的每坐标 LR 误差不足 1/Qg；
正区间宽 <=2^-32，经 r/(1+r) 的 Lipschitz 常数 1 传递，
本两分量情形的总 gate 偏差上界至多 4*2^-32。

读出列差为 Delta=(917456−131120)/QB>0。
理想类别差至少 (4/5)Delta；
实际保存类别差及两侧误差半径都远小于这一下界的余量。
因此 semantic 区间能够严格分离两类，unique_index=0 有纸面依据。
不需要通过首跑结果调整精度或断言。

## 5. x=2：尾界、类别 1

未平移距离为 (64,16)，实际 arguments=(48,0)。
48>=32，因此分支恰为
zero_anchor:1、proved_tail:1、finite_taylor:0。
非锚点区间是 [0,2^-32]，其中点为 2^-33。
中点归一后乘 Qg 的非锚点值严格小于 1/2；
两类 LR 给出保存 gate (0,1)，保存语义输出就是第二行读出。

理想非锚点 gate <=2^-32/(1+2^-32)，
总 gate 偏差上界 <=2*2^-32/(1+2^-32)。
这不足以改变第二行严格偏向类别 1 的顺序；
区间 argmax 因而可证明 unique_index=1。

## 6. 其余断言的范围

保存 gate 精确 simplex，保存读出每行精确 simplex 且 floor=1/8。
因此语义输出精确和为 1，且每类位于 [1/8,7/8]。
semantic enclosures 以保存值为中心加减列跨度误差半径，
再与共同列范围和 floor 范围相交；
保存值本身同时属于这些区间，因此第 82–84 行断言成立。

这里调用的是 t=0 的解析 query，没有时间积分或梯度训练。
“time_integration_used=false”“gradient_used=false”符合当前实现范围；
不能外推成运行过 FBSDE 轨迹或任意时刻推理。
本测试没有新真实标签、质量评分或训练优化器运行。

## 7. 本次阅读回执

四份上述文件均逐行全文静读，测试文本经 AST 解析，未执行。
所有结论绑定明确字节；后续修改需另行记录。
首跑若出现预算拒绝、接口异常或断言失败，应保留原件与成本，
不能把本静态审阅充当运行成功，也不能回改静态预期掩盖失败。
