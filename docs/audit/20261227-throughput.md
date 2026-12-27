# Trillionnium-Chain 吞吐量、计量证据与执行资源审计

日期：2026-12-27（America/New_York）。本附录与唯一开发计划配套，审计公开集成候选 `7036395693dc3d8512d6fe15b41281c0254c8afe`（V12）。最先检查的本地 `6e783177b8915b060792d0016b2c1d700b6d6bdc` 未被确认发布，不能称为 GitHub 最新已发布实现。本轮计量检查已在 V12 重新执行；测量与控制面并行修改的验收范围分开。

## 1. 当前能够成立的结论

**仓库现有证据不能给出合格公共网络 TPS，也不能给出已验证的全局有效学习吞吐。** 已有真实原生组件、受限本地业务 campaign、权重分发记录和较完整的计量方法；其源码、资源布局与验收谓词必须分别报告。[当前状态](../../config/consensus-mainline.json) 仍明确 `public_testnet_ready=false`、`release_ready=false`、`production_consensus_activation=false`。

[四类吞吐合同](../../formal/throughput-v1/README.md) 正确区分了独立确认交易、独立接受的有用任务、完整权重版本访问、真实模型计算及后续采用。它们的分子不能相加，区块数、ACK、下载完成、action-scoring forwards 也不能改名为 TPS 或 decoder tokens/s。

## 2. 历史观测必须按原始来源分开

本轮检查了以下保留文档、计量源码和对应读数控制；没有重新下载表内全部大型历史 CI 产物，也没有把历史测量重新绑定为 V12 执行结果。

| 来源及合同 | 保留结果 | 支持的判断 |
| --- | --- | --- |
| `64cb26b53ed82be14049000387040ba119f00e1e`，原 workspace test profile | Legacy 2.656805504 CPU-s、Authenticated 2.623309213 CPU-s；均 `PUBLIC_MUTATION_CPU_BUDGET`，native exit 101 | 原资源合同失败；外层 `Ok` 或成功编译不能覆盖内层失败 |
| `b97f632`，四秒业务窗 | 已检查 artifact 中各有七个及时 ACK，独立确认 0/1 | ACK 不能充当确认；四份 artifact 不构成完整性能分布 |
| `5606a971`，三次三十秒阶段 campaign | 每次 baseline 1/3、from-zero 0/3、late-product 0/3；合计及时确认 3/27 | 未执行、超时 round 保留在原分母 |
| `7d6567b9`，exclusive History 路径 | 3/27 及时确认，0/3 完整 campaign、0/9 完整 phase | 局部共享 writer 修复未自动关闭这一独立路径 |
| `594536f75038f5154829eee1bdff5701249e2eac`，run `39538607709` | 189 honest submissions、27/27 确认 round 及时；三次用时 97.15/97.14/97.11 秒；六个 hostile phase 均未达到原 paid-credit depletion/overlap | 观测覆盖及这组负载下及时服务成立；原压力验收仍失败。27 round 不能直接视为27个唯一新交易或饱和公共 TPS |
| SmolLM 历史完整版本 | 272,190,131 字节、十一成员、180 秒 transfer cohort；两臂评分均16/32，`NoUpdate` | 完整传输与模型改善是独立结果；64 scoring forwards 不是生成 tokens |
| 原 SmolLM 失败 cohort | 272,189,990 字节、35秒 cold-transfer 合同 | 后来的成功下载不能替换这一失败 |
| R9 idle-wait | 六次 selected 功能调用产生18条完整读回观测；原24-process/864-observation性能 cohort 尚未开始 | 有功能验证和前瞻设计，没有已测性能提升 |

出处：[原资源失败及阶段成本](../development/TRNM_SYSTEM_ORIGINAL_BUDGET_FOLLOWUP_20261101.md)、[唯一计划中的分源记录](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)、[四类指标与 SmolLM 范围](../../formal/throughput-v1/README.md)、[R9原实验合同](../development/STORAGE_R9_IDLE_WAIT_OBSERVER_EXPERIMENT_V1.md)。`594536f` 对应[原始运行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/39538607709)。

