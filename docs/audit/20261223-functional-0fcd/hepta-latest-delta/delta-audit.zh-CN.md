# Hepta main 增量审计：17568f4 → d7b8b2c

本补充固定比较 `17568f4011b1947a3731dbc764689244b6ef0ac5` 与 `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`。后一提交的 GitHub 时间为 **2026-12-23 11:25:33 UTC**。这是对指定新快照的增量复核，不把旧基线的测试自动延伸为新 HEAD 的执行证据。本轮仅读取 GitHub，写入外部审计证据目录；未改动 Chain 已冻结源码、开发计划或远端分支。

## 1. 结论

**新 main 确实新增了可用的、有明确边界的 Bellman 联合估值原语，以及合成实验和检查器；但没有闭合普通 Agentd、Cell 学习协调器、CURRENT/FinalUse 或 Hepta–Chain 的完整学习交易。** 原审计关于“已有局部真实执行、尚缺独立评估与独立消费的完整跨仓闭环”的结论保留。能力清单需要增加联合经验模型、固定风险估值和整张动作表预算三项，不能继续把 Bellman 模块整体概括为只有旧的均值/边际模型。[增量差异](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/17568f4011b1947a3731dbc764689244b6ef0ac5...d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3)；[当前原生映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md)。

新接线文档明确把 owner 适配函数标为尚未实现。其后增加的整张动作表函数已经实现了其中一部分累计结构预算，但仍没有把模型估值接入原 owner 的实际选择、执行确认和产品终端使用流程。不能把一个已完成的原语等同于整条接线完成。[接线设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)；[动作表源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)。

## 2. 实际差异范围

GitHub compare 返回：向前 **9 个提交**、向后 0，merge base 就是原审计基线；共 **56 个变化文件、26,659 行增加、0 行删除**。所有文件均位于两个范围：`codex-rs/hepta-bellman-operator/` 和 `experiments/multimodal_output_portfolio/native_joint_20261223/`。其中 9 个 Rust 文件增加 1,694 行，另有原生映射文档；大量其余增加是实验数据、日志和派生图表，不能按总行数计算产品完成度。机器可读原件见 `metadata/compare.json`、`metadata/commits.json`、`metadata/summary.json`。

| 提交 | UTC 时间 | 变化主旨 |
|---|---|---|
| `5b8a332fd508204fccb837e7bda1567e57e135d2` | 10:37:22 | 保留 outcome 与 next-state 配对的经验联合模型 |
| `fdf5fe1738fc9adc81e34357f9913c5a6a77e485` | 10:39:46 | 冻结目标下的联合 entropic backup、verified fitting |
| `6a2f35d4ae7a89732aeeffea12bfd8e0de093981` | 10:51:14 | 数学条件与接线设计 |
| `868c650335f0adfbe83f6b260da9f18fc5ed4557` | 11:11:44 | 完整候选动作表与累计结构预算 |
| `278b96d6bf95685d1d81f27013cc38b9857c6a7d` | 11:12:54 | 冻结合成实验与测量结果 |
| `42ced2b751184c5ace0ed76bd50f43f79af1a4b5` | 11:13:52 | 单独实现的合成结果重建 checker |
| `379cf946f195d3a46fca7a08138da6b699d47deb` | 11:15:29 | checker 测试和非盲冻结时间线 |
| `52eaffcde506eb07c23733f0af179b07ed3a0ae4` | 11:17:12 | 完整 counts、检查结果与执行记录 |
| `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3` | 11:25:33 | 图表和限定 Rust 验证日志 |

以上时间均为 2026-12-23；提交列表由固定新 SHA 的 GitHub commits API 读取，并与 compare 的九提交计数核对。

## 3. 新增代码的完成度

