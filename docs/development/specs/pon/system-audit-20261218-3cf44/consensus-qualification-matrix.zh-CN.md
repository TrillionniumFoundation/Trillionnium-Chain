# Trillionnium-Chain 当前资格矩阵与共识证明路线

审计基线：开发候选 `a5ddf8550c82248b027ba2ab20128adf86131e28`。这是供主报告整合的专项工作稿；源码结论针对固定 Git 提交，不将后续本地 Cell patch 算入原候选资格。

CI 快照时间：纽约时间 **2026-12-18 19:52:33**（UTC 2026-12-19 00:52:33）。父报告最新 API 快照列出该 head 的 39 个 run：**20 success、18 failure、1 cancelled**；原 pending 的 `trnm-required-baseline` run `50334032839` 已在 UTC 00:42:08 结束为 failure。这是该次 API 返回的 run 样本，不是模块通过率、项目完成比例或所有失败的根因分类。最新 `ci_refresh_20261218.json` 与早先快照都保留。

## 1. 完成度结论与证据口径

**当前候选具有大量实际原生实现、受控运行证据和研究契约，但尚未获得完整共识安全、开放网络及普通 Hepta 持续进化闭环的生产资格。** 不应给没有验收权重的“完成百分比”。18 个模块都登记了 `documented=true`、`has_native_component=true`、`has_executable_contract=true`，也全部保留 `native_product_integrated=false`、`independent_accepted=false`；每条 responsibility 的 `ordinary_product_entrypoint` 均为 null。[S1]

这些是资格声明，不能解释成“没有 Rust runtime”：代码存在实际 `make → W1 → admit/M06 → SQLite commit → activate → recovery/confirmation` 路径。相反，某个可执行组件或历史 PASS 也不能证明当前18模块的普通产品集成已经完成。`consensus-mainline.json` 仍将顶层 runtime/work-profile/public-testnet/release 资格留为 false/null，同时把现有 native application scope 明确描述为按 profile 选择的 ledger/model/evidence/recovery。[S2]

| 字段 | 可以说明什么 | 不可推导什么 |
|---|---|---|
| 已实现 | 固定提交有代码、真实入口、状态 owner 和错误路径 | 当前已运行或生产可用 |
| 当前已执行 | 精确 commit、命令、参数、工具、source interval 和实际结果 | source controls 代替 native suite；进程成功代替业务验收 |
| 历史证据 | 原 commit/tree 的实际记录，按原范围保留 | 将旧结果重标为 a5ddf855；selector 注册代替执行 |
| 仍开放 | 缺少的数学前提、工程入口、执行矩阵、独立验证或业务验收 | 通过计划、配置或修改布尔值关闭 |

### 当前直接观察到的执行证据

| 证据 | 实际观察 | 可授予范围 |
|---|---|---|
| PQ run `50334032681` / job `155268938018` | source-integrity、recorder、PQ integration/claim/surface controls、repository 成功；inventory exit 1，打印 task-lock portability identity mismatch | 前置命令确实执行；不能给后续 PQ native tests 授予 PASS |
| CPQ1 run `50334032974` / job `155268938202` | compiler、locked workspace/fuzz graph、content/graph vectors、hash-purpose、source/recorder、repository 成功；inventory exit 1 | 当前这些命令及 provider preparation 有证据；不证明后续 retained libraries/history/Clippy |
| 本专项只读核对 | 六个冻结 manifest 全 source identity、旧 FILES canonical shape/缺失路径、V5 23个 source pin 对照固定 Git blob | 静态来源诊断；没有运行 native node 或共识实验 |

CPQ1 所提供 job 日志没有打印内部 traceback；其相同 task-lock 原因来自父代理报告，不能说成该份 job 日志直接展示的异常。`ci_inventory_review.json` 保留该区别、原始日志 SHA-256、job/artifact 身份和完整 mismatch。[E1]

### 历史证据索引

已读取实际 manifest 的原身份与声明范围。以下均是历史域；即使其中 `all_commands_passed=true`，也不是当前 HEAD 的运行结果。模块表中的关联是证据族导航，不表示覆盖后来新增的全部 feature/test selector。[S1]