应分别保留两种失败：服务未按时完成；服务按时完成但没有达到预先指定的压力。无压力下成功不能覆盖第一种，第二种也不是已经证明持续饱和条件下可用。这些属于不同来源和不同验收合同，不能选取有利片段混成一个“最新 benchmark”。

## 3. 主要性能约束与可保留的优化方向

### 完整状态与历史仍决定大量成本

[模块成熟度](../../config/pon/module-maturity-v1.json) 对 M06、存储和恢复保留完整 State、非账户线性扫描、完整 History 确认和持续保留的历史。显式 `authenticated-v1` 改进了部分账户路径和持久化，没有使端到端路径自动变成只依赖 touched keys 的成本。

`64cb26b` 同一次 Authenticated dispatch 的阶段数据为 admission 2.620870793 CPU-s、complete commitment 1.206653171、complete state root 0.599297054、execution parent binding 0.355868312、account graph 0.000732593。这些是嵌套线程区间，不能相加，也不能把两者差值全部归因于序列化。该 fixture 指向完整输入、承诺/发布及执行路径的成本；不是所有业务分布的普遍排序。

应分别测量不可变 parent 内的重复读取消除、语义等价的增量状态处理、批量 durable 写入和客户端已验证历史的增量续接。每个优化需观察内存、错误与恢复路径。[完整块成本合同](../../formal/throughput-v1/COMPONENT_COST_OBSERVATIONS_V1.md) 已说明84行 paired M06观察不包含 Node ingress、SQLite commit/fsync、网络和确认，不能外推端到端 TPS。

### Cell 粒度过小时，发现元数据可能主导流量

[单 Cell 发现实验](../../scripts/experiments/discovery_cost_v1/README.md) 对1,028字节 payload：已知peer直接访问需要1,312 response bytes；一个目录为8,250；四个目录为29,064。单目录 lookup 响应增加6,938字节，加入由编码器推得的请求后，两向应用层额外成本为7,257字节；后者不是物理链路抓包值。热缓存可以免数据下载，仍不能免去当前发现与授权成本。

[按组件更新实验](../../scripts/experiments/component_transfer_v1/README.md) 对同一目标release显示：六组件组中仅一个中间组件变化时，组件方法响应1,312字节，对照group方法为15,796；但十六处变化把连接数加倍，计入目录lookup后某些场景失去优势。实验使用单机loopback、已知地址和外部目标pin，不等于公共发现或完整Hepta服务。

优先比较批量目录答复、会话复用、不同Cell粒度、共享缓存和按需提取；保持完整release pin、上下文/撤销检查和原下载截止时间。必须量总字节和首次可用结果，不能只统计有效payload。

### 并行传输仍需经过实际持久化与确认

[现有observer](../../trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer.rs) 把client、两个逻辑source及代理放在同一物理主机。它保留各资源owner、计时完整transfer并包含原生读回，是有用的组件观察；不测独立主机/WAN、整模型GPU加载、真实外网链路字节或长期留存。

[架构比较合同](../protocol/pon-nakamoto-v1/details/ARCHITECTURE_COMPARISON_V1.md) 的串行batch、并行proposer和signed reference DAG三臂共享原PoN owner及单durable writer。它能定位传播和队列差异，不能因此宣布已实现另一套DAG/BFT/PoW共识，也不能把论文TPS移作本项目测量。

## 4. 本轮本地执行与 sparse checkout 边界

