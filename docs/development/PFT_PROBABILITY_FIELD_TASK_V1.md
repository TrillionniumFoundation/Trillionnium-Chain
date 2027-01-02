# PFT 概率场 FieldTask：Stage 1 独立入口

状态：源码实施候选；本次只做静态解析、接口核对与字节冻结。六组测试尚未执行。
既有九个 FieldTask 产品文件及其 profile 保持原字节；不改旧分派、共识、资金或原生消费者。
唯一开发计划仍是既有 TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md；本文是新入口规格，不另立开发计划。

## 1. 已实现的第一阶段

新增独立的 validate_task / execute_task / verify_result 和 CLI，支持 FieldUpdate、FieldEvaluate。
新 family 为 gaussian-positive-probability-fixed-basis-v1；profile 使用 stage1 命名空间。
严格对数区间与训练 NLL 充分接受门没有接入，acceptance_policy 明确以 no-nll-stage1 结尾。
本阶段的 verified 只表示声明数据、原始统计、已保存更新关系、保留界及查询数值通过。
没有严格 NLL 门时，不返回 reference-training-NLL-nonincreasing，也不接受请求方自报的下降证书。

生产依赖逐字固定：
- Gaussian base SHA256 a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad，Git blob 738a1c3a332f01a54247f95745529dcc7cc3f17b。
- Probability producer SHA256 b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67，Git blob a1b24c83ca29bf317094c6b7c6e59a453e822a13。
- 仓库 TrillionniumFoundation/hepta-private-ci；本适配器不复制或修改生产算法，运行时显式传入上述源码文件。
- 实际调用 responsibility_counts、merge_counts、update_from_counts、probability_outputs；不调用 fit_probability_readout 的额外训练预测诊断。

完整设计依据为 hepta-papers@4d3df52237c59e5cde221c9a5ab43d36e8307584 的
research/pft_fbsde_hepta/shared_gaussian_field_20270102/PFT_PROBABILITY_WORK_PROFILE_INTEGRATION_DESIGN_V1_ZH.md，
blob b55a7e84e979a30ac54a62265d78be54c4749cd9。本实现明确修正其 6.2 节的数值对象：生产更新包络取保存的 Ctilde，参考计数区间只负责来源与误差核验。

## 2. 场与任务语义

wrapper 精确字段为 schema、family、numeric_profile、class_ids、base_field。
base_field 保持 hepta.gaussian-decoupling-field.v1 / gaussian-mixture-analytic-fbsde-v1 / numpy-binary64-logsumexp-v1。
B 的每项严格正，实际 binary64 行和仅在 1e-12 容差内；不把容差改写为精确 simplex。
centers、masses、ell2、sigma、nu、T、K/D/V、类别顺序固定；候选仅能改变 B。
第一版是原 zero-driver Gaussian family，拒绝 feedback H、fixed-head、ridge、protected_x 或任意新终端条件混入。
查询输出 raw p(t,x)B，以及请求时的相应 Z；输出不做 post-hoc normalization。
给定 X 是外部输入；本入口不执行或认证 encoder/tokenizer。terminal 仍是登记解析场在 T 的读出。
归一化 decoder 仅用于系数保留界的条件性解释，不改 raw Y/Z 或宣称归一化后的同一个 BSDE。

manifest 使用完整精确字段集合、外部 expected_manifest_sha256 和原始 payload 字节 hash。
Update payload 恰为 parent、dataset、partition、query；Evaluate 恰为 field、query。
旧 ValidatedTask 不被此入口接受；新的 ValidatedProbabilityTask 也不会被旧 unpack 接受。
每个入口重新核对不可变字节；同一次调用内使用已核验 context，不跨请求缓存。
raw wrapper hash 和按 GaussianField.to_json 规范化数值后的内部 parent hash 分别保留。
source pin 只绑定代码字节，不提供代码签名、数据真实性或物理执行认证。

dataset 精确字段为 schema/source_id/class_ids/rows；每行恰为 sample_id/x/label/weight。
sample_id 唯一，label 为整数，weights 非负，允许全部为零；每行另绑定规范 JSON 内容 hash。
partition 的 ordered_shards 必须精确一次覆盖所有行，包含零权重行，不许缺失、重复、额外或空 shard。
每个 shard 绑定同一个内部 parent、dataset、partition、shard ID、有序行内容 digest、行数和 raw total weight。
counts-only、局部分片先归一化再平均、换 parent 复用 counts 均不属于此契约。

