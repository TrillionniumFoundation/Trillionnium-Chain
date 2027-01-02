# 全时刻直接场首次执行包：冻结前静态规格

## 1. 本包的状态与范围

本包只完成源码组装、逐字身份核对、AST 解析及加载依赖排序。
科学模块导入、科学 API 调用、测试执行、拟合和 Git ref 变更均为 0。
本说明中的调用次数是手工静态预期，实际执行账本才是运行事实。
首次启动由根代理审阅、发布和安排；本包不得自行预跑。

运行标识为 `pft-alltime-field-colab-20270102-05110-v1`。
唯一 work 目录为 `pft_alltime_field_v1_05110_once`。
唯一输出归档为 `pft_alltime_field_v1_05110_artifacts.zip`。
私有加载前缀为 `_pft_alltime_field_once_05110_v1`。

仅选择 `AllTimeFieldTests` 的 9 个冻结方法。
旧 producer、reader、inference 与 root 的 24 个测试方法均不进入 suite。
旧模块仍按冻结依赖导入，以支持新查询的加载、独立来源核验和公共算术。
导入旧测试模块只建立函数和类定义，不选择或调用旧测试。
旧 produce_field_bytes 与旧 query_field_bytes 的静态预期调用次数均为 0。

## 2. 来源和原字节

组合 capsule 共 80 个成员，其中 48 个为 Python 源文件。
原旧 45 成员及新增 alltime 29 成员按实际文件字节核对。
旧 SOURCE_FREEZE.json 原文保存在 provenance/direct_v1_SOURCE_FREEZE.json。
新的 SOURCE_FREEZE.json 绑定全部组合成员，只有它自己不自引用。
该组合清单不把历史索引误说成已执行结果。

最新 alltime 测试为 244 行，SHA256：
`8a174b8005ca86826bf3862bc423e8b9c8e6be6bce50155a0b9de2ccb56d9c38`。
旧 alltime snapshot 的测试 pin 尚指向 UTF8 修正前字节。
本包把旧 snapshot 原样保留为 provenance，并在组合清单列出这一处已授权差异。
其余 28 个 alltime 成员与该 snapshot 相等。

独立静审报告 SHA256：
`f11bbd9653b98909f8cf2789fc343f7c91b11d4e9b5b64588da21003c36bcd24`。
报告、READ_RECEIPT.json、FINAL_SOURCE_IDENTITY.json 和 TEST_UTF8_FIX.diff
均原样进入 provenance/alltime_review/；组包没有修改这四份原件。

原 observer 保持 380 行、18,712 B，SHA256：
`6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d`。
新模板不改变其编码、异常、计数、检查点或预算行为。

## 3. 单次 claim 与加载

独立源码文件含全部 capsule、observer、plan、模板及 outer freeze 的嵌入字节。
首次元数据校验在科学导入之前完成。
observer/plan/template/root-freeze 文本使用 zlib 压缩后的 base64 嵌入；
capsule 本身已是 ZIP，继续使用原 ZIP 的 base64。
有界解压最多请求 cap+1 个输出字节，并要求完整单流、无尾数据、无未消费数据。
每份解压后的原始字节仍必须匹配冻结 SHA256；科学源码和 observer 没有改变。

persistent cwd 内的 STARTED 文件以排他创建建立单次 claim，并同步父目录。
work 目录也要求不存在；已有 artifact、claim 或 work 不得覆盖或重试。
claim 不替代服务端的唯一请求纪律；根代理另负责一次 provider 提交和原任务查询。

每个模块必须在 AST 拓扑顺序内首次加载。
加载一个模块后，立即包装其观察边界，再允许下游 from-import。
只允许冻结家族内模块和明确的标准库 allowlist。
不注册生产包的公共模块别名；OracleBudget 在所有依赖中保持同一类身份。

## 4. 观察边界和计数语义

保留旧 35 个函数边界，新增 10 个 alltime 边界，共 45 个函数边界。
另外观察唯一 OracleBudget.__init__ 边界。
新增边界包括 query、decode、gate、field_values、coupled_values、wire、
load_case、read_fixture_bytes、save_query_pair 和 run_actual_saved_queries。
公共边界内部的标量算术不逐项包装；预算对象状态原样捕获。

observer 的原返回/原异常计数先于返回后的证据编码。
证据失败不能被登记成科学拒绝，也不能凭丢失后缀声称成功。
完整参数、返回、异常、budget 前后属性、嵌套关系和原 bytes 均使用原编码器。
bytes 使用可恢复 base64；整数/Fraction/float 维持原无损表示。
边界时间为嵌套时间，不可相加为独立计算时间。
未设置预算的字段可能为 null，不能解释成消耗 0。

