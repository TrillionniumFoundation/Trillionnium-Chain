# 已公开历史工件的两次复核

2026-12-28 UTC 在 Linux x86_64 上分别取两个提交的干净工作树，执行项目预检、历史清单比对和完整的 external-evidence-contract 检查。两次都通过。两次复核共享原始历史，不能按两次独立市场验证计算。没有改写原始记录、开启模型资格、发放奖励或更改主分支。

|工作树|UTC 起止|套件|测试通过|原始日志 SHA-256|
|---|---|---:|---:|---|
|[研究分支 afedb692](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/afedb692d1964e82fae41db72ddfdbcaa6abc8ce)|20:41:25–20:45:00|11|311|a668c12f1f46ea057e2a70de2b9714ab5120cf472fc92ea6e00ed0bd6f6765f5|
|[#1120 独立整合 e0c6c872](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/e0c6c872cb6df02d8bac149368ddd343f0c365f5)|21:06:36–21:09:45|11|312|d2f02cee87cad01fed065e5001e2628dc1c7756b1425e6825f0939107f3feb30|

日志留在执行机，包含用时及本地路径，只发布摘要。各套件的测试数量依次为 38、14、16、20、24、78、18、28、23、20、32。整合版本的第二组为 15。两次运行的原候选分别保留自己的模块证据识别逻辑。表中统计不含单独执行的清单测试。GitHub 上原 PR 的工作流仍以其自己的提交和检查结果为准。

## 可逐字节复算的清单

[历史比对程序](../../scripts/ci/audit_artifact_projection.py)读取固定历史对象，检查原始成员、允许替换的位置、当前内容和公开清单。下列文件数只对应[九组历史清单](retained_projection.json)。路径数指被替换的位置数，单个文件内可能有多处。

|包|成员数|有变更的成员|路径位置|
|---|---:|---:|---:|
|pon-client-confirmation-v1|71|3|234|
|pon-closed-round-v1|122|14|320|
|pon-contract-authority-v1|26|7|71|
|pon-evaluation-bundle-v1|117|5|65|
|pon-native-node-v1|173|13|717|
|pon-native-session-v1|197|10|538|
|pon-public-readiness-v1|1334|80|1294|
|pon-v3|76|5|291|
|pon-v4|44|6|295|
|合计|2160|143|3825|

[四个成本子目录](retained_cost_projection.json)的 20 个成员中有 6 个含指定替换。成本清单和上表有重合，不能直接累加。单独比对成本成员时还要验证执行来源、命令身份和原始清单。当前格式的新测量仍按其自己的完整规则验证。历史投影不能用作任意新输出通过验证的依据。

|成本包|清单成员数|有变更的成员|
|---|---:|---:|
|pon-contract-authority-v1|5|1|
|pon-native-node-v1|5|1|
|pon-native-session-v1|5|2|
|pon-closed-round-v1|5|2|

## 复现范围

从含完整 Git 历史的仓库根目录启动，需能读取固定的历史提交 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88。对上表两个提交复算时，将此目录的两个 JSON 放在工作树之外，令 PROJECTION 指向该副本。两次复核均使用 Python 3.12.16、NumPy 1.26.4、cryptography 50.0.2 和项目配置的 OpenSSL 3.5.9 环境。

~~~sh
set -eo pipefail
bash scripts/project-preflight.sh
python3 -B scripts/ci/audit_artifact_projection.py . | cmp - "$PROJECTION/retained_projection.json"
python3 -B scripts/ci/audit_artifact_projection.py . --cost | cmp - "$PROJECTION/retained_cost_projection.json"
python3 -B scripts/ci/test_artifact_projection.py
python3 -B scripts/ci/test_work_cost_report.py RetainedFileTests CostEvidenceVerificationTests
bash scripts/ci/ci_job.sh external-evidence-contract
~~~

本轮未复现 GitHub 托管环境的完整跨架构运行，未观察到独立所有者与买方之间的新交易。历史复核不能代替有授权的请求、独立消费、真实成本、撤供比较与结算后的撤回处置。