| 代号 | 原 implementation commit / 证据包 | 原范围与限制 |
|---|---|---|
| H1 | `8b87fee77ddee6a9778e8bebe880ba2627b05d5d` / `evidence/pon-v1/manifest.json` | revision1 work/ledger/model、loopback；另有原 input source `e7b36311fe5306bf63b7f88985801307e9e47d8c`；仅历史 |
| H3 | `242906bae4f281c738c60adbd2c053d2ded1eae5` / `evidence/pon-v3/manifest.json` | native/reference invariants、long history、work costs、同管理主体 hosts；非独立接受 |
| H4 | `30b85c34d1be404dcccd9f415286bb43b00f64ea` / `evidence/pon-v4/manifest.json` | block-scoped native comparison、同管理主体 binary parity；非 public TPS；ordinary Hepta/三代改善/物理断电/public-ready 均 false |
| HE | `50e158640d8278ca94dbecb6539dab96c6a9fb84` / `evidence/pon-evaluation-bundle-v1/manifest.json` | sealed evaluation/consent、实际 zero-adoption/reward；命令通过与没有模型改善并不矛盾 |
| HC | `ed4d95c3e558ad28b5f3132152704bdf77df5f49` / `evidence/pon-client-confirmation-v1/manifest.json` | regression、两种 receiver-verifying client backends；不重新证明模型效用、public network 或 full native node |
| HS | `fbe72b70f096d04290b8ef14ac95a4b32cdaf4fb` / `evidence/pon-native-session-v1/manifest.json` | native compute cache、incremental root、early precheck、controlled receiver confirmation；非 full node/public capacity |
| HN | `b34561d1ade376512a34fed3fd78938ed2431ecd` / `evidence/pon-native-node-v1/manifest.json` | native development consensus/storage/CLI、bounded batches；public node/未来效用/ordinary Hepta/独立接受未获资格 |

## 2. M00–M17 完成度矩阵

全部18行均“有技术文档、有 native component、有 executable contract；普通产品集成与 independent acceptance 未关闭”。模块名沿用 `docs/modules/`。责任和 remaining 来自固定 maturity manifest。[S1] [S3]

