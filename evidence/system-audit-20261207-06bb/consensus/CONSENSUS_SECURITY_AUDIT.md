# Trillionnium-Chain：PoN、密码学与抗量子专项审计

审计日期：2026-12-07（America/New_York）。本文件是主审计的专项证据稿。

## 1. 范围、版本与结论

主线固定为 `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。最初阅读的 `66963f7a` 是
其他会话的本地未发布donor，不能作为远端最新版本。主代理核对的远端最新BT候选为
`a1ec973d8be0927f2ad3ee877074f67cc8e27770`；已另行完成[六文件语义补审](LATEST_CRYPTO_DELTA_A1EC973D.md)。
此前密码学清单的27文件中21相同、6不同；完整验真和HOLD资格保留，新的noise framing、
BT parallel/source接口及Curve25519安全更新分别列明。本报告正文行号和本次main实验
仍固定主线，不能将其改写成candidate native执行结果。

结论：已实现了真实的实验性数学验证、工作量累计、难度与时间规则、开发网络应用和
若干真正的后量子签名／传输部件。尚不能据此认定 permissionless PoN 的计算安全、
公共服务可用性、完整 Hepta 自我演化或全链抗量子安全成立。最关键的缺口是工作原语
与廉价伪造的接收成本、有效工作率与 DAA 的联合安全论证、生产授权全路径，以及
独立节点上的真实后续任务增益。这些不是增加测试次数即可证明的命题。

仓库也明确保留这些边界，不能把它描述成一个已声称 production-ready 的上线系统。
下面的P0/P1是本专项对发布阻断优先级的判断；其中多项已被项目文档公开承认，
不能包装成本次新发现的生产环境漏洞。

配套的[密码学使用表](CRYPTOGRAPHIC_USE_TABLE.md)列出真实算法、调用路径和行号；
[PoN安全前提与反例](PON_SECURITY_ASSUMPTIONS.md)给出需要补齐的13项证明义务、
本次DAA重放和激励边界；[公开证据索引](PUBLIC_EVIDENCE_INDEX.md)区分原始历史证据
与本次新执行。三个文件与本报告共同构成本专项交付。

## 2. 已有源码的实质内容

### 2.1 PoN 实际是 Nakamoto 型工作竞争

`docs/protocol/pon-nakamoto-v1/CONSENSUS.md:9–20,67–89` 定义独立验证、最大累计
required-work 分叉选择和概率确认。`trillionnium/crates/trnm-pon-node/src/consensus.rs:141–223`
确有 512 位整数、非零 target 的精确 `floor(2^256/(T+1))`、branch-local retarget、
median-time 和 future-time 检查。它不按模型评分、节点数或质押投票计算 work。

难度候选参数为 N=16、间隔10秒、最近11个时间戳、四倍调整限制；它们是实验参数。
整数计算正确不能替代 common prefix、chain growth、chain quality 的安全证明。
该证明还需要明确有效攻击工作比例、传播延迟、验证排队、算力变化和可选任务成本。

### 2.2 W1 确实验证完整数学关系，但没有证明不可更便宜地计算

`WORK_PROFILE.md:18–94` 定义 q=4294967291、64×64矩阵、rank-8挑战噪声、固定49,188字节
证明。它验证 `C=AB` 和挑战相关的完整 tile transcript；这是一份全量重放证书，
不是一个已经获得密码学简洁性和安全认证的 SNARK/STARK。

`pon_work.rs:143–163` 的 `VerifiedWork` 字段私有。`checked_proof_statement` 在709行开始，
750行先做廉价 ticket；840行进入完整重放，870行比较 transcript，896行比较 product，
900行才构造 `VerifiedWork`。因此本次没有发现“仅通过 ticket 就被当成有效工作”的漏洞。

这项正面结论不能推出工作成本下界。源代码也有 prepared、low-rank、zero、paired等
合法实现；诚实实现的计时从来不是最便宜攻击策略的下界。

### 2.3 数学新鲜性、输出价值和学习增益是三个命题

固定 A、B 时，不同 header/nonce 的有效 transcript 不同，但 decoded product 恒为 AB。
`WORK_PROFILE.md:163–168` 已明确这一点。本次新实验也直接重现了它：四个不同 challenge
通过完整验证，四个不同 transcript，只对应一个 product digest。

所以不能把所有 mining FLOPs 计入新的训练贡献。应单列：唯一任务／输出、真正的新参数、
实际被采用的版本、未来独立任务增益、所有失败挖矿尝试、维护开销及所有验证者的重复计算。

固定AB重用本身**不证明免费有效区块，也不证明工作硬度已被破坏**。新的header/challenge
仍绑定新的完整transcript；prepared生产者允许摊销AB准备。真正需要审查的是这种摊销
是否已被安全和价值核算纳入，以及是否还存在更便宜的合法策略。四个有效proof的观察
只能反驳“每次挖矿都产生一个新有用输出”，不能被扩张为有效工作伪造。

## 3. 对抗性发现与发布阻断

### C-P0-01：廉价伪 transcript 可以迫使昂贵重放

已知设计缺口、此次重新执行确认；不是已成功伪造有效区块。

任意选择假的 t，然后尝试 `H(ticket,c,t)<=T`，不需要生成 W1 的挑战矩阵 transcript。
固定大小、字段、task、product均可保持合法；廉价过滤会通过。接收方需要做完整
transcript计算才能拒绝。`WORK_PROFILE.md:128–134` 和 `pon_work.rs:709–905` 均支持此结论。
接收端有有界队列／配额和缓存，这能限制本机损害，但缓存不会阻止持续生成新身份与新假证明。

本次 main 标量实验：8个从零假trace，13次hash试验，8次cheap-filter通过，8次完整
`TRANSCRIPT` 拒绝。随后准备的独立云脚本预注册16组，在两类任务、两种target上做同样实验。
本地预跑16/16全部命中上述边界，共348次hash试验。没有使用以前成功证明作为伪造前提。

这些计时是 Python oracle 的实施计时。原生 Rust 在 transcript失败后会跳过部分 product
correction，Python evaluate仍完成该部分；不可把 Python 比值作为Rust接收放大率，
更不能把它写成公共网络攻击带宽、TPS或最坏情况成本界。

闭合条件：保留完整数学验真，明确匿名／女巫攻击模型，在同一target与同一原始CPU、
内存、连接、worker、deadline预算下验证持续新身份的实际构造、完整接收和独立诚实确认。
若换简洁证明，必须为具体关系、参数、验证坏输入成本和整条证明链重新审计，不能把
“有一个证明正确执行的zkVM”当作“该工作难以被捷径计算”的证明。

### C-P0-02：有效工作、任务选择、DAA和量子挖矿尚无联合安全界

已有正确的 target/chainwork 算术，不等于当前W1每次成功具有一致不可规避成本。
有效攻击工作比例应计入准备、预处理、低秩／零结构、硬件、任务选择、废弃挑战和隐匿分叉。
显式signed-task-dev-v1的开发配置 `qualified-work-task-v1.json:54–70` 只有16个genesis demand
及一把公开DEV源身份；其bootstrap maintenance到height1000失效。这个fixture不是任意
长期网络的任务供给证明；不能误报为所有历史默认路径都在height1000停止，64行明确保留
历史默认genesis/tag12域的分离。

量子签名与量子挖矿也是不同问题。可逆执行、uncompute、加载、重启、难度变化和网络竞争
都必须入账。Bailey–Sattath的论文展示了特定量子时间戳／难度操纵结构：难度提高c倍，
经典累计work提高c倍，而理想Grover成本只提高约sqrt(c)。这不是本次已经实施的攻击，
也不是“近日量子机已经能破链”的结论；它说明不能从ML-DSA签名推出PoN量子安全。

闭合条件：先固定完整实验与策略族，给出条件性的经典和量子成本／成功概率论证，
将可允许的算法优势转为有效work假设，再对branch-local时间、难度、传播和确认做联合分析。
不能仅把work积分机械改成平方根；那会同时改变经典矿工的激励和原安全假设。

本次还取回了main保留的完整历史native archive，再用main reader对PNH1/PGH2各114份
完整PNW1重新验证。两者都得到普通分支height/work=65/130、压缩分支64/793；所有
parent-child时间戳严格递增，三次retarget的原始端点跨度都是正15秒、clamp后38秒。
五个针对性模型控制同时通过，覆盖单调压缩、冷恢复、条件量子计权和平方根计权。
这实证反驳“只加parent timestamp monotonicity便足以消除压缩计权行为”；没有测量
攻击者以更低物理成本获得这些有效块，不能声称已证明量子获利或CP/CG/CQ失效。

### C-P0-03：全链PQ安全尚未成立

已有真实实现：`pq_auth.rs:1–8,154–170` 用 RustCrypto FIPS204 ML-DSA-65；可选OpenSSL
仅是独立签名来源，没有失败后退回Ed25519的OR验签路径。`pq_profile_auth.rs` 有
ML-DSA65/87参数候选。`ingress/pq_network/tls/context.rs:143–150` 固定TLS1.3及
X25519MLKEM768；这是值得保留的部件。

但普通显式development CLI仍有Ed25519账户，PQ TLS也可以承载经典账户应用。
`ACCOUNT_AUTHORIZATION_DEVELOPMENT_BOUNDARY_20261110.md:17–29,84–95` 清楚区分二者。
`config/pon/pq128-lifetime-composition-current-v3.json:2,8,404` 的全局失效界为null、
覆盖证明false、全链PQ qualification false。本次执行其真实检查器，结果确为HOLD。

哈希必须按用途区分preimage、second-preimage、collision、multi-target与Fiat–Shamir。
SHA-256的理想量子preimage成本通常按平方根搜索讨论，不能把它的256位输出直接写成
全系统128位安全保证；通用量子collision查询复杂度和内存假设不同。NIST类别也不是
把每种算法统一折算成一个“全链bits”数字。更宽的hash不能自动解决错误授权或量子DAA。

闭合条件：所有效力路径——交易、任务、Cell发现、模型发布、治理／升级、恢复、旧账户
迁移、FinalUse、外部副作用——绑定真实当前密钥和独立撤销／单调前沿；建立每用途参数／
查询预算、寿命、组合误差与实现映射；必须独立审查，不能仅把unknown填0或把flags改true。

### C-P0-04：同一控制者的签名集合不能证明去中心化学习与增益

`public-evaluation-model-evolution-v5.json:27–28` 明示four controlled development keys。
多个签名可证明登记密钥作出了声明，不能证明其操作者互相独立、评估集未泄露或未来任务
变好。`qualified-work-task-v1.json` 的source attestation也不能证明真实需求、数据权利和
任务私密性。应持续保留NoUpdate／Retain，不能为挖矿或奖励强迫每代提升。

闭合条件：真实且互相独立的训练／评估／消费控制域，固定实际安装父版本，预注册新任务
窗口、控制组和所有失败，保留投毒／后门／遗忘反例、费用与因分叉产生的结算责任。
对已知source做预算归并能防该身份的拆分奖励，但不能无条件识别匿名账户的共同控制。

### C-P1-05：选中的旧RISC Zero研究profile已被上游撤销

`config/pon/w1-upstream-security-v1.json:40–46` 仍记录历史
`trnm-w1-risc0-3.0.6-poseidon2-join-v2`，当前批准profile列表为空。
上游GHSA-g6qg-9j8p-7j87（2026-11-11）的具体问题是Groth16 wrapper和recursion的
claim-digest limb欠约束：持有一个有效Groth16 receipt的攻击者可替换成其选择的非法
ReceiptClaim而被接受。受影响的zkvm版本是<3.1.0；recursion为<4.1.0，groth16为<3.0.6。
修复还包括重新生成电路、控制身份、receipt和Groth16 setup/verifying key，不能只改
SDK版本字符串。这不是“所有hash-based STARK理论已被破解”的证据。

当前原生PNW1是另一条完整重放路径，不能因Cargo.lock出现旧Groth16依赖就断言
生产PoN已经使用它。本次没有重现上游攻击对W1的完整利用。

检查器`w1_upstream_security.py:291–296`在源码层永久拒绝旧profile的current-use。
本次完整检查先被缺失历史`succinct.bin`阻断，因而不能声称它在真实历史证据上到达了
这个拒绝分支。其14项单测13通过、1项真实证据测试报错；原始失败已保留，不能减分母。
独立fixture的撤销、版本混装、假current布尔提升控制通过，但fixture不替代历史证明。

## 4. 实际执行证据

本地read-only main preflight `bash scripts/project-preflight.sh --audit` PASS，26 packages。
本地没有Rust工具链，故本专项没有重新构建或执行原生Rust测试；没有借用其他会话二进制。

| 执行 | 观察 | 能说明的范围 |
|---|---|---|
| main自建8-case fake-trace probe | 8 cheap-filter通过，8 full拒绝；保留源文件前后SHA | Python原始关系边界 |
| 同task四个fresh challenge | 4个trace，1个AB，完整验证 | 新鲜工作不等于新增输出 |
| `test_work_precheck` | 5/5 PASS | Python拒绝顺序／完整验真 |
| `test_native_consensus_reference_v1` | 13/13 PASS | native输入域的独立Python算术oracle；不是原生Node执行 |
| `pq_chain_claim_guard.py` | exit0，HOLD，whole_chain_pq=false | 正确保持资格不成立 |
| `pq_lifetime_composition.py` | exit0，HOLD，actual bound=null | 未把未知合成零风险 |
| `w1_upstream_security.py --require-current` | exit2，missing历史succinct.bin | 当前工作副本证据不完整；未完成历史验真 |
| `test_w1_upstream_security.py` | 13 PASS / 1 ERROR | 真实历史输入缺失，fixture不能替代 |
| cloud_probe.py本地预跑 | 16/16边界、348 hash试验、4 trace/1AB，2.67秒 | 为独立云provider准备同源码复现；尚不等于云端已执行 |
| 定向DAA/量子计权模型控制 | 5/5 PASS | parent单调并不消除压缩计权；条件模型不证明实际获利 |
| PNH1 retained DAA reader | 114份完整W1，4个改header full拒绝，12.09秒 | 本次Python重放历史字节，不是新native入块 |
| PGH2 retained DAA reader | 114份完整W1，5个改header full拒绝，11.18秒 | 另重算witness hash，不等于AAM1或M06验证 |
| DAA源与输入身份 | 12源文件、230输入文件前后哈希相同 | 固定所读字节，未认证物理host或完整构建 |

全部结果在`main-probe/`和`cloud-local-check/`，脚本创建新结果目录或独占创建result.json，
保留失败。云端脚本SHA256为`84ec304654f18038dad314258bd574bd58bcfba4c6eaf1563bd618aa70ce32b8`；
预注册SHA256为`425591455a49048ba2a0b34826e84235107b4843de9a8a48e9c4e6f13cdbe83d`。
这16组和先前8组使用不同清楚命名的挑战，不能把二者合并为一次预注册24组活动。
主代理随后已收集Kaggle和Colab执行；云端原始结果和最终逐字段比对由主报告收录，
本专项的本地预跑记录不会被改写成云端记录。

DAA复现位于`daa-replay/`。取回的原native archive是4,657,951字节，SHA256为
`6c33da56842862608e365acb7c69d72175538556a2a76b74254f7b0357de9c81`，标记原native执行源
`d23488c5f9b4a6696c3799b12f14b8af0a1b81fc`；本次reader源是上述main `59bd6ae`。
没有将原始观察日志当作本次原生执行，没有重放全部历史失败nonce，也没有测量WAN、
物理挖矿速率或量子设备。CP/CG/CQ和终身失败界仍为null，qualification仍为HOLD_NO_GO。

## 5. 架构决策与下一步

应保留：严格有界字节格式、完整私有checked类型、branch-local累计work、重组与不可逆
本地事实分离、角色／资源预算、显式PQ profile、source-pinned证据，以及work与模型价值
分别核算的架构原则。这个边界划分比把所有训练、评估、传播和执行放进一个共识循环更合理。

需要重构／替换的是不满足原始接受条件的具体瓶颈：W1公共验证路径、长历史／全状态热路径、
生产级身份／恢复组合、真实模型供应与独立验证。不能把这些缺口隐藏在更多文档和布尔门后面。

先用相同预算获得最便宜已实现合法工作和最便宜新伪造的成本剖面；同步冻结实际作用域与
理论假设。再把“有效交易goodput”“验证工作goodput”“独立可用模型bytes/s”“真正采用的
唯一贡献／增益”分开测试。大模型权重和训练安排在数据／计算面，热共识只提交必要且有界的
承诺和状态变化。任何新的succinct backend、DAG、BFT发布委员会或外部settlement方案
都需要显式改变信任／协议配置及独立接受，不能作为原PoN已闭合的替代声明。

## 6. 一手研究资料（需主代理重新open后用于聊天引文）

- Komargodski–Weinstein, *Proofs of Useful Work from Arbitrary Matrix Multiplication*,
  arXiv:2504.09971v4：该版本自己把最优安全归于猜想；不能把其渐近开销直接移植到64×64实现。
  https://arxiv.org/abs/2504.09971v4
- Garay–Kiayias–Leonardos, *Bitcoin Backbone with Chains of Variable Difficulty*：
  动态算力和变难度的安全需要明确额外条件。
  https://eprint.iacr.org/2016/1048
- Bailey–Sattath, *51% Attack via Difficulty Increase with a Small Quantum Miner*：
  量子搜索成本与累计work／时间戳的耦合。
  https://arxiv.org/abs/2403.08023
- NIST FIPS204、FIPS203、FIPS205：ML-DSA、ML-KEM、SLH-DSA分别承担不同职责。
  https://csrc.nist.gov/pubs/fips/204/final
  https://csrc.nist.gov/pubs/fips/203/final
  https://csrc.nist.gov/pubs/fips/205/final
- NIST IR8547 final（2026-10-27）：量子脆弱算法向标准化PQ算法迁移的最新标准参考。
  https://csrc.nist.gov/pubs/ir/8547/final
- Brassard–Høyer–Tapp：通用量子collision query与空间时间权衡。
  https://arxiv.org/abs/quant-ph/9705002
- Don–Fehr–Majenz–Schaffner：Fiat–Shamir QROM结论依赖具体协议假设，
  不是“使用hash即自动PQ”的定理。
  https://www.iacr.org/archive/crypto2019/116940247/116940247.pdf
- RISC Zero官方漏洞与修复：
  https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87

本专项没有将任何未证明命题改成已完成，没有变更生产配置、启用服务、替换实际共识或推送远端。
