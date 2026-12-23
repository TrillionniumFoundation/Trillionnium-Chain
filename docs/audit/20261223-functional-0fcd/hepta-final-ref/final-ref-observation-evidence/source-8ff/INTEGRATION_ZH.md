# 联合估值接入现有生成 owner 的最小方案

这是基于 `17568f4011b1947a3731dbc764689244b6ef0ac5` 的既有 controller 和本轮 `fdf5fe1738fc9adc81e34357f9913c5a6a77e485` 联合估值接口的接线设计。本文件中的适配函数尚未实现；不把设计签名计为生产接线完成。

## 1. 复用的代码与一个必要区分

- `codex-rs/hepta-ndu/src/feedback_generation.rs` 已导出二动作 `Emit/Refine` owner。
- `codex-rs/hepta-ndu/src/modality_portfolio.rs` 是四模态 MP1 owner，动作是 Emit 加四个具体模态的 Refine；专用 binary 用 `#[path]` 引入，类型目前是 `pub(crate)`。
- `codex-rs/hepta-bellman-operator/src/joint_entropic.rs` 提供一步固定风险的联合估值，不提供 STOP、decoder、预算或真实执行。

四模态不能压缩为一个匿名 Refine 值，否则会丢掉选中的模态及随后确认哪个 latent 的依据。最小四模态接法应复用 MP1 协议，或在现有模块内加入适配器；不复制另一套预算状态机。

## 2. 建议的研究接缝

输入为既有 session、不可变 joint model、冻结 target、当前状态映射、动作映射、净 outcome 合同、外部 Emit 终端值及其来源、共享 WorkControl。输出为既有 decision 和完整估值记录。

执行顺序必须是：

1. 读取 owner snapshot 与适用目标、模型、成本 profile。
2. 核对建模时与当前推理使用的 state/action 编码。保留模型的可复用状态身份与本轮 session 身份的区别。
3. 用 owner 的真实规则确定合法动作和完成全部输出所需的 reserve。
4. 对所有仍合法且有支持的 Refine 动作，使用同一 model/target 计算值；任何合法动作缺支持或缺 continuation 都拒绝本轮估值。
5. 检查整张动作表的累计结构工作量、取消与 deadline。
6. 一次性调用既有 choose，由原 owner 扣费并进入等待实际执行确认的状态。
7. 实际 refinement 或 decoder 执行后，沿用原 `confirm_refinement/confirm_emission`。预测的后继不能充当执行确认。

所有数值检查必须在 session 变更之前完成。choose 之后已经进入 pending execution，现有接口没有自动退款或无条件取消完成语义，不能伪造 acknowledgement 来清空 pending 状态。

## 3. 状态、模态顺序与目标绑定

MP1 的 `joint_digest()` 只绑定四个 latent。完整控制状态还包含预算、各模态已 refinement 次数、phase、目标和模型版本。只比较 latent identity 不足以证明两个决策问题相同。

模型的 state ID 也不能简单改成每轮新 session/version 的身份，否则历史数据通常没有该新状态的支持。需要先定义对生成和控制足够的可复用状态编码，再把当前执行上下文显式绑定到该编码。

已有数据与 owner 的模态顺序不同：

| 接口 | 顺序或编号 |
|---|---|
| E64 `E64_PROTOCOL.json` 的 input_modes | text、image、audio、video |
| MP1 `ModalityV1` / modality-index 语义 | text、audio、image、video |
| generation rollout 位掩码 | text=1、image=2、audio=4、video=8 |

必须按模态名显式转换，不能把 E64 的第二个向量直接当作 MP1 的第二个 latent。自然 encoder bank 的 context ID 也不能替代 refinement 后的状态编码。

冻结 target 绑定 eta、continuation 和声明合同；它不证明自己已训练或求解，也不自动证明与模型、horizon、目标单位相容。一个估值表应固定同一 model/target；跨轮版本改变必须另行记录。

## 4. STOP、成本和量纲

Emit 的值应保留现有外部终端入口，并固定其状态、单位和来源。没有 Emit 样本时不能填零。若未来让 Emit 也通过联合模型估值，必须先提供真正适用的终端样本与终端 continuation 约定。

MP1 当前是固定研究 profile：总预算 351232 MAC，初始化 3584，四路 decoder 合计 330240，每次 refinement 8704，最多两次。它不是任意自然模型的实测成本。

硬预算的物理扣费与效用中的软成本是不同账目。物理 MAC 由 owner 扣一次；entropic 输入已是当前节点净 outcome，不能再减同一效用费用。完整 episode 终端得分也不能当作即时 reward 后再次加 continuation。

联合样本的 Q32 outcome 限于 `[-1,1]`，但冻结 continuation 和输出 Q 允许有限 F64。不得把最终 Q 强行裁到 `[-1,1]`。若使用正尺度 `S` 将 reward 和 continuation 同时除以 `S`，对应 eta 应乘 `S`，输出值再恢复尺度；量化误差需要另行记录。变长路径不能任意加每步常数偏置。

旧有限控制参考允许零风险，当前原生 V1 要求正 eta。风险中性模式需要独立定义，不能用隐式极小正 eta 冒充。

## 5. 支持、工作量与实际延迟

MP1 要求完整五项表，owner 判定不合格的动作必须使用协议零占位。该零只表示“不参与选择”，不表示该动作被估值为零。仍有资格而模型不支持的动作必须报错，避免零值击败已估出的负值。

`WorkControlV1::checkpoint(completed)` 检查调用者给出的累计量，不自动累计每次独立估值的消耗。对四个动作分别传同一个 control，并不能自动覆盖整张表的总量。需要整轮预检或显式累计，并共享同一 deadline/cancellation。

后续提交 `868c650335f0adfbe83f6b260da9f18fc5ed4557` 已增加
`evaluate_joint_action_table_controlled_v1`：同一 model/state/target 下的
1..=64 个唯一动作先预检 `3 × Σatoms`，然后完整求值，任一失败整体返回错误。
它关闭了完整候选表和整轮结构预算的原语缺口。预测 clone、provenance、hash
不包含在该结构计数内，跨表预算不自动累积，真实 MP1 owner 仍需上述状态、动作、
Emit 来源和执行确认接线。

MAC、结构 work unit 和 latency 是三种不同量。当前 owner 无完整 latency reserve；所有候选估值、传输、实际 refinement、decoder、取消前已耗时间，都需要单独计时。一个人工填入 Q 的常数罚项不能建立真实耗时约束。

controller 的 `1e-12` 比较容差也不是数值误差界。目前原生估值明确不提供 numerical/population error bound，因此接线后只可声明按该浮点规则选动作。

## 6. 信任与验收出口

新 verified joint wrapper 复用 frozen evidence membership，但不独立认证 outcome 或状态语义。适配器的记录是绑定和追溯信息，保持 synthetic/DENY_ALL；它不授予 production dispatch 或修改目标的权限。

该接缝真正完成时，应有同一实际 generator trajectory 上的测试：合法动作均有支持，Emit 有终端来源，model/target/state 映射一致，实际 successor 回填与 latent 变更正确，decoder reserve 不被消耗，失败在 choose 前不改变 session。还需测量完整估值和执行延迟。

E64 特征 bank、一个正确的 Bellman 原语或一个通过的人工 fixture，分别只能支持自己的范围。完整自然四模态生成与普通 Agentd 生产装配仍须独立完成。
