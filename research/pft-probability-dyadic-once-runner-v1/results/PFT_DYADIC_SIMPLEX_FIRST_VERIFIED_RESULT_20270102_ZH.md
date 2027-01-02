# Dyadic simplex 保存与独立核验：原六组首次执行

日期：2027-01-02。本文记录一次固定功能测试，原六组各执行一次，无自动重试，无额外冷跑，无模型训练或质量实验。

## 1. 结果

原六组 **6/6 通过**。实际公开 API 调用 **90 次**，其中 70 次正常返回、20 次按测试设计抛出原始领域异常。独立 reader 的 42 个返回中，**13 个 verified、25 个 refused、4 个 budget_exhausted**。拒绝与预算不足是验收功能，不是成功学习。

源与首跑封装已冻结于 [Chain 061cd02](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/061cd02f27379bb19df0c25bf63422f4173478e7/research/pft-probability-dyadic-once-runner-v1)，原十个数值及规格文件逐字未改。完整 supervisor 进程耗时 **0.323599859 秒**，包括观测、检查点与证据核对，不代表纯数值算子的吞吐。

| 原组 | 核验内容 | 状态 |
|---|---|---|
| 01 | 最大余数分配与并列索引顺序 | passed |
| 02 | 零 slack、单维和零坐标边界 | passed |
| 03 | 实际保存值的代理目标 gap、概率保留契约 | passed |
| 04 | 53-bit 网格与最大 32 维 | passed |
| 05 | 无效输入、输入位数和中间算术预算 | passed |
| 06 | 损坏记录、改变系数和禁用 writer 后的独立 reader | passed |

## 2. 数学对象和实现范围

给定同一 dyadic 网格上的可行父行、实数或有理候选以及下界 \(\ell\)，实现先将下界向上取整，再按剩余质量收缩候选，最后按固定索引打破并列的最大余数法分配整数。
父行提供可行锚点，使取整下界保留可行整数点。

保存的行精确满足 simplex 和下界；在指定概率训练契约下，下界包含 \(\max(\delta,cB_{\rm parent})\)。
误差界与实际保存后的凸 surrogate gap 分开表示：有网格误差界不等于实际训练目标自动下降。
\(p\le53\) 时保存项及非负逐项行和可精确用 binary64 表示；这不扩张为后续 exp、log 或一般点积精确。

实现范围为维数 1–32、整数且非 bool 的网格位数 1–53、精确 Fraction 输入、8192-bit 工作值、16386-bit 临时界和 100000 次声明 helper 操作。
记录解析另有字节、深度与节点上限。超过边界明确拒绝或返回预算不足，没有改变原数值限制以便通过测试。

writer 和 reader 共享 Fraction、输入结构及合法域检查基础设施；reader 不调用量化 writer，其已保存结果验证和 gap 计算另行实现。
本次“独立”指生产计算与验收逻辑分开，并有禁用 writer 的原控制；不声称两个实现没有任何共同依赖。

## 3. 实际调用和预算

| 公开边界 | 原始调用 | 返回 | 抛出 |
|---|---:|---:|---:|
| quantize_row | 34 | 14 | 20 |
| to_record | 14 | 14 | 0 |
| verify_row | 42 | 42 | 0 |
| 合计 | 90 | 70 | 20 |

每个公开调用有完整参数与终态 capture，共 180 份。
另外保存 **49 次原 Budget.fail 异常**，其中 **7 次是预算异常子集**，故 capture 总数为 **229**，没有把 7 重复加到 49。
实际观察到 **103 次 Budget 构造、19,456 次 Budget.tick**；后者含算术、输入验证、JSON 大小和编码等类别，既不是 FLOP，也不是 CPU 秒或可支付的 PoN 工作积分。

没有原调用前观测阻断，没有 evidence failure，没有原始调用终态丢失。六组断言和完整 960-byte unittest 原文均保存。

## 4. 完整证据与本地复核

trace 共 **860 条记录**：631 条事件、229 个 capture；大小 **512,016 bytes**，SHA256：

b83da77c0096a0d7254adbec2b391aa7e1378111c47241899e8f92ea6a213aaf

八个检查点对应观察器就绪、六组各自完成和进程最终态。正常完成的记录全部被最终检查点覆盖。
硬中断后最后检查点之外的执行仍按 unknown-not-zero 处理，本次正常完成不推翻该规则。

远端 supervisor 首先执行冻结的只读 metadata checker。根节点随后对取回的原始 ZIP/JSON 做补充复核：

- 核对原始 receipt、ZIP、全部 37 个成员和 21 个源文件字节身份；
- 核对原十文件与 runner 的 source freeze，核对运行前后 SHA 不变；
- 重新调用同一个冻结的只读 checker，仅解析已保存 trace；
- 独立重算八个检查点的各分段前缀和全前缀哈希；
- 核对最终 checkpoint 的公开调用计数与 Budget 方法计数；
- 核对全部六组状态、原始 unittest 文本和终态记录数。

根复核加载了 **1 个只读 metadata 模块**，加载数值模块为 0，科学函数执行为 0，原测试断言重跑为 0。
它不是第二次科学执行，也没有另算量化或训练结果。
根复核耗时 0.096889711 秒，CPU 0.096497923 秒，单独记账。

根复核脚本 SHA256：

f78a14cdf0f6863f12ed5ccdbf91a1c8daa2a28cf35d0799250a89f6d4545dfb

## 5. 执行身份和成本

- 实际后端：HeptaRuntime ROG operator CPU；不是 Colab/Kaggle 或 GPU。
- durable job：1a2d63050ff-2493-175a。
- idempotency key：pft-dyadic-simplex-first-20270102-05110-v1。
- 完整 supervisor wall：0.3235998590098461 秒。
- OS 回收 user CPU：0.165351 秒；system CPU：0.015004 秒；合计 0.180355 秒。
- OS 回收峰值 RSS：27,928 KiB。
- 源 ZIP：57,717 bytes，SHA256 472c41033263d61e79aa2b208a59d6e49b3065ca37cbac1b84daa100e540746e。
- 原数值 freeze SHA256：06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2。
- runner freeze SHA256：d6a5de6a0e5e31097923b1893d63c0a7c5ceae0597eed452dda670fe9261f261。
- result：318,512 bytes，SHA256 3138898f9f781aacc9fa846a3bfe835fadbd08bcbd44c8e6da115a4dc8e1463e。
- evidence ZIP：154,043 bytes，SHA256 f3c2ad96e1583a2814b8b14ce8dc5c24757fb386fba41ed13bab3fea9595289e。

嵌套阶段时间有包含关系，不能与完整进程时间相加；全部费用是当前小型功能运行的观测值。
冻结前的独立静审修复过 Journal 紧急快照的整数字典键问题，修正在第一次执行之前完成，原六组未改；本次没有另跑故障注入并声称故障路径通过。

## 6. 与固定 gate 训练桥和 PoN 的关系

这六组核验的是通用保存与 reader 原语。另一个固定 gate bridge 使用不同、事先冻结的五个训练 fixtures；其 2 个训练停止、2 个 inconclusive 和 1 个 no-op 有独立来源，两个实验没有相互替代。

该原语现在具有数学推导、固定输入域、独立 reader、原功能测试和完整成本证据，可作为版本化参数场候选任务的保存格式。
它没有证明输入系数确实来自声明数据，也不认证远端历史计算、模型泛化、native HIA 执行、消费或支付。此次 native_pon_eligible=false，economic_credit=0。

