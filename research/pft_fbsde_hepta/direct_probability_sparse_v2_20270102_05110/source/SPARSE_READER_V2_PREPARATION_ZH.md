# Sparse v2 独立 reader：静态准备记录

## 已完成

- 新建独立 direct_probability_sparse_reader_v2，共 7 个核心模块、1 个 init、1 个手写 fixture 模块和1个测试模块。
- 以 wire 49587827c01c1378a2a3e668d03557465036a1df 为合同，独立实现 bytes grammar、完整词表校验、原数据碰撞/支持/KKT、实际 Gaussian 来源和保存风险验收。
- 无 producer KKT、Neumann、LR、posterior 或 codec 导入。
- 原样复用共同 Budget、严格 rational log/exp 和两个 init；共享身份见 SOURCE_FREEZE.json。
- 本地只进行了文本物化、AST、行数和源字节 SHA/Git 对象一致性检查。
- 全部科学源码导入=0，科学函数调用=0，fixture执行=0，测试执行=0，模型拟合=0，Git ref 更新=0。
- 单个新源码最多215行；没有 __future__ import。
- 源码全部 functions.store 与不可变 Git 对象保全；Git fetch 逐字比对已执行。
- 静态回执中的 Python 版本只是准备环境，不冒称未来首次执行环境。

## 同行审阅

producer/query 作者已全文静读10个源文件，报告固定在 Chain blob
14cf368113dc7939774cf1592bce462da272c41d。
该报告准确列明原主入口 b118e173…、原 rebuild 8fc42969… 的 SHA。
其后仅两项小修订：给派生 scale/Delta^2 加8192-bit artifact guard；
报告增加 margin、e_suff_is_plan_only、planned_risk_upper 三字段。
两份新对象分别为 ee78d96d43499c27687bc62fe791145636775a5a、
3fefb87d56caa684e1aa484257fb27880a23c4f9。
最终差分审阅以独立回执为准，不能声称旧报告已经读取新的SHA。
其他8个源文件字节没有改变；fixtures、测试预期和数学接受门没有改变。

## 原定首次检查

测试类是 SparseIndependentReaderTests，严格按 FROZEN_TEST_ORDER 七项。
15次公共 verify_sparse_field_bytes 尝试：
4次预期返回（3 accepted、1 inconclusive），11次预期分类拒绝。
这是执行前手工计数，不是运行通过事实。
嵌套调用及所有预算实际尝试必须按未来真实运行记录，不能填预期数字当实测。
不得导入包后额外调用 fixture 预热、试跑或根据结果调参。

完整 suite 的不同 vocabulary bytes 为5种：
标准V8、标准V2、V8缺项、V8非规范base64、4194305个空格。
最大单个负例4MiB+1；推荐外层对象表完整保存每个不同bytes一次并记录引用。
不能仅以hash替换原件。底层通用decode返回完整dict，若包裹需单独计入输出预算。
顶层 parse_inputs、vocabulary解析报告、reader报告不返回完整词表entries。

## 关键含义

accepted 是绑定原始 states/labels/weights、完整词表、实际保存场的严格风险上界<=epsilon。
它不认证原始数据外部真实性、encoder/tokenizer行为、Neumann执行历史或native/经济资格。
inconclusive 不是成功停点；预算拒绝不是收敛。
actual A 并不被冒称为 ideal Gaussian：来源误差从原状态严格重算。
有符号log风险使用原标签 p*，不以Q_tau二次KL替代。
lower_bound_on_computed_comparison 不是真实模型风险下界。
reader 不做磁盘I/O；外层必须另记录真实原字节落盘/读回。
固定 log_terms=32、temporary_bits<=65536；允许数学上合法的候选在此profile中被拒绝。
