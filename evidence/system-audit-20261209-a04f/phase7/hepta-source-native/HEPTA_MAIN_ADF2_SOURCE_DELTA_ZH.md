# Hepta 最新主线 adf2b4f：接线与证据适用范围增量审阅

日期：2026-12-10（America/New_York）。固定源码：`TrillionniumFoundation/hepta-private-ci@adf2b4fa67d9c8e4a1856ad390d94772cad5403c`；比较基线：`7b19b2269f57776d464d0f5364dd601a2765ba2b`。

**结论：新主线增加了有边界约束的原生任务 Head 推理，并加强了缓存、批次和持久文件初始化；本次增量没有接通默认自动演化产品闭环。原 22 项 source bridge 原生合同测试只适用于原固定源和专用锁文件，不可转移到新主线。**

本次只读源码审阅，执行了 Git/blob 字节核验，没有编译、运行新 Hepta 测试或资源实验，也没有变更其他仓库、服务或权限。不授予生产、共识、效果执行、模型收益或 FinalUse 资格。

## 1. 固定来源

[GitHub 完整比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/7b19b2269f57776d464d0f5364dd601a2765ba2b...adf2b4fa67d9c8e4a1856ad390d94772cad5403c)实际返回 ahead 15、behind 0、32 个变更路径，merge-base 等于 7b19。本次实际获取并逐字节校验了 27 个文件版本的 Git blob（adf2 的 23 个、7b19 的 4 个），覆盖下述推理、缓存、批次、日志、账本、租约、资格辅助、锁文件和关键未变入口。

32 路径另含插件管理、工作流和分支治理变更；它们没有被当作神经元演化或链集成完成的证据。本文件是定向增量审阅，不声称再次审完仓库全量代码。交付仅含本文档和源身份记录，不复制上游完整私有源码。

## 2. 新原生任务 Head

新增 [task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-neuron/src/task_head_native.rs) 共 376 行，Git blob `de86c6716dc495f257f16b3f17fea66d13f7b232`。

| 真实源码能力 | 精确位置 | 适用边界 |
| --- | --- | --- |
| 校验调用者提供的 manifest 外部 pin、权重摘要、精确形状及有限数值 | 97–138 | 不发现或下载网络权重，不证明数据可用性 |
| 262,144 个 f32 参数 / 1 MiB 权重 / 64 KiB manifest 上限 | 14–15、104–108、302–310 | 是有限任务 Head 合同，不是任意大模型的 P2P 聚合器 |
| gate、down、GELU、up 残差、task projection、温度缩放 | 175–257 | 输入已经是特征；没有 Encoder、优化器或持久循环状态 |
| 精确绑定 encoder/checkpoint/preprocess/generation/scope/purpose/revocation_epoch | 19–30、155–164 | 比较调用者 identity 与 manifest，不查询独立持久 authority 的最新撤销状态 |
| 强制 zero_state_only、SHADOW_ONLY、DENY_ALL，输出也固定拒绝效果权限 | 249–269 | accepted 只是分类阈值满足，不是准入、动作、模型采用或 FinalUse 许可 |

源 Head manifest/权重摘要在当前 validate_manifest 中接受编码和非零检查；不能据此推出已验证模型转换正确、训练来源真实或质量提高。该模块开头也明确：哈希绑定 owner 提供的字节 pin，不证明数据质量。

新增 [task_head_native_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-neuron/src/task_head_native_tests.rs) 包含数值参考、3073 宽特征、身份、模态、字节/形状与有限值边界等 10 项测试函数。**本轮只读了测试源码，未执行，不能写成新增 10/10 PASS。** 静态 Torch/erf 参考值亦不构成跨编译器、跨硬件逐位一致的共识数值规范。

## 3. Example 与 Throughput

[native_task_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-neuron/examples/native_task_head.rs) 是有界 JSONL 驱动：从显式本地路径加载一个不可变 artifact，逐行接受已有特征。82–94 行输出 task_admission_allowed=false、action_execution_allowed=false；没有 daemon 默认启动、注册/采用或 FinalUse 接线。

[native_task_head_pool.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-neuron/examples/native_task_head_pool.rs) 是明确受限的资源实验：

- 第 121 行允许 1/32/256/4096 个 resident Head；171–180 行反复解析同一 manifest/权重，每份拥有独立 Vec<f32>。
- 210–225 行 dispatch 和 226–242 行 fanout 为普通顺序迭代，不是独立训练的模型集合或网络节点并行。
- 246 行明确 independently_trained_templates=1；263–268 行明确 native_encoder_executed、new_training_or_calibration、new_independent_quality_trial、target_device_qualified 均 false，能量为 null。
- 合同要求 Linux /proc、固定 800 MiB address-space hard limit，并有 85 秒预算；它测量单进程内存和调用时间。本次没有实际运行输出，因此不报告新延迟、吞吐或内存实测值。

可借鉴的是分别观察冻结 Head 的加载、复制、调用与内存成本。未来网络吞吐实验必须另外纳入独立模型、Encoder、缓存命中/缺失、远端权重访问、版本切换、持久采用和链 finality；resident 副本数不能替代独立智能节点数，局部调用率不能替代共识吞吐。

## 4. 缓存与批次

[cell_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-infer-core/src/cell_worker.rs) 新增 scope_high_watermarks/minimum_generation（64–69 行），在同一缓存对象中拒绝旧 generation 与同键同 generation 的不同 feature。invalidate_scope_generation（146–172 行）支持独立 scope 换代；全局失效入口保留单调 floor（176–186 行）。

