# 当前 RISC0 3.2.0 的完整新证明与独立验证

本目录记录一次真实、正常的原完整 W1 关系证明，以及随后单独启动的验证进程。
这两项已取得正向成功证据。**原 funded owner 的迁移、当前消费者全上下文资格、
guest 的本轮重建、完整成本与生产/抗量子准入仍未完成。** 新配置中的拒绝准入
字段保持 false，旧 profile 和历史 receipt 不作改写。

## 本次实际闭合的范围

- 正常 `ApiClient::prove` 使用未修改的官方 `r0vm 3.2.0`，生成
  succinct/Poseidon2 完整 receipt；未使用 dev receipt 或 Groth16。
- 输入仍为原 49,506 字节 W1 v2 输入，执行的是原 375,928 字节 retained R0BF
  guest。原完整 journal、外部 header/artifact commitments、work ID 和 image ID
  被当前验证器共同核对。
- 真实生成器先执行完整密码学验证并耐久保存，再同进程重读。
  后续独立 Python 控制器另起当前 release binary 的 `--verify` 进程，
  实际返回 0。两层观察分别保留，前一层没有被写成独立进程验证。
- 实际 `--profile`、`r0vm --version`、`r0vm --elf ... --id` 和
  `--native-once` 均成功。验证区间前后 120 个冻结源码/输入逐项相同；
  工具、receipt 和原输入的观察身份也相同。

主要原始记录：

| 证据 | 内容 |
| --- | --- |
| [proof-c1/invocation.json](proof-c1/invocation.json) | 真实调用前记录，保留 guest 未重编译和原 bounds |
| [proof-c1/result.json](proof-c1/result.json) | 完整新 proof 与同进程耐久读回 |
| [proof-c1/succinct.bin](proof-c1/succinct.bin) | 实际新 receipt |
| [proof-c1/expected-journal.bin](proof-c1/expected-journal.bin) | 原完整 16,882 字节 journal |
| [independent-verify-c2/result.json](independent-verify-c2/result.json) | 独立进程正向验证、profile、原关系/image 观察 |
| [independent-verify-c2/commands.json](independent-verify-c2/commands.json) | 各真实 argv、执行区间、退出码和完整日志摘要 |
| [original-proof-terminal.json](original-proof-terminal.json) | 原 HeptaRuntime job 的 authoritative 成功终态 |
| [independent-c2-terminal.json](independent-c2-terminal.json) | 独立验证 job 的 authoritative 成功终态 |
| [manifest.json](manifest.json) | 本目录完整文件摘要及本次结论边界 |

`independent-verify-c2/*.stdout` 和 `*.stderr` 为完整原始字节，不是精选摘录。

## 固定身份

| 对象 | 字节数 / SHA-256 或固定值 |
| --- | --- |
| 新 receipt | 256,990 / `25111b516783f7168ad5c0e0d45bdc3c3783c5feff35e5b4762aa546897dad77` |
| 当前 release verifier | 45,960,512 / `10f38435d233c1901912d31e5616427831ef2f3a3fa1697e374a1b6ccf0f04a4` |
| 实际官方 r0vm | 81,308,904 / `5cbe854677218af734a28f47df71daf43bf552c124a296300ef724ddb726fe6a` |
| 原 input | 49,506 / `67b74fa2f417c0240d974e5ecea410d2b68d97d6dde667603aeb4d7ce59036cb` |
| 原 guest | 375,928 / `25718312ec3c6f5219d832e3516adfb5f82983156f669c5e7daa15bd22d1798f` |
| 原 header | 318 / `7b96038f228a1eedccf7b29ffc54802aba691be7259e33937846c6bf6126d78f` |
| 原 artifact commitments | 64 / `802adcdd951cfb4cd7271df22c3bca6af66fee9f40454c74f8b5ff2c98a1b683` |
| 原完整 journal | 16,882 / `56a5fcd0a18fc4db36aa37583dc8f7f75fe8f811482eec36d9b7121bae6f07ee` |
| work ID | `ccf544056c6df13a5ab4e6c021e587ff0008d92388270e64f72a6e2168a326cd` |
| profile | `trnm-w1-risc0-3.2.0-poseidon2-join-v3` |
| control ID | `0806a4232e95bb395fab8472fde2293dac64a1347eeb1a74e3a70972e74d6a31` |
| control root | `361e9e5b78c94f38bce5bb51b4c8c0464ade2e6b1a57500bb857a33443d0d775` |
| verifier parameters | `d6f799c1857ba2e9471f6eaae59ddea2e2763c2cc9489429ae4ef10b073dd5c2` |

Image words 为
`[1958252411,3287394615,1805488136,1516578702,78549041,790278610,301018785,4279049364]`。
实际 r0vm 的十六进制输出为
`7b8fb87437a9f1c308909d6b8e27655a3190ae04d2b11a2fa12ef111941c0dff`。
此十六进制表示使用 RISC0 digest 的字节顺序，不能把它当作逐个 word 的文本拼接。

## 执行与分项测量

原证明 job 为 `1a2890837e2-774e-5346`，正常开始回执时间为
`1797595346914` Unix ms，成功终态为 `1797600101979` Unix ms。
独立验证 job 为 `1a289595908-774e-5737`。
均使用已配置的 ROG 用户运行，完整工具 argv 在原始回执和 commands 中。