## 3. 真实生产流程

每个 shard 对同一 B0 计数；merge_counts 按声明分片次序相加 raw C；仅调用一次全局 update_from_counts。
候选 B1 在全局行 n_j>0 时为 c B0 + (1-c) Ctilde/n_j；全局零行逐项保留 B0。
活跃行未观测类别按 c 缩放，不能按列把它错误地当零行保留。
全局 W=0 时是 identity/no-op；平均 NLL 未定义，并不记为模型改善。
probability_outputs 总会计算 Z，即使只请求 raw_probability_u_at_t_x；生产预算与日志包含此成本。
source loader 在验证固定 hash 后从已读源码字节载入，将概率模块的 GaussianField import 绑定到同一 base module。
运行缺 NumPy/SciPy、源码不符或数值拒绝都会保留异常；没有替代算法、重试或静默修复。

## 4. 完整行来源复算与参考数值对象

独立 reader 不导入 producer、NumPy 或 SciPy，使用标准库 math 重建所有训练行的 Gaussian gates。
参考对象是本次实际得到、随后按精确有理数解释的 binary64 gates，不是理想 exp 或跨主机 libm 的证明。
对每行计算 g_j B0_jy / sum_l g_l B0_ly；权重先除同一个精确全局 W。
每次贡献以 128 位 dyadic 向外取整；逐 shard 与全局累积区间均保留，零权重行仍核验覆盖和 gates。
结果包记录完整参考 gate 数组及其 digest；输入样本未抽样、未截断。
生产者每个 raw count 除以同一 W 后与参考区间对照，误差须逐项小于 1e-12 + 1e-10*scale。
全局误差包含各 shard 的偏差上界以及保存 global Ctilde 相对保存 shard counts 精确和的聚合误差；l1 上限 1e-8。
raw merge 另按 binary64 RN 顺序复算，不能只靠宽误差门接受任意聚合。
这些检查认证“与给定行一致”的数值范围，不认证 source_id 所称外部来源或编码器。

## 5. 保存计数的更新操作与独立包络

本阶段严格把两个数值对象分开：
- 参考 counts 区间：用于原行来源及误差核对；未来可为 NLL 门提供数据依据。
- 保存的生产 Ctilde：用于实际更新操作及舍入检查；不拿前一个区间代替这条运算轨迹。

给定每行保存的 Ctilde，精确求和 S，并对 V-1 次非负 binary64 加法建立保守包络：
u=2^-53、eta=2^-1074、m=V-1，误差上界为 (m*u*S + m*eta)/(1-m*u)。
保存的 producer row_total 必须位于此包络；正行的下界触及零、溢出或过宽时拒绝。
这允许 NumPy 的不同加法树，但不证明物理执行用了某棵树。
给定已核验的保存 row_total，reader 自行以整数/有理数实现 binary64 round-to-nearest ties-even：
RN(c*B0)、RN(1-c)、RN(Ctilde/row_total)、RN(complement*empirical)、RN(retained+increment)。
保存的 B1 必须逐项等于这个指定顺序的结果，同时落在 row-total 包络传播得到的系数包络内。
这不是浮点近似残差门；正贡献下溢和保留项下溢拒绝，最大系数包络宽度 1e-8。
严格舍入检查以登记的 IEEE binary64 操作为条件；source/receipt 仍不认证真实设备或执行历史。

## 6. 保留界和未实现的 NLL 门

reader 对实际 B0/B1 系数计算精确 rho=min(B1/B0)、s0_min、s1_max，
gamma=min(1,rho*s0_min/s1_max)，并比较预先绑定的 required_floor 有理数。
附带 (1-gamma)/gamma 的有理 NLL 退化上界，条件是 common nonnegative gates、正分母、归一化诊断 decoder。
该界独立于 counts 来源真假，因此必须与来源/更新检查并列；它本身不证明训练成功。
本阶段不计算严格 log 区间、不返回 reference surrogate gain 下界，也不重新预测训练集 NLL。
有权重的 Update 返回 reference_training_bound=not-implemented-stage1；W=0 返回 noop-undefined-mean。
FieldEvaluate 返回 not-applicable；严格 NLL policy 的请求会在 manifest 分判时拒绝。
全局收敛定理、水位更新器与当前一次 binary64 fixed-parent step 是不同对象，本入口不声称实现完整收敛迭代。

## 7. 有界资源和观测

