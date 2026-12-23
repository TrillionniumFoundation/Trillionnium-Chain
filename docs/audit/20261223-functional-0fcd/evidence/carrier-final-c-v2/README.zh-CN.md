# C 提交的原 source-carrier v3 功能验证

**V2 已真实通过全部 7 个阶段和原有 24 个测试方法。** 固定 current 提交为 `384220a665ef27bd830a0e873829c550fefea9b0`，固定 donor 为 `d7624f818394c5d365f5d610dbd125396aa3cf7d`。真实 native carrier 导出并独立回读了 **11,232 个文件、211,647,619 字节**，逐份检查完整字节、路径集合和文件模式。

这是源码来源交付的资格。它**没有**迁移旧 `FILES` 消费者，也不构成 Worker、Node、整个链、模型执行或生产激活资格。这里的时间是本次有限功能检查的过程记录，不能外推为链 TPS、P2P 模型分发吞吐量或全球数据可用性指标。

## 真实结果与来源

| 项目 | 实际结果 |
|---|---|
| 运行 job | `1a2a340d6ac-d253-13896`，succeeded，exit 0，完整且持久化的 stdout / stderr |
| current 来源 | 9,035 个文件，tree `cf50472a87afd580bc0b1462ff5bfc563411f265` |
| donor 来源 | 2,197 个文件，tree `b21a7b4984c743c12e86e3e56e97cae988480f73` |
| 原控制测试 | 24 passed；0 failed / errors / skipped；原 unittest 报告 4.000 秒 |
| 原 native qualifier | `NATIVE_SOURCE_CARRIER_V3_ROUNDTRIP_PASS`；实际命令约 142.597 秒 |
| 完整控制顺序 | 项目 preflight；两个真实来源清单；runtime fmt；原唯一文件的 24 方法；原 qualifier；限定 Clippy |
| 工具与参数 | 固定 Rust 1.95.0；原 runtime edition 2024；原 donor getter、原 manifest/unpack、原内部超时和严格 Clippy 参数未改变 |
| 最终守卫 | 源码字节/模式/提交、Git HEAD 与语义 index/flags/clean、工具、Cargo 配置状态、native publication 全部前后相同 |

直接证据：[运行摘要](observed/summary.json)、[原 qualifier 结果](observed/qualification-result.json)、[精确 24 方法](observed/controls.result.json)、[发布物身份](observed/publication.after.json)、[实际运行时终态原件](runtime-status.json)。新 CLI 的主入口、BEP52 模块和七方法集成测试源码均真实进入 current 来源域；没有用旧 B 或 808 的 ELF 为 C 背书。

## 保留的失败及准确修正范围

Carrier V1（job `1a2a3399437-d253-137ee`）在 **0 个阶段、0 个方法** 时被外层工具守卫拒绝。原因是宿主安装的 `rustfmt` 与 `clippy-driver` 均为普通 0755 文件、现有硬链接数 2；V1 误将源码文件的单硬链接前提应用到所有安装工具。这不是项目测试失败，也不是原 qualifier 失败。

只读检查确认 rustc、rustfmt、clippy-driver、Python 的完整字节身份均与固定 A 轮工具原件一致。V2 仅在外部控制脚本中允许这两个确切工具的已核对 bytes / SHA-256 / 0755 / nlink 2，并增加从真实文件描述符记录的 device、inode、mode、nlink 前后检查。其余六个实际工具全部 nlink 1；源码、index 和导出物仍要求单硬链接。没有复制或修改系统工具，没有修改仓库 producer、runtime、原测试、原 qualifier 或其 rustc 条件。

原件：[V1 摘要](v1/summary.json)、[原异常](v1/failure.txt)、[原运行记录](v1/jobs.json)、[完整工具观察](v1/tools-descriptors.json)、[与 A 的实际比较](v1/fixed-a-comparison.json)、[控制脚本最小修正](controller-v2.patch)、[实际 V2 控制脚本](controller-v2.py)。两轮独立 `--dev` preflight 和全部原始输出均保留在完整证据归档中。

## Donor 的原失败和精确恢复

原 donor 准备发生在 B 提交 `4fc999640173c949c2bacf8e6544b8982c9047bb`。原 checkout 后的清洁检查失败，未执行 build 或 test；[失败报告](donor/prepare-report.json) 保留原命令和异常。随后的[恢复报告](donor/repair-report.json)记录：仅从官方 GitHub 原 Git blob 恢复 50 个缺失文件、2,455,621 字节；2,147 个既有文件不变，最终 2,197 个所需原来源逐份匹配，current 与 donor 的 HEAD、语义 index 和 clean 状态符合该次准备契约。恢复阶段本身未执行 getter、native build 或研究任务。

C 的 V2 验证复用了这个真实 donor，随后另外执行了原 getter、原 native 容器和独立回读。恢复记录中的 B 与资格记录中的 C 各自保留原提交身份，不能相互替代。

## 归档和发布读取接口

[发布 reader 输入 section](publisher-carrier-C-section.json)绑定 16 份实际文件、控制脚本与真实运行时终态的绝对路径、bytes 和 SHA-256。它只是已完成证据的索引，不是发布授权或已推送声明。[精简副本回执](compact-copy-receipt.json)逐份绑定本目录可直接阅读的原件。

完整归档 [cli-carrier-c-evidence-v1.tar.xz](cli-carrier-c-evidence-v1.tar.xz) 收纳 474 份原件与 1 份交付 manifest：两轮 carrier、两轮 preflight、工具观察、donor 准备失败及恢复过程的原始 stdout、stderr、JSON、真实来源 captures、完整 source manifest、原 inventory 和 Git index 原始 NUL 输出。大 actual-inputs JSON 不在本精简目录重复展开。

归档为 10,364,540 字节，SHA-256 `ea6e903e36c4d72eb2a35502fc9a18e0c62a45d2a32ea681819f0e5df6a79264`。[原打包回执](archive-receipt.json)和[传输核验回执](transfer-receipt.json)分别记录真实打包结果与独立取回：159 个固定版本的分块全部通过 SHA-256 核对，475 个 regular members 的字节、大小、文件模式与精确成员集合全部匹配。[完整清单](delivery-manifest.json)给出每份原件的原路径与身份。归档头的 uid、gid、名称和时间戳统一化；原文件内容及权限模式没有改变。

176,716,480 字节的真实 native binary 与 211,647,619 字节的重复源码解包树仍完整保存在原桌面证据目录。它们不重复转存到文档目录；原 binary 的完整 SHA-256 为 `66820ca26a3e7bc6e5be53ec362bf08600e56cf9a245f7597daecf422bdeebb2`，完整 manifest 的 SHA-256 为 `8c070481a26634eb72241572e19d9022d98f5b734bb7edcf05f4f8c948879af1`。清单的 `omitted_from_transfer_only` 明确记录这两项转存排除和它们仍保留的原路径，不能把压缩证据包当作再次交付了整个 native binary 与源码 payload。