| 分项 | 本次真实观察 | 解释 |
| --- | --- | --- |
| prove 调用 | 4,753,888,572,690 ns，约 4,753.89 秒 | 从 ExecutorEnv 构造前至正常 prover 返回；不含随后 durable write/readback |
| 独立进程内部 decode/public/crypto verify | 10,714,414 ns | 验证器自己报告的该次分项 |
| 独立 verify 子进程墙钟 | 11,795,325 ns | 外部控制器测得，不包含全部源码/工具读取 |
| 独立 native 完整关系 | 381,827 ns | 本次原输入单次 CPU 执行 |
| 原 proof 资源合同 | Rayon 4、CPUQuota 400%、MemoryMax 8 GiB、supervisor 7,200 秒 | 实际边界；不等于实际总用量 |
| 原 proof 最终 CPU/RSS/peak | unavailable | 终态后 systemd unit 已回收；不报告为 0 |
| 本次 segment/cycle 数 | 未采集 | 冻结代码没有保存 ProveInfo stats，不能沿用旧 proof 的数字 |

只有一个新 proof trial 和一次独立正向验证。以上不能推断 p95/p99、稳态吞吐、
网络传播成本、训练收益、GPU 加速比或全系统 goodput。

最初成本收尾命令因清理后的环境缺少 user bus 地址返回 1，原错误保留于
[independent-verify-c2/original-proof-unit-final.stderr](independent-verify-c2/original-proof-unit-final.stderr)。
随后只在实际当前 UID 的正常 runtime 目录读取自己的原 unit，命令返回 0，
但 `LoadState=not-found` 且 CPU/Memory 字段为 `[not set]`。参见
[proof-resource-final-c1/result.json](proof-resource-final-c1/result.json)。
该已卸载单元的 `Result=success` 不是作业成功证据；成功来自原 job 的 durable
authoritative terminal。构建证据中的早期 cgroup 采样仍仅是阶段样本。

## 源码、构建和执行身份的边界

本次 proof 使用冻结的 120 文件闭包。其基线是
`9677fd9e5ace9b533ae5e026f7563248e0e71157` 加独立 current-v3 候选；
候选后来正常发布到 `8eafe632e77abc78cd74b3a7b92bc56de27a3c82`。
不能将一份冻结执行目录直接称为更新提交的完整 checkout。
[build-source-before.json](build-source-before.json) 保留原基线与每个精确文件，
验证前后的完整列表分别保留在 independent-verify-c2 中。

构建使用的真实日志明确为 **rustc 1.95.0 (59807616e)、cargo 1.95.0 (f2d3ce0bd)**。
迁移文档早先写成 ROG 1.100.0 是版本文字错误；本次按原 stdout 更正，不修改
历史日志。机器上存在另一工具链不代表该工具链编译了这个 binary。参见
[build-rustc-version.stdout](build-rustc-version.stdout) 和
[build-cargo-version.stdout](build-cargo-version.stdout)。

本次通过的 4 个 current-profile tests 与 10 个原 relation tests、完整 locked
metadata、严格 Clippy 和 release 构建，仍以父目录构建证据为准。这里不追加
全仓原 suite 或 15 个消费者 feature contexts 的资格。

普通文件路径的前后哈希与元数据相同，属于受控实验的执行观察。它不保证不可
替换执行，不度量动态加载器和所有宿主依赖，也不构成已接受的 native capability。
新 native 消费单元的编译、真实读取、sealed execution 与完整 funded generation
owner 是不同的后续义务，不包含在本目录的成功范围内。

## 完整保留的失败和非闭合事项

第一次独立验证启动收到 `launch_unknown`，原身份
`1a2895752de-774e-5721` 的查询随后未发现工作目录。按 HeptaRuntime 的原
launch lock 和 exact request digest 执行正式退休，future launch 已 fenced，
但历史执行及业务影响继续为 unknown。没有原 key 重放，也没有把它伪记为成功。
该次原始回执见 `independent-c1-unknown-start.json` 和
`independent-c1-retirement.json`。第二次使用新的独立输出目录，实际终态成功。

以下仍开放：

1. retained guest 的本轮源代码重建、历史编译器/锁/flags/路径谱系审阅，以及
   任意输入上的源/二进制关系。单个 journal 匹配不能证明任意输入等价。
2. 实际 current-v3 native 消费、不可变执行授权、原资金合同、intent-once、
   原 deadline、资源计费、取消、恢复、settlement 与支付历史的完整迁移。
3. 同一新 owner/task/version 身份下，在 prepare/intent 之后产生下一次完整
   generation；本次独立 proof 不能追认成该次 funded generation。
4. 完整 feature contexts、全仓资格、分项吞吐与全部成本，以及 PoN 联合安全
   和抗量子条件。

`migration_approved`、`current_proof_use_eligible`、`consensus_admission`、
`post_quantum_soundness_qualified`、`production_qualified` 始终保持 false。

## 回收完整性

远端原始 proof/verify 包为 `proof-and-independent-verify-c2.tar.xz`，
246,572 字节，SHA-256
`b567a85d21f2b23b7106cd046c3bb7b944e3ce488d9e3a411b25c10bc4358f86`。
使用固定 immutable-read version 分四段获取，每段摘要与整包摘要均核对后解包。
[transfer-manifest.json](transfer-manifest.json) 记录各段 offset/version/SHA。
本目录另含后续终态和成本收尾证据，所以目录 manifest 的范围大于该原始包。
