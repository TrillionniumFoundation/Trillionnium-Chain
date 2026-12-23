# 合成联合律控制：实际执行与科学结果

**交付数据来自最终冻结源码的本地完整 fallback；Colab 创建、绑定、入队成功，但科学执行的云端终态和产物未获确认。**

这是一个一阶段合成控制实验，没有访问原媒体、重复 E64、执行 encoder，或训练真实多模态模型。

## 1. 执行 chronology

| 执行 | UTC 时间 | 重复数 | 源码摘要前缀 | 用途 |
|---|---|---:|---|---|
| 完整工程预跑 | 2026-12-23T10:46:34.417318+00:00 → 2026-12-23T10:46:54.601825+00:00 | 2048 | 3cd5f6d4… | 核对产物和 profile 文件大小边界；20.185 秒 |
| 最终冻结本地 fallback | 2026-12-23T10:49:59.328724+00:00 → 2026-12-23T10:50:21.310920+00:00 | 2048 | 7543e1af… | 本次完整科学交付；21.982 秒 |

此外有两个各 2 次重复的 smoke 检查，它们不是 full run。两次完整执行使用相同科学配置和相同种子序列；7 个非源码科学产物的摘要和字节数全部相同。不能把它们合并成 4096 个独立重复，也不能称为首次盲结果。

工程预跑到冻结版本只增加 I/O 拒覆盖、排他创建及源码复制身份保护。旧源码、config、run_manifest 保留在 validation_local/，具体变化见 engineering_to_frozen.diff。提交云 job 后没有修改 experiment.py。

## 2. 云端真实回执与精确阻塞

- 实际创建 CPU DEFAULT / STANDARD / NONE；runtime 分配一次。
- 专属 kernel 绑定成功：owned_runtime=true、owned_kernel=true、phase=bound。
- 科学 job 已入队，随后记录一次 dispatch。job_id 为 564cd1c8-92f1-4f2e-9bb7-67ba0ba1a6f1。
- 派发后的结果观察/刷新返回下面的原始字段；最终限定续查仍相同：

```json
{
  "state": "unknown",
  "cloud_observation": "unavailable",
  "error_code": "FileNotFoundError",
  "refresh_error": "FileNotFoundError",
  "cloud_receipt": null,
  "artifacts": {},
  "submit_attempts": 1,
  "cloud_execution_stopped": false
}
```

原始返回没有提供缺失文件名或 traceback，因此不能把根因进一步断言为代码文件缺失、认证失败、配额不足或策略拒绝。可以确认的阻塞环节是一次派发之后的远端结果观察/刷新。控制进程 exit_code=0 只代表适配器返回了结构化结果，不代表科学任务完成。

保留了原 job/ledger，未重投、取消或释放；远端是否停止、runtime 是否释放均未确认。请求的科学 wall limit 为 180 秒，不能用这个请求值代替实际停止回执。平台回执中已删除账号、私有主机路径、SSH 目标、proxy endpoint 和 session/kernel 标识。

## 3. 冻结科学协议

四原子按 (--,-+,+-,++) 排列，概率为 q/2,(1-q)/2,(1-q)/2,q/2；r 和 V 各取 ±0.5。eta=1，STOP=-0.2。总体边际始终各半。

```text
M_continue(q) = 1 + q * (cosh(1) - 1)
CE_continue(q) = -log(M_continue(q))
M_stop = exp(0.2)
root_CE(policy) = -log(mean_context(M_selected_action(q)))
```

初始 context 分布为 0,1/40,…,1 共 41 点上的固定离散均匀分布。每个 N∈{8,32,128,512} 有 2048 个训练重复，合计 335872 份训练数据、57098240 个训练样本。后一次完整执行重复同一序列，不增加这些独立样本计数。

oracle 可用真分布；三个 learned policies 只从同一批训练 counts 计算经验联合 CE、经验边际独立积 CE 或经验 mean(r+V)，再与 STOP 比较。q 只进入样本生成和动作确定后的解析评价，不进入 learned policy 接口。

真动作阈值 q*=0.407679346246。q=0 与 q=1 的总体边际完全相同，但最优动作分别为 CONTINUE 与 STOP；这给出总体边际本身不能识别该控制决策的直接反例。

## 4. Root CE、regret 与错误选择

Oracle root CE=-0.160959648624，oracle 条件 CE 的平均=-0.159078453298。两者不相等。下表的 root CE 是先对每条 seed 策略计算 root CE，再报告这些值的算术均值；它也不同于将训练 seed 混入初始分布后的 CE，后者在原始汇总中单列。

