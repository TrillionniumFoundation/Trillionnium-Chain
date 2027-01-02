# 固定 Update 任务：调用内解析复用的有界成本验证

## 结果与适用范围

在预先冻结的两个 Gaussian FieldUpdate 任务上，完成了 **36 次完整操作**：producer、原独立 NumPy reader、新调用内 context reader，各执行 1 次记录在案的预热与 5 次计时。36 次全部通过；所有 producer 结果逐字节匹配冻结参考结果，两种 reader 的数学指标完全相同。没有重跑此前的 72 操作研究、诊断或控制测试，也没有启动新的质量实验。

新 reader 的唯一优化是：在当前调用的原严格任务校验已经成功后，复用该调用已解析的相同输入 bytes。原数值源文和九个产品文件保持冻结。两个任务的五次计时中位数均低于原 vector reader；小样本、较宽的时间范围和宿主调度波动限制了结论，不能把本次比例当作普遍加速保证。

| 冻结任务 | producer 中位数 / 秒 | 原 vector 中位数 / 秒 | 新 context 中位数 / 秒 | 原 vector / 新 context |
|---|---:|---:|---:|---:|
| 1,000 训练行、无保护锚点 | 0.228950157 | 0.343342685 | 0.165957117 | 2.068864 |
| 64 训练行、2 个保护锚点 | 0.052100103 | 0.063676643 | 0.056175763 | 1.133525 |

新 reader 相对于 producer 的中位数比例分别为 0.724861 和 1.078227。它在本次 1,000 行任务中较快，在保护任务中仍稍慢；这不是对任意数据、任务规模或宿主的成本承诺。

## 冻结与持久化顺序

源码和计划于计时前发布并精确远端读回：

- 新 reader、控制原件与 KKT 短文：[a42a70db2cbc2f8feb4a60d19dac6aefc74dd71f](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a42a70db2cbc2f8feb4a60d19dac6aefc74dd71f)。
- 比较 runner、cold-import probe、launcher 与 SOURCE_FREEZE：[2e79aed47a654277aee29ee35682ed16ed3c3946](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/2e79aed47a654277aee29ee35682ed16ed3c3946)。
- 计时前完整源文、诊断及控制证据 ZIP：[e304319f9104b81fec7466978da600a26aa5a35d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/e304319f9104b81fec7466978da600a26aa5a35d)，SHA256 为 4a919e251946b5610d72a9bc750316f53a73688a84049e7567c9b836379513ff。

executor 离线发生在比较启动之前。恢复后首先读取已有源文与输出，核对十个 SOURCE_FREEZE 条目，确认 comparison_v1 尚不存在，再保存到 functions.store、Library 和 GitHub。没有依据摘要重建原始日志。一次 Library xattr 写入因工作区空间耗尽失败；对我方两个已远端确认、字节相同的旧证据 ZIP 使用硬链接去重后，保留两个路径及完整内容，重新写入并核对 xattr。随后有足够持久输出空间，比较才启动。本次比较无中断、超时或重试。

实际发布通道是连接身份 ProfHepta 的 GitHub connector，沿既有候选分支 dot/pft-raw-statistics-synthetic-relation-20261226，以 expected-SHA、非 force 方式续提交。此前 HeptaRuntime owner 停止后的替代通道已有用户授权；本批不声称使用了 HeptaRuntime 本地 GitHub 通道。

## 优化边界和原件验证

原 contract.unpack 会完整运行 validate_task，然后再次解析同样的 manifest 和每个 payload。原 validate_task 内的矩阵、Gaussian、paired-data 检查创建局部转换值，不会原地改动解码对象。本轮将精确固定的 contract 和原 vector 源文加载进私有模块命名空间，使用每次调用独有的 ContextVar；缓存只在原严格校验成功后允许命中，成功或异常退出均清空。公开模块未被修改。

每个新 reader Update 都记录了 9 次 decode 请求、5 次实际 JSON 解析、4 次校验成功后的命中，以及 1 次完整严格任务校验。所有形状、有限值、身份、父模型、basis、mass、参数、数据、域、预算、结果结构、保护锚点、rank、驻点和查询值检查仍在原源文中执行。完整训练梯度、保护 SVD 和点值比较均保留，没有跨请求缓存。