| V12命令 | 结果 | 范围 |
| --- | --- | --- |
| `bash scripts/project-preflight.sh --audit` | PASS，26 packages | 项目边界 |
| `python3 -B formal/pon-native-fullpath-v1/test_transaction_throughput.py -v` | 57 PASS | 去重、确认、分叉、时间和分母读数 |
| `python3 -B formal/throughput-v1/test_tail_confidence.py -v` | 13 PASS | 有限样本计算及相关/缺失样本拒绝，不认证独立采样 |
| `python3 -B scripts/experiments/component_transfer_v1/test_transfer.py -v` | 4 PASS | 保留组件记录与条件成本计算 |
| `python3 -B scripts/experiments/discovery_cost_v1/test_analyze.py -v` | 11 PASS | 保留发现数据的计数、重复和时序读数 |
| `python3 -B scripts/ci/check_applicability.py --format json` | 在首个未materialize历史manifest处退出1 | 本地环境输入缺失，完整applicability检查未执行 |

**85个读数控制通过**。八个直接被测实现/测试文件完整字节与V12一致。为云端复现另经实际文件读/导入追踪冻结29个公开V12文件，832,234原始字节；所有文件重新与V12 Git对象逐一核对。这只是这四组控制的实际依赖集合，不是整个仓库源字节覆盖。

`check_applicability.validate` 第278行调用 `report_module_evidence.validate_contract`；后者第295–300行要求历史manifest/qualification位于本地。实际首先停止于 `evidence/pon-v1/manifest.json`。**主审计进一步确认旧worktree沿用 `/*` 与 `!/evidence/` 的 sparse 规则，被列出的七个历史manifest仍在Git索引中，远端V12的首个manifest也可读取。** 因而该退出应标为 `ENVIRONMENT_INPUT_NOT_MATERIALIZED` / 完整检查 `NOT_EXECUTED`，不能说公开仓库删除了全部证据或公开CI因此有缺陷。原始退出与stderr仍保留，不以环境解释改写执行日志。

仓库也确实有[私有原证据overlay工具](../../scripts/ci/stage_private_evidence_overlay.py)，其合同要求同HEAD/tree干净双checkout、独立私有root、固定计划和原始字节。materialize Git跟踪文件、恢复私有原payload、执行历史验证器、取得当前公开CI通过，是四个不同动作；overlay成功本身明确不赋予公开CI通过。不能关闭原校验或生成新JSON充当旧执行材料。

本轮未运行含密码攻击/数学难度研究的全量CI lane。

## 5. 新鲜执行资源与发布通道

通过HeptaRuntime配置主机通道查询，未更改账号、路由、配额或资源配置。

- GitHub：`main`现有GitHub CLI只读返回账号`ProfHepta`，本仓库`pull/push/admin=true`。主代理可经既有本地通道发布；权限查询不是发布回执。
- Compute：固定`hepta-compute`入口在`rog`，`evaluate`使用当时provider状态。
- Colab CPU：11:43 EST新查询的三个既有alias均认证成功；两个`ready=true`且无active runtime；另一个有一个runtime，要求明确绑定而`ready=false`。可用性不保证后续allocation成功，也不授权接管别的任务。
- Kaggle CPU：三个alias均`ready=false`、`authenticated=false`，本轮返回`HTTP_ERROR`，没有细分HTTP状态码。旧文档的401不能直接充当本轮诊断。

两个查询均exit0且输出完整，表示查询完成。为落实用户优先云端的授权，本轮实际完成固定公开源码的85项读数验证任务。精确request为 `chain-audit58-v12-readers-20261227-v1`；`plan → allocate → bind → submit → run → collect → release` 全部保留回执，最终状态 `COLLECTED`、provider `succeeded`、缺失预期产物为零。执行及收集入口均exit0、输出完整且durable；释放回执为 `released`，只处理本次拥有的runtime/kernel。并发inspect曾返回 `ACCOUNT_OR_REQUEST_BUSY`，保留这一中间观察，没有另建请求隐藏它。

固定源码SHA256为 `2e1d50a88bb251882cb96a76f4d7dd2ddaf9b415db528139824777429fd4cd22`，230,064字节，小于入口262,144字节限制。任务包含四组各30秒上限；沿用public profile总上限600秒、1GiB工作文件/32MiB产物。使用CPU实际规格 `accelerator=NONE, shape=STANDARD`；没有提高profile限额或接管已有runtime。云端Python为3.13.18，`PYTHONHASHSEED=0`，29个原始V12源码/数据文件执行后无改动。