| 模块 | 实际实现 | 当前 a5ddf855 执行证据 | 历史原范围 | 主要开放条件 |
|---|---|---|---|---|
| M00 基础协议 | Rust/Python header/tx codec；版本化 canonical envelope、有界 ILF3 | CPQ1 content/graph vectors 成功；非完整 M00 suite | H1/H3/HN codec/native parity | 独立互通、生产升级；decode 不授予 admission/nonce/balance authority |
| M01 密码身份 | W1 完整 relation、scalar/limb 参考核、交易签名 | PQ source/claim/surface controls；后续 native tests 被阻断 | H1/H3/HN work/签名；其他 PQ 资格另列 | 全合法算法成本下界、跨硬件/量子标定、全系统密码边界 |
| M02 共识核心 | 原生 admit、parent target、严格更高累计 required work 的选择 | 所查 CI 不提供当前完整 consensus suite PASS | H3/HN 分叉/恢复/native parity | 13项联合证明、开放 peer 生命周期、完整验证容量 |
| M03 安全/效果边界 | native work attempt；effect entry/revoke reference owner | 本专项未确认当前完整执行 | H3/HN native owner；effect 各自受控域 | 实际 dispatch、外部 exactly-once/对账、撤回与 FinalUse；SQL 回滚不撤销物理效果 |
| M04 P2P | bounded frame、签名 request、durable outbox、受控 block/history 传输 | identity/surface/source controls 是前置证据，非 WAN | H3/HN 同管理主体/allowlisted；HC 接收验证 | 开放发现/gossip、保密、独立操作者、WAN 完整交付、开放身份公平 |
| M05 交易生命周期 | typed tx gates、本地 pool/status、reorg reconcile | 未确认当前完整 pool/node 执行 | HN；登记 local-mempool tests 不等于当前运行 | 自动外部事件、pool/miner 长期生命周期、公平服务和效果对账 |
| M06 执行 | Rust executor、branch deltas、可选 authenticated commitment、有界 integer evolution | CPQ1 vectors 不代替完整执行/重组 | H3/H4/HS/HN；后来 revision16 是新义务 | full-State/非账户扫描、完整 feature 组合、任意 Hepta topology、前瞻效用 |
| M07 存储 | SQLite namespace/staging、显式 authenticated backend、COW account | inventory 失败不是存储实现失败，也不证明通过 | H3/HS/HN 读写/恢复 | 全局增量成本、retained history、物理断电、部署迁移；旧默认/新 profile 分别验收 |
| M08 确认恢复 | reorg journal、recover/publish、epoch fences、depth+work 确认 | 未确认当前完整 native gate | H3/HC/HN process/reorg/receiver | 非 BFT finality；更深有效重组仍可能；物理断电、外部效果、lifetime risk |
| M09 数据可用性 | Cell/closure/version、内容寻址/分块验证、cache/transfer、BEP52 release owner | CPQ1 vectors；非 WAN/独立副本/整模型加载 | H1/HE 受控复制；后续 Cell 专项另列 | 独立 custody/failure domains、长期留存激励、完整 loader adoption；hash 不等于 availability |
| M10 贡献发布 | bounded intake/release/factor；显式 composition successor | source/codec checks 非公开市场成功 | H3/HN release/claim；V3/V4/ILF 各需原执行 | 任务来源、隐藏控制人、分解/复制不变归因、任意拓扑、普通 Hepta 安装 |
| M11 评估挑战 | 冻结 evaluation、bounded score 重算、complete-roster successor | 无本专项当前独立评估执行凭据 | HE sealed/zero adoption；controlled/retrospective 样本另有范围 | 前瞻独立效用、held-out/标签治理、evaluator 独立、可裁决争议、语义 novelty |
| M12 结算 | checked integer reward/escrow/refund/quota；新 generation HIA carriers | 所查后续 native library/history/Clippy 被 inventory 阻断 | H3/HN；当前 HIA scopes 要求专门同源矩阵 | 可持续资金、真实 GPU/服务交付、外部 payout、公平归因；token 非物理算力 |
| M13 同步迁移 | branch rebuild、incoming History、receiver cursor、cold recovery | 未确认当前完整 History/cold gate | HC/HN 原 receiver/replay | authenticated bootstrap/currentness、全保留分支恢复成本、独立 WAN |
| M14 客户端 | native state/confirmation query；纯 inference receipt/model组件 | 无普通 Hepta consumer 完整执行凭据 | HC/HS/HN confirmation；受控 receipt/infer | ordinary destination、撤回/授权/FinalUse、真实 provider delivery |
| M15 节点发布 | 开发 CLI、durable retry、受控 shutdown/child cleanup | API快照仍18failure/1cancelled；前置非 release-ready | HN CLI；HS/HC session/client | 开放 node 生命周期、完整feature/目标矩阵、密钥运维、physical reconciliation |
| M16 控制学习 | 受控 train candidate、compare-or-abstain | 无当前连续改善及真实新任务凭据 | H1/H3 model loop；HE 三次 no-update 是真实结果 | 多代前瞻改善、独立需求评估、常态采用、真实资源/效果闭环 |
| M17 证据安全 | contracts、source/claim guards、campaign readback/qualification | 两 job 多个 current controls 成功；inventory 保留拒绝 | 七类旧包与 qualification readers | 当前完整 CI/native matrix、外部独立审计；读取报告不重新运行实验/授予部署权 |

M08 技术规范名称含 Finality，不表示源码给出了不可逆 finality：实际 result 仍 `finalized=false`、`execution_authority=false`。[S4]

## 3. 十三项联合共识义务：全部 OPEN

### 3.1 来源映射与安全资格分别计数

独立静态核对：`joint-consensus-current-source-v5.json` 的23个SHA-256全匹配固定Git字节。原版/V1各有2个当前Cargo输入差异，V2/V3/V4各有1个Node Cargo差异；旧selector应保留来源拒绝。[S5]

