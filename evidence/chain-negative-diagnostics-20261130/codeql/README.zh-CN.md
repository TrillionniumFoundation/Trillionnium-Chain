# CodeQL 本地 SARIF 成功与官方安全门缺证的分离记录

## 本次可复算的结论

原导出 run [46346496235](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46346496235) 的第二次 attempt 实际失败。保留的原 ZIP 包含 39 次轮询：精确 head `fac333f1ba9c0c376a0987f65bb2a8181a437130` 与 prospective merge `ce905b39d9e75064ef7196d0a05769b026f30273` 的 Code Scanning analyses / Advanced Security check 观察全部为空，selection.ready 全部为 false。原结果仍是 complete=false、target_pr_gate_authenticated=false、target_pr_gate_verdict=null。

同一来源的 [46346496231](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46346496231) 的六个 Actions job 全部成功，但它们的实际名称和用途是 `CodeQL local SARIF`，覆盖 Rust、Python、Actions 的 head 与 prospective-merge 两种来源。精确 [fac333 工作流](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fac333f1ba9c0c376a0987f65bb2a8181a437130/.github/workflows/codeql-real-exact-source.yml) 明确设置 `upload: never` 和 `upload-database: false`；该工作流在普通 stacked PR 上也会运行。它保留真实的本地分析产物，不向导出器提供 Code Scanning API 结果。不能将这六个绿色任务改标为官方安全门通过，也不能从空 API 推断“没有漏洞”。

## 原件与来源

| 材料 | 字节数 | SHA256 |
| --- | ---: | --- |
| 原 attempt-2 artifact ZIP | 200,145 | `a9dcdb968e6184c88ce30b88c90cb7220fc4568375caeddb648a79cae0658525` |
| 原始下载/检查记录 INSPECTION_v1.json | 50,606 | `e1db6fe670a489b3eab7926d4aeabdb52a189150212de4fccd9ccabb3b0cb3eb` |
| 独立复算 helper | 5,774 | `890a9156dfdb5c88b15e3fad05aed4952693f2b4a06662bfac994fa3f40407a7` |
| 精确工作流源码副本 | 10,546 | `9d65b79ee632c3490a84bb55e7015a78d468b6b5ff6ed74d01f2179831c00c32` |

原 ZIP 的 artifact ID 为 15346441706，含 210 个文件，展开内容总量为 977,456 字节。它保留完整的 39 组原始 API 观察、target/result、源码前后身份、原 preflight 与 exporter 测试日志。原头提交的 base 为 `e0991042067e775e90ad9604a4bf1890b8cdc754`；这不是新审计层的源码 epoch。

`LOCAL_SARIF_OBSERVATION_v1.json` 是本轮通过只读 GitHub API 收集的 run/job 元数据投影，保留实际六个 job 的 ID、各 step 结果及来源 URL。它不是新分析执行或原始 HTTP 字节证明。`SOURCE_WORKFLOW.yml` 是上述 fac333 的精确原文件；Git blob 为 `9cea88c15ec764ed5627c70dcab73416e96d6b6d`。该副本位于证据目录，不是启用的新工作流。

## 新的独立复算与拒绝控制

在原 project preflight 检查 26 packages 通过后，用实际 Python 3.14.3 的隔离模式复算原 ZIP；未运行原生资格或新的 CodeQL 分析。

| 运行 | 实际退出码 | 完整子进程 wall |
| --- | ---: | ---: |
| 正常复算原 ZIP | 0 | 51.583542 ms |
| `-O` 优化模式拒绝 | 1 | 53.581458 ms |
| 同长度 ZIP 第 0 字节异或 1 | 1 | 36.003250 ms |

正常运行逐个校验 210 个成员、完整的 39 组精确源码轮询和原失败判定。两个负例的 stdout 均为空，原 archive 在全部控制后仍保持相同字节。损坏控制的 SHA256 是 `8c777276fd806b9051856da304b012417b262d502c03a08a52ebd823215bd368`，生成配方和完整 argv / stdout / stderr 摘要保留在 `AUDIT_RECEIPTS_v1.json`。这些时间仅是本轮只读证据审计子进程，不是 CodeQL 扫描、原压力系统或训练性能。

复算命令：

```sh
python3 -I -S -B audit_codeql_export.py
```

helper 不抽取或执行 ZIP 中的代码。它验证固定 ZIP 身份、成员边界和来源绑定，原结果继续输出 security_gate_authenticated=false、security_gate_verdict=null。它不能独立证明远端执行过程，也不认证任何安全结论。

## 合法的继续执行路径

原配置读取返回 HTTP 403，所以配置状态保持 UNKNOWN。原观察同时记录 base_ref 为 `fix/chain-security-integration-20261129-3346`、base_protected=false，默认分支为 main。

GitHub 的[官方 default setup 说明](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types)将同仓、以默认分支或 protected 分支为 base 的 PR 创建/新提交列为触发条件。原中间 base 不属于该公开条件；这与未观察到默认分析相符，但 403 不允许断言仓库当前默认设置的完整状态或唯一根因。重复等待绿色本地 SARIF 不会补出这一证据。

下一步应在保留并行分支的前提下，构造完整可审的真实合流源，并通过现有 main-base integration candidate 走正常、非 force 更新。新 head 的实际 Advanced Security check、API analyses、SARIF 和原 CI 必须重新观察。不得修改保护配置、关闭安全门、伪造分析、用旧 head 结果认证新源码，或将源码一致性等同于原四秒压力确认、生产激活或有效训练资格。
