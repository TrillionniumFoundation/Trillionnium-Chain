# Trillionnium-Chain 全系统对抗性审计与实施判断

审计日期：2026-12-07（America/New_York）。本报告固定下面列出的源码快照；随后新增的提交不自动继承结论。本文是原唯一开发计划的审计输入，不另建开发计划，不提升任何生产资格。

## 结论

**当前 Trillionnium-Chain 不能被认定为已经完成、已经安全验收的去中心化 Hepta 自动进化基础设施。** 它有实质性的原生实现、详细技术文档、严格的局部权限边界和大量可执行负控，具有继续建设的基础；完整公开共识、普通 Hepta 产品接线、独立未来收益、长期权重可用性和全链抗量子保证仍未成立。

最关键的区分是：**正确计算、昂贵工作、可靠共识、有益学习、合法执行是五个不同命题。** 目前最充分的证据集中在规范编解码、特定数学关系、固定上下文验真、资源与恢复边界；这些不能自动推出后四个命题。也不能因生产资格仍为 false，就说全部代码都是空壳。

本轮已确认并修复 selection 的模型身份关联遗漏、并行 BT 下载的连接预算缺陷和 Unix 慢握手阻塞，补做了同一非阻塞实现下的一／二节点性能对照、两云 W1 边界复现、实际 Hepta serde 解码负控及历史 DAA 字节重放。具体原始结果、失败和后续修复以[证据索引](../../../evidence/system-audit-20261207-06bb/README.md)为准。原生测试的临时目录问题已用实际 EDQUOT 系统调用、路径／线程数对照和默认并发 117 项通过定位；它不是已经证明的并发 race，原失败仍保留。组件修复和整合后完整源码验收分别记录，不用前者替代后者。

本报告不声称已经连续工作满 20 小时，也不声称所有 blocker 已闭合。没有创建每小时续研任务来替代工作。固定任务延长运行时间本身不会补出密码学证明、独立操作者或尚未发生的未来评价结果。

## 1. 版本、文档和实际完成度

### 1.1 本次审计的源码对应关系

| 范围 | 固定提交 | 本次解释 |
| --- | --- | --- |
| Chain 默认 main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 2026-11-15 合并的公开默认分支 |
| 最新检查的 BT 集成候选 | a1ec973d8be0927f2ad3ee877074f67cc8e27770 | PR1082；包含之前的窗口、源端预算、多节点与 libtorrent 互操作工作；尚不是 main |
| 多节点 BT 基线 | dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236 | PR1081；本轮预算红绿与初轮性能实验的源基线 |
| HIA 首次审查快照 | 66b8702b492fcc531df32f48cb316931c4a4cdf9 | PR949 的原审计基线；与 Rust/BT 候选分开统计 |
| HIA 后续固定增量 | 4540befa36f45428256c844a6a3b4ab110abaa53 | PR949 新增 34 提交、111 个文件变化；不把旧快照计数当作最新状态 |
| Hepta 默认 main | 494689d10dde0883f9140b9ed6c42f1c97833fac | 纽约时间 2026-12-02 的当前源码 |
| 近期 owned-target 证据分支 | b1b0bf48c0b37cd2c115c8c8fadb3a444013794d | 证据所在提交；其原生执行源另记为 1a51f678f476e42da9dfd2628f9bb45bef0d79a5 |

来源：[Chain main](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)、[BT 候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/a1ec973d8be0927f2ad3ee877074f67cc8e27770)、[HIA 候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66b8702b492fcc531df32f48cb316931c4a4cdf9)、[Hepta main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)。

[最后一次远端核对](../../../evidence/system-audit-20261207-06bb/remote-head-refresh.json)确认前三个主要执行／集成基线仍分别为 main 59bd6ae、BT a1ec973d、Hepta 494689d；HIA 单独推进到上表的 4540befa。其新增训练评分、SQLite custody／重启、raw finality shadow 和 PQ outer 路径须按各自源码与测试审查；配置里的 component 状态不代表本轮执行了整个 HIA CI。报告固定这一增量，不向后来未审提交自动外推。

本次覆盖全部 M00–M17 模块归属、26 个 Cargo package 的真实结构和公开入口，深入追踪 PoN、任务／效果 owner、模型版本、BT、密码学和性能关键路径；对相关真实测试与历史日志重新读取或执行。这里的“全系统”是跨层覆盖，不是对全部 45,142 个 tracked entries 逐行形式化证明，也不表示审计者可以保证不存在其他漏洞。只读其他会话的工作树不算本轮产出；本轮改动在独立分支完成。

### 1.2 确有详细技术开发文档，主要问题是状态对应和可验收性

a1ec973d 快照有 373 个 docs 条目，其中 349 个 Markdown；唯一开发计划有 1,308,697 字节、17,704 行、526 个标题。M00–M17 均有文档、原生组件和可执行契约。PoN 的 header 字节、work relation、fork choice、时间规则、恢复、Hepta handoff、性能门槛及权重闭包均有具体文档，不能说项目缺少详细技术方案。

但计划兼有长时间的历史增量记录，最新变更会追加在底部；开头日期和早期章节不能代替当前状态。审计前根 README 为零字节，而真正入口在 docs/README.md。历史“某适配器已接入”的段落也未必对应当前 Hepta main。建议保留完整历史，使用生成的 CURRENT_IMPLEMENTATION、机器 registry、固定提交和简明入口描述当前状态，不再用新增文档页数表示完成度。

这些数量和文件 SHA 见[不可变源码快照](../../../evidence/system-audit-20261207-06bb/source-snapshot.json)；它只证明对应文件与登记事实，不认证运行效果。

### 1.3 完成度应按验收轴报告

| 能力 | 已实现／已有证据 | 尚未达到的结论 |
| --- | --- | --- |
| 协议、原生数学、账本与恢复组成件 | 26 packages；18/18 模块有原生组件与契约；真实 Node、SQLite、签名、状态转移和负控 | 18 个模块的 native_product_integrated、independent_accepted 均为 0；不是完整产品验收 |
| W1 | 规范整数关系、完整 transcript/product 验真、私有 VerifiedWork、精确累计 work | 所有允许策略的成本下界、公开服务抗压、联合 CP/CG/CQ 安全 |
| Hepta | admission、评价／版本边界、真实本地 worker 和 once fence 示例 | 当前 main 普通 Agentd 接线、独立学习收益、完整成本／支付／实际下游使用 |
| Cell／BT | 内容承诺、分块、完整读回、有限发现、请求窗口、并行数据传输、局部第三方互操作 | 持久无许可发现、部分 Cell 保管网络、独立故障域、长期付费修复、完整真实模型加载 |
| PQ | 真正 ML-DSA、混合 KEM/TLS、强内容承诺候选 | 跨账户、发布、选择、FinalUse、恢复及共识的全链 PQ 组合保证 |
| HIA | 旧 66b8702b 为 504 components／142 foundations；新 4540befa 为 517 components／146 foundations | 新快照的 node integration 完成数仍为 0；26 个 Rust package 均 partially-ported、退休接受数为 0；9 个 blocking gates 全 OPEN |

不能从这些不同分母算出一个可信的“完成 80%”数字。当前登记 stage 是 invariant-driven-native-application-candidate，work_profile_qualified、public_testnet_ready、release_ready、production_activation 等仍为 false。HIA 组件数量不能代替 live Node、系统 I/O、密码学、服务预算和模型闭环验收，更不能支持现在删除 Rust 参考实现。

来源：[mainline registry](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/config/consensus-mainline.json)、[module maturity](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/config/pon/module-maturity-v1.json)、[HIA 原始统计](../../../evidence/system-audit-20261207-06bb/integration/hia-status-66b8702b.json)。

HIA 新计数来自[4540befa 的 migration registry](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4540befa36f45428256c844a6a3b4ab110abaa53/config/hia-migration-v1.json)：517 项中 516 标为 native-kernel-implemented、1 项等待资格。另一个 hia/components.json 有 632 项并含 partition 索引，不能把 632 当作完整产品功能数。旧栈可移除、whole-chain native 和 production activation 仍为 false。