已有七组数学/异常控制原样复用，增加两个生命周期控制，结果为 9/9 通过。控制阶段共有 scalar 20 次、原 vector 20 次、新 context 24 次 reader 尝试；分别接受/拒绝 14/6、14/6、17/7，合计 64 次尝试，4 次 SVD、0 次 fit。拒绝是预期的异常控制结果，不是被剔除的计时失败。生命周期控制验证每次重建上下文、失败后清理，以及公开 decoder/validator 身份不变。这些已完成的控制没有因 executor 恢复而重跑。

## 输入、结果和计时边界

两个任务沿用先前归档的全部 bytes：同一 128 个 basis、32 维状态、10 维读出、原父模型、配对训练行以及四个查询输入。1,000 行 Update 使用冻结的全训练集，64 行 Update 使用原保护任务及两个锚点。没有读取新标签、test 标签或进行模型选择；重复 fit 是同一固定操作的成本测量。

| 任务 | manifest SHA256 | 冻结结果 SHA256 |
|---|---|---|
| train1000 | b95d13307697f19c57cebac2a8fb85d658ed5cb54ca0e8ea8a1f3b702cac4118 | 90c6b9b5b0bb503aca8c89c32c9bd800766b3b94f2f68a87ea548e4076447446 |
| protected64 | d508bcf7c5b9a6a8120b328c496219119a499fd306f2334cd6ce6c7e231659cc | d157e37361ccbd84356791c974d2dcd38ea20728bd3b1f0ced1bb6445cc3dc64 |

每次完整操作包含任务重新校验、相应的 JSON 解析和输出序列化。producer 的源文件读取、hash、编译和执行在每次操作内；两种 reader 的首次导入在单独 cold-import 探针计账。比较主进程的初始 imports、读取归档和加载 payload 在单次操作计时外，但计入总进程墙钟时间。没有清除操作系统文件页缓存。

三种实现全部在同一个新进程中运行，NumPy/SciPy 原生线程池限制为 1。预热顺序固定为 producer/original/context，计时轮次按计划轮转顺序。每个样本均立即保存到 operations.jsonl 并 flush 输出。保留全部预热和计时值，没有删除离群值，没有与上一宿主的数值混算。

环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、OpenBLAS 0.3.30，Linux 6.18.64 x86_64/glibc 2.41；两个 BLAS 库均报告 SkylakeX、pthreads、单线程。主进程峰值 RSS 97,024 KiB，低于预声明的 512 MiB；300 秒硬超时没有触发。

## 所有五次计时样本

表中单位均为秒，顺序为该实现第 1 至第 5 次计时。完整精度及实际交错执行顺序见原始 JSONL。

| 任务 / 实现 | 样本 1 | 样本 2 | 样本 3 | 样本 4 | 样本 5 |
|---|---:|---:|---:|---:|---:|
| train1000 / producer | 0.159482996 | 0.228950157 | 0.285092903 | 0.227807856 | 0.305733691 |
| train1000 / 原 vector | 0.391071581 | 0.173918020 | 0.343342685 | 0.640768236 | 0.214432726 |
| train1000 / 新 context | 0.135291623 | 0.134331846 | 0.181504994 | 0.281104836 | 0.165957117 |
| protected64 / producer | 0.056824256 | 0.042363268 | 0.052100103 | 0.043729014 | 0.116113387 |
| protected64 / 原 vector | 0.045481050 | 0.063676643 | 0.065193761 | 0.075383239 | 0.059312021 |
| protected64 / 新 context | 0.051409568 | 0.051905726 | 0.066544925 | 0.113012691 | 0.056175763 |

| 任务 / 实现 | 最小—最大 / 秒 | 记录的预热 / 秒 |
|---|---:|---:|
| train1000 / producer | 0.159482996—0.305733691 | 0.232255344 |
| train1000 / 原 vector | 0.173918020—0.640768236 | 0.211941995 |
| train1000 / 新 context | 0.134331846—0.281104836 | 0.167866309 |
| protected64 / producer | 0.042363268—0.116113387 | 0.054647467 |
| protected64 / 原 vector | 0.045481050—0.075383239 | 0.117046845 |
| protected64 / 新 context | 0.051409568—0.113012691 | 0.052758899 |

train1000 新 reader 的中位数约降低 51.66%，protected64 约降低 11.78%。前者的中位数比例大于先前单次诊断所提示的重复解码占比；单次诊断不是稳定性能分解，本次五样本也不足以把全部差异因果归于解码复用。保护任务中部分新 reader 样本反而更慢，因此不能主张逐次更快或稳定的全任务加速率。

## 全部实际成本与调用计数