| 云端原测试进程 | 原始exit | 数量 | 该进程wall秒 |
| --- | --- | --- | --- |
| 交易吞吐读数 | 0 | 57 | 5.129419552 |
| 有限样本尾部读数 | 0 | 13 | 0.624170572 |
| 组件转移读数 | 0 | 4 | 0.930046949 |
| 发现成本读数 | 0 | 11 | 0.250507662 |

85项全部PASS；任务内部完整wall为6.961337156秒。执行申请约11:50:23 EST开始，11:52:44完成收集及资源释放；这一包含分配、绑定、传送和收集的区间与测试进程wall分开。上述耗时是功能控制的运行耗时，不能用85除以它生成网络TPS。

[云端结果](20261227-throughput-cloud/cloud_85_result.json)、[原始测试stderr](20261227-throughput-cloud/cloud_85_stderr.log)、[原始测试stdout](20261227-throughput-cloud/cloud_85_stdout.log)、[provider stdout](20261227-throughput-cloud/provider_stdout.log)、[固定源清单](20261227-throughput-cloud/cloud_85_source_manifest.json)、[去除账号/endpoint等私有字段后的回执](20261227-throughput-cloud/cloud_receipt.json)和[完整可复现任务源码](20261227-throughput-cloud/colab_v12_throughput_readers.py)一起交付。下载后另对六个产物的size/SHA256、八个suite日志摘要、85项精确计数及29个Git对象字节再次核对；不是仅相信单个 `all_passed` 字段。日志中的 `unittest` 成功输出在stderr是该框架默认行为，不是错误退出。

这关闭了“本轮无法经既有固定通道执行并收回Colab任务”这一执行路径问题。它未关闭原生网络TPS、原压力campaign、R9原性能cohort、模型训练和采用验证等不同工作。

## 6. 后续实现和实验次序

| 顺序 | 工作 | 完成材料 |
| --- | --- | --- |
| A | 在完整、正确materialize的公开候选上核对源码/历史输入和当前CI；冻结source、lock、编译器、ELF和资源 | 真实退出与完整记录，保留初始sparse环境失败 |
| B | 相同输入下剖析完整状态读取、root/commit、History catchup，覆盖稀疏与热点账户 | 完整state/receipt等价、wall/CPU/RSS、durable writes、冷恢复，嵌套区间不相加 |
| C | 按R9合同执行完整L/S/P固定顺序cohort | 24进程、864条预期观测，全部失败槽和owner/CPU/内存/磁盘契约；不从成功片段算加速 |
| D | 分组/细粒度Cell的批量发现和持续会话对照 | 完整version bytes、metadata开销、应用与物理网络计量、cold/warm、churn/修复、load-to-first-response |
| E | 固定当前协议与资源的完整业务路径 | 唯一原始transaction ID、共同canonical cut、独立确认、失败/超时、drain、重组/恢复及全部planned slots |
| F | 真实Hepta候选生成到后续采用 | 独立task owner、冻结任务窗、NoUpdate、旧任务保持、实际总成本、后续安装/调用/回滚 |

R9已有8/32MiB、1/2 peers、budget off/on的固定条件；主条件32MiB/两peer/window64/budget on，并指定`P/L >= 1.10`、`P/S >= 1.05`及回退、CPU、延迟联合条件。更换来源或合同需要新预先登记cohort，不能更改旧pins后声称完成原R9。

端到端分子应是同一观测窗内符合验收合同的唯一结果；分母为实际开始至预定drain结束的wall time。并发请求共享这段时间，不能把每线程wall相加充当系统TPS分母；逐请求延迟、总process CPU和物理I/O另报。缺失或时钟未知的槽留unknown，不删除、不填零。

当前已验证的是本轮计量控制与执行通道；公共吞吐、完整压力可用性、独立运营者、完整模型加载和全局有效学习吞吐仍需相应真实实验。