V5仍为：13/13义务open、18/18环境参数null、`security_probability_calibrated=false`、`actual_lifetime_failure_bound=null`、`HOLD_NO_GO`、`listed-files-only-not-build-or-runtime-closure`。原历史native review anchor没有因此获得新运行资格。固定概率研究合同另有classical 8、quantum 8个成本点，全部unproved、上下界null，不能当成现行variable-target W1的已标定成本。[S5] [S6]

| 义务ID | 已有实现/材料 | 需要的实际闭合结果 | 状态 |
|---|---|---|---|
| native-to-model | 两套packet/owner、显式target/clock/work/confirmation、native fork mapping | PNH1/PNP1与PGH2/PNP2完整有效性、恢复、选择、观测到同一模型的精化，覆盖真实入口 | OPEN；pin不是证明 |
| time-target-credit | parent-ancestry DAA、MTP11、future-skew、checked512-bit credit | 时间可接受性、分支target变化、累计credit和真实调度时间的联合证明 | OPEN |
| all-legal-resource-cost | W1 verifier、多种合法producer/reference、成本契约 | 所有合法算法成本包络，含setup/reuse/failed/cancelled/unpublished；实测个例非一般下界 | OPEN |
| joint-initial-state | residual-state/stateful-tail契约 | 相关经典/量子帮助、预处理、初始私有库存、残留进度统一界，epoch/restart不清零 | OPEN |
| adversarial-credit-tail | 自适应全分支credit模型 | 同一资源条件下完整累计required-credit上尾，覆盖未发布与失败成本 | OPEN |
| honest-progress-tail | qualified progress模型 | 在实际容量、参与、outage条件下有效诚实进度下尾 | OPEN |
| complete-delivery | 有界transport/queue、全验证owner | body/DA/queue/W1/M06/persistence/state-ready到eligible view的统一容量/总延迟条件 | OPEN |
| dynamic-participation | bootstrap/entry-debt/departure有限模型 | authenticated bootstrap/currentness、参与窗口、churn界；离线重返不抹债务 | OPEN |
| mixed-resource-calibration | classical/quantum envelope契约 | 统一物理单位和成本换算；每块credit取平方根不自行获得量子资格 | OPEN |
| common-prefix | 严格更高累计验证work的选择 | 跨节点、adaptive starts、初始库存、重启/重组的prefix failure到tail event的实际归约 | OPEN |
| chain-growth | admission/activation与credit累积 | 扣除outage/delivery deficits后，真实eligible required-credit增长下界 | OPEN |
| chain-quality | required work权重，不用model score | stable segment honest credit fraction；block-count和business inclusion另需归约 | OPEN |
| lifetime-composition | native risk ledger | adaptive starts/选择/重启/重组/环境/密码失败的联合账本，风险不因重启再发放 | OPEN |

18个null分组：资源5、参与4、交付3、时钟3、生命周期3。null不是零成本、无限容量、可信时钟或事件独立。未来数值结论需要相应前提有证据，而不只是改JSON。[S5]

### 3.2 当前确认准确含义

非零target下，现行credit为：

\[
w(b)=\left\lfloor\frac{2^{256}}{T_b+1}\right\rfloor.
\]

使用checked512-bit累计值；完全验证且累计required work严格更高才替换incumbent，相同work不替换。model score、更小winning ticket或peer宣传分数不增加chainwork。[S4] [S5]

对inclusion block b与observed active tip c，同时要求：

\[
\operatorname{height}(c)-\operatorname{height}(b)\ge6,\qquad S(c)-S(b)\ge6w(b).
\]

两项都排除b自身；target变化时六个successor不一定满足work门槛。通过只表示在该次真实读取、当前clock/branch达到观察条件；没有标定重组概率，更不授予确定性finality或外部执行权。[S4]

## 4. 六个冻结manifest漂移：具体工程阻断

| 冻结manifest | sources | 当前差异 | 差异集合 |
|---|---:|---:|---|
| task lock | 109 | 6 | portability、components、workspace Cargo.toml/Cargo.lock、Node Cargo.toml、settlement Cargo.toml |
| ack append | 138 | 4 | portability、components、workspace Cargo.toml/Cargo.lock |
| log append | 167 | 4 | portability、components、workspace Cargo.toml/Cargo.lock |
| ingress flush update | 15 | 1 | components |
| private owner bridge | 371 | 6 | 同task lock六项 |
| private submission v6 | 435 | 6 | 同task lock六项 |

