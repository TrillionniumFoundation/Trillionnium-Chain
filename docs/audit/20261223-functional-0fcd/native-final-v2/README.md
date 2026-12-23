# 原生资格 V2：取消终态与已完成子步骤

V2 原 controller job `1a2a2c5fd37-d253-12c9f` 的正式终态保持 **CANCELLED / exit -15**，`cancelled=true`、`timed_out=false`。本目录将取消原件、已经完成的子命令与最终汇总缺失分别保留。

## 取消事实与归因边界

[cancel-request.json](raw/runtime-job/cancel-request.json) 原件只有 `at_unix_ms`、`job_id`、`launch_nonce` 三个字段，118 字节，SHA-256 `ff7202ddd199e55a4da88fa37e9ee842334eafd530f9b3f38ace2fa19d24981e`。它的 job/nonce 与 [exit.json](raw/runtime-job/exit.json) 一致；取消请求时间为 1798028491381 ms，96 ms 后写出取消终态。

[request.json](raw/runtime-job/request.json) 配置超时为 **14,400 秒**，环境字典为空。运行时记录明确 `timed_out=false`。原件不含取消 reason、actor 或审批拒绝字段；本轮没有观察到权限或安全审查拒绝原因，**也不能据此猜测操作者或其他会话的资源管理行为**。没有扩大读取其他会话或全局日志。

运行时 stdout 为 601 字节，stderr 为 0 字节，complete/durable 且无截断。[exit.witness.json](raw/runtime-job/exit.witness.json) 精确绑定同一 job、nonce 与 exit 原件摘要。原日志记录 preflight、fmt、workspace metadata 和 standalone 四阶段通过；standalone 是 **8 项 Rust + 14 项当前来源 + 2 项历史来源测试**。

## 已完成步骤与六个 ELF

两种模式各有 **13 条完整子命令返回 0**：metadata、ordinary/unit/integration 三类构建、三份 roster、4 项初始化库测试、1 项初始化 integration，以及该模式的 strict Clippy。十条 exact 测试的原始 stdout 均实际显示 `1 passed; 0 failed`；它们不等同于后续 controller 的每模式 21 项回归。

六个 Node ELF 均真实存在，ELF magic、完整大小及 SHA-256 已读取并登记；大二进制继续保留在 desktop：

| 角色 | default 字节数 | selected 字节数 |
| --- | ---: | ---: |
| ordinary | 43,180,280 | 43,318,312 |
| unit | 160,170,552 | 160,307,968 |
| integration | 14,426,496 | 14,564,880 |

逐项命令、原测试结果与六个二进制身份见 [observed-outcome.json](observed-outcome.json)。重要原命令和测试 stdout 已在本目录展开；其他原始输出在完整 tar 内。

以下原结果文件**不存在**：总 `summary.json`、`sources.after.json`、`node-initialization/result.json`、外层 `commands/004-node-initialization-qualification/command.json`。因此不能将这些局部完成记录补写为最终 Node 初始化资格或整轮 PASS。没有为被取消的运行补造来源后快照。

## 残留调查与后续

在 V3 启动前，只读扫描原 V2 unit cgroup、原 PID 3659661 的后代/session/process-group，以及专用 native target 可执行程序或编译目标参数，匹配进程数为 **0**。当时 systemd 记录为 inactive/dead，MainPID 0，原 unit 已 not-found。检查时刻与完整范围保存在 [initial-observation.json](raw/investigation/initial-observation.json)；这是一份当时的进程快照，不能解释为 V3 运行期间没有 native 进程。

主代理随后使用同一固定提交、原控制器和设置启动独立 V3。V3 的终态和来源/ELF复核应单独归档。调查及归档未启动 compiler/test、未发送停止信号、未修改源码、index 或缓存，也没有读取或干扰独立的 98 项 source-gate job。

## 完整归档

[native-v2-cancelled.tar.gz](native-v2-cancelled.tar.gz)：**3,979,409 字节**，SHA-256 `77f55fa8ea1f4cae8c55dc76e627458f6dfeaaed119334499cc01c9db540d27d`。

归档包含 **227 个原始文件**，共 23,804,243 字节，以及完整 transfer manifest。按原路径、大小、SHA-256 和 mode 排除并登记 **19 项原件**，共 451,634,041 字节：六个 Node ELF、一个 standalone ELF、一个原始 Git index 及 11 个物化历史来源文件；原件继续保留在 desktop。本目录只选择性展开紧凑证据，没有重复加入完整展开树。

- [transfer-manifest.json](raw/transfer-manifest.json)：全部包含项与排除项。
- [transport-receipt.json](transport-receipt.json)：原运行、调查、封包的状态/完整读取记录及 61 个固定版本传输分块。
- [extraction-verification.json](extraction-verification.json)：全量安全解包与逐文件身份核对；`retrieval_verification=PASS` 和 `original_status=CANCELLED` 各自保持含义。
- [delivery-receipt.json](delivery-receipt.json)：61 个精确复制文件及候选 23 源身份不变记录。
- [cause-details.json](raw/investigation/cause-details.json)：仅本 job 的取消、启动及已完成命令原始观察。

## 后续 V3 终态

同一固定提交的 V3 随后完成 18/18 阶段 PASS；原 summary、来源前后和六份 ELF 身份已独立核对，见 [V3 最终归档](../native-final-v3/README.md)。这一增量不改写本目录保留的原运行或实时快照状态，也不代表整链验收。
