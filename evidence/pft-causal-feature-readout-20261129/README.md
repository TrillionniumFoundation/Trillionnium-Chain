# 原 HCSN 因果特征 → 原 native selected readout

本记录关闭一个具体历史工程缺口：从原任务生成程序和原 selected 父模型重执行因果前向，将本次实际产出的 192×41 特征送入原 Chain adoption owner，再由独立冷进程执行 predict_selected_pft。范围是 n8-s17011 的原合成来源训练任务，候选 bytes 与原归一化/时间身份不变。

## 原件和实际 producer

原 desktop 保留 closure-v1 和 programs-v1 的 checkpoint、协议、SEAL、训练记录、训练/开发缓存与五个历史 relation head。原运行时位于 /home/qian-qi/hcsn-e901-torch280-cpu-runtime-20261112/bin/python：CPython3.12.3、NumPy2.5.4、Torch2.8.0+cpu、CPU、1thread，逐项等于原协议。首次系统 Python 只读探测没有 Torch；随后定位原环境，没有把 ROG 的新环境当作等价。

实际 runner 从 29 项逐文件核验的原源码副本导入。原 baselines_run.load、programs.validate_protocol、programs.validate_prepared、baselines_run.load_parent 全部执行。25项原 HCSN 实现 pin 和3项原 PFT ring pin 保持；当前 ring 源码不匹配旧 pin，因此取回已有历史归档内原 c369… 文件，未改原守卫。

原 make_pair_data(train,p) 用原 SeedSequence([20261125, source, lane]) 重建两路输入，train digest 在前向之前即与原 PREPARED 一致。原 selected_step448、terminal updates512 checkpoint 随后执行2路×192条×12ticks，chunk16，按原 initial_margin 初始化并取 feature[-1]。没有时间重采样、没有新训练、没有构造dev或final-test输入。原prepared守卫会核既有dev缓存和已封存head，未执行其训练或测试。

两路192×20 float32最终特征、两路12×192×2 logits、labels/source全部逐字节一致。重新生成的TRAIN_FEATURES.npz整体恢复原a78c…SHA。原ring.design后41项RMS scale每bit相同；192×41 FP64归一化输入与原四shards顺序和字节完全相同。父模型前后tensor digest不变。

## 消费本次实际产物

既有 prepare_bundle.py 增加成对的可选 --causal-replay 与 --causal-replay-result-sha256 参数；未提供时保留原缓存路径。新路径核外部结果pin、生成文件SHA、作用域、原parent/feature/norm/time身份、dtype/shape/每个字节，然后用本次NATIVE_INPUT.npz加载的实际数组生成native packet和数值参考。原shards仅作对照。新的source/request绑定本次实际raw inputs、执行时间语义、源码receipt和producer结果。

ROG使用此前实际验证的原native二进制，仅向本次私有目录复制，不改旧binary或旧state，不重编译。错误producer RESULT pin被明确拒绝，未生成可消费feature packet/expectations，也未调用owner。正确输入先由原Owner初始化，再由新冷进程持外部保留的recovery floor重开并执行selected readout。

Producer PID1235242，2026-11-29 00:20:52–00:21:07 UTC（外层启动至退出）；native init PID2942240，cold PID2942243，00:26:11 UTC，两者exit0。原deadline checks772次，revision/generation均1。

576个输出与trnm.pft.binary64-rounded-products-exact-sum-rne.v1逐位一致，输出SHA16e2be9c…。NumPy BLAS仍501低位不同，最大8.881784197001252e-16，0符号决策差异；两个数值profile没有混同。

原native示例继续报告feature_program_executed=false，因为消费者本身没有运行父模型。组合记录单独报告causal_feature_program_executed_on_desktop=true，支持来自实际producer命令和封存原件。单次前向时钟不是训练加速比，不能说明backbone BP已被取代。

## 完整证据

- KEY_IDENTITIES.json：完整parent/candidate/raw-input/cache/features/norm/time/request/result摘要与三个PID。
- OBSERVATION.json：实际命令、source/runtime守卫、producer/consumer结果、残余边界。
- SOURCE_RECEIPT.json：29项实际源和来源。
- replay_original_features.py、run_causal_native.py：实际执行的原始runner字节。
- causal-feature-evidence-v1.tar.gz：489957B，SHA f12a40f396c0232f9fbab7551dc35d25d0e2753dc062fa0b9a8a7c158c6860ea，含66项源码/原件/实际producer产物。
- causal-native-observation-v1.tar.gz：971024B，SHA ed959534d18a8b92a27e4de3f29c4d877db9cae969678b8c7dda9136fabafd1d，含完整实际输入、命令输出、错pin诊断、bundle和新owner state。

原PROTOCOL保留原绝对parents_root和原源码身份，重放仍需原守卫实际可访问这些对象；不存在把任意替代路径/环境当作原件的fallback。

## 集成校验

原 current reader 实读 2647 个声明路径并保持 HOLD；18 current、8 CPQ、33 hash、51 root、60 composition、35 joint 共205项原控制通过。Joint首次因稀疏副本缺少一份原合同文档而失败，按原Git对象恢复后通过，原失败仍保留。原native inventory检查通过；旧builder与新增参数未启用的新builder实跑后，17份输出文件逐字节一致。[INTEGRATION_OBSERVATIONS.json](INTEGRATION_OBSERVATIONS.json)保留完整命令、输出、恢复身份及独立审查。此段没有扩大运行时、数学或生产资格。

## 资格边界

这是一个历史父模型和原合成来源任务的真实工程闭包。RESULT是可复核的实验receipt，不是密码学执行证明。尚未证明live-user轨迹采集/同意、跨用户训练效果、任意大模型feature兼容、完整生产runtime、认证分布式执行、FinalUse和奖励。新的foundation model、自动Neural Circuit组织与普遍替代backbone BP也没有由此成立。所有相关资格仍false。