没有缺失source文件。第一次异常出现在`config/portability-inventory-v1.json`；更新一个digest会继续遇到后续差异。完整expected/observed字节数和SHA-256在诊断JSON；历史native manifest不能盲目重绑。[E1]

另有独立缺口：旧embedded FILES共2,220记录；按当前Git的原Rust/config discovery，67个新增路径缺席，含generation-prepare-boundary crate与Node/M12/Cell文件。来源guard失配和旧consumer roster不完整必须分别验收。

已有V3 carrier在真正donor `d7624f818394c5d365f5d610dbd125396aa3cf7d`运行不变原`--check`/六个getter，并在独立current域捕获新字节、native导出/独立读回。Worker V12则对完整Worker资格建立current V8/V42 Cargo/portability/component关系，两者用途不同。[S7] [S8]

建议将V3作为每个tested source的独立x86_64 prerequisite，保留native命令、head/merge、ARM和真实失败。V3仅接受x86_64 Rust host，不能直接塞进ARM lane；pinned HIA compiler本身也未有ARM资格。旧FILES消费者迁移、完整current-native矩阵、ARM资格仍独立开放。此建议尚未实施。[S7] [S9]

## 5. 核心吞吐限制及性能口径

### 5.1 源码能够确认的瓶颈

| 部位 | 源码事实 | 性能含义 | 优化与验收方向 |
|---|---|---|---|
| W1与Node owner | public growth已释放owner后运行完整W1，重取owner时复查clock/parent/epoch | 不能把“W1移出全局锁”再列为缺失功能；下游仍有串行段 | 保留解锁验证和重新绑定，分别测等待/验证/重取锁，避免重复work |
| admission持久化 | 同一BEGIN IMMEDIATE中执行M06、root、delta、COW/write/readback/commit | 增加proof concurrency不能线性提高单writer提交率 | 不改变同事务不变量，减少重复读/编码；分别测SQL、root、write/readback |
| confirmation | batch最多256query；不同body重验retained transition；tip逐祖先到genesis | query数有界不等于耗时不随height增长；存在O(H)祖先工作 | 可研究带epoch/真实membership的可验证增量索引/checkpoint，必须保留clock/reorg与corruption fallback |
| cold reopen | 收集所有retained block IDs，逐分支重做W1/M06，检查全部根 | 恢复总成本随history/branches增长，不能只报warm request latency | 单列冷恢复；增量可信checkpoint需独立验证/恢复设计，不能直接跳过审计 |
| full-State/非账户工作 | maturity contract仍列full-State执行、非账户扫描、history/retention成本 | 局部account/COW优化不证明全局常数成本 | 对accounts/nonaccount keys/history/forks分别扩展正常负载，保持同语义/资源 |
| live queues与预算 | 固定workers/queues/byte grants、绝对deadline和CPU计费；deep State/root/history/SQLite不全可抢占 | 有界入口不自动给deadline/饥饿避免/开放身份公平 | 测正常饱和点/队列尾部/取消后保留负债；队列更大不等于吞吐更高 |
| Cell数据面 | 每版本完整payload需获取和校验；不可变metadata可有限复用 | model bytes/s、version-ready latency、chain tx/s是不同指标 | 固定完整版本/字节数/副本域，测chunk获取与full readback；单列cache hit |

这些是代码审阅结论，不是新压测结果。[S4] [S10] [S11]

### 5.2 不从配置虚构TPS

开发参数`max_transactions=256`、`max_block_bytes=1 MiB`、`target_spacing_seconds=10`、`max_global_proof_inflight=4`是admission/目标配置。目标间隔不是实测产块间隔，不能把这些配置相除标为实际TPS；confirmation depth也不是经过证明的失败概率。[S12]

