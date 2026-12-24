# Pacer / resource bridge 独立审阅

## 结论与范围

审阅 `PACER_RESOURCE_BRIDGE_V1.md`、`STATEFUL_RESOURCE_TAIL_V1.md`、`NATIVE_EXECUTION_CERTIFICATE_V1.md` 及 `pacer_resource_bridge_v1.py`。在文档列明的原概率律、停止时刻、条件矩母函数、资源超鞅、完整交付与同一输出身份等前提下，未发现定理 1、定理 2 或缓冲参数优化公式的代数错误。当前源码和生产环境是否满足这些前提仍未验证，本次审阅没有关闭 native common-prefix、量子资源下界、独立域 DA 或生产接受义务。

本次只修改新证明文档的合同说明，没有修改数学实验代码、旧证据或 17 个展示公式。原文档完整副本保留在 `PACER_RESOURCE_BRIDGE_V1.before.md`；原执行证据继续绑定它当时的文档身份，不将本次审阅伪装成原执行的一部分。

| 身份 | SHA-256 | 字节数 |
| --- | --- | ---: |
| 文档审阅前 | `095b3b230bbcf12793365d3e111c9f10393d2d7762136bcb5c9d03264df249f9` | 18389 |
| 文档审阅后 | `b366a1150f6b7117642dc388a2150533cac2f087b825c60f7faf05271fa81c46` | 20087 |
| 未改的数学实验代码 | `096debf0e1e4bf669d1c53168193246058c3fc17fda19a193ce085bf80dd53cb` | 15760 |

## 已明确的合同

1. **相对时间与停止时刻。** `T_k` 保持从 `tau` 起算。新增绝对完成 cut `S_k` 和死区结束 cut `D_k`，将原公式中的相对时间下标明确解释为原联合 filtration 的对应绝对 cut；要求这些 cut 为停止时刻，并冻结 `tau` 可测参数。以 `D_k` 为条件的矩界可以通过 tower property 返回 `S_(k-1)`，不会把任意未来选点当成停止时刻。
2. **完整初始窗。** `B_H` 明确为 `H_init` 的事前上包络，覆盖 `(tau, tau+L]` 内所有新 honest `b`-free ready blocks 的总权重，包含截止时间戳最后一个因果事件。其不成立的概率仍计入完整 operational error budget。
3. **条件边缘概率。** 有限 slotted 实验的 `p_H` 和 `p_A` 由完整 pre-slot joint history 条件化定义。允许的是保持这些条件边缘概率的所有适应性同槽耦合；仅规定无条件边缘概率不能推出文档需要的等待时间矩界和资源超鞅。
4. **可数 cut 与局部有限。** 明确继承 Native §2 已有的 locally finite causal total order，并加入可数 deadline cuts。该合同排除有界时间内无限 pacer 累积，并为 Ville crossing 提供可数索引；没有暗中使用一个未给定连续时间路径正则性的不可数 supremum。

## 五个重点边界的核对

- **初始时间窗：** 首次完成为 `L+E_1`。定理 1 的累计时间已付初始 `L`，进度下界使用非负截断。定理 2 只覆盖映射后的 later failure；anchor 完整交付前的 early-window 义务仍独立存在。
- **停止时刻：** `Z_k` 在 pacer 完成 cut 上为非负超鞅；先在死区结束 cut 应用条件矩界，再向前一个完成 cut 用 tower property。先停止在有限索引，再递增索引，不需要对未来“运行良好”事件重新条件化。
- **同一时间戳：** 在完成事件之前的 cut 使用 `t <= T_(N(c)+1)`；该完成尚未计入 `N(c)`。初始窗上界的终点取该时间戳所有事件完成后的 cut。有限实验在同槽中先记信用、再记诚实 pacer，因此保留中间 crossing。
- **非独立：** 两个过程共享原联合 filtration。定理 2 使用逐路径包含和 union bound；没有乘两个超鞅，也没有假定资源与诚实进度独立。资源侧超鞅本身仍是待满足的合同。
- **参数选择：** `b*` 是两项正指数和在 `b>=0` 上的约束最小值。`theta`、`eta`、`nu`、`g`、`d` 和包络必须在同一起点已确定；事后按未来 trace 选参数不能直接套用此界。多起点仍须各自有效的条件界与可求和预算。

## 数学代码的条件概率核对

从 `outcomes` 的实际代码得到 eligible slot 的联合表，令 `alpha` 为完整历史决定的 overlap：

| A | H | 条件概率 |
| ---: | ---: | --- |
| 0 | 0 | `1-p-q+alpha` |
| 1 | 0 | `q-alpha` |
| 0 | 1 | `p-alpha` |
| 1 | 1 | `alpha` |

因此总质量恒为 1，`Pr(A=1 | history)=q`，`Pr(H=1 | history)=p`。各项对 `alpha` 仿射，允许区间 `[0,1/16]` 的端点都非负，所以整个区间均为合法条件核。dead slot 固定 `H=0`，A 的条件概率仍为 q。

本次只执行针对该合同的有理数核对：对 `ell=0,2,4` 的全部合法 timer 状态及两个 overlap 端点共 **18** 个核状态，确认质量、非负性和条件边缘概率；完整记录在 `conditional-kernel-review.json`。没有重跑无关旧 suite 或重写已有实验 JSON。

`worst_finite_crossing` 在每个 pre-slot 的 `(remaining,timer,gap)` 状态选择合法 overlap 端点。给定固定条件边缘概率后，未来可用转移只取决于这些状态，历史额外信息不能扩展其转移集合；一步期望对 overlap 仿射，所以端点 Bellman 最大值覆盖保持条件边缘概率的完整历史适应性耦合和随机化选择。此论证的范围就是声明的有限抽象模型，不是实际网络的独立性或可预测性证书。

## 保留的未闭合事项

本文仍不提供实际源代码到该抽象模型的完整映射、真实联合 filtration 下的诚实等待矩界、可认证的完整资源包络、原生 required-work 与资源信用同一性、量子 residual-state operator 证书、完整 early-window 概率界或测得的生产参数。所有现有 HOLD / false qualification 字段保持原状。

验证记录见 `review-validation.json`：17 个展示公式逐字节相同，数学代码 SHA 未变，旧证据未改。项目 preflight 为 PASS。本次运行未赋予任何 native/security/production qualification。
