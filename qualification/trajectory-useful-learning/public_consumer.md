# Hepta 本机观察与 Chain 原生消费边界

**修复后，两域的影子建议在并列时均弃权，后续观察仍能完成。两个版本的 8 个原始模型头全部与当前 Chain 原生分类器冲突。** 历史面板、同机建议和模型版本均无法提供独立消费或 FinalUse 证明。两个研究结果都为 `Refused`，历史判定保持 `Aborted`。没有注册消费者、签发凭据、提交工作、获得奖励或部署模型。

[冻结方案](public_consumer_protocol.md)只覆盖第一行。发现并列差异后，使用第二棵树在独立进程追加同样的对照。补测没有替换第一轮结果，两个结果均包含精确 Git 树、输入文件、原生入口及二进制摘要。

| Hepta 远端提交 | Git 树 | 并列时宿主行为 | 证据 |
| --- | --- | --- | --- |
| [b1fc655a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/host) | `3854755a404e966fd20cb74f3993aa2122d23724` | 给出首个最高分动作 | [原始结果](public_consumer_results.json) |
| [d5a5bf10](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d5a5bf1022fbac224599fbf21e2bdbfa3532af14/research/cell_utility/host) | `4270a0c10f1773d1cb64a09f3d27d1c094b3a8a5` | 当前步和重复帧均无建议，后续唯一动作可见 | [修复后结果](public_consumer_fixed_results.json) |

## 同一版本能核实什么

[离线检查程序](public_consumer.py)调用上游 `host.adapter.replay.run`，使用原公开模拟归档与历史面板 `06c71ef7`。两版各自重建相同事件、充分统计、读出和历史标签。撤回第二个训练来源后，重开存储并核对第一个来源的统计，最后撤回剩余来源和读权限，统计归零。下表是每一轮的数字。两次重放共用已暴露材料，独立任务增量为零。

| 域 | 模拟回合 | 结构帧 | 学习成功 | 失败 | 仅观察 | 入账步数 | 只读建议 | 历史标签匹配 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 航空 | 332 | 8,814 | 140 | 124 | 68 | 1,583 | 717 | 649 |
| 零售 | 760 | 21,323 | 491 | 117 | 152 | 6,142 | 2,033 | 1,881 |
| 合计 | 1,092 | 30,137 | 631 | 241 | 220 | 7,725 | 2,750 | 2,530 |

2,530 是面板内的全部目标步。其余 220 条建议对应每条观察回合的额外前缀，未计入上述标签对照。标签匹配衡量重放一致性，无法说明建议正确率或真实收益。没有调用在线 SDK、外部服务或工具。

最小反例在每个域都只需两个合成学习来源。分别观察空提示特征、单个调用、该调用的返回和回复，两个来源选择不同的首个动作。只使用本机结构帧。训练第一条后，第三方合成读者开启只读会话。将相同模型快照和前缀送入 Hepta Rust `replay` 和 `native_route`，唯一赢家与宿主一致。再学第二条后，旧会话的重复输入被拒绝。新版本恰有两个最高分，原生路由拒绝该输入。

