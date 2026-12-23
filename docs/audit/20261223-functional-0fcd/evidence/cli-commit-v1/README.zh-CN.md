# C 本地提交原始证据

此目录记录已完成的 B→C 同步与本地提交，不构成 C 的 Native、CLI、source gate 或 carrier 资格。

- C：`384220a665ef27bd830a0e873829c550fefea9b0`，直接父 B：`4fc999640173c949c2bacf8e6544b8982c9047bb`。
- 最终 durable job：`1a2a32c7637-d253-136a0`，实际 succeeded / exit 0，stdout 350 字节、stderr 0，完整且无截断。
- 38 项精确变化：6 修改 + 32 新增，即 8 项源码/规格/来源门禁变化与 30 项新增证据。提交后的 Git tree 与经过逐项验证的暂存区一致，工作区干净。
- 28 项累计来源匹配冻结 manifest；B 已有 669 项证据的 bytes/SHA256/Git blob/mode 不变；原 2,303 保护源扣除 6 个授权修改后，2,297 项不变。与旧证据合并去重后共有 2,955 项保持不变。
- 原 staged preflight 与原 `.githooks/pre-commit` 均实际通过，作者/Git 配置未更改。该控制器没有运行测试、构建、研究、push、PR 或 workflow。

`cli-C-commit-originals.tar.gz` 为 1,172,846 字节，SHA256 `8e2d63382fdc04466fab14c099fb86086a03055b775a435897f4bb0c389ec861`。内有 95 个原始文件加完整 transfer manifest；95 个文件的 bytes、SHA256、Git blob 已逐项复核。8 个排除项共 12,056,421 字节，均在 manifest 中记录原路径、身份和理由；包括 6 份 B 原源码备份、已在 cloud 保存的上传包和大型语义 index 原始输出，它们仍保留在 desktop。

第一轮 `1a2a329e956-d253-13670` 保留为真实 FAIL：新增的全 delta whitespace 检查标记了原 candidate.patch 的 7 个空上下文行以及原测试 stdout 的末尾空行。没有修改这些冻结证据来消除告警。第二轮在确认两文件原字节和具体格式后，实际检查其余 36 个路径（包括全部 8 源码路径），并通过仓库原预检与原 hook 正常提交。第一轮失败报告、完整诊断及第二轮范围说明均保留。

Desktop 原 archive：`/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/cli-commit-delivery-v1/cli-C-commit-originals.tar.gz`。上级目录 `runtime-results.json` 保留原始 process start/read/status，包括最终权威终态。完整文件身份、排除理由与分块固定版本读回记录分别见 `transfer-manifest.json`、`archive-verification.json`、`chunk-receipts.json`。没有重复展开压缩包中的大型来源身份清单。
