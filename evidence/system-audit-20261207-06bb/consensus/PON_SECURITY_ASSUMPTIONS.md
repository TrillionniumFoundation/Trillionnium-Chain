# PoN 安全论证所缺前提、已得到的反例及其适用范围

固定代码：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。这是待证明命题清单和
本次证据的解释，不是一份声称已经证明 PoN 安全的定理。

## 1. 必须区分的五个命题

1. **关系正确性**：给定规范 header、任务 A/B、target 和 proof，接收者验证的是否确为
   正确的 challenge transcript 与 `C=AB`，且错误内容不能构造可信 checked 类型。
2. **工作成本**：对所有允许算法及任务分布，取得成功的完整有效 proof 必须花多少资源。
3. **共识安全**：在规定的参与、资源、传播和时间模型下，诚实节点得到的分支能否满足
   common prefix（CP）、chain growth（CG）和 chain quality（CQ）。
4. **学习价值**：这些有效计算是否带来真实消费者采用的独立新任务结果、训练增益，且
   足以抵偿生产、验证、传输、失败和存储成本。
5. **系统全路径安全**：当前版本、账户、权限、撤销、恢复和外部效力是否仍正确，所有
   密码学部件能否在明确量子模型与运行寿命内组合。

主线实现与本次重放给命题1提供了具体证据；命题2–5不能仅由命题1推出。
代码的接受顺序见 `docs/protocol/pon-nakamoto-v1/details/WORK_PROFILE.md:79–93` 和
`trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs:709–905`。

## 2. 固定 AB 重用不是“免费有效区块”的证明

对于固定 A、B，W1 通过挑战相关低秩掩码构造 A′、B′，记录逐 tile 累积 transcript，
再用代数关系消去掩码以解出 AB。对不同 challenge，解码后的有用结果都可以相同；
仍须给出与新 challenge 相符的完整 transcript。

本次从原始 main oracle 生成四个不同 challenge 的有效证明，完整验证全部通过，得到
四个不同 transcript、一个 product digest。这个观察证明的是**共识新鲜性和新有用输出
不相等**。它没有证明 transcript 能免费生成，也没有证明可重放一个旧 proof 获得新奖励。
`pon_wire.rs:125–174` 将 network、parameters、parent、height、timestamp、target、miner、
transaction/state/receipt/task roots 和 nonce 纳入 challenge；PGH2 还通过
`pon_growth.rs:12–40` 绑定 growth witness。相同旧 proof 在改变的 context 下仍须通过
完整验证；本次 DAA reader 的4个PNH1及5个PGH2改头控制都得到 full transcript拒绝。

仓库允许 prepared producer。文档给出的该**特定算法**计数为一次 AB 准备262,144次
field multiply，每个新尝试327,680次，对照原始458,752次/尝试
（`WORK_PROFILE.md:189–199`）。这是有意允许的摊销算法，不是自动的密码学漏洞，
也不是所有攻击算法的下界。即使某个已实现捷径比 reference 快，仍需说明被宣称的安全
假设允许多大的算法优势，以及攻击者是否因此超过联合共识模型允许的有效工作占比。

因此必须分别报告：

- **允许的摊销**：保存 AB、预处理、共享缓存，按全部用途分摊真实准备成本。
- **价值核算错误**：把每次相同 AB 输出或失败 nonce 计算都算成新训练贡献。
- **尚待证明的成本缺口**：没有覆盖自适应选任务、结构矩阵、批处理、硬件和未公开计算
  的全算法成本包络。
- **有效工作伪造**：伪造的数学关系仍被完整 verifier 接受。本次未观察到这一事件。
- **无效输入放大**：假 transcript 通过廉价 ticket 后必须昂贵重放才能拒绝。本次观察到
  这一事件，但这些包没有成为有效区块。

## 3. 可以审查的条件性论证应长什么样

令 `V(B,parent_state)` 表示完整原生接受关系，包含工作、任务资格、状态执行、时间、
祖先和 target，不是仅有 ticket 检查。对 target T，当前记账为：

\[
W(T)=\left\lfloor\frac{2^{256}}{T+1}\right\rfloor,\qquad T>0.
\]

