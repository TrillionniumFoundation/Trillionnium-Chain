# 公开训练制品进入原生历史评估

**可以接入官方开发节点，范围限于三分类源代码归属任务。** 本次从公开源码重新训练整数模型，按官方结构逐项保留全部 3,855 个参数。历史构建与当前兼容构建各完成 13 次样例生成、26 次独立历史核验。每版 24 条输入的特征、路由、整数分数、预测和状态均与复算吻合。7 个不合条件的输入都被拒绝。没有授权、安装、发奖或用户使用。

[原预案](public_native_fit_protocol.md)冻结于 b0b8aab14f19597026faa6a5809e4f9a6deec669。[汇总](public_native_fit_results.json)包含原生二进制、共享源码、训练制品、评估包和程序摘要。只保留计数与汇总。厂商代理动作标签和本实验三类文件归属含义不同，[既有不兼容结论](public_consumer.md)保持有效。

## 训练与质量

使用公开历史源 8089632b9307882fdade69e20d951bcdcf6d3d15 的所有者清单，执行原有 [model_loop](../../formal/pon-nakamoto-v1/experiments/model_loop.py)。按文件划分、片段内容去重，1,601 个训练片段来自 189 个文件，另有 125 个校准片段来自 33 个文件。原训练器先做八步共享基座训练，再作三个非同分布分片的局部训练与校准路由训练，均按原设置各 120 步。本实验未检验这些步骤能否被其他学习算法替代。

[冻结评估包](../../formal/pon-nakamoto-v1/evaluation_bundle.py)使用现有模型、最佳单专家、专家均值与合并训练四项对照，在校准集按文件等权精度锁定最佳单专家。随后独立复算三个分区的逐项预测与全部四个对照的正确数。结果均与原程序一致。

| 已暴露分区 | 片段 / 文件 | 候选正确 | 单专家正确 | 候选文件等权精度 | 单专家文件等权精度 | 文件胜 / 负 | 原统计门 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 评估 A | 371 / 33 | 231 | 233 | 71.3540% | 72.3577% | 5 / 4 | 未过 |
| 评估 B | 302 / 31 | 178 | 184 | 79.0983% | 77.8371% | 6 / 4 | 未过 |
| 消费 | 430 / 34 | 277 | 287 | 71.3043% | 68.7239% | 6 / 4 | 未过 |

片段数量较多的文件对正确总数影响更大。按文件等权后，B 和消费分区的差值方向改变。三个分区的有效胜负对均未达到[原判据](../../formal/pon-nakamoto-v1/evaluation.py)的四重比较门槛。未依据评估结果改选对照。这里的“消费”是原训练程序的分区名，与真实外部使用无关。

## 等值表示成立的条件

[公开模型](../../formal/pon-nakamoto-v1/model_contract.py)是 14,002 字节、比例 1,024 的 hepta-source-owner-linear-256-v1。先按完整公开契约核对标签顺序、特征、来源、维度与数值范围，匹配外部固定制品摘要。再将基座、路由和三个增量的 3×257 整数矩阵原样保留在 13,783 字节的 [Node 模型](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)结构中。两种结构的身份摘要不同，外层约束继续由[对照程序](public_native_fit.py)独立保留。直接把原格式放进节点请求的模型字段得到 `CELL_INPUT_SCHEMA`。没有添加特殊解析路径。

1. 只有原始公开片段按相同分词、截断、符号计数、裁剪及偏置得到相同特征 x，才可比较该行。[节点预处理](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1/source.rs)自行计算特征，未接收已算好的向量。
2. 全部特征和专家启用，路由与分类均在并列时选最低编号，关闭工具与训练，弃权阈值为零。路由 e 由最大路由分数选出。公开模型对类别 c 给分 B[c]·x + D[e,c]·x，原生模型在此基础上加记忆 m[c]。当 m 为零，两者逐类整数值相同，因此预测也相同。
3. [原生状态机](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1/execution.rs)处理一行后将 m[c] 更新为向下取整的 (3m[c]+8192 sign(logit[c]))/4。后续行即使路由不变，也可能改变分类。复算使用同样的有符号向下取整。运行器核对完整后状态及未改变的模型。

## 原生检查与拒绝

按每类任务标识升序选择前四个可还原的纯 ASCII 片段，共来自八个公开文件。12 条分别以零记忆启动，再按同一固定顺序合成一个 12 步的人工连续对照。冷启动正确 6 条，连续状态正确 7 条，5 条预测发生改变。连续组有意混合公开片段，只用于显示记忆差异，不是跨主体共享状态的许可。后续[全量预案](public_native_fit_full_protocol.md)按文件隔离。

