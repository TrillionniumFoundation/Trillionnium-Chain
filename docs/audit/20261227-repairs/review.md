# 四文件独立修复审查

## 结论与范围

结论：APPROVE，限于以下三项局部修复。未发现需要阻止冻结的新缺陷。

审查公开基线：7036395693dc3d8512d6fe15b41281c0254c8afe。
审查对象为 trnm-control-plane 和 trnm-oracle 各自的 src/lib.rs 与 README.md。
审查遵循仓库 AGENTS.md；未修改仓库、重新编译 crate、运行完整 CI 或推送。

本报告来自独立代码审查、Python 大整数差分以及对已有测试收据的核查。
Python 差分是源码算法的 Python 转写与无限精度参考计算比较，不是编译执行 Rust。
本结论不表示项目共识、PoN、模型训练有效性、生产运行或全部 blocker 已被验证。

## Oracle 大整数偏差

位置：trillionnium/crates/trnm-oracle/src/lib.rs，350 行起。

相同值和零基线规则保持不变。完整绝对差可由 u128 表示。
difference 大于等于 denominator 时直接截顶，符合精确比例再截顶的定义。
checked-multiply 成功且 difference 小于 denominator 时，商严格小于 10000，
转换成 u32 安全。

二分回退使用 difference 大于等于 ceil(denominator × candidate / 10000)
判定 candidate 是否可行，与最终整数向下取整的定义等价。
分解分母后，完整阈值不超过 denominator，而 denominator 不超过 2^127；
中间乘积和最终加法均可表示。上中位数保证每轮严格缩小搜索区间，
执行 candidate - 1 时 candidate 至少为 1。至多进行 14 次比较。
原有非零阈值相等即拒绝、零阈值处理和整数舍入规则保留。

独立差分共 831198 例，其中 367572 例进入溢出回退，零差异，
回退最多 14 次比较。覆盖 6 个大分母的全部基点阈值与阈值前后一个整数，
包括不能整除 10000 的分母、i128 两端、[-200,200] 全组合、
固定种子 20261227 的 100000 组随机输入。

保留的修复前 Rust 日志实际记录两个断言失败：
2 对预期 10000，以及 4 对预期 499。
新增测试既验证数值，也验证 validate_snapshot 的策略拒绝结果。

## Oracle 聚合计数

位置：同一源码的 400、439、562、571、586 行。

逐个核查了 Observation、Metrics、Report 的转发方法、样本守恒、
错误标签分类、unclassified failure 例外和 bridge_contract_consistent。
所有影响一致性结论的总和均使用精确 u64 计算。
四个 u32 字段的最大总和是 17179869180，远小于 u64 上限。
公开 u32 方法仅用于饱和显示，转换前截顶。
没有发现把饱和显示值作为内部样本守恒依据的剩余调用路径。

工作树搜索及固定 HEAD 的 git grep 未发现这些方法在其他 Rust 文件中的调用点。
新增测试覆盖 release 绕回伪一致、绕回到零进入 unclassified 例外、
饱和结果恰好等于 u32::MAX 样本数的伪一致，并保留合法最大计数的正向测试。

读取并核对了 8 组既有 receipt/log 的摘要一致性：
修复前 debug 输出 bridge_contract_consistent=PANIC；
修复前 release 输出 true；修复后 debug/release 均输出 false。
最终源码对应的 oracle 测试收据为 129 passed，
严格 Clippy 和格式检查收据均成功。
修复前探针退出码为 0 是因为 harness 捕获 panic，不能记为测试通过。
这些是对已有收据的独立核查，本次审查没有重跑 crate。

## Observer 容量限制

位置：trillionnium/crates/trnm-control-plane/src/lib.rs，160 行起。

容量判断位于未知模块检查、输入校验和既有键重放/替换判断之后。
第 4096 条可插入，第 4097 个新键拒绝；满额后的完全相同重放成功，
替换事实保留 MeasurementSubstitution，未知模块和非法输入保留原错误。
不驱逐旧记录，不因 descriptor generation 更新重置容量。
不同模块共享注册表上限，相同 workload digest 在不同模块仍为不同键。
新增测试覆盖以上条件，并在拒绝后比较完整 map，验证无状态副作用。

## 必须保留的兼容性与工程限定

1. 新增 MeasurementCapacity = 27 保留旧 discriminant，
   但 ControlPlaneErrorV0 没有 non_exhaustive 标记。
   外部使用 exhaustive match 的 Rust 调用者需要新增分支，存在源码兼容变化。
   当前 crate 是 0.1.0、publish=false，仓库内未发现对应外部匹配点。
   不能声称对所有外部调用者完全源码兼容。

2. 4096 条上限解决无界记录增长，但长期 retention、归档、轮换或退役策略
   尚未实现。满额后新 workload 会持续被拒绝。
   不应为腾出位置而静默清空、驱逐事实或重置注册表历史。

3. measurement 未新增 descriptor generation 绑定，这是保留的既有 V0 语义，
   README 已如实说明。不能把容量修复表述为解决了 generation 归属问题。

4. 公共计数字段、序列化结构和 u32 返回类型保留；
   溢出情况下的返回从 panic/绕回改为饱和显示，是明确的语义修复。
   显示值不能作为外部调用者的精确守恒证明。

5. 独立差分不代替 Rust 编译器行为验证、全仓库测试或端到端产品验收。
   本次 approve 仅覆盖审查的四个文件和三个修复。

## 冻结时文件摘要

| 文件 | SHA-256 |
| --- | --- |
| trillionnium/crates/trnm-control-plane/src/lib.rs | 7eb523f68256a54b36db4cb940b3bcab876c151c70fb578ef8799062ed5abd35 |
| trillionnium/crates/trnm-control-plane/README.md | 5bfb9fc5eeb2142034dfb19b675855c0732d2e68c34ebf4188939a1d2c7eaeca |
| trillionnium/crates/trnm-oracle/src/lib.rs | b4cdddacafbff73da34ec447b8f40dbaa10569e9d2797a0270ee52d468cf0148 |
| trillionnium/crates/trnm-oracle/README.md | f574120f623fbae7e9bba3584d01fb31e0d104e4a5a465580de149e0d9edcbac |

## 复现

在本目录运行：

    python3 -B deviation_bps_differential.py --parameters parameters.json --output result-reproduced.json

可选增加 --oracle-source 指向审查的 oracle lib.rs；
脚本只核对源码 SHA-256，不执行源码。
结果记录脚本、参数和被审查源码摘要，随机种子及各组例数。
使用 Python 3 标准库即可，全部运算为普通整数算术，无外部依赖。
