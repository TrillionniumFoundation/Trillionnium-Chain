# 历史两项判断的能力观测工具 v2

这个目录提供只读的历史证据观测器。它读取仓库中已经保存的五份原始 JSON，分别报告执行是否完整和两项受限动作判断是否正确。工具不启动模型、训练、Cargo、SDK、网络或 Git，也不改写原始证据。

## 现有证据与结论

原执行提交为 `030de92be05bfd4f73e199098c12dfeaedf29b17`，本次源码审阅固定到研究候选 `a67b2cc0ab78edae883f668320b3737e5c8c9385`。后者是 policy 内的历史来源标签，不表示新提交已运行模型，也不表示默认分支产品功能完成。

原运行对两个问题都在 `no`、`yes` 两个单 token 分数中选择 `yes`。第一题“8517 是否大于 8516”正确；第二题“8517 是否大于 8518”错误。原运行进程和证据链完整，故 `execution_complete=true`；正确判断为 1/2，故 `capability_pass=false`。这不是自由文本生成结果，不能外推总体模型准确率。

本工具在隔离来源副本上已有一次实际观测：原五件输入返回码 1，保留上述能力失败；九项普通元数据控制逐名通过，缺件控制中的唯一子进程返回码 2并保留拒绝原件。该次运行没有重放模型，不能证明新提交或新的加载路径正确。

## 输入及来源合同

`policy.json` 固定以下五个仓库相对路径的长度、SHA-256 和 Git blob 内容身份，并固定请求顺序、prompt、父 adapter/contract、执行提交和响应 profile：

- `evidence/cell-storage-four-gates-20261111/current/model/summary.json`
- `evidence/cell-storage-four-gates-20261111/current/model/operation-metadata/independent-execution-inputs.json`
- `evidence/cell-storage-four-gates-20261111/current/model/operation-metadata/next-use-observations.json`
- `evidence/cell-storage-four-gates-20261111/current/model/operation-metadata/next-use-result.json`
- `evidence/cell-storage-four-gates-20261111/current/model/operation-metadata/native-result.json`

直接将完整、真实仓库根目录作为 `--input-root`；不要重新制作一套有新身份的历史 fixtures。读取拒绝重复 JSON 成员、非有限数值、把布尔值充作整数、绑定不一致、别名和变化中的来源。所有来源以完整字节和文件描述符元数据作前后守卫，输出必须是新的仓库外路径。

## 普通调用

先按仓库现有规则运行 preflight。以下 `REPO` 必须是规范的绝对仓库路径，`OUT` 必须由调用者事先以 create-only 方式建立，成为该任务拥有的规范绝对仓库外父目录；它下面的 `original-observation` 和 `ordinary-controls` 两个输出子目录必须尚不存在。不要把示例当成新一次执行记录。Python 使用支持原脚本 API 的现成解释器。已观测环境为 Linux/Python 3.12.16，本目录没有新增跨平台资格。

```sh
python3 -I -B "$REPO/formal/cell-two-probe-capability-research-v1/observe_two_probe_evidence.py" \
  --input-root "$REPO" \
  --policy "$REPO/formal/cell-two-probe-capability-research-v1/policy.json" \
  --expected-policy-sha256 04534418840d5e22cee181116c536a6e38876f3342120f2d3b74648e3cc222d7 \
  --expected-reader-sha256 55bf5c5d687c310d6c3bce88013bd34a76a1194696e82b1ab0cf58eee44ae583 \
  --output "$OUT/original-observation"
```

当前固定历史材料的预期返回码是 **1**：读取完整且能力失败。返回码 0 只表示读取器观察到全部固定问题正确；返回码 2 表示输入、schema、绑定、守卫或留存拒绝。调用方必须核对真实返回码、`RESULT.json`、完整 `ARTIFACT_MANIFEST.json` 及所有列出文件，不能通过忽略任意非零返回码来制造通过。

九项普通控制的独立调用：

```sh
python3 -I -B "$REPO/formal/cell-two-probe-capability-research-v1/test_companion_controls.py" \
  --reader "$REPO/formal/cell-two-probe-capability-research-v1/observe_two_probe_evidence.py" \
  --input-root "$REPO" \
  --policy "$REPO/formal/cell-two-probe-capability-research-v1/policy.json" \
  --expected-policy-sha256 04534418840d5e22cee181116c536a6e38876f3342120f2d3b74648e3cc222d7 \
  --expected-reader-sha256 55bf5c5d687c310d6c3bce88013bd34a76a1194696e82b1ab0cf58eee44ae583 \
  --expected-tests-sha256 a1236572026388870f93060fd07a1bc8bb48280eb3695fd753bd75e74984c0db \
  --output "$OUT/ordinary-controls"
```

测试有九个具名方法，要求注册、启动、成功名单相同且无 skip。包括真实历史材料的 1/2 判定，以及一个只省略普通输入文件的拒绝子进程；不会产生模型或原生计算。已审执行边界为每命令 30 秒、两命令合计 60 秒、外层 90 秒，子进程每进程 CPU 15 秒、地址空间 256 MiB、单文件 4 MiB。脚本本身不修改系统资源限制，未来执行者必须明确设置并记录这些边界，不能宣称仅写入文档就已生效。

## 资格与后续

这是一个能力观测 sidecar；它不更改原 `run_passed=true` 的执行语义，不启用模型选择、安装、奖励或 Hepta FinalUse。所有相关 authority 和生产资格保持 false，B09 继续 OPEN。文件仍保留原已审 reader/tests/policy 的完整字节；policy 的 candidate v1 schema 和历史标签未被偷偷升级。

第二题错误的具体原因仍未证实。下一项有辨别力的实验应固定同一模型、LoRA、tokenizer、输入与工具链，比较参考加载路径和 Cell 路径的权重身份、token 序列及原始 logits；不预先认定浮点、下载或舍入是原因，不通过固定算术答案或调阈值修复模型。