[进程驱动](public_native_fit_node.py)在临时目录创建开发节点，沿用[官方历史测试](../../trillionnium/crates/trnm-pon-node/tests/cell_native_v1.rs)的创世时间、父状态设置、工作参数和步数上限。先写完本机样例所有者的全部预期输入并单独固定摘要，再用 [CLI](../../trillionnium/crates/trnm-pon-node/src/cell_native_cli.rs) 的 `cell-prove-reference` 生成，每一份交给两个新的 `cell-verify-historical` 进程独立重放。每次核验均检查五个原生计算块。重复历史核验得到完全相同的结果。两版的节点状态查询前后均无变化。每版的预期输入合计 260,164 字节，生成的历史核验材料合计 7,196,353 字节，不含重复读取和通信开销。

| 负对照 | 两版原生结果 |
| --- | --- |
| 原格式直接嵌入 | CELL_INPUT_SCHEMA |
| 状态保留另一模型摘要 | CELL_STATE_MODEL_ARTIFACT |
| 错误矩阵宽度 | CELL_MATRIX_SHAPE_OR_RANGE |
| 类别超出范围 | CELL_INPUT_LABEL |
| 错误预期输入摘要 | CELL_OWNER_ADMISSION_SHA256 |
| 借用另一任务的历史材料 | CELL_EXPECTED_CONTRACT |
| 将过期样例送到实时检查 | CELL_LIVE_START_WINDOW |

这是真实历史计算的功能对照。开发样例所有者与训练者由同一实验控制，缺少独立授权、当前撤回检查、实际受益人的决策与使用记录。验证没有承诺安装、提交区块或使用模型。原生返回的当前所有者检查、操作消费、检查点提交、FinalUse、外部交付、质量、工作成本、共识与激活标志均为假。[独立版本核查](public_version.md)说明为何其他登记或消费报文也不能自行提供这些事实。

## 复验

[运行器](public_native_fit_run.py)需要 Linux、Python 3.11 以上、NumPy、cryptography、Git 对象与受信构建。原始程序会调用其他固定模块，按原实验环境运行。两个 CLI 直接使用项目开发接口。历史二进制来自该历史源码工作区的已有构建，按该工作区锁文件声明版本。当前二进制来自冻结时的本仓源码，使用 Rust 1.95.0，单线程离线构建。CLI 和模型相关文件逐一核对相同，存储等其他节点代码有变化，完整 crates 树分别绑定。

本机缓存缺少当前锁中的 serde 1.0.230 和 serde_json 1.0.157。当前实测仅在[隔离副本](public_consumer_build.py)复用已登记的四项兼容替换，原始锁没有通过本机验证。缓存齐备时可以另建副本并传入 None，分开报告。程序核对外部给定的二进制摘要和锁文件摘要，二者的构建对应关系仍依赖本机构建者。不得将未经审查的二进制路径传给本地研究脚本。完整仓库从根目录运行以下命令。OLD_NODE、OLD_SHA256、CURRENT_SHA256 由受信构建者提供，两个构建的本机摘要见报告。不同构建路径可能改变二进制摘要。没有独立来源提供生产版本固定值。

~~~bash
set -eu
bash scripts/project-preflight.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d)
export work
git show 8089632b9307882fdade69e20d951bcdcf6d3d15:trillionnium/Cargo.lock > "$work/prior.lock"
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_native_fit
python3 -B - <<'PY'
from pathlib import Path
import os
from public_consumer_build import stage
root = Path(os.environ["work"])
stage(root/"build",root/"prior.lock")
PY
export CARGO_TARGET_DIR="$work/build/target"
cargo build --locked --offline --manifest-path "$work/build/trillionnium/Cargo.toml" -p trnm-pon-node --bin trnm-pon-node --jobs 1
grep 'cargo:rustc-cfg=trnm_sqlite_layout_witness' "$CARGO_TARGET_DIR"/debug/build/trnm-sqlite-io-boundary-*/output
export CURRENT_NODE="$CARGO_TARGET_DIR/debug/trnm-pon-node" CURRENT_LOCK="$work/build/trillionnium/Cargo.lock"
python3 -B public_native_fit_run.py "$OLD_NODE" "$CURRENT_NODE" "$CURRENT_LOCK" --historical-pin "$OLD_SHA256" --current-pin "$CURRENT_SHA256" > "$work/test.json"
cmp "$work/test.json" public_native_fit_results.json
~~~

首次整理汇总时，原评估包的 groups 字段包含公开文件列表。已改为只保留数量并重新运行。未保存逐项输入、预测、权重或核验材料。历史源必须在本地 Git 对象库中可读。原始模型训练结果及评估包的精确摘要是本次实测后固定的回归标识，不能作为外部预先授权。
