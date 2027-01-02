# Stage1 首次观察器修复 v2：冻结方案

状态：新增观察器源码/规格，尚未导入目标模块、运行控制测试或原六组。
原 v1 首次结果保持失败与不完整；v2 是独立的新验证尝试，不重写 v1 成本或历史。

## 1. 已有实测动机与范围

父节点已完整取回原 v1 证据，作者未重跑原 job，也未重新解释缺失终态为零工作。
原 job 1a2d5a068c0-2493-d78；v1 runner 发布 commit 0eabe74e1a9880ab104e0b105a1cfcb37b4fe09e，
ROG 单次封装 commit 294ec13d5ab53c54ca4dbb12c2d748790b9649d1。

父节点提供的观测：

- cold 原 30 秒时限触发 TimeoutExpired，wall 30.220155122 秒，child CPU 0.060221 秒；
  cold COLD_RESULT 缺失，仅留 19 个事件。
- call_id 12 的 call_begin 到 value_serialized 间隔 12.862091858 秒，
  而序列化自计时仅 0.000103423 秒；
  value_serialized 到 value_persisted 间隔 15.247856555 秒，
  而捕获写入自计时仅 0.083384913 秒；紧随的实际 decode 仅 0.000402734 秒。
  这两个事件同步等待已解释约 28 秒，不能把该超时解释成数学 reader 不正确。
- worker 在 600.015943055 秒被 SIGKILL，rc=-9，最终 worker report 缺失；
  外层完整 supervisor wall 600.12595505 秒，OS child CPU 2.210511 秒，RSS 58036 KiB。
- 最终日志 test01 ERROR，test02/03/04 ok，test05 已进入但未完成，test06 未见；
  不能称六组通过。主 CALLS.jsonl 3,065,474 B / 4,163 事件，最后 assigned call_id 29229。
- 原 ZIP 1,508,086 B / 1,422 成员，SHA256
  cd2f00a63f410b5befeb07d74867602fbe44e9574a494f07c125025dda7e2e7e；
  外层 receipt 260,031 B，SHA256 f95529d6593cf60860f87923830447e6278d3c2678ade0390b39ed181e039a0b。

这些数据支持消除逐事件同步与每个 capture 的单文件同步写。
未将所有 600 秒都归因到某个未测系统调用，也未预报 v2 必定通过。

## 2. 完全保留的科学范围

原 Stage1 13 文件固定于 SOURCE_FREEZE SHA
31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491。
原六个 fixture/test 方法、原断言、API 输出、原 cold 程序与 30 秒 timeout/check/text/capture 参数全部不改。
worker wall 600 秒、CPU 360 秒、地址空间 2 GiB、单文件 32 MiB、输出预留 512 MiB 不改。
producer source pins、所有数值容差、预算拒绝、task/profile/family 与科学接受门不改。

原六组仍精确为：

1. test_01_evaluate_and_independent_cold_reader
2. test_02_global_raw_counts_and_exact_retention
3. test_03_contract_partition_parent_and_discriminants
4. test_04_false_local_normalization_and_false_counts
5. test_05_zero_weight_zero_mass_and_unobserved_column
6. test_06_rounding_budget_json_and_effect_separation

计划完整路径仍是 execute_task 8、verify_result 12（含 cold 1）、
responsibility_counts 14、merge_counts 7、update_from_counts 7、probability_outputs 8。
这些仍是计划约束，首次 v1 的实际 partial 工作另存，不能拿计划数补齐 v1。
辅助 observer unit controls 不由原六组 runner 自动运行，也不计作新的 PFT 数值任务。

## 3. 修改的观察存储

新增 stage1_run_storage.py，纯标准库。
所有原 full-mode API 的参数、返回、原异常、traceback、receipt、子进程 stdout/stderr 仍由原 codec 完整编码。
aggregate helper 的每次原调用仍累计 attempt/invocation/return/raise、调用边与时间；
原 hook catalog 与 full/aggregate 划分不改。

不再为每个事件 fsync，也不再为每个 capture 创建并 fsync 一个小文件。
event 与 capture 合并进入 trace/000001.jsonl 等有序流，每行有唯一 trace_sequence 和 record_type。
capture 内容仍包含 call_id、function、suffix、完整 value。
value_staged 事件引用 stream 路径、文件 offset、global offset、字节数、record SHA 与 payload SHA。
value_staged 只表示观察数据已被接受/缓冲，不宣称此刻已同步持久化。

单个内存批缓冲最多 1 MiB。
缓冲压力仅写入 OS，不 fsync；超过缓冲但在原 8 MiB capture 限制内的记录直接写流，不同步。
单 segment 最多 16 MiB，始终低于不变的 32 MiB 文件限制；
按完整记录边界换 segment，最多 64 个打开的 segment，换段本身不 fsync。
整体 trace 不超过原 256 MiB managed budget，checkpoint control bytes 仍计入同一预算。
event payload 上限 512 KiB、capture payload 上限原 8 MiB；trace record 上限 1,000,000。
事件/值本身没有抽样、截断或丢弃；超出观察预算必须失败并保留原工作状态。

encode 后的原始返回/异常事件先入有界内存账本，再做结果捕获、安装后置观察器。
因此编码失败不会把 original_returns 或 original_raises 清零。
与 v1 不同，本层明确放弃“每个原 API 完成事件立即 fsync”的承诺；
未到 checkpoint 的工作在硬终止后可能没有完整持久证据。

## 4. 固定 checkpoint 与崩溃边界

