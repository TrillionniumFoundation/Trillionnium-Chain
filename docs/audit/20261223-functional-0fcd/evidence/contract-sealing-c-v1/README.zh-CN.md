# C 完成资格与发布来源并集

封定 job `1a2a395fd9e-d253-14027` 实际 succeeded / exit 0，输出完整持久、无取消或超时；没有运行新的项目测试、编译或 GitHub 操作，没有修改仓库。源码为 C `384220a665ef27bd830a0e873829c550fefea9b0`，tree `cf50472a87afd580bc0b1462ff5bfc563411f265`。

[实际合同](publication-contract.json) 为 11,908 bytes、SHA-256 `4a877671945fa43537e2d69faab52f11feb7418e795c9628441f69c5764e4998`；[封定结果](seal-result.json) 为 24,030 bytes、SHA-256 `02885982aa1548a9f37335b252912610ea2ce4a7f8667201e71a66a9064722d2`。[原终态](runtime-status.json)和[外层运行记录](sealing-runtime/)分别保存。

原 helper 核验 C Native V4 完整 23 阶段、6 个新 Node ELF 与 2 个新 CLI ELF、CLI 7 方法、2,394 项来源；Source102 的 102 个唯一方法与 66 个 reviewed inputs；Carrier 的 7 阶段、24 方法和 9,035 份 current 来源。三个实际域严格去重为 **9,097 项**。这不是全部 tracked tree 或逐行审查的计数，五份 living audit 正文也不在执行保护集合中。

Native 原核验器读取 10 份文档，本次另绑定实际的 30 项 input-audit-additions，合计 11 份。A 的 12 个记录路径缺失、continuous_physical_preservation=false 和 C V3 取消仍单独保留；新 V4 不替代旧实体。whole_node、whole_chain、production 资格继续 false。

[共同原件压缩包](seal-publication-c-originals.tar.gz) 为 **9,818,324 bytes**、SHA-256 `034288775a88272ef835c57f05d275eb99daf6091d4f8683e4e656c2ec105e75`，保留封定、实际 C 发布及准备目录的 114 个原文件和一份 manifest，共 115 个普通 tar 成员。辅助 lock 文件仅按原目录保留，不成为项目执行输入。

包内 `sealed/protected-inputs.json` 是 9,097 项映射，`sealed/source-verification.json` 保存来源/Git 区间，`publication/input-verification.json` 是发布使用的同一并集。大快照不重复展开。archive 范围仅为三个任务 evidence 目录及登记的 runtime/归档器；不是完整仓库、依赖缓存或全部 ELF 镜像。

只读归档 job `1a2a39dc73b-d253-140ed` 实际 succeeded / exit 0；原输出及终态见 [collection](collection/)。[完整清单](transfer-manifest.json)记录每项 bytes/SHA/Git blob/mode；[本地核验](archive-verification.json)确认 114 份原件及 manifest 一致，无多余/重名成员；[分块记录](chunk-transfer-receipt.json)保存 150 次固定版本读取的偏移和 chunk SHA。合同存在本身不代替成功终态。实际推送见 [发布说明](../publication-c-v1/README.zh-CN.md)。