若在指定经典随机预言机模型下 ticket 是符合所需条件的均匀抽样，则一次尝试命中概率为
`p=(T+1)/2^256`，期望抽样次数为 `1/p`。这只是在该抽样假设下的式子，尚未给出生成
每个**完整合法**ticket 的资源成本、尝试之间的条件分布以及量子访问方式。

需要先规定环境 E：实际资源单位、所有合法任务和算法、参与变化、通信/验证服务、
时钟、跨 fork 状态、初始私有库存、观察窗口和停止规则。资源不能只写成“几个节点”，
也不能把某个 reference 的 FLOP 数当所有设备的真实成本。

随后需要证明同一 E 内的两种概率包络，例如形式上要求：

\[
\Pr[\text{攻击者在允许资源内的完整可用分支信用超出 }U_E]\leq\varepsilon_A,
\]

\[
\Pr[\text{诚实者的完整验证且可交付的有效进展低于 }L_E]\leq\varepsilon_H.
\]

这里 `U_E` 必须覆盖自适应任务、所有分支、预计算、取消/失败/隐藏结果与量子残余状态；
`L_E` 必须扣除重放、排队、不可用数据、stale parent、网络延迟和在线率损失。
它们是需要建立的函数与尾界，本文件没有替它们赋值。

再证明原生分叉选择、时间/DAA以及确认失败事件可映射到上述包络事件；最后合成环境、
密码学和所有自适应确认起点的风险。不能把任一独立小概率直接复用到无限多次确认，
也不能在重启、reorg或更换身份后把此前费用和风险清零。

这类条件性命题才可能回答“在什么假设下安全”。在关键 `U_E`、`L_E`、实际交付延迟、
参与率和环境预算仍未知时，不能声称“<50%算力即安全”或给六次确认编造可靠性数字。
仓库 `config/pon/joint-consensus-qualification-v1.json:25–90,106–138,168–198`
正保留13项 open 义务、18个 null 环境输入和 null 的 CP/CG/CQ 失效界。
它的 `reviewed_native_source_commit` 在139行指向旧 `2d9baf313e54e49a4507c5057578e89ddbe7a1b6`；
其 source binding 明确只覆盖所列文件，不能当最新全构建或运行时闭包认证。

## 4. 十三项缺失证明义务与针对性反例

下列 obligation ID 是真实配置名，不是本次新造的完成度标签。反例一栏区分实测、条件性
数学反例和仍需构造/界定的攻击族；未写成已经发生的生产攻击。