这些状态仍是进程内 BTreeMap/Option。其性质限于该对象生命周期；不能推出重启、多进程、多 owner 或磁盘回滚后的共同 floor。它们没有替代 Revoke 所需的独立持久 reservation/anchor/floor/history 事务，也未与 FinalUse 共用线性化 fence。

[cell_batch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-infer-core/src/cell_batch.rs) 376–423 行新增同 generation drain：不兼容 scope 队首留队并优先参加后续轮次。worker 最大 microbatch 被限制到现有 1024 上限，router 原始输入在排序/去重前有界。相关测试源码覆盖同键不可变、换代、独立 scope 与延后队首公平性，未计为本轮实际通过。

SharedWorkerPoolV1::drain（cell_worker.rs:291–304）只将内存请求组成 batch 并更新 groups_committed/activations_committed 计数。该函数没有执行数据库持久提交、链 finality 或有效神经元升级，不能按这些名称计算产品成果。

## 5. 持久化小修复

| 文件与位置（均为 adf2） | 实际变更 | 对审计的影响 |
| --- | --- | --- |
| hepta-agentd/src/plasticity_anchor_journal.rs:104–107 | 空文件写 header 前 seek(0)；测试采用初始 cursor=4096 | 修复 cursor 依赖，不新增跨 owner CAS |
| hepta-learning-ledger/src/witness.rs:56–69 | 创建 witness 先 seek(0)，有恢复测试 | 增强文件合同，不改变 CURRENT/FinalUse owner 边界 |
| hepta-neuron/src/metrics.rs:173–179 | 空指标文件初始化先 seek(0) | 初始化修复，不是模型效用证据 |
| hepta-memory/src/local_lease_outbox.rs:3508–3518 | SQL LIMIT MAX_LEASE_ROWS+1（4097） | 在判定超限前约束读入行数；仍是本地 lease |
| hepta-neuron/src/qualification.rs:134–148 | 规范排序键覆盖全部 8 个写入摘要的样本字段 | 修复相同时间/延迟样本顺序影响摘要；只评价提供的样本，authority 仍 DENY_ALL |

[固定提交与文件列表](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/adf2b4fa67d9c8e4a1856ad390d94772cad5403c)。上述实现及相关测试均为静态读取，没有执行测试或漏洞复现。

## 6. 默认产品接线未在本增量中完成

完整 32 路径比较未包含 hepta-learning-artifacts、selection/CURRENT、FinalUse、agentd neuron_runtime/config 的改动。以下最新文件字节另与已有 7b19 源文件比较，全部相同：

| 路径（codex-rs/ 下） | adf2 实际 Git blob |
| --- | --- |
| hepta-agentd/src/neuron_runtime.rs | 58b196367826f87b9a0c65f7d24fd229b8d47413 |
| hepta-agentd/src/config.rs | 0d1a54ed4e91bc44516d88575d116c12a193cfcf |
| hepta-learning-artifacts/src/owner_host.rs | 5d931c9800e28d9f0b92cc5fb3cf87d8cb1bd361 |
| hepta-contracts/src/final_use.rs | 3cc75fab4185789514e4ecc7522e52f1ca59249f |

[neuron_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/hepta-agentd/src/neuron_runtime.rs):3–7 仍明确 owner 组合本身不激活 daemon 启动路径；40–45 行仍通过既有 InferenceControlModelPort 调用。新 Head 被 lib 导出并由两个 example 使用，本次没有接入这条默认入口。

本增量没有提供默认“训练 → 独立评估 → 链 finality → 完整模型装载 → 持久采用 → 真实收益 → 下一轮训练”的产品执行证据。分类 accepted、identity 的 revocation_epoch 相等、缓存 generation floor 均不能推导为 FinalUse 效果权威。

## 7. 原 bridge22 的证据范围与下一次验收

原 native03 的 22 项合同、严格 Clippy 和 fmt 是真实历史观测；Hepta 固定 7b19，专用 integration lock SHA-256 为 `abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350`。这些结果继续有效，但只证明该源/图/样本。

最新 [codex-rs/Cargo.lock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf2b4fa67d9c8e4a1856ad390d94772cad5403c/codex-rs/Cargo.lock):14875–14885 将 serde_json 1.0.154 升为 1.0.157，registry checksum 同时变化；上游锁 blob 从 `3e7856fc44de06de3176d754197f39b0a7e4c8e9` 变为 `174aafd5408b5145c3910010ad43e1739c86b66d`。这里没有断言专用 integration lock 等于上游工作区锁。新源/图需要独立实际回执。

新版本验收至少需要：

1. 固定 adf2 完整原始工作区，在独立 sibling 集成；全部上游 manifest/source 字节不改，不只复制几个 crate 后修改继承项。
2. 正常 Cargo 解析专用新锁并保留完整 source/graph/features 对应与原始错误；原锁、原失败和 native03 结果原样保留。
3. 在准确新组合上运行必要的 22 项合同、严格 Clippy/fmt，分别记真实执行、未执行和失败；测试源码或旧结果不改标签。
4. 新任务 Head 若需接入，先建立保持 SHADOW_ONLY 的显式适配及 artifact/feature 身份核验；共享持久 fence、最新 owner 状态和效果入口闭合前，FinalUse/默认启用保持 false。
5. 独立质量、收益、分布式吞吐另有固定模型、数据分割、硬件、限额与网络条件的实验；template pool 不替代它们。

本次未执行这些移植步骤。局部源码改进有实际价值，但不使原目标的剩余 blocker 自动闭合。
