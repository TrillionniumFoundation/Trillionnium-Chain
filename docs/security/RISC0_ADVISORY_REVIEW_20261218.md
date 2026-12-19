# RISC Zero 公告复核与声明清单，2026-12-18

## 结论和范围

复核基线为 `feature/chain-hia-native` 的
`523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b`。
本次保留该基线所有 Cargo 锁文件、证明、历史参数及资格状态。
**旧 W1 RISC Zero profile 仍不能取得当前使用资格；迁移未完成。**

仓库在本次复核前已经实现上游撤回机制。本次新增的是超出其固定
selected-profile roster 的 Cargo 声明清单及独立静态控制，不能把已有撤回机制
记作本次首次发现或首次实现。此文是研究记录，不替代
[唯一开发计划](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。

本次只做防御性的版本、来源、文件完整性及资格边界检查。未加载受影响证明后端，
未复现公告漏洞，未连接运行节点，未确认已部署系统受损。文件路径分类不能证明
运行时依赖可达性或不可达性；锁文件出现 Groth16 也不能证明实际使用了该证明格式。

## 当前上游修复基线的后续校正

下文的初始声明清单、119/119 补齐观察和原 owner 决策，保留各自原始源码、
观察区间与当时审阅的版本家族。随后核对上游 2026-12-15 发布的
[RISC Zero v3.2.0](https://github.com/risc0/risc0/releases/tag/v3.2.0)、
[GHSA-2hwm-f3w3-mqh4](https://github.com/risc0/risc0/security/advisories/GHSA-2hwm-f3w3-mqh4)
和 [GHSA-ch2h-hq7p-7w22](https://github.com/risc0/zirgen/security/advisories/GHSA-ch2h-hq7p-7w22)，
确认 **3.1 修复家族已经不能充当当前迁移终点**。新的候选须审阅 3.2.0 SDK/
prover 工具链、4.2.0 电路家族及新的控制根和参数；涉及 Groth16 的路径还须
审阅 3.0.7 与新的 setup。禁用 Groth16 不解除其他旧 receipt 家族的迁移义务。

当前迁移使用独立版本化候选，并要求重新生成原完整 W1 关系的证明、在新
verifier profile 下实际验证、保留原关系和输入身份，再完成原 owner 的迁移
审阅。此次上游事实校正不改写旧记录，不批准旧 proof，也不把新的依赖声明、
编译通过或云端任务结束当作迁移完成。原资格仍保持拒绝。

## 初始人工复核的一手依据

| 来源 | 本次采用的事实 | 不由该来源推出的结论 |
| --- | --- | --- |
| [RISC Zero v3.1.0 release](https://github.com/risc0/risc0/releases/tag/v3.1.0) | 2026-11-10 发布的修复涉及多个证明组件；composite、succinct、Groth16 和 on-chain receipt 家族均至少受到一项问题影响；须重新生成依赖的 receipt，并配套更新 prover 工具链。 | 不能因为应用禁用 Groth16，就认定其他旧 receipt 家族不受影响。 |
| [GHSA-g6qg-9j8p-7j87](https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87) | 公告列出 `risc0-zkvm < 3.1.0`、`risc0-circuit-recursion < 4.1.0`、`risc0-groth16 < 3.0.6`。 | 声明版本命中不能单独证明本项目某条运行路径可以被利用。 |
| [GHSA-qvmf-qrrq-p2w4](https://github.com/risc0/zirgen/security/advisories/GHSA-qvmf-qrrq-p2w4) | 旧 zirgen 生成物需要通过修复后的生成器重新生成；涉及电路、递归程序、control roots 和相关 setup。 | 只替换 SDK 版本字符串不能证明旧生成物已经被替换或验证。 |

这是上述公告与 release 的人工复核快照，不是实时漏洞数据库，也不覆盖所有
RISC Zero crate 或其他上游公告。版本比已复核修复家族更高，表示需要重新审查，
不意味着必然存在同一漏洞。

## 已有撤回机制

原有
[w1_upstream_security.py](../../scripts/ci/w1_upstream_security.py)
与
[w1-upstream-security-v1.json](../../config/pon/w1-upstream-security-v1.json)
绑定选定的真实 Cargo 声明、锁文件、source mapping 及历史证明身份。
三个被选中的 backend 是 `v2_verifier`、`hardened_verifier`、`guest_v2`。
该固定范围内有 15 个旧修复家族包记录；不是 15 个独立漏洞。

该 owner 的已复核迁移批准列表为空，`require_current` 不提供成功批准路径。
即使把诊断 DTO 中的布尔值改为真，也不能得到资格。
[pq_proof_profile_binding.py](../../scripts/ci/pq_proof_profile_binding.py)
已经调用这一上游生命周期检查，并绑定到同一证明身份。
[ci_job.sh](../../scripts/ci/ci_job.sh)
已经运行原 owner 及其负向控制。

这些是源代码与离线资格策略。不能由此声称任意已部署 Node 都已经在运行时
执行同一门禁，也不能把历史证明的可重放性提升为当前安全性。
本次未修改该 owner、其登记、选定 profile、历史 proof pins 或既有 CI 契约。

## 新增声明清单

新增
[risc0_advisory_inventory.py](../../scripts/ci/risc0_advisory_inventory.py)
复用既有上游 owner 的五包修复家族及版本分类，不建立第二套迁移批准列表。
它枚举 Git 已跟踪及未忽略的新 `*Cargo.toml` / `*Cargo.lock`，读取固定字节上限内
的普通文件，记录 SHA-256，并在结束时重新检查文件字节及路径 roster。

普通依赖、workspace 依赖、target 专用依赖和 package 重命名声明均纳入记录。
清单检查是否存在邻近锁文件及精确声明对应的锁定身份；这是一项保守声明检查，
并未执行 Cargo resolver。非标准 workspace 布局仍需单独审查。
不同版本的同名包全部保留，不以其中一个已修复版本遮蔽旧版本。

路径标签分别表示 native workspace、formal research、历史/fixture 或其他目录。
标签不分析函数调用图，不认证实际安装的 crate，不证明动态加载行为。
仅有 `NO_KNOWN_AFFECTED_ACTIVE_DECLARATIONS` 也不能推出可上线、抗量子合格或
迁移完成。

### 本次可读基线的观察

本次留存原始日志的重新执行观察窗口开始于 **2026-12-18 07:36:07 UTC**
（America/New_York：2026-12-18 02:36:07，UTC−05:00）。
执行前后的本支线源文件和 Cargo 声明摘要一致，实际读取数量仍为 69。
以下数字属于这一固定观察窗口，不能将后来补取的历史文件追溯计入本轮覆盖：

| 观察 | 结果 |
| --- | --- |
| Git Cargo 路径 roster | 119 个路径 |
| 本地实际读取 | 69 个路径 |
| 未展开的历史/fixture 路径 | 50 个；`inventory_complete=false` |
| 非历史路径的文件读取覆盖 | `active_source_inventory_complete=true` |
| 命中的非历史锁文件 | 7 份，均位于 `formal/pon-nakamoto-v1/` |
| 旧修复家族包记录 | 35 个锁定记录，包含跨锁文件的重复项 |
| 其中直接匹配 GHSA 包版本范围 | 21 个记录，3 个包名 × 7 份锁文件 |
| 其中属于 release 配套修复家族 | 14 个记录，2 个包名 × 7 份锁文件 |
| 主工作区 `trillionnium/Cargo.lock` | 未见这 5 个受检包；不等于完成全依赖安全审计 |
| 原始诊断状态 | `KNOWN_AFFECTED_ACTIVE_DECLARATIONS` |
| 当前证明资格 / 迁移批准 / 全链 PQ 资格 | 均为 `false` |

路径 roster 的 SHA-256 为
`e4d9f7188a4906cefd8113ad929eff47a50c2bb3597d1658ecd7460c7d6a8878`。
这不是全仓内容哈希；每个已读文件的独立字节摘要位于命令 JSON 输出中。
未读取的 50 份历史快照不能被计入已复核的文件内容。

| 锁文件，均相对 `formal/pon-nakamoto-v1/` | 锁定 `risc0-zkvm` |
| --- | --- |
| `w1_batch/Cargo.lock` | `3.0.6` |
| `w1_batch/methods/guest/Cargo.lock` | `3.0.6` |
| `w1_hardened_verifier/Cargo.lock` | `3.0.6` |
| `w1_v2_verifier/Cargo.lock` | `3.0.6` |
| `w1_zkvm/Cargo.lock` | `3.0.3` |
| `w1_zkvm/methods/guest-v2/Cargo.lock` | `3.0.3` |
| `w1_zkvm/methods/guest/Cargo.lock` | `3.0.3` |

上述七份锁文件还共同锁定 `risc0-circuit-recursion 4.0.5`、
`risc0-circuit-rv32im 4.0.5`、`risc0-zkp 3.0.5` 和 `risc0-groth16 3.0.5`。
后两类证据必须区分：公告直接列出的三个包版本范围，与 release 记录的完整
配套修复家族，不能合并表述为五条独立公告。

### 命令和返回码

在仓库根目录执行：

```sh
python3 scripts/ci/test_risc0_advisory_inventory.py
python3 scripts/ci/risc0_advisory_inventory.py
python3 scripts/ci/risc0_advisory_inventory.py --require-no-known-affected
python3 scripts/ci/risc0_advisory_inventory.py --require-current
```

默认命令输出诊断，成功完成读取流程可返回 `0`，但当前报告仍明确拒绝资格。
`--require-no-known-affected` 在受影响、未审查或缺失的非历史声明存在时返回 `2`；
当前基线应被该模式阻断。声明版本恰好匹配已复核补丁家族，仅可满足这一狭窄的
依赖条件，不批准迁移。

`--require-current` 将当前使用资格继续交给原
`w1_upstream_security.inspect` / `require_current`，没有新增批准路径。
若稀疏检出缺少原门禁所需的历史证明材料，原 owner 会拒绝，不能把缺失材料
解释成通过。新增脚本尚未改变现有 hosted CI 的固定执行 roster；集成该诊断的
后续变更必须遵守原 CI/source-integrity 契约。

上述固定观察窗口中，`--require-current` 实际返回 `2`，原因是缺少
`evidence/pon-w1-full-v2-20261105/succinct.bin`；这不是原完整证明门禁重放通过。
三种诊断模式的 stdout、stderr、返回码和源文件摘要均单独留存。

新增
[test_risc0_advisory_inventory.py](../../scripts/ci/test_risc0_advisory_inventory.py)
在重建检出上执行 **18 项控制，18 项通过**。测试使用本地合成 TOML、临时 Git
目录及原拒绝 owner；覆盖多版本、未知来源、预发布/未来版本、别名与 workspace、
缺锁、锁不匹配、稀疏历史、重复记录、无效文件、符号链接和资格拒绝。
测试没有生成或验证任何 RISC Zero receipt。此结果不包括原完整证明重放套件、
Rust 构建、网络实验、迁移证明或全链安全验证。

## 迁移需要闭合的证据

1. **冻结现有历史身份。** 保留旧声明、receipt 和原始失败记录；新候选必须使用
   独立版本化 proof-profile namespace，不能原地刷新历史 pins 来制造已修复印象。
2. **复核完整生成与验证工具链。** 初始记录中的 SDK/prover `3.1.0`、电路
   `4.1.0` 及相关 `3.0.6` 家族只保留为历史审阅。当前候选按上文 2026-12-15
   新修复家族重新绑定 SDK/prover `3.2.0`、电路 `4.2.0` 及所有实际采用的配套
   crate；涉及 Groth16 时审阅 `3.0.7` 和新 setup。所有 feature、锁文件、安装
   源码、二进制身份和生成器均须核对。依赖声明本身不足以证明实际 prover
   使用了新电路。
3. **重新建立证明身份。** 生成并复核新电路、递归程序、control root、参数摘要及
  完整 receipt。客体 ELF 的重建和 image ID 必须复核；若客体字节保持相同，
   image ID 不必为了改版本号而强制改变。相反，证明参数或控制根改变时不能继续
   沿用未经审查的旧 receipt。
4. **重跑原关系和原调用路径。** 新候选应覆盖完整输入/输出关系、递归组合、
   常规错误身份与错误参数拒绝、旧 proof-profile 拒绝、新 proof-profile 验证、
   原生 admission 和恢复流程。不能用更小的替代问题冒充原 W1 已合格。
5. **独立处理密码学与共识资格。** 修复经典 soundness 问题不自动提供具体的
   QROM 健全性界、生命周期失败概率、抗量子工作量条件、有效神经训练证明或
   去中心化共识安全。这些联合条件仍须在原资格 owner 中分别闭合。

本次闭合的是声明覆盖与资格不被误报的工程边界。受影响后端迁移、当前证明资格、
完整运行时依赖审计、全链抗量子论证以及生产激活仍未闭合。

## 后续当前清单：119/119 实际读取

首次记录的 69/119 读取及 50 个未展开路径保持原样。随后在真实提交
`427c6f17805d72400f48baff87752f987c125086` 上，于 2026-12-18
08:28:21–08:30:44 UTC 补齐全部 **119/119** 个 Git Cargo 路径：两个从本地
Git 对象、48 个从 31 个 GitHub blob 恢复，逐个验证原始 Git 身份，没有覆盖
已有文件或修改 reader、security owner、lockfile、schema 或预算。

新观察仍有 **35 条活动研究目录记录**，与首轮逐项一致。七个新读取的历史
锁文件/快照另外含 35 条，故完整观察为 **70 条重复声明记录**，其中 42 条直接
对应三类公告包范围，28 条属于 release 配套修复家族。这不表示漏洞数量翻倍，
也不改变当前 native workspace 中未出现受检五个包的有限结论。

三种静态命令实际返回 **0 / 2 / 2**。诊断完成仍为
`KNOWN_AFFECTED_ACTIVE_DECLARATIONS`；要求无受影响活动声明继续拒绝。
该轮 `--require-current` 拒绝的首个原因是非 Cargo 输入
`evidence/pon-w1-full-v2-20261105/proof-result.json` 缺失，不能将 Cargo 清单
完整当成原证明 owner 已完整重放。`current_proof_use_eligible`、
`migration_approved`、`whole_chain_pq_qualified` 均保持 false。

逐文件身份、原始三种命令和完整输出见[后续证据](../../evidence/system-audit-followup-20261218/README.md)。
本次没有重跑 18 项控制、编译或运行 RISC Zero 后端，也没有重标首次观察。

### 原 owner 的补齐输入后决策

随后按原 Git 身份补回 `proof-result.json`（198,014 B）和
`upstream-sources.json.gz`（69,332 B），总计 267,346 B；其余输入未覆盖。
全部 **25/25** 个固定输入匹配原 pin 后，仅执行一次原静态
`python3 scripts/ci/w1_upstream_security.py --require-current`。
该次于 2026-12-18 08:39:55 UTC 实际退出 2，stdout 为
`KNOWN_AFFECTED_SELECTED_PROFILE`，拒绝理由明确为
`selected proof profile is not eligible for current use`。
15 个 selected-backend 包记录属于该 owner 的选定范围，不与全 Cargo 清单
70 条或活动目录 35 条混用。此前缺件拒绝和全部旧证据保留。

此结果确认原资格 owner 在完整固定输入上实施既有 withdrawal 策略，不是一次
新 proof 验证或后端运行。仍须关闭受影响依赖、经审阅的新 profile、重新生成的
proof/verifier 身份绑定及历史迁移审阅条件；资格开关继续为 false。
