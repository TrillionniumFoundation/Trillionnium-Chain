# Direct probability 24 组首次执行：独立静态复核

## 范围与结论

已全文读取 observer 新旧版、统一 template、prepare helper、plan/root freeze/metadata，
render helper、README，以及来源 ZIP 中三份 root 新源码。
35 份既有科学源码本轮核对冻结字节身份；数学审阅沿用各组件既有记录。
没有导入目标模块，没有运行 observer、runner、科学 API、fixture 或测试，
没有修改原件、提交云任务或移动 Git ref。

未发现冻结输入中的实质阻塞。该结论不预报首次执行通过。

| 对象 | SHA256 |
|---|---|
| 旧 observer | 43c479f8d3ac21c4af2a56c31b0414810127dd465c7eb1f5e3678806ac742a61 |
| 新 observer | 6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d |
| template | 35e4ad9baec7dfa110789d906d57add003b0265c89397c41a50ba135ac5ab3a0 |
| execution plan | 2c4cb91e54d90ba3fee93240e7b6fc783b7b414a6c24273d1bf444bbdbf47887 |
| root freeze | bd7408b7923669929782c7c01514b1d70cb27fcc088e65cd3ea7e779b3cec358 |
| prepare helper | b46def1aa95f24903a8fac58a4994f8993cfa247a837609ef1f0340bcb996bcc |
| rendered runner | a4bca7e5f323a21838b002ae1c0ddf552bdf13e895076dc8dc8ff8cc3a6a7e21 |
| 来源 ZIP | 3c80f543fdece2c447557781bc36d832720b627efa7f17fb63d41631624db84c |
| render helper | 2a54307779a38da150a573ae49f0abe008478ce4a7468a6ba67cc77fe91a9179 |
| README | bd9ded9d4bfc8b30582e36dfeaefc821b9df5c120c79ed79a8ad59ae58594b87 |

template/rendered 各 392 行；新 observer 380 行；prepare 128 行；render helper 58 行。
rendered 为 212062 B，来源 ZIP 为 85814 B。
五项实际嵌入 bytes 均与原件一致；由 template 替换 marker 重建 rendered 也逐字一致。
外部 preparation receipt 的 rendered SHA/长度匹配实际文件。
这些操作仅解码、AST 和文件身份检查，没有执行两个 render/prepare helper。

## plain object、别名与异常

新增分支只处理 exact type(value) is object，最多登记 64 项。
object 子类不会因此放行；其他类型沿用原明确的 Enum/dataclass/Budget 等分支。
未知且原不支持的类型仍抛 EvidenceFailure，没有任意 repr 降级。

opaque_objects 强引用保住完整 observer 生命周期，防止对象回收后 id 复用。
相同对象在各 capture 中保持同一个 opaque ID，不同对象仍可区分。
它只记录本进程身份，不是跨进程对象重建或授权证明。

wrapper 在实际 inference_types 加载后立即登记它的真实 _CONTEXT_SEAL，
写入完整模块名的 named binding，随后才向下游暴露模块。没有另造 seal。
budget=object() 的前后参数现在均能捕获，原 require_budget 异常仍可实际交付。

观察预算耗尽仍会明确毒化资格。pre-original 失败记阻断；
post-return 失败记观察器替换返回；原函数已经抛错时仍 bare raise 原异常，
after-raise 捕获失败只登记证据失败，不偷换原异常。

## 六 package 的加载

来源 ZIP 的 45 个成员与 manifest 44 个原件逐项匹配 bytes/行数/SHA。
38 份 Python 只做 AST；其中 35 份与三组件冻结原件一致，另 3 份为 root 新增。

模块仅装入 private prefix；冻结 import 只返回已经加载并包装完的依赖。
没有给 canonical 科学 package 名安装外部 alias。
OracleBudget 类本身不替换，只包 __init__，因此多包 exact-type 检查保持同一身份。
公共函数当前模块定义后立即包装，随后才允许 downstream from-import。
实际 seal 也在其模块对下游可见之前登记。

## 24 组、IO 与计数

固定顺序为 producer 6、reader 8、inference 6、root 训练集成 3、root 保存后查询 1。
逐项检查方法名和声明顺序，没有自动发现新测试或重试失败用例。

输出环境变量在模块加载后、首组测试前设置。
两份 root IO 源都在调用时读取环境变量，没有 import 时提前缓存路径。
前三个 root 组各真实保存并读回 task/dataset/candidate；
最后一组只读先前 tight-two-hard 三份原件，prepare 一次，
对训练状态外 1/2、1/4、2 查询并分别保存 query/result。
总计 15 次 create/flush/fsync/readback 加后来三份训练文件读取，没有训练重放。
实际 IO 由 root 记录，原 reader/inference 的未自行磁盘读取标志保持原值。

以下仅为静态路径预测：

| 边界 | 尝试 | 原返回 | 原异常 |
|---|---:|---:|---:|
| produce_field_bytes | 20 | 7 | 13 |
| verify_field_bytes | 45 | 17 | 28 |
| prepare_field_bytes | 10 | 9 | 1 |
| query_field_bytes | 25 | 9 | 16 |
| decode_query_bytes | 25 | 13 | 12 |
| shifted_gate | 12 | 10 | 2 |
| semantic_probabilities | 10 | 10 | 0 |
| stable_exp_bounds | 103 | 102 | 1 |
| largest_remainder | 38 | 38 | 0 |
| encode_canonical | 18 | 16 | 2 |
| neumann_integer_matrix | 9 | 9 | 0 |
| save_read_bytes | 15 | 15 | 0 |

reader 计数为 32+9+3+1=45；exp 为 14+22+39+9+9+4+6=103。
拒绝不算成功学习；不符预测时不能给 qualified_functional_result。

## 唯一执行、故障和成本

claim 为 create-only 并 fsync，作用域明确为同一 persistent cwd 加唯一 provider 请求；
不是跨独立主机的全局防重。已有 claim/artifact 或 namespace 会拒绝，无自动科学 retry。

逐组 checkpoint 保留原参数、返回、异常与 subtest 失败。
观察失败停止后续 suite；未完成、fatal、活动调用或证据失败均使后缀 unknown。
source_before 的 5 个 root 原件加 45 个来源成员，对应预定 source_after 50 项。
source 身份、静止态关系、主计数检查均参与终态资格。归档失败也保留已写原件。

run() 时间覆盖 observer/science 加载和已命名阶段；
排除解释器启动、顶层 stdlib 导入及 provider 调度/传输。
600 秒为外部 provider 声明，脚本未安装本地 CPU/RSS 硬限，报告明确披露。
嵌套 boundary 时间和累计 budget 快照不得相加冒充总体成本。

render_frozen_runner.py 只核四件来源、唯一 marker、AST 和 create-only 输出，
不导入科学 package 或运行 suite。它与已核 rendered 的重建规则一致。
README 的总体范围与实际代码一致。发布前建议两处语气更准确：
“最后四组完成……”改为“最后四组预定验证……”；
身份槽“只用于……”改为“本次预定用于……”。
这属于首次执行前的表述澄清，不改变四件冻结输入或数值协议。

## 后续依据

根节点负责唯一首次提交、原 job 回查、原件取回和运行后独立核验。
本报告不预测实际预算、耗时、provider 成败或 24 组会通过。
没有模型质量、encoder 训练、泛化、native PoN、支付或共识资格结论。
