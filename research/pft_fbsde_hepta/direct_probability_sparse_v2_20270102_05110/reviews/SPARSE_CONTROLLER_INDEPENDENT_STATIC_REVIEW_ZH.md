# 稀疏 v2 单次首跑外层：独立源码静审

## 1. 结论与实际审阅范围

最终 package_v3 未发现阻塞首次执行的实质源码问题。本结论只针对冻结源码、控制流、完整原值留存和有限资源合同；没有导入或运行科学模块、观察器、fixture、测试或训练。

逐行读完了 466 行最终控制器、165 行新增落盘集成、167 行独立 bytes join 检查器、304 行元数据组装器和 102 行渲染器。此前完整读过最终 137 行 BytePool 与 393 行 observer，本次核对其字节未变。

同时静读固定 producer、reader、query 三套测试及入口/加载相关源码，核对 20 组选择、公共调用路径、预算创建、指数/对数调用和后期拒绝。原科学模块的数学独审仍按其既有报告引用；本报告不伪称新科学试验通过。

本次独立元数据脚本完成 298 项字节、AST、拓扑和嵌入身份检查，0 项失败。脚本只把目标源码作为文本数据解析，不调用其中的函数。

## 2. 最终绑定

|对象|SHA256|
|---|---|
|run_sparse_probability_once.template.py|7bb0f2f79200b4f0cd4d07b1e20eb40ee72e007e3021c94c17c476cff5db616c|
|run_sparse_probability_once.py|eb6566f557f375ac35e79c7c8c87deb2852c642eacbde277a1cdf924396ba54d|
|ROOT_ONCE_SOURCE_FREEZE.json|a61db357432496d1d8297e5dfc431e1ded4605a5808f580850ba4778a1bbefad|
|FIRST_EXECUTION_PLAN.json|acf424196d29a7ded7c9b8a8096213b656c7a55a9cbd4d74261a07231e7db192|
|科学 capsule|587670c983fca67d9ba8de70b9de9a51a25546658eee7e6df6f2ad2c92cadfff|
|sparse_once_bytes.py|95cbc6a9a99c9384f8adab084d0ccc23349cecf4023f644bfd857874d84fff58|
|sparse_once_observer.py|f5bf0e54c394c63893ed76b2ee179057cb51dcb2e6aeb9a9fa07d78a7385957d|
|verify_sparse_bytes_pool.py|861428640e02c0c318167740391211b820dbd98c12e70ccef4ac9585041e1ec8|
|新增 test_sparse_saved_integration.py|a28a2c8b9f39195d343867a2abac86e9fad116ceddff674d99b1eaf4f87ea79c|

最终 rendered 源 183894 B，低于 262144 B 的提供方源码帽。科学 capsule 为 100563 B，48 成员、37 Python 源、5 个私有包。package_v2 到 v3 的全部科学成员逐字相同。

独立回执 SPARSE_CONTROLLER_PEER_METADATA_RECEIPT.json 的 SHA256 为 2a4079d74b63618497eb5505bfddb4c284aebd66bfd74b9112b1e7184ca903aa。

## 3. 独占首跑与加载闭合

持久 cwd 中的 STARTED 文件使用 create-only 写入并 fsync；固定 artifact 已存在时拒绝。科学源的首次 exec 在成功声明、建立工作目录和保存原始来源之后发生。重复同一持久路径不会第二次加载科学代码或重跑测试。

此锁的范围是同一持久 cwd 加唯一提供方请求，不是跨任意机器的全局互斥。解释器启动、stdlib import、来源解码和 observer 定义可先发生，报告未将其伪称科学调用。

模块按 AST 导入依赖排序，每模块定义完成立即安装所选边界包装，再允许下游 from-import。全部 37 源及 5 包身份固定；科学包的导入映射只落到同一私有 namespace，没有公开同名包替换或未冻结科学依赖回退。

OracleBudget 维持同一个类身份，构造边界完整观察。查询 context 的私有 seal 按对象身份记录，未重建或绕过 seal。

实际只构造 producer 6、reader 7、query/load 6、新增落盘 1 共 20 个指定方法。类实际方法顺序逐项核对，没有自动发现并重放其他旧套件。

## 4. v3 有界嵌入修订

v3 相对已读 v2 的完整差分只改变外层运输和归档计费。每份嵌入先限制 base64 长度与压缩输入 cap+16384；解压最多 cap+1 字节，再要求长度合格、eof 为真、unused_data 和 unconsumed_tail 都为空，并核对原始 SHA。

它拒绝拼接流、尾随数据、未完成流和超输出帽。独立脚本对全部 7 个实际嵌入原件解码并逐字比较，没有执行模板中的 embedded 函数。

