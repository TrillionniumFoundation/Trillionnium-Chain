# PFT 概率场 Stage1：原定六组实际通过与证据复核

## 结论

原定科学源码、测试输入和超时不变的 Stage1 v2 已实际执行一次并通过 6/6 组。
独立保留证据检查器随后核对了完整压缩包、源文件身份、逐调用捕获、检查点前缀和主/子进程计数。
本结果闭合本任务 profile 的六组功能验收；没有产生模型质量、原生激活、支付或新增共识计分。

运行通过不是前次失败记录的替代。v1 的 600 秒超时、cold-reader 30 秒超时及未完成调用，
继续保留在提交 08bbb84663c9d53765eda26c6be0b73b70a3a315 的完整原始证据中。
v2 修复的是观察器 I/O 与完成计数：有界缓冲、明确 fsync 检查点及原函数返回后立即记账。
没有放宽原测试内容、cold-reader 30 秒预算或 worker 600 秒预算。

## 冻结身份与运行

- 仓库：TrillionniumFoundation/Trillionnium-Chain。
- 候选分支：dot/pft-raw-statistics-synthetic-relation-20261226。
- 科学源码冻结 SHA256：31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491。
- v2 修订 1 观察器冻结 SHA256：1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db。
- 执行包与实际 launcher 事先提交：c6db72d9cbbb749691d334df0b37472e4be66264。
- 实际后端：HeptaRuntime 连接的 ROG；任务 1a2d5d0eaab-2493-116a。
- 幂等键：pft-chain-probability-stage1-rog-20270102-05110-v2。
- 运行一次，无科学重试、参数搜索或测试删减。
- 首个使用非绝对 executable 的启动请求在创建 job 前被拒绝；改为 /usr/bin/python3 后才创建上述唯一 job。

此前优先尝试的 Colab 请求仍为 reconciliation required；Kaggle 账号返回 401。
本次明确使用可用的 ROG，不能写成 Colab/Kaggle 已执行。

## 实际结果与成本

| 对象 | 实际记录 |
| --- | ---: |
| 原六组 unittest | 6 passed，0 errors，0 failures，0 skipped |
| execute_task | 8 |
| verify_result（含 cold 1 次） | 12 |
| responsibility_counts | 14 |
| merge_counts / update_from_counts | 各 7 |
| probability_outputs | 8 |
| 完整 supervisor 进程墙钟 | 2.209334194 秒 |
| OS 回收子进程 user + system CPU | 0.800015 秒 |
| OS 子进程峰值 RSS | 63828 KiB |
| outer 最终回执编码前墙钟 | 2.316982898 秒 |
| cold-reader 独立进程墙钟 | 0.126919212 秒 |
| cold-reader CPU | 0.068436 秒 |

嵌套函数 inclusive timing、主观察器 timing、cold process timing 与 OS 子进程 CPU 存在包含关系，不能相加成总成本。
调用数包含嵌套 helper，不是独立训练任务、有效样本、神经元或 PoN 算力收益。

| 计数 | main | cold | 两进程合计 |
| --- | ---: | ---: | ---: |
| 尝试 / 原函数调用 | 61484 | 1451 | 62935 |
| 原函数返回 | 61413 | 1451 | 62864 |
| 原函数抛出 | 71 | 0 | 71 |
| 观察器阻断 / 证据错误 | 0 / 0 | 0 / 0 | 0 / 0 |

拒绝路径是预定功能检查的一部分，不能从成本中扣除。
完整值捕获的 main 调用为 1294，cold 为 28；其余 helper 使用 aggregate 计数，
检查器核对保留的最终计数及组合规则，没有声称逐条重建未逐条记录的 helper。

## 证据完整性

原始 ZIP 为 1678152 B，55 个唯一成员；包括 25 个源码/规范文件与全部运行输出。
SHA256：8662e367d3a89df75c072493e7c39b53bee2c32ad087b72b78c7cc1899b72e9b。

外层 JSON 为 175474 B。
SHA256：b597a51dd7867723f2550066028ad821681b2b68b354f4def12080f091603bda。

main trace 为 10287008 B、10404 条记录，含 7816 events 与 2588 captures；
SHA256：f2331b37cf40b1a2db9e4e6af164f2e9ac453b0caca178fde11a9d8a7f717b5e。
cold trace 为 238732 B、231 条记录，含 175 events 与 56 captures；
SHA256：f163b534563c528fa8c3a1537e201e780cf9e7001f1aa6f35ae6f9e71ff0f988。

检查器独立重算 ZIP CRC、每个成员的 SHA256、捕获值的 canonical JSON 身份、
记录偏移、记录 SHA256、参数和返回/异常配对、完整模式调用计数，
并逐一核对 main 8 个与 cold 1 个持久化检查点的实际前缀。
末端覆盖完整，未完成调用为空，检查点之后记录为零。
“fsync 返回”是 OS 层完成记录，不被扩张为物理介质或断电存活认证。

最终检查器 SHA256 为 4bca7729f35a038791638d3e7f18cdac1beed46970089ffc0231224fe1a1a904。
最终 Stage1 检查耗时约 1.500360454 秒墙钟、1.499998507 秒 CPU。
此前同一 Stage1 内容检查曾通过一次；统一检查器的 Gaussian 分支状态字符串修订后，
又做了最终元数据复核。这些都是保留文件读取，科学源码导入和科学函数调用均为零。
各次检查记录和原检查器版本均保留。

## 对 PoN 的具体意义

已经实际验证的内容是：固定任务 profile 的输入绑定、生产者计算、独立结果读取、
保存/再读取、拒绝路径以及相应调用与资源记录。
这为可复算的 probability-field work unit 提供了一个具体可执行入口。

仍须独立接入的对象包括：严格 conditional-NLL 接受层、完整当前后验迭代与停止、
真实消费者使用、数据来源与覆盖、跨运营商执行、收益/结算及主网激活。
既有二进制浮点门控 profile 与新的理想 Gaussian 区间 reference 也不是同一数学目标；
必须明确版本和参考语义后再连接。