| 配置中的 open 义务 | 必须明确的前提或证明 | 适用反例、已有证据及限度 |
|---|---|---|
| `all-legal-resource-cost` | 对允许任务、准备/跨挑战复用、结构化矩阵、全部失败/取消/隐藏尝试和硬件建立成本下界或明确的有条件假设 | **已有代码事实**：prepared 计数低于 reference 且输出可复用；足以反驳“reference计时即最优下界”，不足以证明免费有效区块。`WORK_PROFILE.md:122–126,189–199` |
| `mixed-resource-calibration` | 经典和量子实现使用同一资源/信用模型，含可逆执行、加载、uncompute、测量和并行限制 | **已跑条件性模型**：期望经典queries16→256，linear credit比16；假设Grover平方根成本比4，单位假设量子成本信用比4。模型未含retarget过渡和实际设备。`test_joint_consensus_boundaries.py:109–121` |
| `joint-initial-state` | 初始私有工作、经典帮助、跨fork缓存、量子建议与残余态有界，并在restart/epoch间保留成本 | **需覆盖的攻击族**：把长时间预处理或缓存放到观测窗外，再声称窗内单位工作廉价；不能用干净测试进程证明攻击者无预状态 |
| `adversarial-credit-tail` | 对自适应且跨全部分支的已准备有效信用给上尾界，不能只分析选中公开分支 | **需覆盖的攻击族**：隐藏分叉、task/header/nonce选择、择时发布、跨目标多路搜索；一个固定nonce流的平均性能不覆盖这些策略 |
| `honest-progress-tail` | 在同一环境下证明诚实者完整合格进展的下尾界，包括任务缺失和验证/存储/网络压力 | **本次实测**：从零假trace通过cheap filter、full replay拒绝，说明诚实验证服务可被无效输入占用；Python观察不等于原生WAN耗尽证明。qualified任务供给仍为有限开发fixture |
| `time-target-credit` | 对parent-local target、原生时间资格、时钟与实际资源消耗的联合过程给安全界 | **本次重放反例**：每个child时间戳严格大于parent仍允许65/130与64/793这组压缩计权轨迹；反驳“仅增加parent monotonicity足够”，不反驳正确陈述的概率CP定理 |
| `complete-delivery` | 完整验证的可用数据、传输、队列、状态准备及可选父头传播具有明确延迟/容量界 | **需覆盖的攻击族**：便宜header可见但body/权重不可用；链路流量与实际可交付完整valid work不等价。局部连接配额本身不防持续新身份 |
| `dynamic-participation` | 可信bootstrap/currentness、进入债务、退出义务和参与变化窗口，不能按登记key计独立资源 | **已有配置事实**：four controlled development keys不足以证明四个独立操作者；公开DEV任务源与finite genesis demands不能证明长期permissionless任务供给 |
| `native-to-model` | 把PNH1、PGH2全部数学/任务/账户/状态/时钟/选择/恢复分支映射到一个明确模型 | **本次范围限制**：reader能验114份W1和DAA，不能重开SQL、执行M06账户/任务admission或认证物理host；把reader PASS称为原生系统证明属于范围错误 |
| `common-prefix` | 将跨节点前缀丢失、初始私有库存与自适应选确认起点映射为有界失败事件 | **需覆盖的攻击族**：攻击者挑选有利的开始点或隐藏库存；六次确认是配置阈值，不自动产生风险数字。证书reader也不创造独立BFT最终性 |
| `chain-growth` | 明确单位模型时间内最少的完整合格required credit；扣除outage与delay亏空 | **逻辑反例**：块数多不意味着同样信用或业务进展；已有65/130对64/793只是说明高度和信用不同，不说明哪方真实生产速率更快 |
| `chain-quality` | 稳定分段中的诚实required-credit份额；若需块数份额或业务公平性，另给归约 | **逻辑反例**：不同target块权重不同；信用CQ不自动等于诚实块数比例，更不等于某个模型任务获得公平服务 |
| `lifetime-composition` | 自适应确认/查询、重组/重启、坏环境及密码失败在固定寿命内的组合，风险不能refill | **已有配置事实**：actual lifetime bound为null且覆盖未证明；测试次数增加或把unknown设零不能补此归约 |

上述动态参与和任务事实分别见
`config/pon/public-evaluation-model-evolution-v5.json:27–28`、
`config/pon/qualified-work-task-v1.json:54–70`。
后者是**显式 signed-task-dev-v1 profile**的有限供给，不应误报为所有历史默认路径在
height1000统一停止；配置64行明确说明它与历史默认genesis/tag12域分离。

## 5. 本次 DAA 证据：单调时间戳修补不充分

原生历史执行来自 main 中保留的
`evidence/pon-monotone-daa-20261111/native/native-run-d23488c5-v1.tar.gz`，
4,657,951字节，SHA-256：
`6c33da56842862608e365acb7c69d72175538556a2a76b74254f7b0357de9c81`。
它标记的原生执行源为 `d23488c5f9b4a6696c3799b12f14b8af0a1b81fc`。
本次从该真实Git blob取回完整archive，再用 main `59bd6ae` 的独立Python reader重算。

| 本次实际执行 | 结果 | 可信范围 |
|---|---|---|
| 5个明确命名的parent-monotone/冷恢复/量子计权/平方根计权模型测试 | 5/5通过，0.204秒进程时间 | 逻辑状态和整数模型；不是原生工作量实验 |
| PNH1 strict-monotone retained reader | 114/114完整product/transcript，4个改header控制full拒绝；12.09秒 | 对原始保留字节独立重放；不是本次原生入块或W1失败nonce成本重放 |
| PGH2 strict-monotone retained reader | 114/114完整product/transcript，5个改header控制full拒绝；11.18秒 | 另重算114个growth witness hash；没有验证AAM1账户证明语义或执行M06 |
| 输入和源码身份 | 两份report+228个packet共230个文件前后相同；12个源文件哈希前后相同 | 字节完整性，不是独立物理host或构建可信证明 |

