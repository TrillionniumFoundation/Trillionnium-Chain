# 严格 reference NLL 六组首次执行规范

执行前冻结；只执行已冻结的新增NLL六组，不运行原Stage1六组，不修改科学源码。
NLL source freeze：eb026077d18342cf988bcdd0a9651c8da423d1327795cfe1ca275c22418d98ba。
完整NLL源已发布于Chain d3caf2eb39e1e09df8f710f568c1a792fd548788。

## 固定执行

单个fresh worker运行一次；无自动重试、调参、提高精度、修改门槛、追加质量实验。
worker墙钟600秒，CPU soft/hard 360/365秒，address space 2GiB，单文件32MiB。
原cold程序、argv语义、30秒timeout不变；父进程保存原程序、七个已知输入文件和完整返回。
全部为冻结synthetic fixtures，不读取真实新标签或holdout。
开始和结束核对全部源码；完整OS child CPU和进程wall计入导入、计算、拒绝及持久化。
嵌套inclusive耗时不能再次相加。

## 观察范围

原字节复用已通过的Stage1 v2观察器：
stage1_run_audit.py SHA256 16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3；
stage1_run_storage.py SHA256 7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f。
不改100000 observed calls、256MiB evidence、8MiB capture、1MiB buffer、16MiB segment预算。
就绪、每个测试结束、最终结束均同步检查点；硬中断后未同步后缀为unknown。

完整输入/返回/异常只观察：
accept_conditional_nll、acceptance_from_bound、reference_count_error、evaluate_bound、LogBounds.enclose；
producer入口execute_task；private reader validate_task/verify_result；公共log_interval；cold外层。
Exact.check与private unpack为aggregate；其他helper未逐调用插桩不表示没有发生工作。
private modules加载后只加透明wrapper，不替换输入、算法、数值预算或返回。
log engine导入时已执行32项log(2)初始化，早于hook，由完整import阶段与进程成本记录。

cold内部不加wrapper；完整原代码、输入、stdout报告、父进程OS观察全部保存。
cold内部计数来自固定源报告，不描述为外部逐调用trace。
aliases由原层清理，外层hooks最终恢复。

## 固定预期

原新增六组：来源与非增、恒等/充分界失败、零权重/Evaluate、伪造counts/顺序、
非单位row mass近零区间、预算/源身份/独立cold读取。
9个producer任务：8 Update、1 Evaluate。
主进程NLL API有13次调用尝试：12次返回报告、1次额外参数TypeError；
另有1次cold调用返回certified。总14次请求包括未进入函数体的签名拒绝。
必须6/6通过，无skip/expected failure，计划调用与cold完成一致。
指定拒绝/未判定是正确预期，不只数certified状态。

已完成原函数先计数，后序列化失败单列证据错误。
既有observer controls仅复用于相同源字节；新runner科学suite尚未执行。

## 保存与性质

保存源码名单、test log、trace/capture、检查点、cold输入/报告、worker/supervisor及外层回执。
不完整、证据错误、源码变化与超时均保留，不能以重跑覆盖。
新增层使用实际Stage1 binary64 gates的精确有理解释，不能替换为理想Gaussian exp声明。
没有model quality、consumer、payment、native adoption或consensus credit。
