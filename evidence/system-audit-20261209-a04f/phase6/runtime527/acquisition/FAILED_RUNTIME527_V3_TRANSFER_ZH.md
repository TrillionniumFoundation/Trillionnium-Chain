# Runtime 5.27 V3：第二阶段传输超时，模型测试仍为 0

V3 workflow `trnm-a04fb8df-runtime527-offline-cpu312-03` 停在第二阶段。准备目录与来源核验成功；唯一一次 Mac `scp -3` 复制在约 120.619 秒后权威终态为 `timed_out / exit 124`。第 3–6 阶段（完整获取、完整缓存转送和原 28 项离线控制）均未启动。这不是 Transformers 5.27 的模型兼容性失败，也没有任何模型兼容性通过证据。

## 已冻结、已验证、未执行

| 对象 | 本次事实 | 证据 |
| --- | --- | --- |
| 原 14 源 / 28 个模型测试 ID | 字节、名单和 TEST_CODE 不变，模型测试实际执行 0 项 | capsule `4f76db7c1216bb6cfa7a0d200c3d0c69cb1d6806015368a02675392a164c0271`；10 项本地传输控制中的来源对比 |
| 拒绝 HTTP 重定向 | 实际 301/302/303/307/308 handler 均拒绝，未调用后续 opener；10 个小型控制通过、0 skip | `runtime527-local-transport-controls.json`、命令原始输出 |
| 原未执行下载版本 | 16 个原始文件逐字节保留 | `review-before-redirect-rejection/ARCHIVE_LOCATOR.json` |
| 新冻结方案 | 18,474 B，SHA256 `fe9b097753a4f8d160ff3e12e69573336a433b41623f0f0b6638caac0022e69f` | `runtime527-acquisition-offline-v3-proposal.json` |
| 准备阶段 | `1a25f1c68ff-10ced-248a`，succeeded / 0；远端 3 个小文件完整回读哈希正确 | `v3-stage01-*` |
| 片段复制 | `1a25f1ec0f6-10ced-24c4`，timed_out / 124；stdout 和 stderr 均为空 | `v3-stage02-copy-partial-status-final.json`、`v3-stage02-copy-partial-output-final.json` |
| 完整 47 payload 获取 / 原生模型控制 | 均未启动 | `runtime527-v3-transfer-failure-verified.json` |

原 ROG 片段仍是 66,846,720 B，完整片段 SHA256 `b3bce149b8552aef6b9481e0ebd6c85e7c7e625ce31631baa7980eba56dc5409`，复制前后同一不可变读取版本 `66306:31589106:66846720:1796878692185859761:1796878692185859761`。原 v2 失败任务目录未被覆写。

ai395 复制目标只有 **8,878,080 B**，SHA256 `420d398838353373fd4e4cd88a9842cccdb06f76c63eb85a996048d57c9cf2cf`。它不是批准的 66,846,720 B 输入。尚未独立核对其是否为原片段的对应前缀，不把它当完整 Torch wheel，也不在原 V3 身份下继续续传或下载。完整 Torch 184,378,187 B 的既定 SHA 仍只是本次未执行获取阶段的验收条件。

## 状态与预算的准确口径

一度收到延迟返回的 `running` 观测；随后获得权威终态，时间戳与创建记录相差 **120,619 ms**。因此保留前者为历史观测，不能据延迟回读推断超时监督失效。最终监督器确实返回 timeout；Mac detached backend 没有宣称 Linux CPU / MemoryMax 控制。没有因超时改变原任务的期限、目标目录或幂等键。

## 原云任务继续独立保留

Kaggle filelock02 原 request 在 inspect06（2026-12-10 08:37:46Z）仍为 `RECONCILIATION_REQUIRED / HTTP_ERROR`，没有 kernel ID 或执行回执。新 Colab CPU312 inventory 的 inspect02 与 collect02 仍未确认内核执行；当前观测为 `FIXED_RUNTIME_NOT_FOUND`，官方 collector 因 `COLAB_RUNTIME_OWNERSHIP_UNCONFIRMED` 保留 reservation，不能宣布已释放。两次错误添加 `--json` 的 inspect 调用在参数解析阶段退出 2，单独保存，不计为任何云任务执行。

## 后续可审查方向

先只读确认 ai395 是否已有真实 CPython 3.12 以及具体 micro 版本，或是否存在已配置、可验证的主机直连通路。若改变解释器、获取方式或传输方向，冻结新的执行配置、资源预算和身份；原 V2、V3 的失败证据保持原样。新方案若完整重取 Torch，必须把额外字节计入新预算。只运行局部 tiny 控制即便将来全部通过，也只证明相应组件边界，不恢复旧 campaign、不能证明完整模型 qualification、共识有效计算或已迁移活动安装入口。
