# 当前 244aa 压力失败：只读关键路径复核

原 4 秒业务目标在 head 和 prospective merge 的 original/fresh 四组压力运行中都失败。7 个诚实块已经在窗口内提交，失败发生在独立客户端完成原 History 重放和确认之前。Host qualification 没有报告错误；本记录没有运行新测试、改阈值或给冷账户预热。

## 原始身份与失败

来源是 [GitHub Actions run 46205395932](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46205395932)。head 源为 `244aa2d764b18e895d21bffceea033dcd2cde248`，prospective merge 为 `6073c90c5d70e63c6684e144fc9a620358ebb49e`；二者实际 tree 都是 `f3fe732356affc3c1d05eb68ed73bec23ebe3c7b`。内层通用 source recorder 的 `kind` 字段均为 `head`，因此 lane 身份取自外层保留工件和原命令，不能只靠该内层字段猜测事件类型。

两个工件均逐字节核对 ZIP SHA256 后读取：

| 工件 | 字节数 | SHA256 |
|---|---:|---|
| w1-fresh-head.zip | 6,941,913 | `3894708f286f1648f1d54309943d21cd4d4a8f8076f5f6505183961b24af36c2` |
| w1-fresh-merge.zip | 6,757,362 | `258d00536390006a71b972334d6970ffbf52129d979c6a592fbcf703ae2acedf` |

两 lane 实际 native binary 的前后 SHA256 都是 `e13cb82bfb22f454146a0ccc416b9c4a30b8f403cc8dd06366e77062bcddb9fe`，source-before/source-after 检查都通过。Host child-result 的 `host_errors=[]`，但 native child 退出 1。original case 的原生子程序返回 0，独立业务 reader 仍因 `finite_target_met=false` 拒绝 `CONFIRMATION_TARGET`；fresh case 的原生子程序返回 101，报告 `FRESH_NATIVE_TEST_FAILED`。这两种失败必须分别保留。

四份原 report SHA256：

| lane / case | SHA256 |
|---|---|
| head / original | `eae8c7189c681ec4f1631b2822c3a272c3551e31c9a85087849fdce693bb2e35` |
| head / fresh | `09323a1eb65daeb02072bbdd7b5b4bce2915dc83cc0a45fa469616d5ae17ce43` |
| merge / original | `067d4a6128237e3e97ad6a078a1670dd2fb9c6f51417aaa7903b5c5b247fea86` |
| merge / fresh | `52e4ba0a29eeeb5df17a9dc3b86226c8f64806d94370a4dbb00f870821054dd3` |

## 从 Submit 到独立 replay 的时间

以下秒数均相对各次原 4 秒 traffic window，不跨运行拼接。History page index 使用原零起始编号；baseline 的确认时间不是 pressure 的可用额外时间。

| lane / case | 无攻击 baseline 确认时刻 | pressure 最后一次成功 Submit | 首次独立 replay 起止 | 最后 replay index / 截止返回时刻 | pressure 确认笔数 |
|---|---:|---:|---|---|---:|
| head / original | 1.596558 s | 1.003440 s | 1.007294–1.531198 s | 5 / 4.000682 s | 0 |
| head / fresh | 1.581758 s | 1.697975 s | 1.704262–2.999862 s | 1 / 4.000867 s | 0 |
| merge / original | 2.884159 s | 1.200532 s | 1.293179–2.791502 s | 1 / 4.094708 s | 0 |
| merge / fresh | 2.974163 s | 1.887033 s | 1.981861–3.697268 s | 1 / 4.081772 s | 0 |

每组 pressure 的 7 次 Submit 和已发出的 History 网络调用均返回 `ok`；末次失败记录是独立 native replay 的 `PUBLIC_REQUEST_DEADLINE`。超过 4 秒才返回的失败不产生确认信用，也没有使用压力结束后的 drain。由这些记录不能推断网络服务没有排队成本：例如 fresh/merge 已花费约 1.887 秒才完成 7 次提交，随后首个 History 网络调用又花约 94.6 ms。

