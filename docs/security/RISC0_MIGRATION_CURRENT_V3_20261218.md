# RISC Zero 当前证明配置迁移 v3：2026-12-18

本次增加独立候选 `trnm-w1-risc0-3.2.0-poseidon2-join-v3`，目标是给原完整
W1 v2 关系重新生成正常证明，并在独立进程中用新参数完整验证。新增代码、锁图
和配置不是迁移验收。旧 profile、receipt、锁文件和原资格 owner 不作原地改写。

## 当前上游边界

官方 [v3.2.0 release](https://github.com/risc0/risc0/releases/tag/v3.2.0)
发布时间为 `2026-12-15T22:28:57Z`，对应提交
`31f6d18c3aac6032f2d1730f9886af3c2724ad6d`。本轮核对
[RISC Zero 公告](https://github.com/risc0/risc0/security/advisories/GHSA-2hwm-f3w3-mqh4)
和 [Zirgen 公告](https://github.com/risc0/zirgen/security/advisories/GHSA-ch2h-hq7p-7w22)
后采用 SDK/r0vm/cargo-risczero `3.2.0`、rv32im/recursion/keccak `4.2.0`、
groth16 `3.0.7`、zkp/binfmt `3.0.6` 和 build `3.0.8` 家族。先前文档中
`3.1.0`/`4.1.0` 的观察是历史边界，不能据此批准当前候选。当前 receipt 必须
重新产生，不能只修改依赖版本文字。

新 profile 限定 succinct/Poseidon2，关闭 dev mode，不选择 Groth16。参数为：

| 身份 | 固定值 |
| --- | --- |
| final `join.zkr` control ID | `0806a4232e95bb395fab8472fde2293dac64a1347eeb1a74e3a70972e74d6a31` |
| control root | `361e9e5b78c94f38bce5bb51b4c8c0464ade2e6b1a57500bb857a33443d0d775` |
| succinct verifier parameters | `d6f799c1857ba2e9471f6eaae59ddea2e2763c2cc9489429ae4ef10b073dd5c2` |
| control Merkle depth | `8` |
| inner control root | `None` |

这些是从固定上游源码读取的候选 pins。只有实际编译后的上下文检查和完整新
receipt 验证，才能补齐运行时证据。

## 原关系保持条件

新 crate 直接复用原关系源码、原 ImageID 和原有界 decoder。输入仍是原
49,506 字节 `input.bin`，独立 header、64 字节 model/input commitments、
完整 journal 和 work ID 必须一致。新 proof 不能替换成更小的问题。

保留的 `guest.bin` 是原 375,928 字节 `R0BF` 程序，其 SHA-256 为
`25718312ec3c6f5219d832e3516adfb5f82983156f669c5e7daa15bd22d1798f`。
新程序会用当前 SDK 重新计算 ImageID，并要求完整成功 claim。**本次采用
retained-original-v2-binary 路径，未重编译 guest。** 原 guest 的构建重现和
审阅义务继续保留，不能因 ImageID 相同而记为完成。

证明命令使用显式 backend 路径、实际 SHA-256 和版本，完整关系执行后调用
正常 `ApiClient::prove`。完整新 receipt 保存后同进程重读，再由独立进程
`--verify` 复核。工具和源码需要执行区间前后的身份记录；普通路径的前后摘要
不是不可替换执行绑定，也不是受信硬件证明。

## 本轮实际观察

初始源码基线为 `9677fd9e5ace9b533ae5e026f7563248e0e71157`。新 crate 是
该基线上的隔离新增路径。`cargo generate-lockfile` 在配置主机真实完成，
生成 309 项 package 的锁图，SHA-256 为
`c5528eff9a5585cd38e8fb42ca31dd46f949a25947a14beb092b49a23ac9359d`。
`cargo fmt` 真实成功。随后元数据下载 240 秒、`cargo fetch --locked` 600 秒
分别超时；这两次观察没有到达 Rust 编译和关系测试，不能报告测试通过。

按计算资源优先级，经 HeptaRuntime 的正式 `plan → execute → collect` 路径
真实分配并绑定 Colab T4。固定 request 为
`trnm-w1-risc0-current-v3-20261218-c1`，源码 SHA-256 为
`8b2de519a96ee2046db89ee18c4acf492e22c1f4d2932c223a57b1dd70805b23`，
任务时限 600 秒。观察结果：

- 固定提交及新增候选共 120 个源码/原输入文件逐字节摘要核验通过，执行后源码
  身份保持一致。
- `nvidia-smi` 实测 Tesla T4、15,360 MiB 显存。GPU 存在不等于 prover 使用过 GPU。
- 安装隔离 Rust 1.95.0 的最小工具链时，`rustup-init` 返回 `-25`（SIGXFSZ）。
  原日志停在下载三个组件阶段。适配器公开合同的默认每文件硬限制为 32 MiB。
  本轮没有修改或规避该限制。
- 没有执行新 proof，`normal_proof_pipeline_complete=false`。外层 provider 的
  `compute_succeeded=true` 只说明 Python 任务返回，不能覆盖任务内部的失败结果。
- `collect` 已核验保留产物，并确认原专属 runtime 释放，状态为 `COLLECTED`。

原始产物 `migration_evidence.tar.gz` 为 10,674 字节，SHA-256
`339b1a9901e94eed4b75a66be66869d275767e9e30bca2e657345f6544e4879b`。
其内容包含完整命令、原日志、120 文件 manifest、前后身份和任务结果；另保留
控制器的 allocate/bind/run/collect/release 原始回执。失败记录不改写为成功。

后续在已有配置的 ROG 主机运行正常隔离构建。原始 c1/c2/c3 版本 stdout
实际均为 cargo/rustc `1.95.0`；本文件先前写作 `1.100.0` 是工具链归属的
文字错误，现按原日志更正。机器另有安装的工具链不代表它编译了该 release
binary，也不能将本次构建归于 Colab 的失败安装。原 120 文件在该主机再次
逐字节核验通过；以下观察仍保留各自的完整时间区间与原始输出：

| 步骤 | 实际结果与范围 |
| --- | --- |
| 首次构建 | 下载当前锁依赖后，`sha2-asm` 的 C 编译器写 `/tmp` 报 `Disk quota exceeded`；保留原失败 |
| 正常临时目录修正 | `TMPDIR` 指向该任务自己的工作目录；没有清理他人文件或修改配额 |
| 新 profile tests | 4/4 通过，包括实际 3.2 参数上下文、原完整关系、原 guest ImageID、旧 profile 拒绝 |
| 原 relation `--lib` suite | 10/10 通过；该计数不包含全仓消费者或生产资格 |
| 离线 metadata | 因 Android 条件依赖尚未缓存而失败；随后允许正常下载补齐完整图 |
| 完整 locked metadata | exit 0，原始 JSON 1,442,985 字节，SHA-256 `b7c7d51a52d594133856d1c155082d00d25d53b0615d4d96d9cd1238de6b6fd6` |
| 当前 crate clippy | `--locked --all-targets -- -D warnings` exit 0 |
| release binary | exit 0，85.589927233 秒；45,960,512 字节，SHA-256 `10f38435d233c1901912d31e5616427831ef2f3a3fa1697e374a1b6ccf0f04a4` |
| 实际 release `--profile` | exit 0，当前编译参数上下文通过 |
| 实际 release `--native-once` | exit 0，完整原输入、外部 artifact commitments 与原 journal 通过 |

官方 Linux archive 已在该主机实际下载并核验，53,396,192 字节，SHA-256
`76a7b1459ebbf5ec664f8ab4d7b8d69735eaa993ec0fa444156e581aec03dbfc`。
从中提取的 `r0vm` 为 81,308,904 字节，SHA-256
`5cbe854677218af734a28f47df71daf43bf552c124a296300ef724ddb726fe6a`，
实际 `--version` 输出 `risc0-r0vm 3.2.0`，exit 0。这个未修改的官方 backend
本身已超过上述 Colab profile 的 32 MiB 每文件限制。

正常完整 fresh proof 已在新的 `proof-c1` 输出目录实际启动。执行合同为四个
Rayon 线程、CPUQuota 400%、MemoryMax 8 GiB、supervisor 7,200 秒限时。
系统 cgroup 已观察到 `CPUQuotaPerSecUSec=4s`、
`MemoryMax=8589934592`；这些是实际资源边界，不能据此宣告 proof 完成。
本文件首次发布冻结时尚未取得新 receipt 或独立验证成功结果；这保留为当时的
观察。随后原 job 已正常完成，新增的正向证据如下。上述 14 项测试和构建身份
本身不替代新 proof/独立验证，也不替代全仓消费者资格。

### 完整新 proof 与独立验证的后续实际结果

原证明 job `1a2890837e2-774e-5346` 已取得 authoritative `succeeded`、
exit 0、完整耐久日志和终态发布确认。正常 prove 调用耗时
`4,753,888,572,690 ns`，生成 256,990 字节新 receipt，SHA-256 为
`25111b516783f7168ad5c0e0d45bdc3c3783c5feff35e5b4762aa546897dad77`。
它在当前 3.2.0 控制根/参数下证明原完整输入，完整 journal SHA-256 保持
`56a5fcd0a18fc4db36aa37583dc8f7f75fe8f811482eec36d9b7121bae6f07ee`。
生成器的结果仍明确标注独立进程验证尚未发生。

后续独立 job `1a289595908-774e-5737` 重新启动实际 release binary 的
`--verify`，取得真实 exit 0 和完整正向密码学验证。它同时核对外部 header、
artifact commitments、完整 journal、work ID、原 image 和当前 verifier 参数。
验证器报告的 decode/public/crypto 分项为 `10,714,414 ns`，控制器测得该
子进程墙钟 `11,795,325 ns`。实际 `--profile`、`r0vm --version`、
`r0vm --elf ... --id` 和 `--native-once` 也分别成功。120 文件冻结闭包及工具/
输入在验证前后逐项一致。完整记录见
[fresh proof 与独立验证证据](../../evidence/pon-w1-risc0-current-v3-20261218/fresh-proof-c1/README.md)。

第一次独立验证启动曾返回 `launch_unknown`。原身份通过正式的原锁退休
能力 fence 未来执行，历史执行未知保留；第二次使用独立目录取得成功。
原失败/unknown、退休和后续成功的回执都保留，没有改写旧结果或盲重放。

最终成本收尾首次因缺少 user bus 环境失败；正常读取当前用户 runtime 后，
原 systemd unit 已回收，最终 CPU/peak 字段不可用。前期采样仅是阶段样本。
冻结程序未保存新 ProveInfo segment/cycle stats，不能沿用旧 proof 数字，
也不能用单次观察外推稳态吞吐或完整成本。该次普通路径执行未构成不可替换
执行授权；新 native 消费者、funded owner、guest 重建和迁移批准仍分别开放。

完整构建证据包 `build-evidence-c3.tar.xz` 为 105,880 字节，SHA-256
`5d7823760ac04af9c30e9db72d6b3fdb857342bf7b937b973c1ca21d5dc7ca93`，
包含三次构建的完整原日志、metadata、source before/after 和工具观察。
主审复核已检查后两次构建全部 28 个 stdout/stderr 的字节数与摘要、各 120 条
源码前后身份、4+10 测试、Clippy 和 release 结果。`before` 为包含 `files`
的 manifest 对象，`after` 为文件列表，比较的是各文件条目。
参见[本轮原始证据](../../evidence/pon-w1-risc0-current-v3-20261218/README.md)。

配置 JSON 在实验发起时冻结，不作为动态验收看板。执行后的实际结果另行记录
于上述原始证据；其拒绝准入字段继续保持 false。后续 proof 结果使用独立观察，
不在运行中修改源码、配置或原输入。

## Guest 源码和历史二进制的剩余边界

已读取原 [reproduction 记录](../../evidence/pon-w1-pinned-rebuild-20261105/reproduction.json)
及其 wrapper、成功日志和失败日志。该历史观察记录了 guest
`rustc 1.88.0-dev (de85b1d3d 2025-06-26)`、host Rust 1.95.0、实际物理源码
路径和一个 cache path remap。记录声称逐字节重建相同原 guest；这不是本轮
重新执行的重建。历史执行提交 `2810f7c…` 与发布提交 `a635200…` 不能混称。
后者的 Git tree `7e6ba31424eb17617d217cfe4eebe9c62b95ad97` 已从 Git API
核对；原 `executed-source.bundle` 的 23,795 字节和 SHA-256
`3fec57ad77fd68dc922d5aa24a7d4b9ffcac5b45b77992e598f8b39418ab08d5`
已核验，`git bundle verify` 通过。

在历史 guest/relation、methods-v2 及两项 native 依赖目录的 99 个历史文件中，
80 个与当前字节一致，19 个已有变化（该统计包含文档与 examples）。原 guest
main、guest Cargo manifest、relation lib/v2 保持一致；**完整传递构建来源并不
一致**。历史 guest lock 为 45,363 字节、188 packages，SHA-256
`9eb533e5746b597225d6dd91131efd1dec481464dc3d776ba4aa1bfc927bcabe`；
当前为 46,025 字节、191 packages，增加 JSON 依赖并升级 zeroize。native
`pon_work.rs` 也发生内部函数拆分与可选 tile 回调扩展，需要按实际默认调用路径
审阅，不能因一个输入的 journal 匹配而批准任意输入的源/二进制身份。

原 `R0BF` 分解出的 user ELF 为 343,504 字节，SHA-256
`a1c4136af52cf91e8cbaa6e4642f7e71b1e731e957f93df12f0a347c3e2782e6`；
kernel ELF 为 32,392 字节，SHA-256
`7ffd942e4e8babd771094f549ad080cfea8ecb2c05c986e275c011f41979d921`。
该 kernel 已与当前真实锁包 `risc0-zkos-v1compat 2.2.3` 所携 ELF 摘要核对一致。
这缩小了 kernel 来源问题，未完成 user ELF 的本轮源代码重建。

ROG 的历史物理路径不存在，宿主 `/workspace` 不可写；Docker daemon 访问
明确返回 permission denied。本轮没有绕过该权限。复现旧 image 仍需合法可用
的原构建环境；若改用当前 guest 源码/锁/工具链构建，则应生成独立新 guest
profile，并重新绑定其 image 和完整关系验证，不能静默更换当前 retained profile。

## 迁移验收仍需分别满足

1. 当前锁图和实际 feature context 下编译成功，原完整 relation suite 及 profile
   检查通过，原源码和输入执行区间身份完整。
2. 从核验过的当前 backend 实际生成完整新 receipt，并保留实际控制根、参数、
   完整 journal、image、工具和成本证据。
3. 独立进程重新读取并完整验证该实际 receipt；旧 profile 拒绝和普通错误身份
   拒绝不能替代正向成功证据。
4. 原 guest 构建/审阅、当前 consumer、native admission 和恢复路径的迁移由
   原 owner 单独审阅，不因本研究工具成功而自动批准。
5. 具体密码学健全性、生命周期失败概率、量子工作条件和 PoN 联合安全条件
   继续分别论证。当前算术关系的 proof 不证明训练收益或生产可用性。

`migration_approved`、`current_proof_use_eligible`、`consensus_admission`、
`post_quantum_soundness_qualified` 和 `production_qualified` 均保持 false。
