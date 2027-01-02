# Dyadic 首跑包装：独立静态审阅

## 结论

最终 runner freeze SHA256 为 d6a5de6a0e5e31097923b1893d63c0a7c5ceae0597eed452dda670fe9261f261，Git blob 为 972623d76d311d2ee7df9cbca637b3dd07a5e02a。
本次核对其20个受绑定文件全部字节相符：10个原target、10个runner依赖；加freeze自身共21文件。
静态复核没有剩余实质阻塞。此前发现的一处紧急异常序列化缺陷已在冻结前修正，并重新读取修正后的具体行。
这是 source/static 审阅；没有导入或执行数值模块、observer controls、六组测试、模型或科学函数，没有移动Git ref。
任何首跑成功与实际成本必须由根节点随后取得的完整执行记录给出。

## 阅读范围和来源

五个新Python模块全文静读：run_dyadic_once.py、dyadic_run_journal.py、dyadic_run_budget.py、dyadic_run_suite.py、check_dyadic_evidence.py。
stage1_run_storage.py逐字等于此前已全文读过的版本，SHA256为7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f；本轮明确复用其既有正文覆盖。
原test_dyadic_simplex_v1.py共173行再次全文读，SHA256为324e290e653b309645997080d59775fa23bb717f368485dcea583d71e9b7c4c9。
原common/writer/verifier只追加读取Budget构造、tick/fail、公开API和reader模板相关区段，既有bridge最终来源审阅单列复用，不声称本轮重读其全部正文。
RUNNER_SPEC.md、EXPECTED_CALLS.json、RUNNER_SOURCE_FREEZE.json及RUNNER_STATIC_REVIEW.md均全文读取；STATIC_PARSE结果仅核文件身份，不执行其中程序。

原十文件freeze保持06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2。
原目标发布commit f2575a1cb24bd30c219afa932be471e45aa53614是根提供的持久来源。runner明确remote_commit_authenticated=false，实际资格由固定源字节核对支撑。
本审阅只核这些本地实际字节及其Git对象身份，没有冒充独立验证GitHub分支权限或远端主机状态。

## 原六组与静态调用推算

| 原组 | quantize尝试/返回/抛出 | to_record | verify | verify状态：成功/拒绝/预算不足 |
|---|---|---:|---:|---|
| 01 余量与tie | 3/3/0 | 3 | 3 | 3/0/0 |
| 02 slack、V1、零坐标 | 5/4/1 | 4 | 4 | 4/0/0 |
| 03 保存后gap | 2/2/0 | 2 | 2 | 2/0/0 |
| 04 p53与32维 | 2/2/0 | 2 | 2 | 2/0/0 |
| 05 无效输入和预算 | 19/0/19 | 0 | 19 | 0/16/3 |
| 06 损坏输出与独立reader | 3/3/0 | 3 | 12 | 2/9/1 |
| 合计 | 34/14/20 | 14 | 42 | 13/25/4 |

原六个TestCase方法按原参数与断言各执行一次。没有添加第七科学组、替换输入或遇失败后重跑。
正常完整轨迹预测90个公开API调用：70返回、20抛出。每次参数与终态各一capture，共180份。
原Budget.fail共49次抛出，另存49份完整异常；其中7次为BudgetError子集。因此正常预期capture总数229，不能把7重复加到49。
Budget构造103次来自90个公开边界加13个成功reader的receipt模板。tick类别必须实际观察；静态预期不是实测CPU、收益或训练工作单位。
预计拒绝与预算不足属于固定功能控制，不能说成模型学习成功。

## 原程序调用语义

worker先从核验后的字节加载common/writer/verifier，再装三个公开wrapper与Budget观察器，最后导入原测试。
因此测试from-import绑定观察器；reader禁用writer的原负对照仍保持原意。
包装器调用原函数一次，保留参数、结果和原异常；Budget对象使用原class，仅观察原init/tick/fail方法。
Budget实例保持强引用，避免对象id复用混账；每实例tick次数和类别与原operations/categories对账。
reader仅吞其原DyadicError，观察器的AuditFault为RuntimeError，不会被冒充成合格领域拒绝。
调用前记录失败计blocked；原调用已有返回/抛出时，先计入内存终态，再做结果编码，避免把已发生计算记成零。

Fraction保存精确n/d，float保存hex，tuple/list区分，dataclass完整字段保留。
12288-bit捕获预算能够保存原8193-bit拒绝样例；没有通过截断输入来通过观察器。
公开调用计数、完整参数/终态capture、49原预算异常与103构造由非数值checker再次对账；不重放求解函数。
checker还核trace顺序、分段摘要、capture位置、逐组状态、完整unittest文本和最终checkpoint。

## 冻结前修正的实际问题

旧Journal blob1191fbf3035d49b006cf8dc54f91471aecbfd680在fault中直接保存self.active。
active使用整数call_id作字典键，而encode明确只接纳字符串字典键。因此任何进行中调用触发observer/evidence故障时，EMERGENCY编码会再次失败。
原逻辑虽可能在正常最终退出时保存内存故障记录，但紧急持久化窗口存在真实缺口。

修正后的Journal blob f4b901f16fb7a770437e9ebf4515cbfda7164615，SHA256 3843500d2b00243c91eb72c1db8eb88c518e3ae31e69d1ee5367bd57cc2be727，共272行。
第139–142行对known_counts复制每行，active键转str并复制值；第254–257行state同样规范化active键。
已逐行复核该修正，正常路径计数与原六组均不变。旧blob保留为未执行草稿；本审没有运行故障注入来声称该路径已实际通过。

## 终态、资源与成本

监督进程只启动一个python -I子进程，输出目录及各产物create-only。源前后逐字核对覆盖原十文件与runner。
worker wall120秒、TERM后2秒再KILL，supervisor alarm180秒；worker CPU60/65秒、监督进程30/65秒。
AS每进程512MiB，文件描述符64，单文件16MiB；worker管理证据32MiB外加紧急128KiB，stdout/stderr各1MiB。
监督回执合计2MiB，首次输出可用空间至少64MiB；不满足则不开worker。原数值预算不扩大，无自动重试。
这些是OS限制和软件watchdog，文稿没有把不可中断内核I/O宣称为硬实时。

worker必须六组全部passed、静态计数吻合、源未变、观察器无故障且完整trace读回，才返回成功。
监督进程还要求child exit0、没有controller_error、独立trace核验成功以及stdout完整终态；缺失或不完整不能通过。
硬终止后checkpoint之外明确unknown-not-zero；有限正常复核不保证任意断电或恶意主机行为。

唯一child的OS user/system CPU、RSS及block覆盖整个子进程；worker分阶段时间含观察器，嵌套阶段不能相加。
launch到首次观察退出与含管道持久化的launch-through-wait分别记录；owner最终receipt前后计时范围注明。
Python解释器早于脚本的启动成本归外层作业，不伪称从最早脚本时间完整单独测出。

## 边界和交付

最终冻结字节可进入根节点安排的一次首跑；本静审不预告运行一定成功。
本任务没有读取真实数据集/标签，不训练或评估模型，不调用native/HIA，不授消费、付款或共识信用。
完整20文件SHA256/Git对象核对见STATIC_IDENTITY_RECEIPT.json；报告与该回执保存在Library。