旧宿主的 [`_Session.push`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/host/controller.py#L257) 仍调用 `argmax` 选择首项。补测中[修复后的实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5a5bf1022fbac224599fbf21e2bdbfa3532af14/research/cell_utility/host/controller.py#L257)跳过这一步，收到返回帧时又可给出唯一建议，成功结束为 `observed`，版本保持不变。原生程序仍以报错结束该次调用，双方只在“并列时不提供动作”这一点上达成一致。

两版均拒绝训练源撤回前开启的会话。读出恢复原值时修订号已经前进，旧版本仍被拒绝。原生计算与最终复查之间撤回读权限、撤回后重复发送，以及刚好到期时都被拒绝。检查假设同一可信本机控制器、私有状态和可控测试时钟。最终复查没有与外部副作用原子提交，不处理复查后撤回、时钟回退或多方共同回滚。

## 实际执行了哪些原生入口

[Rust 探针](public_consumer_probe.rs)在临时目录打开开发节点，只计算 `Node::cell_expected_from_owner` 的预期任务。使用[仓内合成样例](../../trillionnium/crates/trnm-pon-node/tests/data/cell_native_v1_oracle.json)的已知请求可通过。修改输入规范或字节摘要分别得到对应错误。[完整版本样例](../../formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json)可解码并通过加载器检查，改变版本标记或加载承诺则拒绝。这里从样例取加载上下文，只验证格式和一致性。生产环境还需要独立批准的上下文。

每轮将航空、零售各四个原始头，以及各两次合成建议和对应版本，一共 16 个 JSON 载荷交给真实解析器。第一条建议取唯一赢家，旧版第二条取并列时给出的动作，修复版第二条取撤回第二个训练源后恢复的唯一赢家。没有把弃权编码为提案。所有建议只做拒绝测试，未送往真实执行者。模型头来自公开历史训练，合成建议来自最小反例，两者没有拼成一份声称同源的消费证明。

| 检查 | 每轮结果 | 适用边界 |
| --- | --- | --- |
| [模型及所有者任务](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs) | 模型解析和所有者请求各拒绝 16/16 | 逐包计算实际字节摘要，确认请求因输入结构失败。把原矩阵单独放进合成样例的临时副本，8/8 得到 `CELL_MATRIX_SHAPE_OR_RANGE` |
| [完整版本 TCV1](../../trillionnium/crates/trnm-data-availability/src/cell/version.rs) | JSON 拒绝 16/16，原始 ASCII 版本另拒绝 4/4 | 需要完整模型根、环境清单、成员清单、上下文和生成代 |
| [张量清单 TMA1](../../trillionnium/crates/trnm-data-availability/src/cell/tensor.rs) | 拒绝 16/16 | 张量清单仅表示字节和元数据计划 |
| [Hepta 已授权制品交接 V1](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs) | 规范解码拒绝 16/16 | 仅测试原始载荷能否直接解析，未签发或验证任何新凭据 |

当前 `pon-cell-stateful-native-int257-v1` 接收片段任务、三类输出、基底、路由和三个增量矩阵。每个矩阵为 3×257，整数范围为 ±32,767。历史 Hepta 动作头使用二元特征、Q24 读出，形状为 15×65 或 16×65，含偏置。独立遍历确认 8 个头也都存在超范围值。即使只考虑输出，任何把 15 或 16 个不同动作映射成三个类别的单次编码都会合并至少两个动作，无法在所有标签上无损还原。未进行缩放、截断、填充或标签转换。实验不排除未来建立独立、经过所有者批准的动作消费者。

[宿主存储](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5a5bf1022fbac224599fbf21e2bdbfa3532af14/research/cell_utility/stream_owner.py)的版本绑定存储实例、修订号和统计字节。[Hepta 路由驱动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5a5bf1022fbac224599fbf21e2bdbfa3532af14/research/cell_utility/native_route.rs)使用固定第一代。传递同一快照可以核对数值，无法推导外部注册表中的当前代、环境承诺或撤回前沿。

## FinalUse 仍缺的事实

只读建议仅有标签、序号和版本。结果文件逐项列出 [Hepta FinalUse](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5a5bf1022fbac224599fbf21e2bdbfa3532af14/codex-rs/hepta-contracts/src/final_use.rs) 绑定的 5 个字段、授权的 8 个字段、Chain 所有者请求的 12 个字段及交接的 17 个字段。字段名对比只用于定位差距，无法验证外部事实。

1. 需要真实所有者分别确认使用主体、目的地、请求、范围和载荷。可信宿主要有独立的签发信任、授权代、可信时钟、撤回前沿与持久单次消费检查。
2. Chain 所有者还要提供匹配的模型任务、允许用途、时间窗、前态、策略与当前父块。其 `verify_cell_live` 明确保留当前权限、撤回和最终用途给外部所有者。原生预期任务和交接格式均不授予此权利。
3. [采纳、计量和后续自主消费](public_readback.md)还需独立控制与真实受益证据。这里没有运行真实效果入口或真实用户实验。历史预算、排除记录与资格均保持原状。

## 复验

在 Linux 可信本机上从 Chain 根目录运行。[离线测试](test_public_consumer.py)只需本仓。完整复验按[上游说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1fc655aa2f0371196f6ce69c39ca9456bae032e/research/cell_utility/REPRODUCE.md)准备模拟档案 `TAU` 和包含三个指定二进制的 `CELL_BIN`。将两个不同 Hepta 工作树的 `research/cell_utility` 绝对路径分别设为 `OLD_SRC` 和 `NEW_SRC`。新工作树还要能读取第一棵树的 Git 对象，以核对共享依赖。Hepta 二进制摘要变化时本配置拒绝复用既有记录。

本机 Rust 1.95.0 离线缓存缺少原锁定的 `serde 1.0.230`，原锁构建未完成。以下实测使用[隔离构建脚本](public_consumer_build.py)，只在临时副本用历史锁中的 `serde`、`serde_core`、`serde_derive` 1.0.229 与 `serde_json` 1.0.149 替换四项。两次独立构建得到相同探针摘要，两个结果分别再次逐字节复现。兼容构建不代表原锁已通过。依赖齐备时省略 `--compatibility-basis` 参数及其值，在新目录另行核对原锁。脚本检查锁文件与 SQLite 布局见证。运行器记录探针和所给锁文件的摘要，需信任本机构建者确实使用该锁。其他机器的探针二进制可能不同。

```bash
set -eu
bash scripts/project-preflight.sh
work=$(mktemp -d)
git show 8089632b9307882fdade69e20d951bcdcf6d3d15:trillionnium/Cargo.lock > "$work/prior.lock"
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_consumer test_public_readback
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CARGO_NET_OFFLINE=true
python3 -B public_consumer_build.py "$work/build" --compatibility-basis "$work/prior.lock"
trial="$work/trial"
python3 -B "$OLD_SRC/transfer.py" "$TAU" "$CELL_BIN" "$trial"
python3 -B "$OLD_SRC/transfer.py" "$TAU" "$CELL_BIN" "$trial" \
  --evaluate ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d
probe="$work/build/probe"
lock="$work/build/trillionnium/Cargo.lock"
python3 -B public_consumer.py "$OLD_SRC" "$TAU" "$trial" "$CELL_BIN" "$probe" "$lock" > "$work/base.json"
python3 -B public_consumer.py "$NEW_SRC" "$TAU" "$trial" "$CELL_BIN" "$probe" "$lock" --fixed > "$work/fixed.json"
```

从归档重新生成的权重和面板分别与原文件逐字节一致。上游神经网络基线在两个域均触发 100 轮未收敛警告，保留原配置。`trial` 含本机临时中间量，不能提交。报告仅输出汇总、类型名、证据绑定和拒绝状态。仅对本次冻结版本和输入作结论。
