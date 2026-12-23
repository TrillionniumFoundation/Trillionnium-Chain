# 面向原始全模态目标的阻塞项

状态日期：2026-12-23。主干基线和研究快照见 [SCOPE.json](SCOPE.json)。
这里按可验证出口记录进展，不用源码数量或规范完成率代替系统完成率。

| 编号 | 阻塞项 | 当前状态 | 关闭出口 |
|---|---|---|---|
| J1 | main 无保留 outcome/successor 联合配对的经验模型 | 本轮已关闭这个原语缺口 | `5b8a332f…`；不可变联合模型、去重、精确计数、工作限制和原有 crate 回归通过 |
| J2 | main 无直接消费联合律的固定风险递归 backup | 本轮已关闭这个限定 profile 的缺口 | `fdf5fe17…`；冻结 continuation、稳定 F64、缺值/下溢拒绝、共享 successor 梯度和动作翻转测试通过 |
| J3 | 新联合 fit 没有复用 frozen dataset ingress | 本轮已接入既有 membership admission | 新 verified wrapper 与错误 evidence-set 回归通过；原始 outcome 语义仍需数据 owner 保证 |
| J4 | 逐动作 control 不自动累计整轮候选预算 | 本轮已关闭完整候选表的结构预算缺口 | `868c6503…`；同一冻结输入，1..=64 唯一动作，整表预检，失败无部分结果；65/65 crate tests；实际 CPU/latency 和跨表预算不在该计数内 |
| M1 | Merton 权重和计算份额混为一谈 | 定义和条件已明确 | [THEORY_ZH.md](THEORY_ZH.md) 区分物理混合、计算时钟和随机动作；不套用通用逆协方差公式 |
| M2 | 将平均条件效用误作全局初始效用 | 公式已明确；实验按两者分别报告 | root exponential moment 必须按初始 context 分布聚合 |
| M3 | 学得 continuation 与本层样本的数据依赖 | 限定有限模型的推导已补全 | 独立阶段采样、条件集中、全动作事件与两条 1-Lipschitz 归纳；不自动覆盖共享参数或自然连续状态 |
| E1 | 没有真实四模态 encoder bank | 已有研究线关闭特定 E64 范围 | `7d005e380…` 的聚合回执记录 16 上下文、64 forward、16×4×768 bank；本轮未重新核验私有原包 |
| E2 | encoder bank 到可训练 Hepta 初值的自然任务桥接 | 未闭合 | 使用 E64 等真实特征完成可训练 adapter、明确缺失模态与状态充分性，并保存独立输入上的实际输出 |
| G1 | 自然文字、声音、图片、视频共同生成的 decoder 与损失 | 未闭合 | 实际四种可交付输出、语义一致性和缺失/退化输入的质量证据；类别读出不能替代该出口 |
| C1 | native backup 到实际生成控制器的状态/动作/预算接线 | 未闭合 | 同一当前状态、目标、模型、continuation、可行动作和成本 profile 的显式映射；真实 successor 回填；不绕开 owner 约束 |
| C2 | 正风险经验律的总体校准与稀有事件覆盖 | 未闭合 | 独立 episode/model-version 拆分下的联合律校准、尾部敏感度和多步误差；经验 support 本身不是总体保证 |
| T1 | 全模型 NDU 训练和动态生成反馈 | 未闭合 | 梯度覆盖 encoder、动力学和 decoder；记录 law-changing 项、停止/reset 处理及冻结运行版本；真实训练/验证分离 |
| T2 | 相对强基线的总质量与成本优势 | 部分小任务证据，目标未闭合 | 等实际预算下对最强固定 schedule、risk-neutral、普通训练和同类联合生成器比较；保留负结果与控制器/decoder 成本 |
| H1 | HIA 全模型数值与训练后端 | 未闭合 | 目标 profile 的浮点/定点数值规格、tensor/device 能力、实际 kernel 和整体延迟；当前整数 direct profile 只能支持合适的窄控制内核 |
| P1 | 普通 Agentd 的 invocation provider、evaluation trust 与神经状态 owner 装配 | 固定 main 上未闭合 | 在普通入口实际装配并测试对应 provider/trust/state owner；不能以空 evaluator 或 synthetic receipt 替代 |
| P2 | canonical ProductRunner 评价 provenance 接入 Agentd | 固定 main 上未闭合 | 生产合同所列 qualification receipt 消费路径与独立 cohort 统计组合完成 |
| P3 | 长期独立评价、选择、canary、回滚和发布 | 未闭合 | 真实 owner、未来观察窗口与目标主机验收；状态机类型和单元测试不能替代这些执行证据 |

## 已有结果对下一步的约束

12/23 continuation 分支已经报告真实 joint-digit 的小幅效用提升，同时保留控制器耗时；初值/phase 三臂训练相对固定 phase 有正增益，相对 direct MLP 的均值仍较低。HIA action-choice 路径在已测 NumPy 实现上增加延迟。批量 phase forward 的加速是特定 CPU batch 的执行结果，并非训练质量或 HIA 全模型加速。

所以后续应优先复用真实 E64 bank、可训练 phase 及已测 continuation 基线，把自然联合生成与真实成本接起来。重新做一个没有输入语义的四个数值槽，或只延长运行时间，不会关闭 E2、G1、T1、T2。

## 本轮的外部执行边界

本轮先实查 hepta-runtime 的 Colab/Kaggle 路由。Colab readiness 成功且允许申请 CPU；查询时未列出可复用活跃 runtime。Kaggle readiness 在认证刷新处返回 401。这是当次观察，不是平台永久不可用的结论。后续合成联合律实验的实际申请、执行和收取结果存放于 `cloud/`。

Colab 原任务的 IOPub 后续诊断直接发现 `public_resource_contract_mismatch`：
private CPU600 合同配 `private_inputs=null`，在科学子进程启动前被 public 合同校验拒绝。
科学结果来自完整本地 fallback。取消已请求，但 ledger 仍为 unknown；规范 release
因 `RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB` 被拒绝，停止/释放未确认。
未改写 ledger、allowlist 或 release map。需要运行时维护者提供覆盖“已派发但前置校验失败”
的 canonical recovery；本轮不能将该资源回收 blocker 标记关闭。
原错误与脱敏诊断见 [parent_reconciliation.json](cloud/parent_reconciliation.json)。

没有创建按小时重复的续研任务。未把启动一个长作业解释为完成持续主动研究，也未宣称全部阻塞项关闭。
