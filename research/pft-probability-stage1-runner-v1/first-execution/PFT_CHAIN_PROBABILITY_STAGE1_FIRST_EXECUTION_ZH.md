# PoN 概率参数场 Stage1：首次执行失败与原始证据

## 1. 当前结论

原始 13 个 Stage1 源文件和六组用例保持冻结；唯一首次运行因审计记录的同步写盘等待而未完成全部验证。工作进程达到原定 600 秒 wall 上限，被监督进程终止；冷读进程先达到原用例的 30 秒限制。
本次资格是 **执行失败、六组验证未完成**。不能把三个已完成的测试写成整套通过，也不能把尚未观测的调用、结果或费用填写为零。
完整保存了 1,422 个执行来源及输出成员、原始外层回执，以及只读取原件的身份/调用记录核验。没有为证据收集重新执行科学任务。

## 2. 冻结来源和唯一运行

| 项目 | 固定值 |
|---|---|
| 仓库 | TrillionniumFoundation/Trillionnium-Chain |
| Stage1 原 13 文件提交 | 29abf1dd04347cf14b2c665a765fbdd72a2a1ebd |
| runner 完整冻结提交 | 0eabe74e1a9880ab104e0b105a1cfcb37b4fe09e |
| 实际外层 launcher 提交 | 294ec13d5ab53c54ca4dbb12c2d748790b9649d1 |
| Stage1 freeze SHA256 | 31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491 |
| runner freeze SHA256 | bb2ef61daa298fe0212c991f2aaeebd5787d0ad464c906b63941322d0749dbd4 |
| 执行源包 SHA256 | 3aaa5e898ddad57741719f765cfe8195f90397e106a4fb56f701ba51472b6e37 |
| 实际 stdin launcher SHA256 | 36071a33457c84b019a2f9c4a21df34bbf6e76cb1a89903de946c591d9b33c82 |
| ROG durable job | 1a2d5a068c0-2493-d78 |
| idempotency key | pft-chain-probability-stage1-rog-20270102-05110-v1 |
| 实际环境 | Linux ROG；Python 3.14.4；NumPy 2.3.5；SciPy 1.16.3 |
| 科学启动 / 自动重试 | 1 / 0 |

[冻结 Stage1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/29abf1dd04347cf14b2c665a765fbdd72a2a1ebd/research/pft-probability-field-task-stage1-v1)和 [runner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/0eabe74e1a9880ab104e0b105a1cfcb37b4fe09e/research/pft-probability-stage1-runner-v1)的原状态文档保留运行前语义，本报告追加真实执行状态。
原 Stage1 没有钉住 NumPy/SciPy 发行版本；表中是实际环境观察，不能追溯写成原协议规定。云请求仍按原请求 reconciliation；这次是另行记录的 ROG CPU 作业。
实际执行和 Git launcher 是上述 8,606 字节版本；初次本地静态文件多一个末尾空行的身份不替代实际 stdin 身份。

## 3. 原始测试进展

| 用例 | 原日志观察 |
|---|---|
| test_01_evaluate_and_independent_cold_reader | ERROR；原独立冷进程 30 秒 TimeoutExpired |
| test_02_global_raw_counts_and_exact_retention | ok |
| test_03_contract_partition_parent_and_discriminants | ok |
| test_04_false_local_normalization_and_false_counts | ok |
| test_05_zero_weight_zero_mass_and_unobserved_column | 已进入；600 秒终止时未完成 |
| test_06 | 原日志没有进入记录，完成状态未知 |

worker 最终结果文件缺失或不完整。外层监督结果保存 timed_out=true、worker returncode=-9。
HeptaRuntime 的最终 durable process 状态为 failed、exit_code=1，stdout 274 字节、stderr 0 字节均完整持久；其 timed_out=false 指外层进程自行返回失败，不能用来抹去内层已保存的 600 秒超时。

## 4. 实际成本与观测到的写盘等待

| 观测层 | 实际值 |
|---|---:|
| 完整监督子进程 wall | 600.1259550499963 秒 |
| OS 回收子进程 user CPU | 1.730180 秒 |
| OS 回收子进程 system CPU | 0.480331 秒 |
| 二者合计 | 2.210511 秒 |
| 子进程 peak RSS | 58,036 KiB |
| 外层截至最终回执编码前 wall | 600.3616998050129 秒 |
| 冷读子进程 wall | 30.220155122 秒 |
| 冷读子进程 user/system CPU | 0.046952 / 0.013269 秒 |

