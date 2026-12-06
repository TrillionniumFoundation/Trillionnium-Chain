# Trillionnium-Chain：去中心化 Cell 在线学习审计与实修

本轮读取时间为 2026-12-05（America/New_York）。审计固定仓库提交，不把分支报告拼接成一个已验收系统。下述测试是代码级拒绝行为验证，不是训练或生产运行。

## 1. 实际版本与 CI

| 项目 | 本轮实际读数 |
|---|---|
| main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`，2026-11-15；tree `4c554367bbbff5a8a7183b30eb37a7e321a561cb` |
| 分支库存 | REST branches 两页完整返回 149 个分支，第三页为空 |
| 学习评估修复基线 | `fix/chain-learning-boundary-audit-20261204-5362` = `d078e4effd39192d3193688c43840a9d37f4509d`，2026-12-04 21:53:23Z；parent `c57031678aee09fb04493fda049d67258f8588cf` |
| HIA 候选 | `feature/chain-hia-native` = `59fbb2fd2535b7ef51d9dffa6107755a430462f5`，2026-12-05 09:10:51Z |
| main 必需基线 | run `43729710156` = failure；`protocol-contract` 失败，两项 `cross-arch-cost` 失败；repository-truth、rust-baseline、fuzz-smoke、external-evidence-contract 成功 |
| 学习分支 CI | run `47434286217` Archived consumer and ledger readback = success；这不是 main 全量基线成功 |
| HIA 候选观察 | `hia-native-migration` run `47503063619` 在本轮读取时 pending；PoN original budget component controls run `47503063318` = failure |

本轮通过 GitHub 插件枚举 main 根树、其 crates 子树（1,991 个条目）、docs 子树（376 个条目），以及 HIA 子树（3,295 个条目）和部分相关测试树。语义检查聚焦训练 primitive、model commons、Cell adoption、数据/版本边界、评估成本与 paid readback；未声称逐行审查全部历史 evidence 或重新运行所有 Rust 包。

main 的 RELEASE_READINESS 明确仍将 native consensus runtime 完整性、work-cost hardness、Sybil-safe admission、普通 Hepta 集成、真实模型效益、独立多主机验证留为开放义务。CodeQL 成功不能代替已失败的 required baseline。

## 2. 已有的可复用结构

main 的 `docs/protocol/pon-nakamoto-v1/MODEL_COMMONS.md` 已经写出用户目标所需的主循环：授权任务、局部训练、参数发布、独立节点评估、router/composition 适应、整体模型评估、公开发布、真实消费、下一轮学习。文档也已区分 shared base、organ adapters、cell adapters、router 与 typed graph，并允许周期蒸馏成为另一份可复现模型。主要缺口不是再发明一份流程说明，而是将现有所有权和真实效益连接成同一版本的执行闭环。

`trnm-data-availability/src/cell/adoption/store.rs` 实现独立的 adoption owner、持久 snapshot、candidate observation、Adopt/Retain/Defer/Rollback 转移及 selected guard。其 recovery floor 需要外部所有者保管。它不因接受一个版本而授予 Hepta 实际执行权限。

`cell/adoption_boundary.rs` 将仅允许变化的 Base/Adapter/Router payload 与网络、共识、费用、Root authority、软件、配置分开。base/tokenizer/layout/runtime、loader profile、文件角色与依赖图固定。故新的 Circuit 拓扑、tokenizer 或执行软件不能伪装成普通权重 delta；必须拥有独立版本和采用流程。现有安全边界可服务高效 Cell 组合，不应在拓扑搜索时绕过。

数据可用性目录中已有 manifest/chunks、BEP52 peer、RS46 erasure/custody、release snapshot、sealed loader、retained recovery、selected-version guarded reading 等代码。目录和测试存在不等于多个独立提供者已经实际持有当前候选的全部字节；冷恢复、当前模型加载和真实任务仍需联合验证。

`trnm-pon-node/src/cell_native_v1/execution.rs` 的训练路径确有 loss、backward、gradient mask/clip、momentum 和整数权重更新，而非空函数。它使用固定 route/discrete state 的 stop-gradient，代码直接标明 `not-bptt`。这是一种受限原生训练关系，不是任意 foundation model 训练能力，也没有由此得到无 BP 全模型学习的结论。

## 3. 不能从当前证据推出的结论

main 的 `CELL_LEARNING_BUSINESS_READBACK_V1.md` 保留 2026-11-08 的真实模型 archived Selection/NoUpdate，但原评估已暴露、不是独立控制，且选中候选在下一任务回答错误。NextUse 同一 principal/agent/cell 的不同 run 不等于独立用户 B。独立消费者原始认证 receipt 仍缺失。

较新的 `evidence/cell-circuit-funded-evaluation-20261123` 则记录独立冷进程加载 parent/candidate，各四次模型调用，21.212086 CPU 秒与 19.229477623 秒 elapsed 的历史观察；但模型材料是约 6.3 KB base safetensors 加小 adapter，两任务是 controlled fixtures，费用是 2,000 development ledger units，训练量/模型改善奖励/共识 credit 均为零。其 positive candidate-only future row 可证明该工程夹具通过，不能证明真实跨用户迁移或 foundation model 涌现。

最新学习分支 `dev_loop_identity.py` 将 family、parent/candidate、exposure、router、runtime、evaluation、native consent 与 implementation 固定到同一个身份。v2 runtime artifacts 还核对已安装 distribution 的文件清单，但明确 `runtime_closure_complete=False`。这比只写版本号更强，仍不证明当前消费者实际权限、完整动态依赖、真实独立用户或完整业务效果。

最新 `dev_circuit_evaluation.py` 重算每行语义结果、路由、逐 cell 调用和 token 开销，重放原记录后仍返回 `prospective_arrival_authenticated=False`、`actual_consumer_use_verified=False`、`production_adoption=False`、`learning_improvement_bonus=False`。公开输出也不授权 settlement 或 consensus credit。这些 false 不是遗漏一个布尔开关，而是缺对应外部事实。

## 4. 已实修的真实路径问题

固定基线 `d078e4e...` 的 `circuit_work_from_rows` 只要求 token count 不超整个 Circuit 的上限；未约束各 cell 冻结的 `runtime.max_input_tokens`，也未独立重放 producer registry 的 `native_chat_v2` 和每个配置上限不超 Circuit budget 的关系。

因此可以保留 5-token 的 reader 实际声明，将该 cell 冻结上限改成 4，重新计算 node/model/bundle/request/END 等全部普通摘要，旧 reader 仍接受。旧实现也接受 max-input 为 bool/float/零/缺失、model 的上限超出 bundle 上限、冻结协议为 legacy/缺失但输出声明 native_chat_v2。它们不是简单 hash 不匹配，而是拥有自洽摘要的矛盾执行声明。

本轮已在原文件加入八行生产验证：每 node 的 runtime 必须是 dict 且显式 native_chat_v2；输入/输出的 model 上限必须为 exact positive integer，不能超出对应 Circuit 上限，实际计数也不能超过各自 model 上限。输出原有 generation / EOS 校验保持。

新增原 archive 的反例测试先在旧代码上运行，6 个方法中有 25 个子例因“应该拒绝而未拒绝”失败。另一个使用真实 `execute -> paired_performance -> COST/DELIVERY` 路径的工程测试，mock 的只是 worker 与计费来源；旧实现接受上述 5-under-4 矛盾并返回，说明拒绝缺口可到达出版边界。修后该例抛出 ValueError，原 worker 输出仍保留，但 COST/DELIVERY 均不存在。

修后 38 个精确选择的方法通过，包含现有 Circuit work、dataflow、router，新增 frozen model contract，原合法 Circuit 出版，新的出版拒绝和已有出版保护。两节点恰好达到各自 input cap 的边界正例通过。测试用时 0.208 秒；本轮没有加载模型、训练、执行原生支付或申请 GPU。

EOS 首次终止最初也被列为候选问题，但没有贸然修改：archive 固定的 producer 使用单输入 `generate(do_sample=False, ...)`，未明确钉住 `num_beams/num_return_sequences`，而生成配置可能产生终止后的 PAD 尾。只保留 EOS、不保留 PAD 和 strategy，无法对所有配置正确判断“EOS 必须最后”。应先版本化并冻结 generation profile，再增补这条规则；本次保留现有接受范围，避免误拒合法输出。

## 5. 对 PoUW 与权重直接编辑的实质约束

现有 NEURAL_WORK 将三件事分开：statement correctness、computational qualification、honest service availability。W1 目前需要 full recomputation；合法结构化矩阵、预计算、low rank/zero/sparse、失败尝试、receiver rejection amplification 等都影响真正的最廉价生产成本。源码一致或模型算得对不能替代这些分析。

解析算子或 closed-form/RLS 编辑越高效，越不能按声称的 BP 步数或传统训练 FLOPs 发放共识工作量。验证一个更新使冻结任务表现变好，与证明攻击者为此承担不可规避成本，是不同命题。建议学习奖励由独立的边际效用及完整资源成本支配；保留独立的共识 credit 判定。现有仓库已写出三类经济量分离，应沿此实现，不要将 `parameter changed`、CPU秒数或用户密钥数转成 chainwork。

同理，Cell 数量增长带来更多异质样本和并发试验，只是潜在条件。当前仓库证据还未显示固定预算下 learned Circuit 战胜 strongest single/shared/fixed-graph controls，也未完成多位独立消费者的真正未来任务采用。这些是用户原目标的实验关口，不能由新 verifier 或 HIA 文件数关闭。

## 6. 本次可交接的文件和集成方式

- `circuit-model-runtime.patch`：基于 d078 的两文件 patch。
- `latest/scripts/dev_circuit_evaluation.py` 与 `latest/scripts/test_dev_circuit_evaluation.py`：修后完整源。
- `RESULT.json`：before/after Git blob、SHA-256、日志 hash 和测试范围。
- `fetched-source.json`：32 个最初下载源/原 archive 的确切 Git blob。
- `before.log`、`before-publication.log`：原失败；`after.log`、`after-publication.log`、`focused-regression.log`：修后观察。
- `run-focused.py REPO_ROOT`：同一选择器在第一轮源码执行 38 个方法，在后续最终源码执行 40 个方法；只把原正例出版测试的 captures 限制到现有 Circuit archive。

本隔离下载目录无 Git metadata；按照 AGENTS 先执行的原 `scripts/project-preflight.sh --audit` 返回 128，原失败保存在 `preflight.log`。不得把此结果标为 preflight PASS。最终集成须在真实 checkout 执行未改动的 preflight，更新唯一开发计划的对应段落并保留必要 source-map 绑定；本代理未改任何远端或生产默认。

## 7. 同轮后续：零输入下界和真实 source-map 检查已闭合

以上 38-method、首次源码哈希和隔离 preflight 失败是第一阶段原观察，均保留。继续对照 Hepta 的 `measured_output` 后，发现 Chain 在重算 token 数组摘要、行 cost 和 outer summary 后仍接受两个 slot 的 `input_tokens=0`；producer 原合同要求至少一个输入 token。`zero-input-before.log` 保留这两个旧错误接受和空输出正例。最终只把 input 下界设为 1，output 仍可为 0，不更改 EOS/PAD 假设。

最终两份源码已整合进真实 Git checkout，未改 index、commit 或远端。未改动的 project preflight 在真实 checkout PASS（26 packages）。同一 focused runner 在最终共享源码执行 **40/40 PASS，0.227 秒**；原 38-method 结果仍绑定原字节，未被冒充为最终版本。最终增量、全量补丁、源身份和观察分别在 `zero-input-followup.patch`、`final-circuit-model-runtime.patch`、`ZERO_INPUT_RESULT.json`、`final-shared-focused.log`。

首次真实 source-map 检查因 sparse checkout 缺文件而 REFUSE，保留 `source-map-inspection.log`。随后恢复固定 d078 的全部 1,498 个缺失文件：每条路径、Git blob、字节长度和普通文件 mode 均与固定树核对。六线程用时 733.301 秒，下载已核验 blob 内容 186,517,614 bytes，另有 1,733,842 bytes 来自已有 Git objects；未使用 GPU 或模型。恢复阶段五份当前修改文件 SHA-256 前后完全不变。

恢复后的原 checker 首次完整检查成功；再纳入零输入修复、唯一 plan 的真实结果和 Hepta #8045 固定提交引用，更新同一个 plan 的 source-map 当前身份，并在最终五份源码上再次完整执行。最终结果：**exit 0，2,650 declared paths，`current_source_correspondence_checked=true`，0.8858 秒**。`status=HOLD`、`source_revision_bound=false` 和所有 qualification false 保持原义。所有 frozen inputs、path rosters 均未变更；这不是 native consensus 或生产资格通过。

最终 source-map SHA-256 为 `292e8380e5267044b2d80ec1e1af29ea9590e228919b0576b79c1eeb2dcabdbe`，aggregate blob-map SHA-256 为 `3cb8b4cdb038f0bec41300a82c58aa067111cd2c992c820c4d8714f40b0df853`。完整版本轨迹见 `SOURCE_MAP_FOLLOWUP.md`、`source-map-materialization-result.json` 和 `source-map-inspection-final.json`。本轮环境缺口和发现的三个 retained-runtime 合同缺口均已在所述 scope 内处理；第 3、5 节的外部执行、真实效用和生产资格问题仍不能由这些结构测试证明。

## 固定来源

- [main / release readiness](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/RELEASE_READINESS.md)
- [main / model commons](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/MODEL_COMMONS.md)
- [main / neural work](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/NEURAL_WORK.md)
- [main / business readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md)
- [main / adoption boundary](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs)
- [main / native training](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/cell_native_v1/execution.rs)
- [latest selected / paired evaluator](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/scripts/dev_circuit_evaluation.py)
- [latest selected / loop identity](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/scripts/dev_loop_identity.py)
- [historical Circuit evidence](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/evidence/cell-circuit-funded-evaluation-20261123/README.md)
- [failed main baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156)
- [scoped learning branch CI](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47434286217)
