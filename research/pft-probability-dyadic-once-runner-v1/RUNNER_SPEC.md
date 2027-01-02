# Dyadic simplex 原六组唯一首次执行封装 v1

## 状态与身份

仅 source/static；本封装未导入数值模块或执行原六组。根节点审阅、发布后启动一次，无重试、额外冷跑或参数搜索。另一 bridge 的不同 fixture 结果不算本六组运行，也不重跑 bridge。

原十文件逐字保持不变。根节点报告源为 TrillionniumFoundation/Trillionnium-Chain@f2575a1cb24bd30c219afa932be471e45aa53614。
原 SOURCE_FREEZE.json SHA256：06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2。
本封装不自行认证 GitHub ref，实际检查全部源字节。新增 RUNNER_SOURCE_FREEZE.json 绑定原十文件及整个runner，调用者提供其完整SHA256。

## 静态逐项调用推算

下表是原断言按预期完整通过时的预测，非运行观测；提前失败时保留实际数量，不补齐、不复跑。

| 原组 | quantize 次数/返回/抛出 | to_record | verify | verified/refused/budget_exhausted |
| --- | --- | --- | --- | --- |
| 01 余量/tie | 3/3/0 | 3 | 3 | 3/0/0 |
| 02 slack/V1/零坐标 | 5/4/1 | 4 | 4 | 4/0/0 |
| 03 保存后gap | 2/2/0 | 2 | 2 | 2/0/0 |
| 04 p53/32维 | 2/2/0 | 2 | 2 | 2/0/0 |
| 05 无效/预算 | 19/0/19 | 0 | 19 | 0/16/3 |
| 06 损坏结果 | 3/3/0 | 3 | 12 | 2/9/1 |
| 合计 | 34/14/20 | 14 | 42 | 13/25/4 |

pair每次调用三个公开边界各一次；reject调用quantize/verify各一次。
组01三个pair；组02四个pair加一个直接拒绝；组03/04各两个pair。
组05为三个p拒绝、十三个普通reject，再加V33/输入位数/工作位数三个预算例。
组06一个pair，加一个禁用writer时的verify、七个损坏记录、一个超长记录、两组各一次quantize/to_record/verify的gap/换系数检查。

公开调用共90次：70返回、20抛出；每次参数和终态各一份capture，共180份。
原Budget.fail预期49次均抛出，其中7次为BudgetError；另存49份异常capture，正常终态共229份。
Budget构造预期103次：90个公开边界的Budget，加13个成功reader的receipt模板。
正常tick类别次数必须实际观测，不预造为CPU或收益单位。预期拒绝不是成功学习或质量改善。

## 冷启动、覆盖与记录

监督进程验证所有源后，仅启动一个python -I子进程。子进程再验证，并从核验后的内存字节compile/exec加载common/writer/verifier。数值模块名必须未存在于sys.modules；Fraction等标准库可预先导入，共享基础设施明示。

安装quantize_row、writer.to_record、verify_row wrappers和Budget观察器后，才导入原test模块。原测试import因此绑定已安装的观察器。六个原TestCase方法按冻结顺序各运行一次；保留原断言、subTest和unittest文本。

每种公开边界分别记录attempts、original_invocations/returns/raises、wrapper_returns/raises、blocked_before_original、evidence_failures。原函数只调用一次，不改参数/结果/例外/目标预算。Fraction保留n/d，float保存hex，tuple/list区分，dataclass保留字段；捕获上限12288bits可原样保存8193-bit拒绝输入。

进入原函数前捕获失败，标记blocked并清除已知未调用的active项。原函数返回/抛出先记入内存计数和终态事件，再编码结果；序列化失败不能抹掉已执行的操作。
Budget.__init__/tick/fail调用原方法；原fail异常逐项保存。普通tick按实例和类别聚合，并与原Budget.operations/categories对账。保留实例强引用防id重用。
Budget.receipt与DyadicError.to_record不另计作三个公开边界，其结果保留在原capture、预算状态和报告中。

## 缓冲、检查点与失败

storage逐字复用已通过实际运行的Stage1 v2fix1存储器，SHA256：
7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f。
仅复用I/O及原格式名，不执行Stage1科学代码。1MiB缓冲，压力写出不逐事件fsync。
检查点固定为观察器就绪、每个原组结束、进程最终态。正常终态完整读回trace；硬终止后最后检查点之外是unknown-not-zero。

unittest片段进入同一trace，最终另保存原样TEST_OUTPUT.txt。
独立只读checker核对90调用、229captures、49预算异常、103构造、逐组状态、预算类别、capture locator、checkpoint与原unittest文本；不导入/重放数值函数。
源前后核对覆盖原十文件和整个runner。观察器故障使验收失败，不伪装成原BudgetError或零操作。

## 固定执行预算

| 项目 | 限制 |
| --- | --- |
| worker wall watchdog | 120秒；TERM后2秒仍未退出则KILL |
| supervisor alarm | 180秒；外层作业继续保留异常/终止证据 |
| worker CPU | soft60秒/hard65秒 |
| supervisor CPU | soft30秒/hard65秒 |
| 地址空间 | 每进程512MiB；不是两进程合计512MiB |
| 打开文件/单文件RLIMIT_FSIZE | 每进程64/16MiB |
| worker受管理证据 | 32MiB，另有128KiB紧急记录 |
| stdout/stderr | 各1MiB，监督进程边读边限制 |
| supervisor证据 | 合计2MiB，单份1MiB |
| 首次输出空间 | 至少64MiB，不足则不启动worker |
| 公开API尝试 | 上限128，正常预期90 |
| Budget实例/tick/fail尝试 | 512/1000000/128 |
| 重试 | 0 |

这是软件watchdog与OS resource limit，不声称不可中断内核I/O的硬实时保证。
需要CPython3.11..3.14、Linux resource/信号和原profile要求的binary64。
不依赖NumPy/SciPy，不安装升级依赖；无法设置限制则失败，不放宽。

## 成本与首次启动

监督进程记录唯一子进程完整OS user/system CPU、峰值RSS、输入/输出block。
launch到首次观察退出的wall包括启动、导入、原测试、审计和清理；另记包含管道持久化的launch-through-wait wall。
worker函数和import分阶段计时标明范围；嵌套observer/serialization/checkpoint时间不能相加当成新总时长。
worker最终receipt写入后的测量由stdout单独返回；监督进程记录自己的OS CPU与早期脚本import起算wall。
解释器早于最早脚本计时的启动wall由外层作业记录，不伪称单独测出。

根节点固定全部文件后执行一次：
python -I run_dyadic_once.py --source-root target --output-dir /ABS/NEW/RESULT_DIR --freeze-sha256 FULL_NEW_FREEZE_SHA256

结果目录必须不存在；所有结果create-only。
START.json、worker/trace、worker/checkpoints、worker/TEST_OUTPUT.txt、worker/WORKER.json、worker.stdout、worker.stderr、FINAL.json共同组成一次结果。
缺终态时不伪造完成、不把缺组标通过、不补跑；必要修复另建版本并保留原成本。
本封装不读取数据集/标签、不训练模型、不评模型质量，不授native/HIA/PoN、实际消费、付款或共识权重。