six-axis contract的scale cohort每组测8个块，明确`p99_for_this_cohort=null`，并规定至少100个独立观察才给出其定义下的p99；未计量stage CPU必须null。它也明确component结果不能替代原public business gate。[S13]

主报告应分开记录：

1. 完整W1生成/验证的latency、CPU及setup/失败/取消成本。
2. 同交易/状态语义下native admit/commit/activate的实际unique operations/s。
3. 接收端完整验证后、原确认条件下unique transactions/s。
4. cold bootstrap/recovery总时间、bytes和读写量。
5. 完整Cell version的usable bytes/s、首次ready与完整readback成本。
6. 被实际采用、在预先定义未来任务上改善的model generations/资源单位。

没有测量时保留unknown/null。microbenchmark只填写对应项，不替代其他项。可用下式组织正常负载测量：

\[
\lambda c_r + m_r(H,S,F) < C_r.
\]

λ是声明工作负载的到达率，c_r是每操作对资源r的实际需求，m_r是history/state/forks引出的维护负荷，C_r是部署容量。它只是必要的稳定性建模条件；没有测得输入、调度/突发/完整交付模型和安全余量时，既不是TPS证明，也不是p99保证。有限处理容量的第一手研究说明，通信/验证队列须进入共识安全—性能模型，不能只依赖固定网络延迟。[R3]

## 6. 不虚构概率的安全证明路线

这是待逐项完成的验收路线，不是已完成定理。经典backbone、变难度与量子结果可提供模板，但有各自参与、同步、查询与随机预言机假设，不能因为都叫PoW就直接迁移到W1。[R1] [R2] [R4]

### A. 冻结语义并建立实现精化

对真实profile、wire/domain、target/reward、完整validity、root/receipt、branch selection、clock、reorg/cold recovery建立单一状态机。状态含durable epoch、pending journal、queue/budget及retained branches。公开入口映射到规范转移；成功结果说明确立的事实，错误/取消说明哪些效果已持久化。

交付源码到规范的对应关系、独立精化证明/审查、正常轨迹和crash-prefix语义检查的覆盖范围、未覆盖入口清单。有限测试可发现偏差，不能证明任意执行。

### B. 分别证明work soundness与资源成本

先证明verifier接受意味着数学关系、task/parent/context/target完整绑定。另行证明获得有效credit的资源包络。计算证明可证明结果正确，不能自行证明它没有被重用、没有更快算法或包含未观察到的训练成本。

模型要声明classical CPU/GPU、memory/IO、quantum coherent oracle、预处理及跨任务复用。正常benchmark可以给具体实现成本观察/上界；一般下界需要数学依据，不能从测得FLOPs推导。16成本点及其组合范围没有依据前保持unknown。

### C. 在同一环境下证明服务与进度

选择明确可验证的参与/部署环境，测正常完整交付链：available bytes → transport → queue → W1/M06 → persistence → eligible view。统一声明clock skew/drift、outage/churn、bootstrap entry debt、历史保留与状态服务条件。在同一条件下推导有效诚实进度下尾和adversarial credit上尾，不能为不同性质选互相冲突的有利前提。

Colab/Kaggle可承载同源GPU/prover/模型组件与跨机器重现实验；临时lease、同管理主体和托管环境本身不授予独立custody、开放网络或生命周期持久性。测量记录实际资源/软件/source identity，资格依声明部署范围决定。

### D. 完成CP/CG/CQ的原生归约

先证明真实原生失败事件如何进入上述tail event，再分别得到common prefix、credit-chain growth、credit-chain quality。business inclusion、block-count quality、model utility和外部service是额外性质。depth+work确认只能在相应前提和归约完成后给条件化risk bound。

### E. 生命周期组合

令G为已证明或外部验证的环境条件，F为声明生命周期内的失败事件。只有已经证明所有原生失败被事件清单覆盖、各项条件概率界有效后，才可用如下框架记账：

\[
\Pr(F)\le\varepsilon_{\rm env}+\varepsilon_{\rm crypto}+\varepsilon_{\rm bootstrap}+\sum_i\varepsilon_i.
\]

