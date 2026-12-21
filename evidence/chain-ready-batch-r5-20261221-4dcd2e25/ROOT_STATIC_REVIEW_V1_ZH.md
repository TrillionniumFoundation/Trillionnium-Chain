# R5 就绪块批量发布：独立静态复核

复核范围为格式后的八份源文件及原正常 store/Owner 契约。源补丁为 `ready-batch-formatted-v1-source.patch`，29,087 字节，SHA-256 `00e5304f471c1d4ba998211d20117848f42bf57a60040f2b1cb1f243298e6455`。本记录不代表编译、功能或性能通过；这些必须使用实际执行日志。

## 核心数据流

`fetch_parallel::<false>` 保留原逐块发布调用及更新顺序，原公开返回结构不变。`::<true>` 使用独立公开 API 和返回报告。在一个原循环轮次内，完成 staging、原 storage-binding 验证和 session 检查之后，才记录对应 digest；同轮不重新分配已标记 peer 的缓冲。移除当前失败 peer 不会移动已处理的较早位置，收集时再按 digest 识别 surviving chunk。原 missing/assigned 保持唯一占用。

集合最多包含每个 active peer 的一个原有块，因而不超过 P≤8；Vec 元素是描述符/字节引用，不复制载荷。原 staging 计数覆盖仍保留到轮末的缓冲。没有额外网络等待来填满批次。store helper 再执行各成员完整验证，沿用原 permit、绝对 deadline、checkpoint、FULL commit 和 sidecar 检查；当前候选不改变 store/cache_wal。

只有 store 调用成功才清除 missing/assigned、释放缓冲、累加供应者及成功发布数；所有 missing 为空后仍做原完整有序读回和完成信用。对 N 个实际下载的不同块，成功事务数 K 满足 ceil(N/P)≤K≤N，最大批量≤P；不要求每轮达到最大批量。

## 正常失败及兼容性

新 API 的 batch storage 错误直接结束本次操作，局部 socket/staging 随返回释放。先前批次提交保留；当前 COMMIT 或提交后 sidecar 错误不能推出零可见写入。该语义与旧路径的逐 peer 拒绝不同，已在新 API 注释中明确，没有默改旧 API。原 session 不被复制、退款、重置或扩大。

新正常测试覆盖一/二 peer 成功、实际字节读回、重新打开后复用同一 session、热缓存无新连接，以及有效输入下 cache 行容量不足：失败没有完成信用，已花预算保留，单 peer 的首个成功批次在后续失败后仍保留。测试输入来自原 fixture，三块实际不同。它不证明断电行为或全部错误时序。

新 observer 使用独立 schema；参数解析在构造 fixture 前拒绝 ready-batch 与 normal-phase/publication-trace 混用。window 保持原控制路径。API 自身未禁用其他通用阶段 collector，故准确表述是旧九阶段发布观测不覆盖批量入口，不是所有通用观测都无法使用。

## 结论与后续门

所审正常功能范围未发现阻碍。原 helper 的验证、预算、同步策略和旧 API 兼容性必须由实际门结果继续核实；新公开 API 尚未改变普通 release/产品调用者。性能必须基于冻结后的同一 binary、明确 ext4 和原完整矩阵，保留无改善或失败的结果。该记录不允许将组件改动标为生产采用。
