# 当前 V4 metadata CI 候选：真实执行检查点

## 已固定的工程交付

- 候选 commit：`9ce5aa0ad2cde90209de8f6189c2b91872bb5dff`
- tree：`d3bec1b678399d8b318de4a6ce778bb9a5b42578`
- 唯一父提交：`ff296105c8b2adb9173823254e0ef7901f89debc`
- 仅四个路径变化：原 metadata 工作流、新 CI wrapper、新十项普通合同测试、实施说明。原 V4 reader/config 和冻结七输入未改。
- 正常 Git 产生的相对 ff296 小包：12 个真实对象，37,048 B，SHA256 `aeb842d0a3a545991d4f2ed87829b0546f3cb942dfc7eda3fd6d657a556a83ed`。在另一个新建私有 bare 库普通 `index-pack --stdin` 实际 exit 0；没有声称全仓对象闭包。
- 完整 patch：46,215 B，SHA256 `e1a9f87d397a304f7342de7bf5919237a2d2abb1aa48d4356c43b5cb1a298d83`。

## 实际执行结果

| 观察 | 实际结果 | 边界 |
| --- | --- | --- |
| 新固定命名控制 | 31/31 注册、启动、成功；0 error/failure/skip；exit 0 | 原 21 个 V4 控制加 10 个 CI/报告合同控制 |
| 当前 HEAD V4 wrapper | PASS/HOLD；exit 0；4.671 s | 实际源是本候选 9ce5，不是将 ff296 或已发布 dd73 改名 |
| 固定历史 V2 wrapper | PASS/HOLD；exit 0；1.709 s | 固定 948/tree320ee2；原 V2 原始报告仍 source_revision_bound=false |
| 库存来源全量比对 | 1,839 实际 Git 路径 = 1,839 物化路径，逐 blob/完整字节对应 | 当前 generator --check 实际 exit 0；没有刷新或变更库存 |
| YAML 结构解析 | PyYAML 6.0.3 PASS | 十个真实 stage ID 与最终 outcome 字段完全一致；不是 Hosted CI 执行 |
| 原 131 控制的本地 serial01 | overall FAIL | 18 项第一模块 PASS；第二模块因本地 sparse 未物化真实 import 依赖，在加载阶段拒绝 |
| 原 131 控制的本地 serial02 | 300 秒明确 deadline 后 TIMEOUT | 真实补齐四个 import 源文件后运行；18 项第一模块 PASS，113 项模块未形成完成收据。exit_code=null，不能记 131 PASS |

当前 V4 仍实际读取 2,676 历史路径 + 1 强制补充 manifest、267 项 PQ 覆盖、完整 188 lock 包/边、132 metadata 节点、26 members、四个直接 consumer 和 28 个真实 metadata 源输入。保留的原始 Cargo 执行身份仍是 33e8，未把记录转授新 native 执行。所有资格 false/null。

历史本地验证用真实 948 Git 对象建立 2,707 路径、217,389,461 B 的独立投影；逐 mode/blob/SHA/完整大小核验通过，完整路径 map 已保留。没有声称该本地投影是全仓 checkout。Hosted workflow 使用正常完整历史 worktree，尚待真实新 invocation。

## 对应范围与工作流变化

四个改动路径与原 2,676 map、补充 manifest、七个保留输入的交集都为空。native manifest/lock 未改，旧 V4 content map 与 reviewed changes 保持原值。metadata 工作流本来不在旧 2,676 声明域内：本候选将其绑定到真实提交中的新工作流 blob，并用普通合同测试检查；完整 tracked worktree 的前后验证留在 Hosted CI 中执行，不能用 V4 的有限域报告冒充已经完成。

工作流显示名变为 `PQ current provider v4 and fixed V2 history`，job ID 为 `current-provider-v4`。继续使用原 600/540/60 秒时钟、原 131 控制的两进程 owner、原 source before/after、inventory、pinned checkout/upload actions 与失败保留。新步骤在同一个 deadline 内运行 31 项控制、固定历史 V2、当前 V4；最终重新计算完整两份报告，核验源、run/attempt/clock 和实际 stage outcome。

checkout 改为 fetch-depth=0，以便真实取得固定 948 和原 metadata execution commit；没有增加十分钟上限，也没有性能改善声称。完整 fetch、tmpfs owner、最终 stage 与 upload 需要一次实际 Hosted invocation；本地 serial timeout 不能推断两 worker 的 Hosted 状态。

## 明确保留的未解项

三个 native 调用仍是旧 `cpq1_current_gate.py`：CPQ1 full-content、PQ system continuation、throughput evidence。原 `test_cpq1_current_gate.py` 固定了它们整组命令。本候选不改旧 guard/test/工作流，不修改 QROM 参数、旧数学/历史 pin、native 选择器或生产标志。后继必须版本化整个对应合同，保留原 native 命令、矩阵、预算和 guard 测试。

根已读取的 b69 原始 CI artifact 的首个实际 source-integrity 拒绝是 `current source changed: tests/fuzz/Cargo.lock`。旧 provider guard 对 0.1.1 的要求是静态后继边界，不能把它改写成本次 CI 第一个实际失败。

## 纠正与失败原件

最初普通 sparse checkout 某 README 返回 pathspec 不存在，曾被错误推断为仓库缺项。后续真实 ls-tree 与完整 blob 读回已经纠正：两份 README 在 948/ff296 都存在；正常 sparse reapply 后物化字节完全一致。

- `qualification/full-pq-r3/README.md`：blob `66d63977a072bc53b4843361163b528d822cc1a2`，4,368 B，SHA256 `3638848626518b16f78dc48f76dce3e672b511591dbc49f9d7f499e4c6ac8270`。
- `evidence/pon-pq-account-native-20261028/README.md`：blob `2885a560883ff59e67411e8bec5813d2f132587a`，6,743 B，SHA256 `26d81c2637f34a717f05cfcd3ff6c1b509083ec3fe3dea90df0eacbc83c08f2f`。

`legacy-profile-evidence-absence01.json` 保留了早期错误文字和实际已显示 present=true 的原观察；`legacy-profile-sparse-correction02.json` 明确纠正，最终源码文档没有缺失断言。这不是产品 blocker。两个 serial 控制失败/timeout 的全部原 stdout/stderr/JSON 也保留，未覆写为成功。

## 发布与后继验证

本代理没有 push、改发布 checkout 或运行 native/攻击复现。根可正常导入真实对象并合并保留 9ce5 执行祖先。合并后的实际 HEAD 要重新执行 V4 对应门和真实 Hosted workflow；不能把本候选的本地结果当作新发布 HEAD 已通过。当前已发布 dd73 身份由根独立维护。
