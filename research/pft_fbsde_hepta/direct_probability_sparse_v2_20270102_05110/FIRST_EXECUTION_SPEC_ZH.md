# 稀疏直接概率场 v2：唯一首次执行规格

## 1. 当前状态与职责

本包目前仅完成源码阅读、静态 AST 检查、原件哈希核对、ZIP 组装和单文件源码生成。没有导入科学模块，没有执行 fixture、observer、测试或求解器。root 负责独立静审、Git ref 和唯一云端首次执行；本包生成者没有提交云任务。

`run_id = pft-direct-probability-sparse-colab-20270102-05110-v2`。

`artifact = pft_direct_probability_sparse_v2_05110_artifacts.zip`。

此前 dense v1、全时刻查询和其他 profile 的执行结果不属于本次运行。V=50304 只是一份预先定义的合成 ID 映射；重复的 `AA==` token bytes 不证明真实 tokenizer、语料、LLM 质量或编码器行为。

## 2. 冻结来源

|组成|原冻结 SHA256|原组数|
|---|---|---:|
|producer + query/load|13ba055cf1816fe214644cca005531e9bd65c62fda228333914306e9f590f075|6 + 6|
|independent reader|ea2751e2bcb7ab06becc073839d598c5f1883f71138c742b7e6290d1a13443d7|7|
|新增实际保存集成|a28a2c8b9f39195d343867a2abac86e9fad116ceddff674d99b1eaf4f87ea79c|1|

37 个 Python 科学源、48 个 capsule 成员、5 个私有包。原 producer/query 的 20 个新源、reader 的 10 个新源、5 个共同基础依赖均保持原字节；新增集成包只有 init 与测试两源。SOURCE_FREEZE 对每个成员完整绑定长度、行数和 SHA256。两份原组件清单作为 provenance 原件保留。

共同 OracleBudget、Fraction、严格有理 exp/log 基础设施只加载一次。reader 不导入 producer KKT、Neumann 或保存算法，独立重建原始标签目标、实际 Gaussian 来源误差、实际残差和有号原标签风险。

## 3. 固定执行顺序

1. 原 producer 的 6 组。
2. 原 independent reader 的 7 组。
3. 原 query/load 的 6 组。
4. 新增 `test_20_actual_saved_large_vocabulary_query` 1 组。

总共 20 组，按 FIRST_EXECUTION_PLAN 中的完整方法名顺序构造 unittest 实例。控制器检查类定义中的实际方法顺序与冻结列表一致，不执行 discovery，也不自动追加任何测试。

原 19 组保持内存原件语义。第 20 组是明确的新用例，不能用其通过代替任何旧组，也不能把它写成已经运行。

## 4. 第 20 组真实保存链路

使用原 `fixture("C")`：两个精确状态 0 与 1、标签 ID 2 与 50000、V=50304、C=2、k=32、L=17、固定原 profile 和预算。没有新数据、精度搜索或选择器。

首先将 task、dataset、完整 vocabulary 分别 `xb` 写入，flush + 文件 fsync + 父目录 fsync，完整读取并逐字比较。producer 只接收这些读回 bytes；随后 candidate 同样写入与读回。

独立 reader 使用实际四份读回原件。prepare 再对同样四份原件独立验收并提取不可变上下文，故本组确有两次 reader 工作，不能去重成一次费用。

一个 prepared context 用于非训练点 1/2、1/4、2。每个 query 先保存并完整读回，再调用 t=0 语义查询；每个 result bytes 也实际保存并完整读回。共 10 次有实际原件的 create-only 保存/读回调用。

预声明断言：中点两活跃 ID 严格并列，1/4 唯一最大 ID 2，2 唯一最大 ID 50000；实际保存 Z 保持纸面常数，Neumann 完成级数为 17、乘积项为 136。以上只是固定源码断言，不是预先运行得到的结果。

任何写入、fsync、读回或数值失败原样传播。已完成 I/O 回执和计算阶段写入原异常属性，外层完整捕获；不重试写入或科学计算。

## 5. 大 bytes 原件池

至少 65536 B 的 exact bytes 单独完整保存于 `raw_objects/<sha256>.bin`。首次写入使用 `xb`，完整读回与原值直接相等比较；同摘要再次出现时也读取完整文件，验证长度、路径和全部 bytes 相等后才复用引用。

每个正常边界仍捕获完整 args、kwargs、原返回或原异常。大 bytes 的快照是含长度、摘要和路径的可核验引用；真实 bytes 文件全部进入同一个归档。小 bytes 保持规范 base64 内嵌。

这是内容保存去重，不减少实际函数调用、词表解析、完整比较或训练工作。byte-value 可逐个重建；不声称重建不可变 bytes 的 Python `is` 身份。

plain `builtins.object` 的 seal 和负例对象沿用有界强引用身份表，保持同一进程内别名与生命周期。未知任意类不被降级为 `repr`。

reference attempts、completed references、failure、写入尝试、完整读回和重复比较字节分别记录。超限、原件差异、短写和 checkpoint fsync 失败均留下 pool.failure，不能继续标为正常证据。

成功有界读取的返回长度用于 readback/full_compare 统计；失败 OS 调用实际发生的物理 I/O 字节可能未知，不能据此声称为零。

## 6. 固定资源边界