| 能力 | 本轮确认的实现 | 仍不能据此声称 |
|---|---|---|
| 经验联合模型 | `fit_joint_transition_model` 按 state/action 分组，保留精确 outcome/next-state 配对；限制 16,384 个来源样本、每对最多 1,024 个 atom；拒绝重复 evidence；模型内部不可变，公共 prediction 是分离副本 | 真实观测独立性、完整状态语义、未知状态泛化、通用神经网络训练 |
| 固定目标联合估值 | `FrozenJointEntropicTargetV1` 固定正 eta、合同与 continuation；估值使用精确 `count/sample_count`，缺 continuation、非有限数值和丢失正质量时拒绝 | 通用 NDU 求解器、真实学习策略、已证明的数值/总体误差界、STOP 或 decoder 执行 |
| 完整动作表 | 1–64 个唯一动作，预检整表 `3 × Σ atom_count` 结构工作量，共享取消与 deadline；任何动作失败均不返回部分表 | 完整 MAC/CPU/通信成本、硬延迟保证、跨次调用累计预算、在线选择或生产 dispatch |
| 冻结数据接收 | 新 verified joint wrapper 复用原 `VerifiedWorldModelDatasetV2` 与 frozen evidence membership | 对 caller 提供的 outcome 数值、state 含义和现实来源的独立认证 |

这些边界不是本审计额外推定的缺陷：源码和映射文档已经明确限定它们。估值结果中的 `numerical_error_bound` 与 `population_error_bound` 都为 `None`；联合预测、估值和动作表保持 `AuthorityPosture::DENY_ALL`。整表结构计数明确不含 prediction clone、provenance 和 hashing 工作，因此不能把该计数当作完整验证成本或吞吐上界。[联合模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)；[联合估值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)；[动作表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)；[数据接收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/src/dataset_bound.rs)。

## 4. 对原审计结论的逐项复核

除审查 diff 外，本轮分别读取两个固定 SHA 下四个相关 crate 的目录信息。其 `src` Git tree 对象逐一相同：

| 来源目录 | 两端相同的 Git tree |
|---|---|
| `codex-rs/hepta-agentd/src` | `363a92b0c8d105f512dfd13bb30b4108ed9d4a3e` |
| `codex-rs/hepta-neuron/src` | `0937e89f84de7283fe8145fff11a7dd9edd1b698` |
| `codex-rs/hepta-learning-artifacts/src` | `f3844aae58811c7629a86436027463cfc060c871` |
| `codex-rs/hepta-learning-ledger/src` | `7e5b0e506b187783b5eaa0f13f87865d1dfe5deb` |

原始观察存于 `metadata/unchanged-owner-trees.json`。这里证明的是源码身份相同，不能替代新依赖组合下的完整编译和产品回归。

| 原结论 | 增量结论 |
|---|---|
| CellDefinition、兼容 bundle、三项参数 CAS、更新与回滚 owner 已有代码 | **保留。** 相关 owner 源树未变；本次没有新增实际 Cell 权重发布、安装或 P2P 消费链路。 |
| 学习迭代 coordinator 与原 owner 的 CURRENT/FinalUse 边界 | **保留。** artifact/ledger 源树未变；联合数值原语不获得 selection、activation 或最后使用权限。 |
| Agentd 已有局部 shared-terminal fit/load/predict 接线，但 bootstrap 默认及最终产品采用仍有限定 | **保留。** Agentd 源树未变；不能将新增 Rust export 当作已接入普通产品。 |
| 格式绑定、同 actor 不同 run、独立实现 checker 均不等于现实独立 evaluator/consumer | **保留。** 新合成 checker 没有产生原产品独立消费、实际任务收益或 FinalUse receipt。 |
| 完整跨仓“普通任务→学习→评估→链上确认/结算→原 Hepta 下一任务使用”尚未验证 | **保留。** 本次范围没有改动 Chain，也没有相关双仓端到端执行记录。 |
| 原 HIA 登记职责 0/18 不应解释为零实际调用 | **保留其原限定。** 本次新增 Rust Bellman 原语没有改动该登记或完成其验收；已有局部实际执行也没有因此消失。 |