这只是条件化组合形式，不是该项目已完成的安全定理。要覆盖adaptive starts/选样、restart/reorg、未公开历史及残留状态；无限运行需可求和或适当time-uniform论证。联合上界不需要把事件虚构为独立事件；各ε值及适用域未证明前继续null。风险额度不能重启后重新发放。

### F. 当前源与完整执行矩阵联合验收

来源维护、实际binary/feature/target、source/registry interval、完整原suites/ignored census、fmt/Clippy、业务结果和理论前提分别出具证据。保留失败/canceled，不通过筛命令、改资源、放宽deadline、重绑历史pin关闭原义务。新实现通过版本化资格可增量接受；whole-chain/public/production仍须相关条件共同满足。

## 7. PoN与有用学习激励的分离论证

### 7.1 三个不同判定

| 判定 | 可以确立 | 不能单独确立 |
|---|---|---|
| V_consensus 共识有效性 | canonical work、parent/task/target、完整ledger/state/receipt、合法credit | 模型有用、训练新颖、泛化改善、贡献因果/公平价值 |
| V_evaluation 评估采用 | 冻结任务/metric、真实artifact、parent/controls、同评估预算与必要prospective window | 无遗漏依赖、隐藏共同控制不存在、一般功能等价、长期需求 |
| V_use 实际使用 | local owner、完整可用版本、执行环境、资源预留、撤回/授权/FinalUse、实际输出 | 链确认授予永久授权、自动exactly-once物理效果 |

V_consensus不蕴含V_evaluation，V_evaluation也不自行蕴含V_use。链提供共同账本和可验证条件承诺，评估/任务治理负责效用事实，本地Hepta owner决定实际执行和外部效果收口。[S14]

### 7.2 保留三个奖励责任

现有ECONOMICS已经分开mining、model commons、service payment，该方向应保留：

- Mining按有效work、canonical branch、maturity获得奖励；model rank不能改chainwork，evaluator不能据评分排除数学上有效miner。
- Model奖励按特定release的可重复、独立测量和实际采用规则，从预留有限预算支付。无改善或不确定时可合法no-update/no-payment，这不是共识失败。
- Service/storage按自己的实际交付和预留成本结算。token与GPU-hours/bytes-days不能无转换合同直接相加。[S14]

若model score直接成为fork weight，评估源/数据集控制/打分规则就同时变成账本安全假设；训练随机性、浮点差异、评估不可用与policy分歧会扩大共识关键面。将训练置于链下任务/对象层、以明确证据和有限预算进入应用状态，可限制这种耦合。这是架构边界建议，不是现系统已完成permissionless useful-learning的证明。

### 7.3 当前已有后继，不应重复报告旧缺口

V3 complete-roster aggregation、bounded integer score重算，以及V4限定2–4份delta的完整bundle derivation和positive leave-one-out权重规则已经有实现。旧revision3顺序敏感行为按历史规则保留；不能将这些后继说成尚无实现。[S14]

同时，V4保留了同一完整bundle通过重新分解改变已知同源报酬份额的现象；预算和source caps仍然有效。它说明**分解不变性尚未建立**，不是cap绕过、伪造或未经授权扣款。此处不披露构造步骤，也未运行复现。反例回归测试通过，表示诚实记录了现象，不表示经济公平已经修复。

此外仍开放隐藏共同控制、复制/重参数化归因、因果贡献、选择偏差、未来任务效用、数据与授权来源、持续hosted capacity funding。正确byte/proof不自带经济价值，签名有效不代表评估者独立。

现阶段准确定位是：**Chain可继续发展为Hepta网络的版本、任务、资金、交付证据及可撤销确认基础层；PoN名称和矩阵计算本身不能建立一个已证明会持续改善的去中心化智能系统。** 闭环还要求共识安全、完整且兼容的Cell版本、独立前瞻评估、有限可持续预算，以及普通Hepta owner真实采用/授权/效果路径同时达标。

## 8. 来源及交付边界

以下源码链接固定到本次候选，不使用浮动分支。历史manifest保存于候选树中，其执行资格仍属于上文原implementation commit。

