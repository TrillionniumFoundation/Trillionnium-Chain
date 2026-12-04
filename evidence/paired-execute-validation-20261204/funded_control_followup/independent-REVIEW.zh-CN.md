# Funded owned execution fixture 的独立复核

## 结论

对 `/workspace/scratch/3a1d1d905789/chain-work` 基于 `4862b0938245bdb1f0be1dfc8248c6f2975187cf` 的 `scripts/test_dev_funded_owned_evaluation.py` 改动完成只读复核，**未发现需要阻断修复的协议/计量/真实性边界问题**。

审阅 diff SHA-256 为 `d05146af9da322bb1bf1ef4b239bda9b13c3dcbffd1f29fdcd352fe3998b46ac`；新文件 blob 为 `cd63604efc73628f29898f309285040c32a8fc77`，SHA-256 为 `0f90c30edc87810d792f2769a988fc3e1068b339433d7bbb2367380251cc2cda`。独立保留的 diff 和身份记录在本目录。

修复的实际问题是 CI run `47365437583` / job `145153863193` 中旧 synthetic PAYLOAD 只有 REQUEST/RESULT，缺少新生产前置校验必需的逐行文件与 END。该修复补齐原会计控制的协议输出，没有回退或绕过新生产语义校验。

## 协议绑定

每个 parent/candidate arm 仍在真实 `os.fork()` 的独立 child 中运行。`protocol_rows(arm)` 在 child 中调用 `os.getpid()`，同步更新该 arm 的 prediction PID、所有 Circuit node output PID 和 END PID；parent 等待两 child 后读取它们实际写出的 END，原校验继续要求两个 arm 的 PID 不同。

模板来自原 archive 的两行/arm，原任务输入、token/relay/router 结构被保留；根据本次请求重绑 task ID、整个 task digest、含 engineering 标记的 bundle digest 和新 semantic receipt。嵌套 model bundle 内容不变，故节点模型 digest 仍有效。所有 row hash 在上述重绑之后生成；END 绑定 request pin、arm、model digest 和实际逐行摘要；RESULT 读取实际 END，而非预造另一个 receipt 表。

逐行 outcome 明确使用 `engineering_process_control/1` 自定义 verifier，来源 hash 绑定当前 synthetic PAYLOAD 自身。future 两 arm 均声明 false，retention 两 arm 均声明 true，与 RESULT 的 neither/both、gain=0 完全一致。`check_cost` 又调用原 `paired_performance`，要求所有 `answers_regraded` 为 false、future delta 为 0。既有 json-artifact 独立重评逻辑没有被冒用为本夹具模型效果。

## 计量和拒绝控制

本次 diff 仅改测试文件。以下六份生产文件以及五份原 archive 文件与当前 HEAD 做了 byte-for-byte 比较，11/11 完全相同：`dev_circuit_evaluation.py`、`dev_funded_owned_evaluation.py`、`dev_owned_evaluation.py`、`dev_evaluation_payment.py`、`w1_owned_process_collector_v1.py`、`dev_owned_wait4_timeval.py`；原 REQUEST 与 parent/candidate 两行各二份。

原 detached/timeout/source-mutation 分支、`setsid()`、真实 CPU busy loop、真实 waitpid、原 unshare `-Urn`、pidfd、wait4、collector 及原 CPU/wall 拒绝路径未替换。原 busy/idle 差分、owned descendant 归账、CPU 超限无 COST/DELIVERY、超时只 reap 自己后代、保留 sibling 等断言仍在。

新 `malformed-row` 控制在 candidate 首行故意写错 task digest，随后正常重算整行 hash 和 END。这使测试越过单纯文件完整性，实际检验模型/task/receipt 语义绑定：即便真实 worker 已 COMPLETED、collector 已全部 reap 且 CPU 非零，仍必须拒绝生成 COST 与 DELIVERY。这一负面控制与本轮生产修复所封闭的具体漏洞一致。

## 真实性与测试范围

PAYLOAD 和 row/result 明确保留 engineering-only、actual-model-executed=false、student-execution-claimed=false、production-eligible=false；四项 authenticated-user / prospective-arrival / production-adoption / settlement 均为 false。`circuit_loaded` 和 `measured_circuit_work` 是满足既有结构协议的模板字段，不能据此宣称本轮真正载入/执行了模型。新注释和断言明确这一点，原 source templates 也未变成新的训练证据。

原 reservation signature 字节明确未重新签名；本夹具只测试 wire/identity 比较，不声称真实 native signature 或支付授权。Cost 的真实 caller CPU/wait-domain 计量与模板 model/token 字段须持续按此边界解释。

独立审阅实际执行的只有模块 AST 与内嵌 PAYLOAD AST 解析、diff/文件摘要及 11 份原文件精确比较；没有重跑 root 已执行的控制。Root 报告原四个失败加新负面控制共 5 项 targeted 在 4.245 秒内通过，属于 root 的执行结果。本报告不将 source review 冒称为全 174 项通过；旧历史 archive 缺失/下载失败仍须保留为原门失败，不能改 hash 或跳过。