父子、监督和内层 CPU 观测有重叠，不可相加为新成本。提供商账单、网络 RTT、外部模型费用没有独立观察值。
冷进程第 12 号 decode 调用：call_begin 到 arguments 编码事件相隔 12.862091858 秒；编码事件到持久化事件相隔 15.247856555 秒。记录的纯编码仅约 0.000103 秒、参数文件写入约 0.083385 秒，实际原 decode 仅 0.000402734 秒。
runner v1 在事件记录中逐项同步 fsync。上述两个事件间隔包含相应同步等待；两段合计约 28.11 秒，已耗去冷读预算的大部分。这支持优先修复审计写盘路径。一般调度与文件系统等待未被逐项隔离，不能把全部 wall 精确归因于某一系统调用。
原工作进程最终日志比早期状态查询进一步前进至 test05，本报告以完整回收的末态文件为准。

## 5. 保留调用账及未观测尾部

主 CALLS.jsonl 为 3,065,474 字节、4,163 事件；691 个 full-mode call_begin，650 个原调用返回、35 个原调用异常，6 个开始记录尚无原调用完成记录。1,376 个保存参数/返回文件均与事件中长度和 SHA256 一致。
冷进程日志 7,390 字节、19 事件；4 个 call_begin、1 个原调用返回、3 个缺少完成记录；4 个保存值文件全部对应。缺少完成记录不等于原调用未开始，也不等于无后续成本。

| 主进程 full-mode API | 开始记录 | 原调用返回记录 |
|---|---:|---:|
| execute_task | 5 | 4 |
| verify_result | 5 | 5 |
| responsibility_counts | 8 | 8 |
| merge_counts | 4 | 4 |
| update_from_counts | 4 | 3 |

最后保留的全聚合 checkpoint 位于主事件序号 3,822：28,321 次 attempts/original invocations，28,274 次原返回、47 次原异常、28,273 次 wrapper returns。它早于最终保留日志，不能当成整个进程最终调用总数，也不能加到上表形成独立总数。
仅有 full-mode 的逐调用记录和部分聚合 checkpoint 被持久化；终止后的未持久尾部一律标为未知。科学操作、验证、编码和审计 I/O 的嵌套耗时不作重复求和。

## 6. 原件完整性核验

原始证据 ZIP：1,508,086 字节，SHA256 cd2f00a63f410b5befeb07d74867602fbe44e9574a494f07c125025dda7e2e7e。
原始外层回执 JSON：260,031 字节，SHA256 f95529d6593cf60860f87923830447e6278d3c2678ade0390b39ed181e039a0b。
只读核验脚本验证 ZIP CRC、全部 1,422 个成员集合/长度/hash、23 个执行源文件、7 个 runner 文件 pin、14 个 Stage1/依赖 pin、监督回执原件及上述日志/保存值文件的一致性，全部通过。
两个非执行 context 文件不在本次执行 ZIP 中；它们已有源冻结记录，本轮不冒充在执行包内重新验证。执行源在收尾复制时仍匹配冻结身份。
原始 7,303 行外层回执和全部原始成员保留于二进制证据包和 Library，没有压缩成摘要后丢弃原件。只读核验没有 import 目标科学模块，没有重新评分或产生新模型结果。

## 7. 后续修复边界

下一版 runner 只调整审计写盘和 checkpoint 策略，保留原 13 科学源文件、同六用例、30 秒冷读与 600 秒主预算。新 runner 先静态审阅、冻结身份，再独立执行一次必要修复验证。
在正常结束时保留全部事件和参数/返回值；在硬中断时，最后持久 checkpoint 之后仍记未知。修复执行将另存版本和作业身份，本次失败及其全部成本继续保留。
严格 Gaussian 指数包含、NLL 上界验收、原生 HIA 接入、模型采用和 PoN 结算各自仍有独立条件。当前 Stage1 研究任务无新增共识信用、无生产采用、无付款激活。