| 边界 | 尝试 | 原返回 | 原异常 |
|---|---:|---:|---:|
| query_alltime_field_bytes | 40 | 15 | 25 |
| decode_alltime_query | 40 | 20 | 20 |
| alltime_gate | 18 | 16 | 2 |
| field_values / coupled_values / alltime_wire，各自 | 16 | 16 | 0 |
| load_case / prepare_field_bytes，各自 | 10 | 10 | 0 |
| read_fixture_bytes | 34 | 34 | 0 |
| save_query_pair | 3 | 3 | 0 |
| run_actual_saved_queries | 1 | 1 | 0 |
| shifted_gate | 17 | 16 | 1 |
| stable_exp_bounds | 53 | 52 | 1 |
| largest_remainder | 16 | 16 | 0 |
| encode_canonical | 16 | 15 | 1 |
| 旧 produce_field_bytes / query_field_bytes，各自 | 0 | 0 | 0 |

其余边界仍完整记录，但不编造未逐项手推的精确调用预期。
本表不构成实际通过记录；与实际不符时保留失败，禁止回改预期装作通过。

## 5. 固定九组与真实 I/O

九组依次覆盖单状态全时刻、移动中点协方差、t=0 原保存结果、
非零时刻独立 Bernoulli 界、二维带符号耦合、闭合 schema/时域/身份拒绝、
预算与非预算拒绝、完成场计算后晚序列化拒绝、实际查询文件消费。
各组 query 尝试数为 3、3、3、2、1、20、4、1、3。
第六组包括 17 个单字段变更、重复 JSON 键、非法 UTF8 和 None context。
第七组的低 work、低 temporary、错误 budget 类型及超任务 cap 都保留原异常。

外层先创建 actual_alltime_io，再设置 PFT_ALLTIME_ACTUAL_OUTPUT。
load_case 直接读取冻结 testdata 的 task、dataset、candidate；
34 次 read_fixture_bytes 包括这些原件和四份历史查询结果。
最终一组把三份新 query 与三份对应新 result 排他写入实际文件，
分别 flush、fsync 并原样读回；这些操作由已冻结 fixture 源执行。
这不是重新训练，也不复跑生成历史 candidate 的旧测试。
所有新增实际 I/O 文件进入最终归档。

## 6. 资源边界和失败

rendered 单文件为 230,558 B，低于 262,144 B 源码帽。
原 24 MiB 总 capture、8 MiB 单 capture、4 MiB 元数据、
10,000 次边界尝试、80,000 个事件、64 个 opaque 对象上限保持不变。
归档全部原输入加 manifest 上限 30 MiB，压缩归档上限 32 MiB。
source 成员上限 128 KiB，总解压上限 2 MiB，capsule 上限 1 MiB。

历史 dense 24 组记录为 11,602,587 B capture、1,005 次边界尝试。
这只提供既有运行背景；本轮 N≤2、d≤2、V≤3 及较少 exp/异常调用
使原上限看起来有余量，但本包没有证明最终捕获总字节的严格上界。
不以这一估计替代实际 cap：超限时保留原件、资格失败，不自动放宽或重跑。

模板不自行安装 CPU/RSS 硬限制；600 秒 provider wall 限制由执行服务设置。
报告记录单进程 wall、CPU、RSS、源码身份、I/O 与归档成本；
不能称作多机加速、模型质量、native PoN 验收或经济 credit。

每测试结束持久检查点，终态检查点随后落盘。
硬中断的未检查点后缀仍为 unknown，不根据已通过前缀推断全 suite。
结果要求九组全部完成、测试成功、source 未变、账本静止、
全部预声明计数匹配且 observer 无失败，才是 qualified_functional_result。

## 7. 本次准备过程与调用方式

第一次静态组包使用旧原文 base64 嵌入方式，被 256 KiB 源码帽拒绝。
这一失败发生于元数据 packager，未导入任何科学模块。
随后仅压缩 outer 嵌入文本；观察器、测试、数值模块、固定参数和预算未改。
完整 AST 和逐字回读均针对最终包；旧准备失败不登记为科学运行。

根代理审阅冻结后，在唯一受控工作目录执行：
`python run_alltime_field_once.py`。
此命令现在尚未执行。不可用导入模板、执行 test module 或单独调用 fixture 预跑。
若服务提交状态未知，应查询原请求；不得用新的启动重试猜测第一次是否运行。

