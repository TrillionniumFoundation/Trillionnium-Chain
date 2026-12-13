# Kaggle filelock442 请求 01：失败与证据回收边界

请求 `trnm-a04fb8df-kaggle-filelock442-01` 已按原身份完成 inspect/collect，最终为 **provider ERROR、router COLLECTED、兼容验证 FAILED、实际 0 项测试**。不能把 router 生命周期完成写成测试通过。

冻结源 SHA-256 为 `7de8fbc93be15723f20b09b5bdab526a201f7bf4eb6f7701b86b48084b4278a1`，原 provider request 为 `hc-ce83fdd04e790e9cd409aa4abc23c7431f317cfb`，kernel 150922038/version 1。读取和回收始终保持原身份，没有重发原请求、改源、改 ledger 或换账户。

完整保留的 provider stdout 是 1,849 bytes，SHA-256 `aefe5dede415d163a83cdd138f097be5b9fa824ae11e2d769630bfc16bc1cc1d`。其中任务自己的 summary 记录 child exit 1、0 tests、约 0.709 秒、采样进程组 RSS 峰值 42,049,536 bytes、qualification=false。具体 child stderr 和 step 回执在未收回的 artifact 内，因此**具体失败原因未知**。没有证据证明是 ensurepip、venv、某个模型依赖或测试本身出错；也不能把 trace 中外层 notebook 的 Python 路径当作所选 child 的完整环境证明。

所读官方 frozen `execution.py` 在源脚本抛出非零 `SystemExit` 时直接传播错误，不继续写执行 artifact manifest。官方 Kaggle adapter 只为 COMPLETE execution 提供通过验证的 artifact 下载；router 在 ERROR 情况下保留日志，并明确列出三个缺失 artifact。因此 collection receipt 中 `files=[]`，缺少 `filelock442-environment.json`、`filelock442-evidence.json`、`filelock442-summary.json`。这是真实的回收限制，没有通过修改 dispatcher 或手工改状态绕过。

新的请求 02 保留原模型依赖锁和原 12 文件 capsule 的字节，只对私有安装器及证据外壳作显式适配：标准 venv 不依赖平台 ensurepip，通过官方固定 hash 的 pip wheel 建立私有 installer；完整失败仍写入 artifact，并把环境、step argv/rc、stderr 摘要送入平台保留日志。外壳完成仅表示证据写完；兼容成功必须由原 child exit 0、9 项实际测试、0 skip/error/failure、完整精确锁和版本记录共同判定。该适配**不构成对请求 01 根因的追认**。

本失败必须与后续结果共同发布。精确清单及每项字节/SHA 在 `KAGGLE01_PUBLISH_ITEMS.json`；后续成功不得覆盖或删除该失败。