| N | 方法 | 平均 root CE ↑ | 平均 root regret ↓ | 错误动作比例 ↓ | 条件 CE 平均 |
|---:|---|---:|---:|---:|---:|
| 8 | empirical_joint | -0.188191 | 0.027232 | 28.35% | -0.184263 |
| 8 | marginal_product | -0.218589 | 0.057629 | 49.83% | -0.215271 |
| 8 | risk_neutral | -0.219953 | 0.058994 | 46.89% | -0.213296 |
| 32 | empirical_joint | -0.176413 | 0.015454 | 20.23% | -0.173434 |
| 32 | marginal_product | -0.222489 | 0.061530 | 52.92% | -0.219896 |
| 32 | risk_neutral | -0.232915 | 0.071956 | 54.03% | -0.225213 |
| 128 | empirical_joint | -0.165088 | 0.004129 | 10.18% | -0.162980 |
| 128 | marginal_product | -0.219883 | 0.058923 | 52.55% | -0.218088 |
| 128 | risk_neutral | -0.239701 | 0.078742 | 58.26% | -0.231635 |
| 512 | empirical_joint | -0.161921 | 0.000961 | 4.95% | -0.159999 |
| 512 | marginal_product | -0.209952 | 0.048992 | 47.44% | -0.209149 |
| 512 | risk_neutral | -0.240229 | 0.079269 | 58.54% | -0.232131 |

root regret=oracle_root_CE-policy_root_CE。错误比例对 41 个 context 和训练重复平均。所有评价使用真分布解析值，训练拟合分数不当作收益；评价没有另一次 Monte Carlo 抽样误差。

## 5. 每条策略分布和配对差值

经验联合方法的每 seed root CE 分布：

| N | 标准差 | P05 | 中位数 | P95 |
|---:|---:|---:|---:|---:|
| 8 | 0.008246 | -0.202931 | -0.187707 | -0.175701 |
| 32 | 0.006443 | -0.187517 | -0.176046 | -0.166690 |
| 128 | 0.002647 | -0.169962 | -0.164575 | -0.161632 |
| 512 | 0.000825 | -0.163494 | -0.161719 | -0.160960 |

同一训练重复下的配对 root CE 改善；方括号为均值的近似 95% Monte Carlo 区间：

| N | 联合 − 边际独立积 | 联合 − 风险中性 |
|---:|---:|---:|
| 8 | 0.030397 [0.030037, 0.030757] | 0.031762 [0.031372, 0.032152] |
| 32 | 0.046076 [0.045688, 0.046464] | 0.056502 [0.056151, 0.056853] |
| 128 | 0.054795 [0.054419, 0.055170] | 0.074613 [0.074478, 0.074748] |
| 512 | 0.048031 [0.047759, 0.048303] | 0.078308 [0.078273, 0.078344] |

这些区间只刻画训练伪随机样本变化，不刻画真实多模态任务的不确定性，也不是把两次相同种子的完整执行当作独立复现实验。

## 6. 有限样本误差仍集中在动作边界

N=512 时，经验联合的全局错误动作比例约 4.95%，但阈值附近仍难区分：

| q | oracle 动作 | 真 continue CE | 错误比例 | 条件平均 regret |
|---:|---|---:|---:|---:|
| 0.375 | CONTINUE | -0.185363 | 29.44% | 0.004310 |
| 0.400 | CONTINUE | -0.196580 | 44.63% | 0.001526 |
| 0.425 | STOP | -0.207672 | 38.43% | 0.002948 |
| 0.450 | STOP | -0.218642 | 25.63% | 0.004779 |

因此较小平均 regret 不表示所有 context 的动作都已可靠。各 q 的 Wilson 错误率区间和由确定动作间隙换算的 regret 区间保存在包内 context_metrics.json。

风险中性方法在更大 N 下更稳定地选择 CONTINUE，但它优化的目标与 entropic CE 不同，所以本例的风险敏感表现反而变差。边际独立积也存在结构性误设：总体极限为所有 context 选择 STOP，root CE=-0.2；有限 N 不保证其风险单调下降。

## 7. 数值与字节核验

9 个 logsumexp 边界案例通过 100 位 Decimal 校验；网格真 CE 的最大绝对误差 1.044181e-16。512 个梯度坐标差分检查的最大误差 2.621190e-11；有限 1-Lipschitz 检查的最大超出量为 0。这些是有限数值检查，不是全域形式证明。

完整包内 8 个产物均通过 manifest 字节数及 SHA-256 核对；所有 counts 行的和等于相应 N，种子索引与保留的 schedule 一致。外部独立 checker 的结果由父任务/Kant 单独报告，此处不代其宣称通过。

- 完整包路径：local_fallback/experiment_bundle.zip（保持原位、未重新打包）。
- 完整包大小：3323615 bytes。
- 完整包 SHA-256：31eb8d369a3d6ae4f976e7c8401ce341ca46260b9e7f3e18a0e96e74da3f21d3。
- 最终源码 SHA-256：7543e1af197752a61ef3a8b3addf3c0db521b2cdd8795d3994836821832f302d。

## English execution note

Two complete local runs were performed: an engineering prerun, then the frozen-source fallback. Both used 2048 repetitions and the same scientific configuration and seed schedule. All seven non-source scientific artifacts are byte-identical. The second run is not a new independent replication or a first blind result.

Colab CPU allocation, dedicated-kernel binding and adapter queuing succeeded. A single dispatch was recorded, followed by FileNotFoundError during result observation/refresh. Cloud scientific completion and artifacts remain unconfirmed. The delivered complete scientific archive is the local fallback, not a preflight and not a cloud-success claim.

This is one-stage synthetic control only. It establishes no real multimodal training, media-quality improvement or encoder-training result.