在接线方面，新文档还准确列出必须解决的具体事项：E64 与 MP1 的 image/audio 模态次序不同；可复用模型状态不能简单使用每轮 session 身份或仅有 latent digest；合法但无模型支持的动作不能用零分占位；Emit 需要真实终端值来源；预测 successor 不能代替实际执行确认。这些是后续实现与轨迹验证的验收项，当前适配器没有因为本文档存在而完成。[接线设计与未实现声明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

## 5. 测试与执行证据分层

### 本轮实际重跑

本轮从固定 `d7b8b2c…` 取得 checker、测试、producer 源文件，先核对它们与 `checker_freeze.json` 的三项摘要完全相同，再运行：

```text
python -B -m unittest -v audit_experiment_tests
Ran 10 tests ... OK
```

测试覆盖根效用与条件效用/seed mixture 的区分、配对关系、counts/seed/完整记录集、数值比较、manifest 和 ZIP/GZIP 边界。三份源文件及仓内原 qualification summary 在前后均未改变。日志与命令/来源记录为 `checker-tests.stdout`、`checker-tests.stderr`、`checker-tests.json`。

这十项是新 SHA 的限定功能自测。没有执行 producer、没有读取完整 3.3 MB 实验包、没有重跑 65 项 Rust 测试、没有作完整 Git 工作树/Cargo/CI 资格检查。当前 GitHub 文本读取接口对该二进制包返回 UTF-8 限制，失败原件另存 `metadata/bundle-fetch-limitation.json`。**原审计 67 项测试仍归属于原固定来源，绝不计作本次新 HEAD 执行。**

### 仓库新增并保留的证据

新源码增加 22 项 Rust 测试入口；`stage4_test.log` 留存一次限定 crate 的 **65/65、0 skipped** 记录，`stage4_clippy.log` 留存 scoped Clippy 完成记录。本轮检查了这些原件和相关测试源码，但没有独立重跑这套 Rust 二进制，因此它们列为**仓库留存证据**。[Rust 测试日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/verification/stage4_test.log)；[Clippy 日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/verification/stage4_clippy.log)。

合成实验归档明确属于一阶段、已知总体分布的控制问题，不是真实四模态训练。完整交付记录来自本地 fallback：2,048 个训练重复、固定 41 个 context，最终执行约 21.982 秒。工程预跑和最终冻结执行使用相同科学配置及种子，不能合并成 4,096 个独立重复。[实际结果及时间线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md)；[运行清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/local_fallback/run_manifest.json)。

独立实现的 checker 归档报告称从完整 counts 重建了算术与指标，但同时明确：不重放 RNG，不认证云平台身份，不证明真实多模态收益。冻结记录还声明作者在冻结前已阅读 producer 源码并获知部分聚合结果，属于非盲检查，不能升级为盲预注册、独立现实运营者或未来任务收益证据。本轮对该完整归档的数字仅核查其报告内容，未冒充独立重算。[完整 checker 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/independent/full_local_fallback_audit/audit_summary.json)；[冻结时间线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/independent/checker_freeze.json)。

### 云端与 CI

该提交的 Colab 回执记录 runtime 创建、kernel 绑定和一次派发；派发后观察为 `unknown`、`FileNotFoundError`、`cloud_observation=unavailable`，`cloud_receipt=null`、产物为空、实际停止未确认。控制适配器自身成功返回不代表科学任务完成。归档没有足够信息定位缺失文件或进一步断言根因。本结论针对提交中的保留回执，不是对当前云实例另作实时健康检查。[平台回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/platform_receipt.json)。

本轮另对固定 `d7b8b2c…` 实时读取 GitHub Actions：`blocking-ci` **cancelled**（run `51320471480`）、`postmerge-ci` **cancelled**（run `51320471486`），另一个 dynamic `Push on main` 仍 **queued**（run `51320470189`）。所以不能把旧的 11:18 观察文件或 scoped 本地日志当作新 HEAD 完整 CI 通过。取消原因未在本轮判定；也没有发起任何 workflow。读取记录保存于 `metadata/live-head-actions.json`。[blocking-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51320471480)；[postmerge-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51320471486)；[排队项](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51320470189)。

## 6. 对总体报告的最小更新

应增加新 SHA 和新增联合原语/合成证据的范围，保留原 67 项测试的旧来源标签；保留原跨仓闭环、来源独立性、CURRENT/FinalUse 和普通产品完成度结论。完整 `report-addendum.zh-CN.md` 可直接作为补充段落加入总体报告。

后续接线应复用现有 owner，先实现明确的 model/state/action/模态映射和真实 terminal 来源，再在同一条实际 generator trajectory 上检查完整候选支持、choose 前拒绝、实际确认、decoder reserve 与端到端延迟。联合模型、经验估值和合成结果提供了新的工程基础，尚未提供这条真实执行证据。

机器可读结果为 `delta-evidence.json`。27 份固定 SHA 文本源及其身份记录在 `file-manifest.json`；这不是全仓副本。旧审计报告、新增源码、原始运行证据和本轮重跑均分开标注，没有更改原证据或提升其证明范围。