- [S1]：18模块maturity与责任/证据登记。
- [S2]：顶层mainline资格声明。
- [S3]：模块规范入口。
- [S4]：原生growth confirmation。
- [S5]：current-source V5联合共识契约。
- [S6]：固定概率研究成本契约。
- [S7]：current/frozen source carrier V3。
- [S8]：Worker V12 current graph契约。
- [S9]：pinned HIA compiler environment/target guard。
- [S10]：growth admission/recovery。
- [S11]：public growth的owner/W1/clock接线。
- [S12]：开发网络配置。
- [S13]：六轴性能声明与测量范围。
- [S14]：奖励、守恒、模型评估与效用边界。
- [H1]：原始v1历史manifest。
- [H3]：v3历史manifest。
- [H4]：v4历史manifest。
- [HE]：evaluation历史manifest。
- [HC]：client confirmation历史manifest。
- [HS]：native session历史manifest。
- [HN]：native node历史manifest。

本专项在线核对的第一手研究：

- [R1]：Garay、Kiayias、Leonardos，The Bitcoin Backbone Protocol: Analysis and Applications；作者所在大学论文记录。
- [R2]：Garay、Kiayias、Leonardos，The Bitcoin Backbone Protocol with Chains of Variable Difficulty，2019修订/CRYPTO2017。
- [R3]：Kiffer、Neu、Sridhar、Zohar、Tse，Nakamoto Consensus under Bounded Processing Capacity，CCS2024，作者全文。
- [R4]：Cojocaru等，Quantum Multi-Solution Bernoulli Search with Applications to Bitcoin’s Post-Quantum Security，Quantum7:944，2023。

R1核对了静态参与、hashing power与同步前提的作者机构摘要。R2取得原论文摘要/作者机构记录，支持变化参与需要额外条件；没有将其数值阈值直接用于W1。R3核对作者PDF的处理容量模型，用于说明queue/verification capacity必须进入安全—性能分析，不引用或复现攻击流程。R4核对期刊原文摘要，其classical honest parties与quantum query模型不证明现行W1物理成本、变难度或whole-chain PQ安全。

- [E1]：本地详细诊断，38,474 bytes，SHA-256 `f5ab40a65926facac8ac3d25fa98724ffaa4c037e10b006afb1424e112752e4f`。
- [PQ原失败job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032681/job/155268938018)。
- [CPQ1原失败job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032974/job/155268938202)。

本片段未修改仓库、未新运行native tests、未执行攻击或漏洞复现。当前Rust正常验证由主报告的实际命令记录补入，不与这里历史域混用。该文件是主报告的中间材料，按Library工作流保存在临时scratch供整合，最终交付由主报告保存。

[S1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/module-maturity-v1.json
[S2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/consensus-mainline.json
[S3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/modules/README.md
[S4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs
[S5]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/joint-consensus-current-source-v5.json
[S6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/formal/pon-nakamoto-v1/fixed_probability_contract_v1.json
[S7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/distributed_source_carrier_v3.py
[S8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/hia/platform/worker_ingress_current_graph_v12/contract.py
[S9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/ci/prepare_hia_component_environment.py
[S10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-pon-node/src/store/growth/recovery.rs
[S11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/growth.rs
[S12]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/devnet-v1.json
[S13]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/config/pon/performance-six-axis-v1.json
[S14]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/protocol/pon-nakamoto-v1/ECONOMICS.md
[H1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-v1/manifest.json
[H3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-v3/manifest.json
[H4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-v4/manifest.json
[HE]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-evaluation-bundle-v1/manifest.json
[HC]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-client-confirmation-v1/manifest.json
[HS]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-native-session-v1/manifest.json
[HN]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/evidence/pon-native-node-v1/manifest.json
[R1]: https://www.research.ed.ac.uk/en/publications/the-bitcoin-backbone-protocol-analysis-and-applications/
[R2]: https://eprint.iacr.org/2016/1048.pdf
[R3]: https://www.avivz.net/pubs/2024/nakamoto_capacity.pdf
[R4]: https://quantum-journal.org/papers/q-2023-03-09-944/
[E1]: sandbox:/workspace/scratch/3cf44cd9410f/ci_inventory_review.json