## 冷信用只是第一段，后续 work 同样受到共享资源约束

原 independent verifier 第一个 page 的 reserve span 在四组 pressure 中分别约 400.958、400.281、303.145、399.305 ms。该 span 包含真实 reserve 重试与 sleep；并非纯 CPU 消耗。后续所有 page 的 page-level reserve 均一次获准，`reserve_budget_refusals=0`；这时仍出现了上述最终截止。把整个失败解释为“只缺一次冷启动 reserve”不符合记录。

原 `kernel_cpu_observation` 对选定区间读取的是完整固定父 cgroup 及其后代的 `cpu.stat`，不是 importer 线程或某个 worker 的独占 CPU。它为以下区间提供了有界时钟和计数：

| pressure lane / case / page | native work 的计数读取区间范围 | nr_periods / nr_throttled 增量 | 全父组 usage 增量 |
|---|---:|---:|---:|
| head / fresh / 0 | 796.769–796.897 ms | 8 / 8 | 191.452 ms |
| head / fresh / 1 | 895.948–896.095 ms | 9 / 9 | 207.792 ms |
| merge / original / 0 | 901.684–901.933 ms | 9 / 9 | 225.975 ms |
| merge / fresh / 0 | 1001.051–1001.299 ms | 10 / 10 | 254.988 ms |

这些是真实共享配额限流观察，与“已拿到本地逻辑信用仍然不能及时完成重放”同时发生。`throttled_usec` 可累计多个并行执行单元，不能直接当作一条业务的等待时间；各选定区间与 Host/native phase 也可能嵌套，不能相加成总墙钟或据此锁定单一因果责任线程。

Host 检查在此次数据中仍占可见 CPU 成本：head/fresh 的未完成压力 replay 共记录 2,312 次 checkpoint、68.167 ms checkpoint CPU，其中被 work owner 归属的 2,194 次共 64.796 ms。merge/fresh 共 1,400 次、81.566 ms，其中 work owner 的 1,302 次共 74.756 ms。这些 CPU 范围包括每次实际调用 checkpoint 的线程，不能与排除了 scoped workers 的 importer CPU 直接解释成精确比例。本记录没有删减任何 Host 检查，也没有把此前已落地的相邻 checkpoint 消除再次当作新方案。

## 对 Cookie 候选的约束

Cookie 候选去掉的是公共入口中可证明冗余的整对象 clone 和同一不可变 stage 的重复 id 计算。原记录没有单列这两项的完整业务贡献，不能从上表计算候选加速倍数。更快的拒绝还可能让闭环攻击客户端发出更多请求，所以组件成本减少也不自动推出端到端改善。

下一次 acceptance 仍使用原 required workflow、4 秒、CPU `25000/100000`、16 个压力客户端、原冷账户及全部签名/Host/guard/FinalUse 检查。不会因为本分析而更改测试、预热信用、优待某个 fixture caller 或宣称确认门已通过。

## 可复核材料

[只读派生胶囊](read-only-critical-path-evidence.zip) 为 196,941 字节，SHA256 `375e80b9d65a4677af1e1aa0986ac0a0a59ff4ea1ee0e0f7021c1e34589418d1`。它保留四份 report 的结构、标量记录、全部 page replay 提取及较小的关键路径 JSON；原 ZIP 身份也在其中。`CRITICAL_PATH.json` 的 SHA256 为 `a507a3396a0e7e20fc5861eeef37207b688a8a47a6da05a9ca1cc80e58734944`。

[源与 Host 原回执](CURRENT_244_SOURCE_AND_HOST.json) 保留两 lane manifest 和 Host child-result 的完整 JSON，SHA256 `22c284b6d5c01abe648902f25729130ae9d37d7d3b75f3c1401812c89f24eb86`。四个只读提取脚本与上述胶囊一同交付；它们读取既有 ZIP 并创建新的输出目录，没有触发 native 程序或新 CI run。脚本里的 `source_head` 指所研究 PR 的 head；prospective merge 的实际编译身份以源回执为准。