主 worker 的 checkpoint 固定为 observers-ready、每个原 test 的 stopTest、process-finalization。
cold 仅 process-finalization 一次，原 30 秒窗口不增加。
不按 API 调用或 capture 次数触发 fsync，不引入计时器后台线程。
普通缓冲压力与 segment rollover 都不触发同步。

checkpoint 顺序：

1. 在 trace 中记录 checkpoint 请求及完整 counts、call edges、active calls、assigned call IDs。
2. 写完 pending buffer，对本 checkpoint 之后有新增字节的 segment 各 fsync 一次。
3. exclusive-create 一个 checkpoints/000001.json 等 marker 并 fsync。
   marker 绑定逻辑 prefix 的 sequence/字节数/SHA、各 segment prefix、当时 aggregate 状态。
4. 正常 close 不重复 fsync 未变化的 trace；关闭后逐段 readback，
   核对连续 sequence、event/capture 总数、字节数与实际 prefix SHA。

同步完成表示 OS 文件 fsync 返回；不是硬件持久性或掉电存活认证。
如果 marker 缺失、末尾记录不完整或终态缺失：
上一个成功 checkpoint 之后的 suffix 标 unknown-not-zero。
文件中可读的额外记录可以作为保留的 partial 观测，但不能据缺项声称后续调用数为零。

终态 passed 必须同时满足原六组断言/计划实际调用数量/cold 完整、
无 audit fault/incomplete call，以及完整正常 trace readback 成功。
partial append、超过记录预算、结果编码失败、marker 失败或 readback 失败都不产生 passed。
若写入返回不确定，标记 partial_append_possible，禁止把同一不确定批重新 append；
不通过重复数值任务补证据。故障路径保留 EMERGENCY 与原计数。

## 5. 成本记账

原函数时间继续包含其调用的嵌套观察器成本，排除自己的返回值编码。
checkpoint 在原 test 的外层，不伪装为数学算子的计算收益。
单列 event encoding、trace append、trace fsync、checkpoint marker persistence、
terminal trace readback、value serialization、capture staging、原 suite/cold 全部 wall/CPU。
主进程、子进程 OS 计数与嵌套 API 时间不重复相加。

正常 cold 只有一个 trace segment 时，仅最终 checkpoint 同步该流一次；
它还有原控制文件的写入和最终 receipt，不能预报总 wall <30 秒。
主 worker 仍受原 600 秒上限约束；任何未来失败仍按实际完成度保存。
v2 不对比不同环境的裸数字推导收益，也不把 v1 的 600 秒已发生成本删除。

## 6. 尚未执行的观察器控制

test_stage1_buffered_observer_v2.py 是独立的 6 组非数值控制，不自动加入原六组：

1. synthetic return/raise 的完整参数/返回/异常轨迹；逐事件没有 fsync，
   checkpoint 和 finalization 才产生同步调用。
2. checkpoint 后已完成调用但未 checkpoint 的 suffix 保持 unknown，旧 marker 不虚记这些调用为零。
3. 固定 buffer pressure 写 OS 但不同步；超记录预算拒绝。
4. 原函数已经返回但返回值不可编码时，保留原 invocation/return，不能改为 original_raises。
5. 在单独 unit process 暂时降低观察 segment 阈值验证换段；
   另验证 trace 字节变化会拒绝完整终态。
   该低阈值不进入原六组的冻结 IO profile，也没有扩大科学预算。

6. arguments 无法编码时，本地 invoked 标志确认原函数未进入：attempt=1、invocation=0、
   blocked_before_original=1、evidence_failure=1，已知阻断项从 active 移除，完整 audit fault 仍保留。
   原本位于 wrapper 前段的调用预算/已有故障拒绝继续只记一次 blocked，不重复增加。

这些 unit controls mock os.fsync（部分还捕获 os.write），只验证调用位置/账本语义。
它们不是物理持久性实验，也不是原 six-group 运行或新的 producer 成果。
目前未执行，不能称 6/6 通过。
如根节点决定运行，控制测试成本应另列；随后原六组仍只按新版本的明确计划执行一次。

## 7. 发布与未来命令

新增目录 research/pft-probability-stage1-runner-v2，与 v1 并存；
run_stage1_once.py / cold / audit 使用 v2 schema，support 文件逐字复用 v1。
追加 SOURCE_FREEZE 固定完整源码、规格、IO profile 与原科学输入 pins。
作者不推进 branch、不执行原 job、原 suite、unit controls 或新模型。

未来原六组命令仍由根节点审阅后决定：

python -I -B <v2>/run_stage1_once.py --stage1-root <原固定根目录> --base-module <原base源码> --probability-module <原概率源码> --output <源目录外全新目录> --freeze-sha256 <v2追加freezeSHA>

不改变版本约束：Linux/Python>=3.9；实际 NumPy/SciPy 版本在 producer receipt 记录。
v1 观察到的 ROG 环境为 Python3.14.4、NumPy2.3.5、SciPy1.16.3，但本次没有新运行。
原 v1 ZIP 与回执继续作为独立失败证据保留。

## 静态审阅修订 1

根节点在首次执行前发现并要求修复 pre-invocation 记账缺口：
full call_begin / capture(arguments) 的 AuditFault 原先未增加 blocked_before_original，且保留已知未进入项为 active。
现用单调用 invoked 标志区分，保留原 fault/evidence failure，仅修正已知未调用状态；不改变任何原函数调用参数或数值逻辑。
新增独立 control06，未执行。被替代的未执行 v2 freeze 为 ffc43b72d4b0f0350398d7191939bdd174fd4ca813321116065005ccdcd20831，原包继续保留。