两种profile都重现：共同祖先至height15；普通分支到height65、required work130；
压缩分支在height16以后每次timestamp=parent+1，到height64、required work793。
retarget在height32、48、64的原始正跨度均为15秒，经过原规则下限变为38秒，相关
per-block credit为7、31、123。连同前31块各2得到
`31×2 + 16×7 + 16×31 + 123 = 793`。

这是一组**满足严格parent单调的可接受有限路径**。它不等于攻击者以较少真实资源
取得793，也没有测量同步诚实矿工竞争、总失败尝试、未发布工作、外部网络或量子设备。
原生历史报告的`observed_now`为明确声明的逻辑时钟，reader不能把它变成真实生产cadence。

`sqrt(total_chainwork)` 作为严格单调实函数不会改变分叉序；整数化还可能制造新tie。
改为`sum(sqrt(block_work))`则改变经典标定。此次已跑模型在相同256次**期望经典query**
下得到64对16的新分数，存在4倍区别；它也未包含合法分支target过渡的成本。
所以“统一开平方”不能作为已证明的修复。

重现命令：

```text
python -B consensus-evidence/run_daa_controls.py /absolute/path/to/main-checkout /new/output-directory
```

完整参数、原始stdout/stderr、输入/source hashes、完整原生archive均在`daa-replay/`。
不同profile、重复原始实验和测试控制不应相加成独立随机攻击样本。

## 6. 激励兼容与 Hepta 演化额外需要什么

链的验证规则只决定哪些状态变化和工作有效；学习价值需要另外的机制和证据。
当前 source attestation说明某把已登记密钥声明了任务，不证明真实需求、独立资金、
数据使用许可或下游增益。四把控制密钥可提供多签技术测试，不能代表四方独立经济利益。

至少应将以下账本分开：

- 任务需求与真实付费方；唯一 task/output 身份及其源、版本、用途和有效期。
- 原始资源成本：准备、生产、失败、validator重算、传输、保留、修复和未采用版本。
- 共识信用与实际付费，不按“声明FLOPs”或重复模型产物无限发放有用贡献奖励。
- 独立下游采用：固定真实父模型，对新的独立任务窗口预注册比较，保留NoUpdate、
  Retain、投毒、后门、遗忘和回滚结果。
- 付款和效果的时间边界：分叉撤销可逆状态，但不能把已花CPU、已泄露数据或实际外部
  副作用当作未发生；恢复/撤销单调状态必须独立保留。

若引入受信硬件、固定发布委员会、纯hash PoW锚或外部settlement，可以形成不同的
工程安全条件；应明确改变了信任模型并另立接受标准。它们不能作为“现PoN已证明”的
替代证据。更高TPS也不能自动提高独立模型增益、有效工作率或长期权重可用性。

## 7. 一手研究和公开依据

- [PoN当前规范（固定main）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/CONSENSUS.md)
- [W1当前边界与摊销（固定main）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/details/WORK_PROFILE.md)
- [13项open/18个unknown的联合配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/joint-consensus-qualification-v1.json)
- [真实历史单调DAA证据及原始archive索引](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/evidence/pon-monotone-daa-20261111/README.md)
- [Komargodski–Weinstein，arXiv:2504.09971v4](https://arxiv.org/abs/2504.09971v4)：矩阵有用工作原语的具体版本，其猜想和渐近结论不能直接移到当前64×64实例。
- [Garay–Kiayias–Leonardos，Bitcoin Backbone with Chains of Variable Difficulty](https://eprint.iacr.org/2016/1048)：动态难度需要额外模型与安全条件。
- [Bailey–Sattath，51% Attack via Difficulty Increase with a Small Quantum Miner](https://arxiv.org/abs/2403.08023)：量子资源与难度/信用耦合的条件性研究，不是本次硬件攻击实测。
- [Don–Fehr–Majenz–Schaffner，Fiat–Shamir in the QROM](https://www.iacr.org/archive/crypto2019/116940247/116940247.pdf)：对真实协议实例应用定理仍需满足其前提和资源变换。

这些资料和反例明确了下一步要证明或反驳的命题；尚未给出缺失的全算法工作下界、
现实环境包络、完整归约和寿命失效概率。保留HOLD是当前证据支持的结论。
