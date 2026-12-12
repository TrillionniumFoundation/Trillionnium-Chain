# Filelock 4.4.2 最小发布证据边界

这份发布集合支持活动锁升级、普通 API 回归和失败/未知研究任务的保全，不声明完整模型兼容通过或全部依赖告警闭合。

- 本地 CPython 3.12.16 / Linux x86_64 的六项普通 FileLock / SoftFileLock 控制已通过：两类锁各自的重入、正常跨进程争用超时、释放后重新获取。原始脚本、stdout JSON、stderr、精确官方 wheel 以及安装回执均在 manifest。未运行恶意目录利用。它们没有加载 Torch、Transformers 或 PEFT。
- Kaggle 01 身份 `trnm-a04fb8df-kaggle-filelock442-01` 已由正式 execute / inspect / collect 确认 provider ERROR，实际模型测试数 0，child exit 1。具体 child 错误尚未取回；不能把 ensurepip 缺少写成已证实根因。三份预计 artifact 缺失；官方保留日志原始 1,849 bytes 已存档，不能忽略这次失败。
- Kaggle 02 身份 `trnm-a04fb8df-kaggle-filelock442-02` 为单独批准的 installer 适配与证据采集版本，同一旧 31-wheel 模型锁和原测试 capsule 完全不变。已经 execute 一次，提交 HTTP_ERROR / unknown；最后正式 inspect 于 2026-12-10 04:24:08 UTC 仍为 RECONCILIATION_REQUIRED，没有 kernel ID 或 artifact 回执。实际执行/测试数未知；已验证模型通过数为 0。没有重发 execute、轮换账户、复用其他任务或改变 dispatcher 状态。
- 02 冻结源回执中的 `source_execution: NOT_RUN` 是提交前冻结状态；本文件和 inspect03 才是更新后的提交状态。保持冻结原件原字节，不覆写为成功。
- 02 的外层 collector 即使 COMPLETE，也仅说明证据已写完。PASS 还必须满足 child exit 0、原七项 tiny 加两项普通模型依赖控制共 9 项真实执行、0 skip / failure / error、精确 CPython 3.12 CPU 闭包、31 个安装版本与 wheel SHA、完整 source/capsule SHA 和磁盘预算。`verify_collected_compat.py` 已准备但未运行，因为没有可收集结果。
- 01 / 02 中 2 GiB RSS 为每 250 ms 采样护栏，磁盘为结束后的 2 GiB 实测检查，均不是内核硬配额。600 秒为所声明运行上限；正式平台状态必须与科学结果分别读出。
- 根 worktree 的当前 source / PQ / base-material 控制单列于 manifest；这些是各自范围的验证，不替代未知的模型任务。首次过宽 CI 测试中断 exit 130 的记录一并保留。
- 新 Transformers 5.27 / PEFT 0.22 adapter、46-wheel 新 profile 与后续原生实验属于另一任务，不在本次最小发布集合，不可充作旧闭包 PASS。

完整的四个 frozen proof/source 输入保持原字节。依赖调整本身也不会恢复已撤回的 RISC Zero 3.0.6 proof-use；其 current_proof_use_eligible 仍为 false。默认 main 的告警状态还需要在合并后按实际扫描重新核对。
