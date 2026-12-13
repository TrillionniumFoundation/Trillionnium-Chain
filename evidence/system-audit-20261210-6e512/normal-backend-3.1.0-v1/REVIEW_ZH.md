# RISC0 3.1.0 普通端到端验证与可复核证据包

## 已完成的窄门

2026-12-10 16:14:28–16:15:31 UTC，ai395 上原 job `1a260bc13e6-10ced-4d41` 正常成功终结。normal43 已以官方 custom Rust1.97 编译新的非空公开 journal guest，并以 host Rust1.95、SDK3.1.0、Ark0.5.1 真实锁文件重编原 verifier19 源码。normal44 使用这些完整摘要固定的新产物，生成全新的 Succinct/Poseidon2 receipt，官方 CLI 和独立编译的 SDK 入口验证都通过。

- 原始 receipt：223,290 字节，SHA256 `637af6fb3d8f2f995623c48408ff6c3c1ff85fbf57bd68011c45961f9aa95c96`。
- ProgramBinary：259,252 字节，SHA256 `fdbcb16af559d6780c65f5fb283b6d1465889ad91f47d9180710f535d996ea34`。
- image ID：`a1a72eeedc8b8209880f92cc46b1ac58ec7016125dd70fd59804a644fce1f9bd`。
- control root：`e6feef13db7aed4a731c7b0852de1f5c89b137726073f625d05333184d3a551d`。
- parameter digest：`f57f355f816d73b9c94cf5c63baa6c70a45fff10cfe3f298a9c2508dc4a06ae8`。
- 实际 control ID：`0ade565f320cba2d0b23003a6323424d3f3d3609bcdcca4c14ab492b15cae153`。这只是普通 guest 的实际 recursion control，不冒充旧 full-W1 的 join profile。
- journal 精确为 UTF-8 `TRNM-NORMAL-RISC0-3.1.0-20261210`。
- 严格 verifier 保留完整 image/journal 检查、4MiB有界 canonical bincode、Succinct/Poseidon2-only、8层canonical control path、禁dev/segment/Groth16等合同。

独立编译入口使用同一个固定 SDK，并非独立的密码学实现。该运行没有执行完整 W1 guest，不证明训练质量、模型进化、共同资源下界、QROM或13项共识义务。所有资格状态保持 false，approved profiles 为空。

## 真实失败与兼容性边界

source40 因当前官方 Ark0.5.0 index 的 yanked=true 正确失败，完整原件保留。source42 获取同一维护分支的官方0.5.1，重新校验160包/147索引名称。normal43 的 host/guest 编译成功，但使用了直接 ELF 模式不接受的 --num-gpus0；固定官方源码对此仅打印错误并return，因此退出0不能代表产生了receipt。normal43 的失败原件保留；normal44独立身份修正调用后才产生新证明。

实际 host 与 guest metadata 的 Ark0.5.1 features 均只有 merlin/snark/sponge/std。src/lib.rs28–29行以cfg(feature=merkle_tree)封装公告相关模块，当前图未启用它。RustSec RUSTSEC-2026-0664 专指 MultiPath::verify；单路径和R1CS不在公告范围。此次升级消除了新图中的撤回版本，但不能只凭依赖名声称历史W1被该漏洞利用，也不能把当前metadata结论外推到官方预编译r0vm内部图。完整静态证据：`ark-051-static-reachability45.json`。

## 来源与锁文件

官方RISC0源码commit `22c5fb90522cb4d9427d4af6c05e747d20be2b7f`。官方Rust archive528,796,425字节的完整SHA256为 `100b597d605b706bec94e1d32bfaaf5851df8d75173f986d4b56a3e90916be53`；官方Linux工具包53,368,396字节SHA256为 `415ca205d4408f5d768b9e4d623f2aac6b869329a6cf965f0c57a88a6dbb5871`。工具版本、展开后各执行文件摘要、kernel来源、archive清单、完整Cargo metadata及真实锁文件均保留在包中。两份新锁由实际Cargo generate-lockfile/update产生，没有手写Cargo.lock。

host lock SHA256 `84453131334825ebb6231c4b87ca442e83b2f31e630ffce0bb21a1058b1b6898`（157包/156registry）；guest lock `e2c0c7974d03795b6e7156aae27937b8bcbe59a8bad8172f7d9a4da7b11f42ea`（153包/152registry）。

## 证据包

`normal-backend-3.1.0-review45.zip`：778,729字节，SHA256 `f58b1088957b8af0bb423b358e7954211f46ac6ab0688cc29ac59578a0ce7dab`。内部 MANIFEST.json SHA256 `33e1e5143af77ef7440817edf05ac18b200aab4c1d046bee01ff4664b3a8441d`，固定64个原件；本地展开后已逐一核对长度与SHA256。包含原始commands/stdout/stderr、四个runner、两份真实锁、全部metadata、新guest源码/ELF/kernel/program/receipt、source40和normal43失败原件、source42成功来源及Rust来源终态。

normal44完整RESULT：8,815字节，SHA256 `646bea81d8e336f5d25ec059fda8a9eb1a9ffb11ae2b1ed73b9d456c0aaf490d`。远端原件仍在 /home/qq/chain-w1-normal-ai39544-20261210-6e512f 与对应normal43/sources42独立目录。

这些样本来自忙碌主机，CPUQuota200%、MemoryMax4GiB、nice10。证明60.821644秒、SDK单次验证248.844029毫秒只是这次正确执行观察，不能同历史完整W1证明或不同硬件基准作吞吐提升比较。旧normal43/44实际环境原样保留；后续runner遵循不重新指定HOME/CODEX_HOME的会话约束，使用独立cwd/TMPDIR和文档化Cargo路径。

## 条件下尾引理复核

令 N_k=Σ(μ_i−Y_i)。在可预测p_i与条件Bernoulli假设下，N为martingale、正增量≤μ_i≤1，与上尾M有相同可预测方差过程V。Freedman给出固定x≥0、v>0的交集事件界 P(存在k:N_k≥x且V_k≤v)≤exp(−x²/[2(v+x/3)])。这不是给定V事件的条件概率。

若固定n、μ_i≥a且V_n≤nb几乎处处，则对0<ε<a，P(S_n≤(a−ε)n)≤exp(−ε²n/[2(b+ε/3)])。当W_i≤b时，p_i(1−p_i)W_i²≤W_i≤b给出该方差界。a=1/2普遍成立；额外证明p_i≤pmax可取a=max(1/2,1−pmax)。这是生成credit的下尾，不保证网络交付、被接受的诚实链进展、固定时间内的机会数或量子可适用性。不得将固定n直接换成墙钟下随机机会数，13门保持开放。

## 下一条真实W1路径

以 da605300b1c8c6810b27805236e3aedb00a3c519 的完整 relation/v2、原guest入口、原crypto/protocol源码建立独立来源清单；只做新的SDK3.1工具/依赖/镜像迁移。旧MLDSA0.1.1维护边界不因为W1普通计算路径未调用签名而自动消失。正在固定原SHA2扩展commit244dc3b08788f7a4ccce14c66896ae3b4f24c166的全部实际编译源码，保留源语义，不把新的profile或旧证明视为批准。先构建新guest/image并界定资源预算，再进行普通正向执行。