root freeze 覆盖六个输入；freeze 自身另作为第七个输入绑定。科学 freeze 覆盖完整 capsule，capsule 中每份源码与解包文件及旧 v2 原件均一致。

## 5. 全量原值与失败留存

BytePool 将至少 64 KiB 的实际 bytes 写入 create-only 原件，首次写后完整读回；重复内容既检查身份也做完整 bytes 相等比较。较小 bytes 在 capture 中保留 canonical base64。大 bytes 的引用可以通过原件无损复原，不只保存摘要。

单 raw 对象 8 MiB、raw 总量 64 MiB、1024 对象、50000 引用；capture 另有单件 8 MiB、总量 64 MiB、10000 次调用、80000 事件上限。metadata 8 MiB。两类保全预算分开，不把减少重复编码说成减少科学调用。

observer 在 after 编码之前记录原函数 return/raise；编码或持久化失败另计 evidence failure。attempt、original invocation、original return/raise、delivered、blocked-before-original 分开，拒绝路径已有成本不会清零。

预算 record 为累计值；嵌套 API 时长与预算快照不可相加当成互不重叠成本。before 的未初始化 Budget 状态和原异常对象也属于完整 capture 语义，不冒充预算零。

每组测试终止有 checkpoint，正常终态再保全原始 ledger；硬中断只能确定已保存前缀，未 checkpoint 后缀标 unknown。源码或封装失败不触发科学重试。

归档阶段逐文件有界读取并检查 symlink，单件 8 MiB、总输入 192 MiB、artifact 32 MiB。v3 新增实际保留 metadata/capture/raw 的各自累计帽。上述计数是保留文件字节，不等同失败操作的物理 IO 总量。

## 6. 新增真实保存组

新增组使用手写 C 的固定原始任务、数据与完整 V=50304 映射。保存并读回 task、dataset、vocabulary、producer 返回的实际 candidate，再独立 reader 验收并 prepare。

随后只在同一已准备对象上查询 1/2、1/4、2；每个 query 与返回结果都实际保存读回。总共 10 次 create、flush、文件 fsync、目录 fsync、完整读取与 bytes 相等比较。

明确有两个独立 reader 调用：显式 reader 与 prepare 内部 reader。prepare 的额外重解析和查询不重训的成本分别保留。

手写断言使用固定 L=17、Z 的对称高低值、完整词表质量、midpoint 的 2/50000 tie、quarter 的 2、right 的 50000。未用一次运行输出反向生成 golden；首跑若不同必须留存失败。

API 内原有 disk_readback_performed=false 不会被篡改为 true；外层真实 IO 是单独事实和回执，不能把内存 API 本身包装成原生磁盘验证器。

## 7. 静态调用数量

按固定测试控制流核对核心预测：producer 18=5 return+13 raise；reader 28=12+16；prepare 12=7+5；query 17=9+8；exp 51 全返回；log 23=22+1；Budget 构造 165 全返回。

Budget 可由各层交叉核对：producer 47、reader 及两个显式调用者预算合计 78、成功 prepare 的额外 extraction 12、query 28，总计 165。这里包含嵌套成本，不是 165 个独立任务。

指数路径包括 producer 8、独立 reader 测试 8、query/load 17、新落盘集成 18，总计 51。N=1 生产和查询可含指数；独立 reader 的 N=1 来源分支直接解析，不应混为同一调用次数。

两个后期拒绝必须保留：P6 在数值候选已完成后拒绝序列化；Q5 在语义已完成后拒绝输出字节。R7 窄位数是在首个对数区间内部拒绝。

全部 38 个边界计划合计 674 attempts、595 original returns、79 original raises，与分项元数据相符。正常路径预测 1348 captures、2696 events；这仍是源码预测，执行事实只能来自实际 ledger。嵌套传播的原异常不得解释为 79 个独立失败任务。

静态 cap 证明保证有界拒绝，不保证每个现实运行必然在全部预算内完成。本审阅没有预执行来测量 64 MiB capture 或 32 MiB artifact 的最终占用。

## 8. 独立 bytes join 与后续验收边界

167 行 join 检查器只读已保存 ledger/captures/raw objects，核对原件大小、SHA、完整 bytes、引用链接、目录覆盖、canonical base64 和计数一致性；不重跑科学计算，也不在首跑 controller 内调用。

它是原值保全与引用关系检查，不单独证明算术结果、来源数据真实性、provider 调度事实或 PoN 资格。科学结果与资源事实仍需根节点结合原始返回、异常、提供方回执分别复核。

若归档或结果写入失败，原始工作目录与已写前缀保留；不得把失败改成一个成功摘要或重复启动同一运行。

本次零科学调用、零 observer 执行、零测试执行、零模型质量实验、零 Git ref 修改。这里给出的是允许根节点进入已授权唯一首跑的源码审阅意见。