### 1.4 最新 HIA 增量的实质进展和边界

对 `66b8702b` 到 `4540befa` 的 34 提交、111 个变更路径，另行保存了完整差分、113 个原始 Git blob 和独立清单／算术复核。111 个路径中没有生产 `trillionnium/` Rust 修改；新增 test-only adapter 链接真实 Node 库，不能据此认定普通 Node 已切换。下面的“已有测试实现”也不表示本轮执行了这些 native tests。该固定 HEAD 的迁移 workflow 在保存时仍 pending，原观察不会被后来结果回填。[独立增量报告与来源](../../../evidence/system-audit-20261207-06bb/hia-latest-delta/HIA_DELTA_REVIEW.zh-CN.md)。

| 路径 | 已有实质实现 | 仍需补齐的系统性质 |
| --- | --- | --- |
| 训练到 held 推理／评分 | 真实 CCT 训练输出、3,084 个候选权重、771 个 router 值；直接 reader 和真实 ordinary 推理；固定数据上的净收益及 e-value 数值前置条件 | 独立未来数据、实际成本、不可重用评价 owner、真正 receipt／Adopt／NoUpdate／下一任务；原参考方法刻意停在 `_receipt` 之前 |
| SQLite pair owner | 同一个 `BEGIN IMMEDIATE` writer 先验证两个事件，再两次 append、一次 COMMIT；测试实现包含真实 SIGKILL 和原 Rust cold read | 采样 dev/inode 不是原子 custody fence；同字节不同 inode 的冷替换仍保留逻辑 checkpoint，外部认证 admission epoch 尚未实现 |
| Raw finality | 真实严格 Ed25519 签名和 quorum；test-only shadow 链接原 Node 库，独立 receiver pin 在 bundle 前读取 | 生产接线、持久 pin resolver 与完整网络资格；此路径仍使用经典签名 |
| PQ outer | 结构和 preflight 之后调用真实 owned ML-DSA-65 `verify_frame`；原 Rust issuer 真签名，含错上下文／过期／坏签名控制 | 真实 TLS ingress、身份准入、replay／预算副作用和普通 Node dispatch |

本轮对 e-value cross-product 的源码输入域独立重算：分子、分母分别至多 3,803／3,761 bits，低于各自 4,096-bit 容量；radix-16 一位乘积加 carry 严格小于 2⁶³。这支持已限定范围内的局部溢出论证，**不是**恶意自适应数据下的统计 e-process 安全证明。SQLite exact-copy 控制也没有启动 Node witness、证明副本持有私钥或形成完整双花，不能把清楚的身份边界夸大成已完成攻击。[原数据、guard 身份与独立重算](../../../evidence/system-audit-20261207-06bb/hia-latest-delta/independent-result.json)。

这条 HIA 分支的原 Cargo.lock 仍锁定 serde_json 1.0.149；本轮 BT 整合线的 1.0.157 修复和执行证据不会自动覆盖它。9 个整体 gates 全 OPEN、26 个 Rust package 全部 partially-ported，仍是正确的完成度结论。[独立 lock 身份](../../../evidence/system-audit-20261207-06bb/hia-latest-delta/retained-lock.identity.json)。

## 2. 对抗模型与不能混淆的信任边界

本轮重点考虑公开恶意 peer、伪造工作提交者、具有不同硬件和准备成本的矿工、串通训练／评价／付费账户、泄露评价集的操作者、返回错误或拒绝提供权重的供应者、网络分区与重组、进程崩溃与数据库恢复，以及具有量子算法能力的攻击者。

以下边界直接影响结论：

- 一把有效签名证明某个 key 签过指定消息，不证明其操作者独立、数据真实、计算有用或授权仍然有效。
- 多台机器、多个 Colab/Kaggle 账号、多个 evaluator key，若由同一控制者管理，仍不能作为多个独立信任域。
- 正确 hash 和完整模型闭包证明字节对应关系，不证明 publisher 有权分发数据，也不授予本地推理或外部工具的执行许可。
- 有界本地资源 owner 能防同一操作续杯，不能独自证明无许可网络抵抗无限新身份；并发 owner 的全局准入仍要计费与限额。
- 链重组可以撤销分支资格，不能撤回已经消耗的 CPU、已泄露的数据或已经发生的外部副作用。原 operation、撤销和 once fence 必须保持独立的单调历史。
- 同 UID 管理员、整台宿主机和全部独立锚同时回滚、内核／动态加载器篡改，不会因一个普通进程输出 KERNEL_PREEXEC.json 而被排除。当前这些是明确的信任条件。

这些界限既防止高估完成度，也避免把故意保留的开发 profile、实验密钥或 HOLD 当成已经发生的生产漏洞。

## 3. PoN 共识：哪些正确，哪些仍缺证明

### 3.1 当前实际是 Nakamoto 型累计工作链

当前规范采用独立全验证、最大累计 required-work 选链和概率确认，不是按 Neuron 数量、模型得分或 evaluator 票数投票的 BFT。当前实验关系使用 q=4,294,967,291、64×64 矩阵、rank-8 挑战噪声；PNW1 proof 固定 49,188 字节，接收者完整重放 transcript 并检查 C=AB。

在“单一等成本工作类别、符合要求的均匀 lottery”等前提下：

$$
p(T)=\frac{T+1}{2^{256}},\qquad
W(T)=\left\lfloor\frac{2^{256}}{T+1}\right\rfloor .
$$

代码真实实现了宽整数算术、父分支派生 target、累计 work 和上下文绑定。这是值得保留的部分。**算术正确并没有证明每个合法任务和每种攻击算法获得一单位 W 都具有相同成本。** “攻击者不足 50%”必须指明有效资源、工作算法、验证服务和网络延迟，不能用节点个数替代。

来源：[CONSENSUS](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/docs/protocol/pon-nakamoto-v1/CONSENSUS.md)、[W1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/docs/protocol/pon-nakamoto-v1/details/WORK_PROFILE.md)。

### 3.2 本轮重现了廉价预筛与昂贵拒绝的差异，没有伪造有效区块

VerifiedWork 的字段私有；只有完整验真完成后才产生该可信对象。任意生成假 transcript digest，再搜索满足 ticket 阈值的 hash，可以通过 cheap filter，但最终会被完整 transcript 检查拒绝。这与“假 proof 成为有效块”是不同结果。

同一固定原始脚本在 hepta-runtime 的 Kaggle、Colab 上实际执行：

| 执行环境 | 从零伪造例数 | cheap filter 通过 | 完整 TRANSCRIPT 拒绝 | 另外 4 个合法挑战的不同 trace／不同 AB |
| --- | ---: | ---: | ---: | ---: |
| Kaggle CPU | 16 | 16 | 16 | 4／1 |
| Colab CPU | 16 | 16 | 16 | 4／1 |

脚本 SHA-256 为 84ec304654f18038dad314258bd574bd58bcfba4c6eaf1563bd618aa70ce32b8；两份原始 JSON 分别为 19,508 和 19,502 字节，已原字节取回校验。Colab 本任务自建 runtime 已释放。脚本执行本身约 3.740 秒和 2.583 秒，使用原 main Python 关系与固定输入；不含 native Node、真实 header 入块、WAN、GPU 或独立操作者测试。Python 与 Rust 的失败后计算顺序不同，不能把 Python 成本比率直接套给原生接收端。

由此应检验的真实服务约束是，在相同资源单位下：

$$
\lambda_h c_h+\lambda_a c_a\le C,
$$

其中恶意无效输入的完整拒绝成本也占用验证能力 C。单 peer 限流、缓存和 bounded queue 有用，但持续新 identity／新 proof 可改变负载。闭合条件是同一原始 CPU、内存、连接、worker、deadline 与 task/target 下，持续攻击期间仍有规定的诚实完整确认，而不是只证明 verifier 最后会返回错误。