| 阶段 | 实际工作 | fit | SVD | 阶段进程墙钟 / 秒 |
|---|---|---:|---:|---:|
| 先前诊断 | 两个固定 Update 各读回一次 | 0 | 1 | 1.208652840 |
| 先前控制 | 9 个测试、64 次 reader 尝试 | 0 | 4 | 1.208151198 |
| 本次冻结比较 | 36 次完整操作、3 次零数值工作冷导入探针 | 12 | 30 | 9.638218666 |

阶段分别计账，不把导入或研究重复计算当作零成本。诊断中的两次完整读回共 0.571596738 秒；控制主体为 0.464055425 秒（不含其初始导入）。本次比较所有完整操作合计 5.664533541 秒，其中六次预热 0.836516859 秒、三十次计时 4.828016682 秒；runner 总墙钟含 imports 为 9.337305245 秒，launcher 观察到子进程 9.638218666 秒。阶段墙钟之和不能当作一次生产服务延迟或链上费用。

| 本次实现 | 完整操作 | 真实 fit | SVD | posterior blocks |
|---|---:|---:|---:|---:|
| producer | 12 | 12 | 18 | 42 |
| 原 vector | 12 | 0 | 6 | 30 |
| 新 context | 12 | 0 | 6 | 30 |
| 合计 | 36 | 12 | 30 | 102 |

24 次数值读回均完成，其中新 reader 12 次，累计省去同调用内的 48 次重复 JSON 解析。它没有减少 full-gradient 行数、保护点、SVD 或数值比较次数。NumPy/BLAS 基础设施仍与 producer 共享，算法独立不等于运行基础设施独立。

| 冷导入对象 | 探针内部导入 / 秒 | 完整探针子进程 / 秒 | fit / 数值读回 / query |
|---|---:|---:|---|
| producer | 1.103690614 | 1.451696598 | 0 / 0 / 0 |
| 原 vector | 0.202127611 | 0.324755021 | 0 / 0 / 0 |
| 新 context | 0.208310405 | 0.801170272 | 0 / 0 / 0 |

新 reader 私有模块加载和编译已体现在冷导入时间中。这里记录的是墙钟、调用数和内存观察，没有测量能耗、货币费用或云平台计费。

## KKT 后续边界与 PoN 含义

[Update 成本与 KKT 复核短文](UPDATE_COST_AND_KKT_REVIEW.md)已经独立发布。当前 1,000 行 reader 本来就不做 SVD；保护任务只做一次 2×128 的薄 SVD，单次诊断仅约 0.000586 秒。此次实际热点证据支持先消除重复解析。

提供乘子、独立验证完整梯度和保护残差，可以在精确的正则化线性读出问题上形成无 SVD 的 KKT 证据。它需要另一个绑定的证据格式与数值 profile，并解决 rank 声明、巨大乘子和浮点残差的边界；本轮没有实现或计时 KKT reader，也没有据此放宽产品 profile。

本批科学数值检查、原生服务采纳、实际付款和共识权重保持分层。本次研究没有新的质量评估、原生 loader/HIA 资格、服务采用或付款凭据，追加共识 credit 为 0。产品九文件和协议没有变化；候选分支没有合并 main 或执行链激活。

实际运行的项目 gate 为 project-preflight --dev，26 包 PASS。源码由十项 SOURCE_FREEZE 以及 runner 内的九个产品 hash pins 核对，均未改变。本批没有执行完整 Rust/Cargo、Clippy 或 HIA build，不能将 Python 数值结果当作那些 gate 的通过证明。

## 可核对材料

- [冻结比较计划](../context_readback_study_v1/COMPARISON_PLAN.md)
- [新 reader 源文](../context_readback_study_v1/context_readback_v1.py)
- [SOURCE_FREEZE](../context_readback_study_v1/SOURCE_FREEZE.json)
- [9 项控制原件](../context_readback_study_v1/CONTROL_RESULT.json)
- [全部 36 操作 JSONL](../context_readback_study_v1/comparison_v1/operations.jsonl)
- [比较启动记录](../context_readback_study_v1/comparison_v1/START.json)
- [精简成本与身份结果](../context_readback_study_v1/RESULT_SUMMARY.json)
- [完整新增证据 ZIP](../evidence/PFT_Chain_Context_Reader_Evidence_20270102.zip)：包含逐任务完整 JSON、原始 COMPARISON_RESULT、日志、诊断、控制、冻结源文与文件身份清单。较长原始 JSON 保存在 ZIP，未为满足提交行数而截断。