|项目|冻结上限|实际约束位置|
|---|---:|---|
|provider 单文件源码|262144 B|renderer 在写文件前检查|
|大 bytes 阈值|65536 B|observer 与 pool|
|单个 raw 对象|8 MiB|pool 准入|
|保留 raw 对象合计|64 MiB|pool + 最终归档分类核验|
|raw 对象数量 / 引用尝试|1024 / 50000|pool 准入|
|单个 capture|8 MiB|observer|
|capture 编码 bytes 合计|64 MiB|observer + 最终归档分类核验|
|当前 ledger / 保留运行 metadata 总量|8 MiB|checkpoint 检查；最终含 MANIFEST 的分类总量核验|
|边界调用 / 事件|10000 / 80000|observer|
|opaque 对象|64|强引用身份表|
|单个归档输入文件|8 MiB|归档前有界读取|
|整个归档未压缩输入|192 MiB|含 raw、capture、metadata、源码与实际 I/O|
|最终 ZIP|32 MiB|实际写完读回后检查；超限原件保留且不合格|
|provider 墙时|600 s|由 root 的正式 provider 请求配置|
|本地 CPU / RSS 强制限额|未安装|只记录 OS CPU、RSS，不虚构限额|

各层预算相互独立。科学 task 的原数值、输入、词表、序列化和 work 帽完全未变。profile 最大形状与位数上限不保证同时能满足文档或时间预算。

静态预测只有两个不同的大 bytes 内容：V50304 原映射，以及 reader 的 4194305 个空格超帽负例；完整不同 vocabulary 内容共十种。实际数量仍以运行原件池为准。这不是预测实际 wall/CPU，也不是免费大词表声明。

## 7. 外层嵌入压缩与 provider 硬界

初稿 265181 B 超过已知 262144 B provider 上限，因此在任何科学执行之前改为 `base64-zlib-single-stream-v1` 嵌入。只改变外层文本运输；原 observer、pool、科学 capsule、fixture 和原始观测语义不变。

解码先限制 base64 和压缩长度，再用 `decompress(cap + 1)`；必须已到 eof、无 unused_data、无 unconsumed_tail，解压原 bytes 再验证长度与 SHA256。没有无界 flush、拼接多流或忽略尾随数据。

当前 rendered 为 183894 B，满足实际 provider 帽。其七项内嵌原件另用标准库数据解码逐字核对；该过程未调用 runner 的函数、observer 或科学源码。

## 8. 私有加载与观测顺序

每个科学模块定义后立即安装已选函数 wrapper，再允许下游 `from ... import ...`。OracleBudget 构造器在首次定义后包装，保留一个实际类身份；构造前的空 attributes 也被捕获。

PreparedSparseField 所属 types 定义后立即注册 `_CONTEXT_SEAL` 命名身份，下游 load/query 才导入。绝对共同依赖和单层相对 import 都只访问已加载、已包装的私有模块；不污染原公共包别名。

观测 37 个函数边界与 1 个 Budget 构造器。逐项名单固定在 plan；不包装 qadd 等标量，不包装会返回完整 V 映射字典的通用 JSON loader。

## 9. 失败与终态

原函数的返回、原抛出、最终交付结果、observer 自身抛出、调用前阻断和返回后替换分别计数。已知调用前阻断不算原函数执行；原函数抛出后即使捕获失败，仍原样重抛原异常。

每组结束和终态执行 checkpoint，批量 fsync capture 与 raw 原件，再原子写 ledger 与 checkpoint。中断时最后一个已持久 checkpoint 之后的后缀可能未知，不能补写为零或重新运行。

call-cap 后仅保留有界阻断汇总，明确无法保留逐项完整参数；一旦发生 evidence failure 就不授 qualified_functional_result。正常终态必须完整 20 组、原断言通过、来源前后相同、栈静止、全部静态计数匹配、无 observer/pool 故障。

所有原始捕获和来源都归档，包括失败时留下的原件。归档因限额或 I/O 失败时保留已有文件和异常，禁止自动重试科学请求。

## 10. 成本、调用预测和独立字节 join

STATIC_CALL_FORECAST 给出 20 组逐路径预测，A/R/E 为原函数尝试/返回/异常。38 个边界合计预测 674/595/79；其中公共 producer 为 18/5/13、reader 为 28/12/16、prepare 为 12/7/5、query 为 17/9/8。Budget 构造预测 165 次，exp 51 次，log 23 次（其中一次原预算拒绝）。

这些是源码预测，不能替代 CALL_LEDGER。79 次抛出是嵌套边界事件，不等于 79 个独立失败任务；正常预测 capture 为 1348、事件为 2696。嵌套 wall/CPU 不能相加，累积预算快照也不能跨边界相加。运行报告分别记录 setup、run 入口到终态 checkpoint、归档组装/读回、整体到归档身份，provider 排队/传输和解释器启动不在这些区间内。

`verify_sparse_bytes_pool.py` 是独立元数据 reader，不导入科学源。正常归档审查时完整读取每个 raw 对象，校验真实长度/摘要/目录覆盖；逐个解析 capture 引用、内嵌 bytes 与 call/capture 关联，并核对重复比较和完整读回账目。它拒绝 partial/failure ledger，不把“不完整”误报为“完整”。

该 reader 不在科学 runner 内偷偷运行；应由 root 在首次结果取回后执行元数据审查。它不重算模型科学，不证明 producer 生成历史，也不提供 HIA/native 执行资格。

## 11. 范围

本轮只做合成 fixture 的可执行功能验证，t=0 语义概率查询。没有全 FBSDE 轨迹、模型训练质量实验、新标签、真实服务消费、资金操作、共识权重或经济积分。`native_pon_eligibility=false`、`economic_credit=0` 保持不变。