来源：[云端原始证据](../../../evidence/system-audit-20261207-06bb/cloud/execution-receipts.json)、[完整共识专项](../../../evidence/system-audit-20261207-06bb/consensus/CONSENSUS_SECURITY_AUDIT.md)。

### 3.3 新鲜工作不等于新训练价值

不同 challenge 的 transcript 可以都合法，而输出都等于同一个 AB。这是当前关系本来允许的数学事实，不能直接推断“免费挖矿”或“旧 proof 可以重放获奖”。新的 header 仍要求新的正确 transcript。

但它排除了另一种过强解释：不能把每次 nonce 尝试的全部 FLOPs 都算作新增模型学习。仓库允许 prepared producer 摊销 AB；某特定算法的准备／每次计数是实现比较，不是所有合法策略的成本下界。

价值账应至少分别记：真实需求、唯一任务／产物、实际新参数、评价与采用、未见任务效果，以及准备、失败尝试、所有验证者重算、传输、保管、修复和被拒绝候选的总成本。模型评分不应直接乘进 chainwork；数据来源签名不应替代不可伪造的真实需求；自买自卖和多 key 也不能虚构独立市场价值。

Komargodski–Weinstein 的[矩阵有用工作研究](https://arxiv.org/abs/2504.09971v4)提供重要思路，但其最优攻击安全依赖具体猜想，渐近 overhead 也不能自动赋给当前 64×64 实例。[PoL 伪造研究](https://arxiv.org/abs/2208.03567)表明仅靠部分训练 checkpoint 回放很容易高估不可伪造性；这不意味着所有密码学训练证明都不可能。

要证明一次真实 Hepta 更新正确，statement 还必须绑定实际 parent 参数、optimizer state、batch／Cell 选择、随机数、损失函数、数值语义和输出 delta。当前有限域的一个 64×64 乘法不覆盖反向传播、优化器、所有非线性运算和完整模型质量。低频汇总多个明确步骤可以摊销验证成本，但必须保留可用的数据与失败／争议路径。

有限域 C=AB 也不自动等于实际 BF16／FP16／FP32 训练的 GEMM。若用定点数映射进有限域，需要规定尺度、范围与模溢出处理，并验证误差对训练步骤的影响；若直接要求浮点逐 bit 重放，需要规定舍入、归约顺序及设备内核。私有训练数据若不能交给全部验证者，则还需另外解决数据授权、保密和可验证执行，不能用一个公开 task hash 代替。正确的某一步训练、执行者确实花过某种资源，以及更新带来后续收益，仍须分别验收。

[VeriLoRA（NDSS 2026）](https://www.ndss-symposium.org/wp-content/uploads/2026-f2361-paper.pdf)提供特定 LoRA 训练步骤的可验证执行研究；论文报告的单 minibatch 证明与验证成本仍明显，且 Hyrax 使用离散对数假设，不能直接充当 PQ 方案。[Hawkeye（MLSys 2026）](https://proceedings.mlsys.org/paper_files/paper/2026/hash/e217c271a57c365a246b0ad39e668ba8-Abstract-Conference.html)的指定 GPU 运算精确 CPU replay 对跨硬件重现有帮助，也不证明模型学得更好。这些方向可分别解决执行确定性与证明成本的一部分，不能替代 work-hardness、评价独立性和后续效用。

### 3.4 DAA 与抗量子挖矿必须联合分析

实验 DAA 使用 N=16、目标间隔 10 秒、median11、四倍 clamp。这些是开发参数，不是生产安全阈值。本轮读取历史真实 native archive，再用当前 main 的独立 reader 对 PNH1、PGH2 各 114 份完整 W1 重放，并执行五个针对性模型控制。

两种格式均重现：普通分支 height/work=65/130；压缩分支 64/793；每个 child 时间戳都严格大于 parent。三次端点跨度均为正 15 秒，按规则被 clamp 到 38 秒。因此，“只补 parent 时间戳严格递增就能消除这种压缩计权”不成立。

**这不是攻击者花更少真实资源获得 793 work 的证据，也不是已证明的 CP/CG/CQ 破坏。** 原历史执行用声明的逻辑时钟；此次 reader 不产生新 native 入块，不测矿工失败 nonce 总成本，也没有量子设备。

[Bailey–Sattath](https://arxiv.org/abs/2403.08023)说明量子搜索成本与线性难度信用的耦合需要专门分析。把总 chainwork 开平方不会改变其顺序；逐块改成平方根又改变经典激励，不能当作已证明的修复。

还可以给出一个明确的条件性限制。设难度为 D，某模型中的最优经典成本为 aD、量子成本为 b√D，其中 a、b 不随 D 改变。如果希望同一信用函数 g(D) 对这两种资源都保持恒定的单位成本，则对两个不同难度 D₁、D₂，必须同时满足 g(D₂)/g(D₁)=D₂/D₁ 和 g(D₂)/g(D₁)=√(D₂/D₁)，矛盾。这个短推导排除了该成本模型下“只改一个难度计分函数便同时完成两种校准”的想法；它不证明真实 W1 已有满足该成本模型的可逆量子实现，也不排除在明确的资源优势、难度范围和参与假设下建立安全界。下一步必须研究这些真实条件及跨难度策略，而不是挑一个指数就宣布抗量子。

目前真实联合配置保留 13 项 open 义务、18 个 null 环境输入以及 null 的 CP/CG/CQ 失效界，详见[证明义务与反例表](../../../evidence/system-audit-20261207-06bb/consensus/PON_SECURITY_ASSUMPTIONS.md)。优先固定合法任务、全算法／硬件优势、准备与跨 fork 库存、诚实进展、传播、时间／难度、动态参与和寿命组合模型，再给条件性安全界；不能把未知量填零获得资格。

## 4. Hepta 集成：真正的“最后一层”应是什么

### 4.1 当前主线未完成普通产品接线

Hepta main 的 AgentdAutomationEffectHost 实际使用 HttpProviderEffectAdapter；不是历史文档所述的本地 PoN adapter。Chain 的 SignedHeptaAdmission 类型和 packet-status 组件存在，也不能替代从当前 Hepta owner 到它们的真实调用。

更具体地，当前 Node exact_packet_observation 有 21 个顶层字段，schema 为 pon-native-exact-packet-observation-v3；其中 accepted_task 有 8 个字段、schema_version=1。当前 Hepta HTTP WireAck 只接收 effect_key、payload_sha256、provider_operation_id_sha256、status，且 deny_unknown_fields。二者顶层字段交集为空。单改“v3”为“v4”不会接通系统。

本轮从固定 Hepta 源逐字提取原 WireAck 类型，在原 11 个解析依赖版本和 checksum 下实际编译：9 个 synthetic schema 用例符合预期；原 v3、只改名 v4、CLI 包装、缺身份、重复字段、ACK 夹带额外权限字段均拒绝。独立移除 deny_unknown_fields 的注入变体被三项负控检出。这个结果验证解码边界，不是整个 HTTP 服务、status／摘要语义、daemon 或模型闭环。

来源：[逐字段映射](../../../evidence/system-audit-20261207-06bb/integration/WIRE_FIELD_MAP.json)、[原生 wire 负控](../../../evidence/system-audit-20261207-06bb/integration/wire-conformance/README.md)、[集成专项](../../../evidence/system-audit-20261207-06bb/integration/HEPTA_INTEGRATION_AUDIT.zh-CN.md)。

### 4.2 不得把局部 NotFound 提升为重新执行权限

若节点 A 已接收操作，ACK 丢失，节点 B 尚未收到，该节点返回 stored_exact=false 并不能证明全局没有执行。新的 PoN adapter 若把它译成通用 provider 合约中的 ProvenAbsent，就可能重复执行副作用。

当前 Agentd 将 NotFound／Unknown 保持 Indeterminate 的边界是正确的。通用 TaskFlow driver 在另一份明确 provider 合约下存在 NotFound→ProvenAbsent 映射；新接线必须证明该合约成立，不能偷用这个枚举名称。应继续查询原 effect_key 和精确原 packet，保留 Unknown，直到原 owner 的权威状态足以解歧。链重组也不能删除本地执行历史。

### 4.3 已修复 selection 的身份关联遗漏

原 qualification reader 在总体和逐阶段检查中遗漏 selection 的 manifest／bundle 绑定。UPDATE 与 NO_UPDATE 都可以出现 selection 指向另一模型或 null，而后续 load／next_task 指向声明模型，旧 reader 仍报告 selection 一致。

本轮在两个既有检查集合加入 selection，覆盖两种 decision×两种 identity×两种错误值的 8 个反例；原代码全失败，修复后相关 95 tests 通过。整体 reader 原先始终 HOLD_NO_GO，故这是实质的诊断／证据关联缺陷，不能称为已经成功越权激活或付款。修复没有更改权限、wire schema 或生产资格。

### 4.4 真学习与正常 NoUpdate 都必须保留

最新 owned-target 证据确有真实 worker 启动、Node/M12 begin、一次执行栅栏、target 自身的 complete 和 crash recovery；原始日志复核支持这些结论。正常 score +1 来自 synthetic declared labels，不能证明未来效用；M12 的 record_costs／complete／bind_delivery／payment 仍未贯通。历史另一个 candidate 下一任务答错的记录也必须保留。

Hepta main 的评价契约要求至少三个分别固定身份的快照、两个未来日历窗口，并预先冻结控制组、数据／任务、预算、样本数、停止及多重比较规则。不同快照不等于独立操作者，不能用历史重放、已暴露标签或同一操作者的多个 key 填补评价独立性。正确结果可以是 NoUpdate 或 Retain。安全、遗忘、后门和实际用户任务收益应与数学执行正确性分别评价。

建议的层次是：局部 Neuron 推理、预取、缓存、有界统计和候选生成快速进行；Cell 候选和跨任务评价在中间周期进行；公共版本发布、基座／拓扑／协议升级在更慢、明确授权的周期进行。同一 run 的 objective 和 artifact 快照不可原地更换；学得的参数／拓扑切换须进入新的已授权 next-snapshot。Chain 适合异步的公共承诺、可审计结算和发布资格，不能要求每个 token 或 Neuron tick 同步等待全球共识。

## 5. Throughput：现有证据、瓶颈和合理改进

### 5.1 必须使用四种不同分母

| 指标 | 应测量的完成事件 | 不能替代它的数字 |
| --- | --- | --- |
| 链业务吞吐 | 唯一交易在完整验证、指定确认策略与 drain 完成后的成功量／总时间 | executor microbenchmark、提交 ACK、配置的 block size／spacing |
| 有效学习吞吐 | 采用并在独立后续任务产生净收益的更新／全部时间与资源 | mining FLOPs、训练步数、synthetic score、签名数 |
| 权重 goodput | 完整校验且可供目标 loader 使用的有效字节／完整获取时间 | socket bytes、缓存目录存在、只取一个 tensor |
| 推理性能 | 指定模型／任务、cold/warm 条件下的 TTFT、吞吐和尾延迟 | BT 传输速率或区块 TPS |

### 5.2 现有系统级压力证据仍有失败

main 的必需 CI run 43729710156 为 failure：protocol-contract、x64 和 arm64 的 cross-arch-cost 失败；Rust shards、repository-truth、fuzz 等有成功。日志中原生准备成功，实际 from-zero 服务 gate 失败，不能误报为“代码编译不通过”，也不能用 Rust tests 成功覆盖服务失败。

仓库性能文档保留了不同源版本的 0/3 诚实确认失败；较后的 df6 活动在原 30 秒窗口内仅完成 2/3，第三次实际完成在 32.613 秒，仍失败；其 hostile 各组 0/3。另一个原始固定门槛是 4 秒、16 hostile workers、0.25 CPU core、2 GiB，两套活动不可合并为一个实验。

完整 history 遍历 O(H)、完整 State 重编码 O(K)、真实共享 sponsor／nonce／release／funding 冲突和单一持久化 owner 仍是实质因素。缓存纯函数、减少重复编码有价值，但并不自动改变这些渐近成本。

来源：[CI 原始运行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156)、[CI 读取记录](../../../evidence/system-audit-20261207-06bb/main-ci-observation.json)、[性能验收文档](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md)。

### 5.3 本轮补齐了原多节点比较缺少的对照

原记录将 blocking W64 和两 peer nonblocking W64 相比，无法把所有提升归因于节点数。本轮新增单 peer nonblocking W64，使用相同实现、同一完整验证终点、相同资源 owner 与原截止，预注册两种尺寸×三种模式×两种源端计费模式×三次重复，共 36 行。

慢握手修复后，最终 HOL-v2 活动的 32 MiB 中位数如下。它的 36 行与前两次各 36 行活动分别保留，未合并样本：

| 源端计费 | 单 peer blocking W64 | 单 peer nonblocking W64 | 双 peer nonblocking W64 |
| --- | ---: | ---: | ---: |
| off | 26.030 MiB/s | 25.111 MiB/s | 41.792 MiB/s |
| on | 25.688 MiB/s | 25.594 MiB/s | 42.254 MiB/s |

这支持该活动特定同机、配置 20 ms RTT 的条件下，双 peer 相对同路径单 peer 取得约 1.66／1.65 倍 goodput。它也增加成本：源端 CPU 中位数分别由 138.37→185.71 ms、139.21→186.36 ms；包含同机 client、proxy、source 的过程 CPU 约由 350→394 ms。三次重复不足以估计 p99 或统计显著性，源端页缓存 warm／未明确，目标 SQLite 每次新建。两个源持有完整副本，结果不证明部分 Cell 分布式保管、WAN、真实完整模型冷加载或链 TPS。

首轮 32 MiB 的 blocking／单 peer nonblocking／双 peer nonblocking 中位数仍保留为 off=22.833／22.834／30.163 MiB/s、on=22.858／21.430／30.904 MiB/s；其中单 peer 有明显尾降。第二轮只修正 observer 元数据，第三轮加入 HOL 修复，各轮源码和环境状态不同，不能用跨轮数值相减来估算某项修复的因果收益，也不与旧 48 行实验混算。第三轮 attempt01 的外层收据封装出错，即使留下 native 输出也不计为合格终态；attempt02 重新建立独立原始 owner 后完成，原失败完整保留。

![最终活动的全部样本、范围与中位数](../../../evidence/system-audit-20261207-06bb/figures/verified-weight-goodput-v2.png)

图表由[固定原始 36 行](../../../evidence/system-audit-20261207-06bb/storage/hol-v2/hol-matched-io-attempt02.stdout.jsonl)重算，SHA-256 为 783d8ea8b915418949e99339f2bcda5e3a17d4ff834f48f9602efac2ea13f9d2；[分析](../../../evidence/system-audit-20261207-06bb/storage/analyses/hol-v2.json)和[制图脚本](../../../evidence/system-audit-20261207-06bb/figures/plot_goodput.py)可复核。完整存储证据有 167 个带 hash 的材料，原锁下 1,051 项 DA all-target/all-feature tests、17 项独立 doctests、strict Clippy 与格式检查通过；这些是组件源／旧锁的证据，后续 serde_json 升级后的整合验收单独记录。

理论上，仅在带宽和服务都充足时，W 个 16 KiB 请求的在途窗口具有 W×16 KiB／RTT 的条件性上界。20 ms 下 W=1／8／64 分别约 0.781／6.25／50 MiB/s；这只是窗口算术，不是实测 WAN 能力。多 peer 也不能超过客户端链路、磁盘、验真、最终组装及实际 loader 的瓶颈。

### 5.4 应先改实测瓶颈，再研究新的排序结构

本轮已经对原 setup 阻塞给出真实 TCP 红绿：相同的 300 ms 原始请求和全局截止下，旧路径因另一个 peer 停在握手而超时；新的 Unix 单线程非阻塞 connect／handshake／metadata／data 状态机完成完整验证。新增测试还覆盖慢节点排在第一位、错误 identity／metadata／关联、partial frame／keepalive 不延长计时、17 字节发送上限、取消 latch 和 SO_ERROR。没有新建 session、扩大预算、增加后台线程或改 wire。两次独立代码审查没有发现阻断性问题，但这不是安全证明。非 Unix 仍保留原串行 setup；Linux 实测不认证所有 Unix 平台。坏 peer 仍可能耗尽共享 byte／frame 总额度，这次修复没有关闭公开服务的全局恶意负载 gate。

| 方向 | 可以借鉴什么 | 必须重新证明或测量什么 |
| --- | --- | --- |
| Bitcoin-NG | 将稀缺 leader election 与交易 microblock 分离 | 恶意 leader、切换／双签／fee、PQ microblock 认证；不解决 W1 验证成本 |
| Prism | proposer、交易传播和 voter chains 分工，流水线并行 | 原 PoW 抽样与网络假设是否适用于 W1；状态、数据和确认成本 |
| GHOSTDAG／DAG-KNIGHT | 利用并发块，减少高传播延迟下诚实工作浪费 | DAG 排序、传播／验证、DA、裁剪、重组与激励；不能把所有 DAG 混称同一安全模型 |
| Narwhal／Tusk、Mysticeti、Autobahn | 数据传播与排序分离、并发流水、故障后恢复 | 它们依赖 Byzantine committee 等条件；直接采用会改变当前 permissionless 工作竞争的信任模型 |
| DiLoCo／分层训练 | 多训练岛较低频同步，降低梯度通信 | 优化收敛、异质数据、恶意更新、验证与奖励；训练算法不是共识协议 |

一手来源：[Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism](https://arxiv.org/abs/1810.08092)、[GHOSTDAG](https://eprint.iacr.org/2018/104)、[DAG-KNIGHT](https://eprint.iacr.org/2022/1494)、[Narwhal/Tusk](https://arxiv.org/abs/2105.11827)、[Mysticeti](https://arxiv.org/abs/2310.14821)、[Autobahn](https://arxiv.org/abs/2401.10369)、[DiLoCo](https://arxiv.org/abs/2311.08105)。

任何论文的吞吐数字都不能移植成 Trillionnium 的预测。特别是，[2026 年修订的 GHOST 分析](https://eprint.iacr.org/2024/1830)表明 tie-breaking 与延迟条件会改变其安全区域；GHOST 与 GHOSTDAG 也不同。当前 serial／concurrent／reference-DAG fixture 不是上述协议的真实实现。

对近期工程更有直接价值的是：统一 owner 下的公平非阻塞网络调度；将权重数据移出链的同步关键路径；按真实冲突划分执行；安全的增量状态承诺和受限历史索引；复用已验证的精确内容且不缓存过期权限；在不松动原 gate 的条件下复测完整业务。只有当传播排序确为主瓶颈，再投入新的共识结构原型。

## 6. BT 式去中心化权重：可行，但需要完整的数据与版本协议

### 6.1 方向可行，且已有实现基础

可以使用内容寻址对象与 P2P 分发，让不同节点持有不同 Cell／chunk，网络联合提供某个完整版本。BEP52 提供 SHA-256 infohash、Merkle piece 验证和块请求；BEP5 提供位置发现。协议定位键、内容身份、发布权限和运行时选择必须分开。

a1ec973d 已保留与未修改 libtorrent 2.0.13 的双向真实传输和错误 torrent 拒绝，传输一个 8,388,860 字节的 synthetic tensor member。较旧 2.0.12 的尾块请求不兼容仍保留失败。不能再将其概括成“完全没有第三方互操作”；也不能把这个单 member、同一主机观察说成完整大模型或独立 swarm 验收。

来源：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[BEP5](https://www.bittorrent.org/beps/bep_0005.html)、[已保留互操作证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/evidence/bep52-libtorrent-interop-20261207-7dca/README.md)。

### 6.2 完整版本根必须绑定哪些内容

建议的不可变 version manifest 应绑定：模型 family、parent／base、所有 tensor 名称与 shape／dtype、量化定义、tokenizer、router、Cell／expert 依赖、adapter merge 规则、执行 ABI／环境、每个对象的完整 hash 与长度、发布签名、有效期／撤销上下文及对应评价。

一个节点按已授权版本解析完整依赖闭包，发现多个候选供应者，在原 deadline／CPU／字节预算内并行获取，逐块验证后写入不可变 cache，最终验证完整有序内容，再原子地形成可加载快照。加载时重新检查当前选择和 fresh FinalUse；canary 失败或版本被撤销时，只能由原 owner 以新 generation 重新选择当前仍获授权、完整验证的前代快照；没有合格前代则停用。旧字节验证成功不豁免当前撤销和 FinalUse，存储层也不自行 select／activate。不能把“下载完成”直接等同“允许执行”。

把各节点 Cell 集合做并集，仅在并集覆盖该版本全部必需依赖、各对象都匹配同一个版本闭包且允许组合时才足够。来自不同模型版本但同名的 Cell 不可任意拼装；文件去重、LoRA 参数重用与数学／行为兼容性是不同问题。

### 6.3 存储分发与分布式推理分别设计

用户无需依赖单一模型服务器是可达到的目标；但这不意味着一个 dense Transformer 的节点能仅加载任意一个 Cell 完成全部推理。常用 base／encoder／router 应持久驻留，热点 Cell 在 SSD／RAM／GPU 分级缓存，冷 Cell 按任务或层边界预取。缺少 S 字节、有效带宽为 B 时，传输时间至少有 S/B 量级，还要加发现、验证、排队与加载。

跨节点逐层执行则是另一份分布式推理协议，要面对激活传输、每 token 延迟、执行正确性、隐私和失效重算。[Petals](https://arxiv.org/abs/2209.01188)证明协同层托管值得研究，不证明 Byzantine 执行、共识安全或 Hepta 学习收益已经解决。共享 encoder／轻量 heads 可降低总权重，但当前 421M encoder、4096 Cells 或 zero-copy 等设想必须用实际模型和峰值内存验证。

### 6.4 当前容量与可用性的限制是实质 blocker

当前 TCM1 单对象上界是 64 GiB，但完整 release V2 的上界为 16 GiB、4,096 个 chunk 引用；不能用单对象上界宣传完整模型能力。现有 CTS1 支持 dense F32/F16/BF16，并未因此支持任意量化布局、完整 MoE 组合或动态 loader。

例如，假设模型有 70B 个参数且全部使用 BF16，仅原始参数约 140 GB（130 GiB）；即使理想化按每参数 4 bit 计算也约 35 GB（32.6 GiB），还没有计入元数据、比例因子和其他依赖。这些都大于当前完整 release 上界，且 4 bit 格式本身未由现有 dtype 支持。Cell 分拆可以优化驻留和传输，不能消除完整版本容量、执行兼容性和峰值内存验收；简单提高常数也不是解决方案。

当前 BEP5 客户端有界、IPv4、没有持久路由表和 announce；UDP／TCP 尝试共用原 owner。它是发现组成件，不是完整无许可存储网络。现有两供应者实验每个都事先持有完整 member，属于两个完整副本，未证明“每个节点只存不同 Cell”的部分驻留服务。

Merkle proof 证明拿到的字节与根一致，不能证明未来仍可取回。需要跨真正独立故障域的副本／纠删码、到期责任、不可预测真实读挑战、修复、续租、资金与退出策略。RS(6,4) 的六个不复制分片分到三个域，无法保证任意两个域同时损失后可恢复：任一幸存域都要有至少四个不同索引，至少需十二个物理索引放置。729 种有限分配枚举支持该条件性结论，不证明现实故障独立或长期托管已经存在。

抽样可用性的 (1-f)^s 漏检表达式同样需要独立、不可预测抽样和相应隐藏／eclipse 条件；不能当永久 availability 保证。任何节点想随时冷取全部版本，需要明确保留范围和持续付费者，不能由 token 铸造本身创造 GPU、磁盘和带宽。

源权限也需贯穿数据面。公开版本应先由原 owner 明确授权再发布；含私有经验的模型可能泄露训练信息，内容 hash 不消除这一风险。若某些 Cell 只允许特定消费者，应将加密内容、访问授权、密钥撤销和已下载副本无法“收回”的边界写进独立 profile，不能把公共磁力链接当成访问控制。链上元数据同样应只包含协议需要的最小信息。

## 7. 抗量子：已有真组件，尚非完整系统保证

### 7.1 必须按用途审核

| 用途 | 当前事实 | 判断 |
| --- | --- | --- |
| 原生 PQ 签名 | 真正 ML-DSA-65；CPQ1 有 65／87 候选 | 组件成立；并非所有有效入口已迁移 |
| 传输 | TLS1.3、X25519MLKEM768、ML-DSA 身份、AES-256-GCM/SHA384 配置 | 有真实混合传输保护；仍可承载经典应用授权 |
| 普通开发账户／部分广告／证书 reader | Ed25519 路径仍存在 | 不能作为全链 PQ 路径 |
| Hepta 跨仓选择与执行 | provider contract、artifact selection、FinalUse 仍有 Ed25519 | Chain 内部 PQ 不会自动升级 Hepta owner |
| PNW1／旧内容承诺 | SHA-256，多种用途 | 必须逐用途和寿命分析；不能只看输出长度 |
| 强内容候选 | TCV2 对实际 chunk／payload 用 SHA-512；旧 SHA-256 校验保留 | 比只 hash 旧摘要更强；所有调用者的强制迁移仍需证明 |
| RISC Zero 研究 profile | 历史 3.0.6 profile 已被 current-use 策略撤销；approved_current 为空 | 不能把旧证明当现行批准；不等于原生 PNW1 已被攻破 |

NIST [FIPS204](https://csrc.nist.gov/pubs/fips/204/final)、[FIPS203](https://csrc.nist.gov/pubs/fips/203/final)分别规范 ML-DSA 和 ML-KEM；它们仍依赖算法、实现、随机数、密钥、side channel 与协议组合条件。SLH-DSA 可作为另一个信任根设计选项，但也需承担签名体积与吞吐代价，不能靠多放一个算法名完成升级。

SHA-256 的理想量子原像搜索常以 2^128 级 oracle query 讨论；通用碰撞攻击的 query 指数可为约 256/3，且有不同的空间／时间条件。因此“SHA-256 等于全系统 128-bit PQ”不是一个完整结论。[BHT 原始研究](https://arxiv.org/abs/quant-ph/9705002)描述了这种差异。也不能把这些 oracle 计数直接称为现实量子设备的攻破时间。

BEP52 的 20 字节 DHT／握手身份是 SHA-256 前缀，并不是本实现启用了 SHA-1。该前缀只能定位；完整 metadata hash 与独立内容／授权 pin 仍必须验证。TCV1 仅在旧 SHA-256 摘要外包 SHA-512，不会自动升级内部 payload 绑定；TCV2 已有对实际字节的 SHA-512 路径，需要审查真正调用者。

来源：[密码学实际使用表](../../../evidence/system-audit-20261207-06bb/consensus/CRYPTOGRAPHIC_USE_TABLE.md)、[main／候选逐文件差异](../../../evidence/system-audit-20261207-06bb/crypto-candidate-comparison.json)。

### 7.2 上游证明依赖和实际算法必须分开

官方 [GHSA-g6qg-9j8p-7j87](https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87)针对具体 Groth16 wrapper／recursion 的输出 limb 欠约束，使不同 ReceiptClaim 可能被接受。受影响 zkvm <3.1.0；修复涉及电路、control identity、receipts 及 Groth16 setup／verifying key 重生成。不能只修改 SDK 版本字符串，也不能泛化为所有 hash-based STARK 理论被攻破。

Groth16 的椭圆曲线配对承诺本身也不能当作 PQ；“透明 STARK”是否能在 QROM 中组合，需要审查实际 Fiat–Shamir、FRI／哈希参数、递归和验证路径。当前原生 PNW1 是完整重放，必须与该研究 profile 分开报告。

本轮最初的上游 reader 被稀疏副本缺少旧 succinct.bin 阻断。随后按固定 main 的真实 Git blobs 补齐七个原文件，共 950,176 字节；23 个 pin 和 reader 的 25 个输入均逐项核对。原 14 项测试全部通过；默认诊断退出 0 并报告 KNOWN_AFFECTED_SELECTED_PROFILE，而 --require-current 退出 2，明确拒绝现行使用。这个复现 blocker 已关闭，但没有运行 zk prover／verifier 或实施漏洞利用，旧 profile 的四个迁移 blocker 和全部资格 false 仍保留。详见[原始前后结果](../../../evidence/system-audit-20261207-06bb/integration/proof-gate/README.md)。

最新候选已升级 curve25519-dalek 至 5.1.0，以处理 [RUSTSEC-2026-0620](https://rustsec.org/advisories/RUSTSEC-2026-0620.html)所述 AVX-512 backend 算术问题；这不能倒算成旧 main 已修复，也不能把该公告扩张为所有后端或已证明签名伪造。构建参数和实际 backend 决定适用性。

### 7.3 本轮依赖修复与真实的 JSON 兼容边界

12 月 7 日发布的官方 [RUSTSEC-2026-0649](https://rustsec.org/advisories/RUSTSEC-2026-0649.html) 和 [RUSTSEC-2026-0650](https://rustsec.org/advisories/RUSTSEC-2026-0650.html) 分别涉及 RawValue 验证绕过与递归深度限制绕过；修复版本是 serde_json ≥1.0.157。a1ec 的 native／fuzz 锁均为 1.0.149。当前实际解析的两张图没有启用 raw_value，因此这首先是锁版本命中，不能单凭公告说本项目已存在可达的远程利用。

本轮由原 Cargo 解析器更新到 1.0.157，native 188 个 package、fuzz 155 个 package 的数量保持不变；只有 serde_json 的版本和 checksum 以及 fuzz exact pin 改动，其他包记录、依赖边未变。对同一官方 RustSec DB 的升级后扫描无漏洞／warning，原命中与下载超时留存。原 cargo-deny 的完整 advisories／licenses／bans／sources gate 仍需独立执行，不能用 cargo-audit 的结果替代。

依赖兼容不能只看版本。固定 43 输入、原 Account／ResponseAuthority 类型与原锁其余依赖的 149／157 对照中，default feature 的 344 项观察相同；arbitrary_precision 下有 10 项差异：7 项来自 -0 表示及其 Value 路径，3 项来自 Value→Value 对大数／小数表示的处理。包括原 Account::deserialize(&Value) 对 balance=-0 从接受为 0 变成拒绝。旧版本生成的 43 份 canonical 输出均可由新版读取；重放这些旧 canonical 字节时，所测直接 state、response preimage 和 typed-envelope 字节一致。原始 -0 直接输入的三种字节则不同，不能据此声称所有合法 JSON 或所有中间表示都兼容。本次是原类型的 codec 观测，没有实际生成或验证签名。

真实 Cargo feature 图中，包含 dev-dependencies 的 workspace all-features 启用 arbitrary_precision；排除 dev 时是 default/std，两者均未启用 raw_value。最终 binary／example 的实际 feature 指纹仍按完整构建核对。该差异必须留在版本迁移与协议输入边界审查中，不能通过修改预期来使测试假装等价。本轮没有授权生产滚动升级或混版本网络。

边界还需精确到调用路径：LEDGER_WIRE 只允许 bounded integers，M06 在编码前检查整数范围，因此 10^40、1e-6、1e-7 三种中转差异不属于其合法 ledger 数字语法。旧 Account helper 从已解析 Value 接受 -0，是解析容错；旧持久化读回要求原字节等于重新编码，原始 -0 与 0 不等，不能据此称旧库正式接受过 -0 存储。签名 ResponseAuthority 的直接 typed 编码不经过 Value→Value。但 157 在 arbitrary_precision 下保留 -0，泛型 Value 的重新序列化相等检查可能表现不同，仍须由实际字段语法、根验证和构建 feature 控制；这份有限对照没有证明所有入口或混版本二进制一致。

14 个现有精确 source-reference 文件只更新审阅过的当前 lock／派生 hash／字节数和一条 review note。独立复核确认 JSON 的资格、未知值、预算、历史和 frozen 引用不变；5 个 Python 文件反向替换精确常量后全文与 AST 均等于基线。它改变的是被允许的精确源码身份，判定逻辑没有放宽。[复核说明](../../../evidence/system-audit-20261207-06bb/local/dependency-pin-review/REVIEW.zh-CN.md)保留了这一差别，后续 current-corpus 重绑和完整 guard 验收另行核对。

来源：[完整供应链补审与前后原始扫描](../../../evidence/system-audit-20261207-06bb/supply-chain/SUPPLY_CHAIN_AUDIT.md)、[JSON 实际差异、原调用路径与全部控制](../../../evidence/system-audit-20261207-06bb/supply-chain/JSON_COMPATIBILITY.md)。官方 index 的另一次完整读取覆盖六图并集的 153 个 crate 名、167 个精确版本，全部找到、checksum 相同、零 yanked；它单列了之前原生在线检查超时，未用后者的空 warnings 假称成功。

### 7.4 合格的 PQ 交付内容

需要给每个真实效力入口列出算法、参数、规范完整消息、可信 key pin、owner generation、sequence、expiry、撤销与恢复语义；旧账户迁移必须防降级及经典 OR 验签回退；链、Hepta 和权重发布一起分析。再固定使用寿命、查询／签名／多目标数量和组合失效预算，保留未知项。

当前 lifetime bound 为 null、覆盖为 false、whole_chain qualification 为 false，是符合证据的状态。不能靠把 flag 改 true、提高 hash 宽度或一次 PQ TLS 握手关闭该 blocker。PoN 的量子资源／DAA 安全也不由签名方案代为证明。

PQ 与吞吐的组合设计也应落到具体字节。本仓库的 [CPQ1 参数](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a1ec973d8be0927f2ad3ee877074f67cc8e27770/trillionnium/crates/trnm-crypto-primitives/src/pq_candidate.rs)中，ML-DSA-65 公钥为 1,952 字节、签名为 3,309 字节。因而适合对完整版本根和明确批次做规范签名，再以强内容承诺验证各 chunk，避免为每个下载块重复携带完整公钥与授权签名。批处理仍须验全体成员，并给不同 owner 保留各自责任；缓存可复用精确不可变内容的数学验证，当前选择、撤销、generation 和 fresh FinalUse 必须重新确认。这里是架构建议，不是新增聚合签名功能；当前 ML-DSA 也不能直接当作 BLS 聚合签名替代品。

## 8. 应保留、重构和限制的架构

### 应保留

规范编码与拒绝顺序；私有 verified 类型；完整上下文绑定；精确整数和确定性执行；nonce／escrow 守恒；MVCC 的真实冲突语义；durable outbox／Unknown reconciliation；不随 reorg 回退的本地效果历史；内容寻址与完整有序读回；原资源 owner 的失败计费、绝对 deadline 和取消；NoUpdate、canary 与 rollback；主线真实的 HOLD 和失败记录。

### 应重构或接通

1. **工作、学习、排序、数据四条路径解耦。** W1 实验关系只提供其明确证明的工作事实；真实训练／独立评价决定模型是否可采用；链决定承诺和结算的顺序／资格；P2P 提供版本内容。任何一条成功不得自动提升另三条。
2. **接通已有 owner。** 当前 Hepta source、artifact、evaluation、operation、FinalUse 为各自事实负责；Node 持久化、M12 和 Cell store 沿原入口组合，避免新建平行 registry／trainer／effect ledger。
3. **最小链上状态。** 记录必要的根、版本、任务／评价承诺、押金责任、采用和结算；不让全部权重和每次推理中间状态进入所有全节点的同步路径。
4. **真正的全局资源服务。** local owner 继续非 clone、不可续杯；增加服务级并发、队列公平、持久累计和真实成本边界。连接与 data phase 在同一 owner 下非阻塞调度。
5. **生命周期和恢复一起设计。** 冷同步、DA 修复、深重组、版本撤销、密钥迁移、客户端选择和外部副作用必须有一致的当前性规则，不能事后用管理员 checkpoint 掩盖普通协议不能恢复。

下图是建议的职责分解，不是当前已经接通的产品拓扑：

~~~mermaid
flowchart TD
    A["Hepta 来源与原操作 owner"] --> B["训练候选与独立评价"]
    B --> C["不可变版本与内容承诺"]
    C --> D["P2P 保管、获取与修复"]
    C --> E["链排序、责任与结算"]
    D --> F["本地完整校验与 safe loader"]
    E --> F
    G["当前选择与 fresh FinalUse"] --> F
    F --> H["实际下一任务与 canary"]
    H --> B
    E --> I["重组与资格撤销"]
    I --> G
~~~

模型进化、软件升级、共识规则升级属于不同权限。模型性能变好不能自动升级共识；链确认不能授权任意工具；Neuron 自适应也不能在正在运行的快照里随意替换拓扑。上述设计可以减少同步负担，但仍须以原 PN1–PN5 验收事实证明其有效。

## 9. blocker 的关闭条件与工作顺序

下表直接映射现有 PN1–PN5，不以待办数量代替安全证明。对一个缺陷的有限关闭，不会自动关闭其上级系统资格。

| 优先级／原工作线 | 具体交付与验收条件 | 当前状态 |
| --- | --- | --- |
| 即时工程 | selection identity 的 8 个反例；原总体 HOLD 不变；相关真实 tests | 已修复并验证 |
| 即时工程／PN3-PN5 Cell | 已准入供应者在原连接预算内完成；第二 peer 不拨号；同 owner 冷重试不能续杯 | 已有 native 红绿与最小修复 |
| 即时工程／PN3-PN5 Cell | slow setup 不阻塞已就绪 peer；原全局／请求 deadline、取消、bytes／frames／metadata pin 全保留 | 原 300 ms 反例有真实红绿；修复源／原锁下 1,051 项 DA tests 通过；新锁整合验收另记 |
| 即时工程／供应链 | 固定 serde_json 原图更新、官方公告复核、合法输入与原消息字节对照、完整原 gate | 原版本命中已更新；保留 arbitrary_precision 的真实语义差异与 feature 适用边界，不转移旧构建资格 |
| 即时工程 | 原生测试的临时目录／并发 2×2 对照与真实系统调用 | 已定位当前 /tmp 用户配额 EDQUOT；同二进制独立 home TMPDIR 默认并发 117 PASS；原始 4 个历史失败没有 syscall，不能伪称逐个证明了 errno |
| PN1 | 合法工作成本包络、无效接收负载、联合 DAA／网络／确认安全，13 项义务 | OPEN；需要研究证明和原资源真实压力 |
| PN2 | 随账户、工作集和历史增长的完整确认、固定 W 下状态访问、冷启动／深重组恢复 | 原业务 gate 未通过；局部优化不抵消失败 |
| PN3 | 当前主线真实 owner 接线、冻结 wire、正确 Unknown 语义、实际 train→select/NoUpdate→load→next task | OPEN；现有例子不能冒充普通产品入口 |
| PN3 | 独立评价、未来窗口、收益／安全／遗忘、全成本与未采用结果 | OPEN；历史／synthetic replay 无法补造未来事实 |
| PN4 | 真实资金、保管责任、到期／修复、拒绝与退出、支付守恒 | OPEN；测试币和多 key 不证明经济持续性 |
| PN5 | 至少三个独立操作者、72 小时最低的冻结 WAN／故障活动，逐 cohort 尾延迟、诚实完成、冷恢复 | OPEN；两云同控制者不满足独立性 |
| 全程 PQ | 跨链与 Hepta 所有效力入口迁移、实际参数／QROM 映射、撤销恢复和寿命组合 | OPEN；局部 PQ 组件不构成全链证书 |
| HIA | 9 个当前 blocking gates、真实 Node 集成、差分和恢复、退休证据 | OPEN；保留现有 Rust 运行与参考实现 |

合理推进顺序是先固定当前源码／接口／接受事件，关闭确定的工程反例并保留失败；并行研究 work／DAA 条件与服务资源模型；再运行不松门槛的完整业务与模型冷加载实验；最后以真实独立操作者和未来数据补齐不能在本地合成的证据。安全研究若得到反例，应修订或替换相应协议后重新验收，不能持续加文档来稀释同一阻断点。

“全部闭合”必须意味着表中每项都有原条件下的可复核证据。持续推导与实验可以消除实现错误、收窄未知和否定错误方案；不能保证一个尚缺关键假设的研究协议一定存在预期证明。

### 9.1 完整 checkout 暴露的失败、修复归责和重验范围

第一版整合实现冻结为 `34890752f3a6ca87af7b3f571e6143dec72ff093`。专属完整 checkout 逐文件核对 45,817 个 tracked files、4,062,809,456 字节和 tree `d92dc96949a26191337f7ab58e2c05f6655afc8f`；因此下面的原 lane 结果不依赖本地稀疏工作树的缺文件推测。使用原 Rust 1.95、cargo-deny 0.20.2、OpenSSL 3.5.9 和所需私人 Python 环境，没有在普通运行主机伪造 `GITHUB_ACTIONS`。[固定源及原始完整门禁证据](../../../evidence/system-audit-20261207-06bb/full-gates-34890752/MANIFEST.json)。

| 检查 | 第一版固定源码上的实际结果 | 解释 |
| --- | --- | --- |
| 原 repository-truth 整条 lane | FAIL；此前多组原 tests 已过，生命周期组 58 项中 1 ERROR；后续步骤未执行 | Cell export 当前 pin 已过期；不能把之前通过的组当整条 lane 通过 |
| 原 Rust 整条 lane | 原 fmt 和两张 Cargo 图的 cargo-deny PASS；workspace 编译后 checkpoint-store 的 35 tests 中 8 FAIL | 我方 wrapper 的长 TMPDIR 导致 `path must be shorter than SUN_LEN` 及随后 socket 未出现；不是已证明的 8 个产品缺陷，后续原步骤尚未执行 |
| 原 current／frozen corpus，独立运行 | 18／113 个具名控制分别全部 PASS；reader 正确输出 HOLD | 原元数据范围验证；不是 GitHub 540／600 秒 hosted wrapper 或系统 PQ 认证 |
| source-integrity／provider-CI／from-zero-CI 控制，独立运行 | 分别 43／9／89 项 PASS | 检查边界和负控；不替代真实 hosted lease／业务执行 |
| 原全库 JSON／TOML 扫描 | 16,331 JSON、123 TOML 中定位一个 0 字节 `.stdout.json` | 历史失败的空输出被误命名；必须保留失败字节，只修正归档扩展名 |

**修复归责需要分开。** `a1ec973d` 原有的 Cell／Node-lib export 字节变化没有传播到部分 current map，本轮用旧源码与未修改的旧 reader 实际重放了原拒绝；这部分是继承的阻断。第一版审计提交更新 serde_json 相关叶子 pin 后，没有补齐 hash-use、root-dependency、joint-consensus、STARK 的 aggregate 常量以及 workflow proof descriptor，**这部分是本轮自己引入的传播遗漏**。两类原失败都保留，不能将后一类归咎于项目原作者。[旧基线拒绝与修复收据](../../../evidence/system-audit-20261207-06bb/local/lifetime-correspondence-fix/baseline-refusal.json)、[逐项传播记录](../../../evidence/system-audit-20261207-06bb/local/lifetime-correspondence-fix/remaining-repair.json)。

修复只重绑已经审阅的 21／31／46／23 文件 current correspondence、派生快照常量和原正向断言；19 个 hash-use 的语义清单、各 route、原安全未知和资格字段不变。workflow 的 proof descriptor 从真实未变的 22 个 source inputs 和 upstream bytes 重建，唯一 descriptor 字段差异为 mapping-contract identity；原旧 descriptor 加入已有 wrong-candidate 负控。它仍报告 `PROFILE_BOUND_UPSTREAM_REVOKED_HOLD`，不恢复被撤销的上游证明资格。[两个完整 descriptor 对照](../../../evidence/system-audit-20261207-06bb/local/lifetime-correspondence-fix/descriptor-comparison.json)。

修复后的原 lifetime-budget 58、lifetime-current 25、root-dependency 52、joint-consensus 35、lifetime-composition 60、hash-use 33 项在本地分别通过。root-dependency 首次重跑仍有一个过期正向 literal，失败记录保留，补齐后另存通过记录。STARK 独立投影审阅保留了原拒绝以及修正后 28 个 route／13 个 sampling 控制通过；这些结果仍需由下一冻结源码的原完整 lane 组合验证，不能相加成不重叠的独立测试总数。[原局部执行收据](../../../evidence/system-audit-20261207-06bb/local/pin-repair-tests/06-test_pq_root_dependency_register.json)、[STARK 的允许变更与原红绿](../../../evidence/system-audit-20261207-06bb/w1-route-review/REVIEW.zh-CN.md)。

旧诊断的空输出保持同一个 Git blob，仅将 `.stdout.json` 归档为 `.stdout`，历史 collector、失败 receipt、stderr 和 metadata 不改。编译 warning 另以一个与其他入口一致的 public example module、两个具名 crate-private helper 的精确 `dead_code` 原因处理；没有移除测试、改变函数体、加全局 lint 豁免或扩大 helper 权限。原完整 Rust lane 尚未执行到 Clippy，因此该预审不冒充一次 terminal Clippy 红绿。[空日志映射](../../../evidence/system-audit-20261207-06bb/local/empty-json-log-repair/rename-receipt.json)、[共享示例审阅](../../../evidence/system-audit-20261207-06bb/shared-example-warning-review/REVIEW.zh-CN.md)。

下一冻结提交必须在短私有 TMPDIR 下重跑原完整 Rust／repository-truth 门禁，并单独绑定最终 ELF 的第三方互操作。真实 GitHub runner 所需的原 lease／systemd 边界也必须在真实 runner 验证；普通 runtime 的组件 PASS 不授予该资格。上述要求不会通过延长原 operation deadline、减少 tests、刷新 owner 预算或改 HOLD 来满足。

## 10. 可复核材料

- [本轮证据索引与范围](../../../evidence/system-audit-20261207-06bb/README.md)
- [固定源码与模块登记](../../../evidence/system-audit-20261207-06bb/source-snapshot.json)
- [PoN 专项与未解证明义务](../../../evidence/system-audit-20261207-06bb/consensus/CONSENSUS_SECURITY_AUDIT.md)
- [密码学实际用途](../../../evidence/system-audit-20261207-06bb/consensus/CRYPTOGRAPHIC_USE_TABLE.md)
- [Hepta 集成、未来收益、HIA 与原 owner](../../../evidence/system-audit-20261207-06bb/integration/HEPTA_INTEGRATION_AUDIT.zh-CN.md)
- [两云原始执行收据](../../../evidence/system-audit-20261207-06bb/cloud/execution-receipts.json)
- [主线真实 CI 观察](../../../evidence/system-audit-20261207-06bb/main-ci-observation.json)
- [BT 修复、三次分开的性能活动及失败](../../../evidence/system-audit-20261207-06bb/storage/README.md)
- [最终活动的完整性能图](../../../evidence/system-audit-20261207-06bb/figures/verified-weight-goodput-v2.svg)
- [最新 HIA 固定增量独立审查](../../../evidence/system-audit-20261207-06bb/hia-latest-delta/HIA_DELTA_REVIEW.zh-CN.md)
- [第一冻结提交的完整源码与门禁原件](../../../evidence/system-audit-20261207-06bb/full-gates-34890752/MANIFEST.json)

报告中的实测值均有明确源码和作用范围；理论推导均列前提；架构建议均作为未来实现与验收要求。没有将文件存在、文档、测试数量、进程退出零或长时间占用计算资源等同于发布完成。