K<=64，D/V<=32，训练行<=256，shards<=16，查询行<=32，参数总数<=8192。
单 payload/result/readback<=2 MiB，payload 总量<=8 MiB；另有逐数组及基于形状的 work budget。
在 producer evaluate/noise 分配之前检查 N*K*D、N*V*D 和实际 Z 路径预算。
参考整数正规值<=8192 bits；中间临时有显式有限界；最多 2,000,000 个受控算术检查点。
检查点计数不是全部算术操作、FLOPs、能耗、执行认证或收益；它只提供确定的算术拒绝预算。
结果预估覆盖 shard counts、参考 gate 数组、dyadic 端点字符串和 receipt；实际最终编码再检查字节预算。
某个 K/V/shard/rows 组合即使各轴未超限，也可能因完整证据包预算而提前拒绝。
预算不足不减少样本、不放宽数值门、不改变 c，不补跑另一精度。
reference 失败或预算拒绝时保留原因、检查点和实际 API 阶段耗时；序列化拒绝不会变成通过。

producer receipt 记录被调用顶层 API 的进入、返回或异常，以及包含其内部成本的 wall/CPU。
它不逐个认证 NumPy 内部 kernel；嵌套耗时不可重复相加收费。
API receipt 明确止于最终结果编码之前；CLI 外层 RUN_RECEIPT 覆盖调用与文件输出，仍排除 receipt 自身编码。
CLI create-only，新建绝对输出目录；已有目录、无效源码、结果写入失败均不覆盖既有材料。
生产失败及序列化失败的 ERROR 保留已经观察到的 producer 调用，不把“无结果”记为“无计算”。

## 8. API、CLI 与首轮六组测试计划

API：pft_probability_contract_v1.validate_task(manifest_raw, expected_hash, payloads)；
pft_probability_task_v1.execute_task(task, base_module=..., probability_module=...)；
pft_probability_task_v1.verify_result(task, result_raw)。
独立 CLI 提供 validate / execute / verify，显式 --manifest、--expected-manifest-sha256、重复 --payload name=path、--output。
execute 另给两个源码路径；verify 只读 --result，拒绝传入未使用的 producer 模块参数。
输出目录只新增 REQUEST、RESULT/READBACK/ERROR 与 RUN_RECEIPT，不能据此触发任何原生 owner。

test_pft_probability_task_v1.py 写好六组纯合成用例，尚未执行：
1. 不可变 Evaluate；独立冷进程禁止导入 NumPy/SciPy/producer，再读回。
2. 不等权两 shard raw (1,9) 合并，c=0.5，B0=(0.5,0.5) 得保存 B1=(0.3,0.7)；另接两个正质量、不同 B0 的非平凡 Gaussian responsibilities。
3. 缺行、重复、额外 ID、类别顺序、错误 family/kind、额外付款字段、错误 policy 与 payload pin。
4. 局部归一化错误及换 parent counts；伪造候选查询使点值相符后，仍由来源复算拒绝。
5. 全零权重 identity；zero mass 全局零行；活跃行未观测列；零行被偷偷更改时拒绝。
6. 候选微扰超过精确更新关系、经济字段注入、JSON 重复键/NaN/非零下溢、行预算及算术预算拒绝。

静态计划为八次 execute_task（1 Evaluate、7 Update）及十二次 verify_result（其中一次冷进程）。
这些是待执行路径的计划数量，不是观察结果。需要显式 PFT_BASE_MODULE 与 PFT_PROBABILITY_MODULE；缺依赖直接失败，不 skip。
测试没有访问 digits、标签库、质量选择或任何资金路径。首次运行由根代理审阅冻结后另行安排，历史未执行状态不回写。

## 9. 效果边界

readback 分开返回 numerical_task、count_source_consistency、saved_producer_count_update、coefficient_retention 与 reference_training_bound。
model_improvement=not-evaluated；actual_consumer_use/native_payment=not-observed-by-this-verifier；reference_service_settlement=not-run。
source_provenance_authenticated 和 producer_execution_authenticated 为 false；additional_consensus_credit 为 0。
native_loader_wire_compatible、current_native_adoption_verified、全部 authorizes_native_* / authorizes_consensus_weight、production_activation 均为 false。
这描述本 reader 的权限；并不否认 Chain 已有独立的 funded-service 开发链资金路径。
数值 verified 不能自动升级为有用性、实际消费、付款、原生载入、HIA 或共识权重。
