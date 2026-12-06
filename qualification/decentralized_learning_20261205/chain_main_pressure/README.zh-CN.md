# 原始 main 四秒确认失败：执行路径与资源归因

审计日：2026-12-05（America/New_York）。**原有 `CONFIRMATION_TARGET` 仍失败，未把失败改成通过，未改四秒截止时间、16 个压力线程、Host 限额或任何 runtime guard。** 本目录读取既有原始执行记录，没有启动新的 native campaign，也没有训练收益或性能提升结论。

## 可复算输入

原始 source 为 [`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)，tree 为 `4c554367bbbff5a8a7183b30eb37a7e321a561cb`。输入来自 [run 43729710156](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/43729710156) 的 x64 job `132859243670`、artifact `14167774072`。

完整 ZIP 为 10,290,039 bytes，SHA-256 为 `84ec49c1810177f7c7f2d96102a43a0116918ef4f26a9977975404e8f8d0e7c4`。其中确认报告 `from-zero-native/confirmation/report.json` 为 15,338,406 bytes，SHA-256 为 `8431147ae5fa7142492265391fc2548c2f3acb4ab143729ca875113471852ecf`。Host before/after 文件另有独立固定摘要，见 [readback.py](readback.py)。读取者先绑定完整 ZIP，再逐一校验所使用的完整 JSON；不执行 artifact 中的任何程序。

```sh
python qualification/decentralized_learning_20261205/chain_main_pressure/readback.py \
  --artifact /absolute/path/to/original-artifact.zip \
  --output /absolute/path/to/new-readback.json
```

本次输出为 [readback.json](readback.json)。它保留原始两个 phase、全部七次 honest Submit 的时钟、History 调用和重放的分项 CPU、Host checkpoint 数量、receiver 计量和完整 suite 的物理 Host counters。输出文件采用创建语义，不覆盖先前观察。

## 已确认的事实

两个 phase 使用同一组七个合法包。攻击前后不变量均成立；原记录中的 `same_packet_sequence_in_both_runs=true`、`invariant_target_met=true`、`finite_target_met=false` 原样保留。

| 原始 x64 观察 | 无攻击 baseline | 16 线程压力 |
|---|---:|---:|
| 最后一个 honest Submit 返回时刻 | 0.199388398 s | 1.373074504 s |
| 接受的 honest Submit | 7/7 | 7/7 |
| 独立完成的 History page 重放 | 7/7 | 2/7 |
| 四秒窗口内确认交易 | 1/1 | 0/1 |
| 确认延迟（从 business start 计） | 2.799224340 s | 未确认 |
| 独立 replay/confirmation 线程 CPU | 495.547151 ms | 150.117215 ms，工作未完成 |
| receiver mutation 总计量 CPU | 35.198018 ms | 251.911461 ms |
| 攻击 client 线程 CPU 总计 | 0 | 319.512847 ms |
| mutation CPU refusal | 0 | 0 |
| mutation 最终 debt | 0 | 0 |

压力 phase 的前两次 History 网络调用分别在 1.375672322 s 和 2.883658961 s 返回。之后独立 verifier 分别花费 1.342208742 s 和 1.097533440 s 完成各自的一页。第三次 History 于 3.981325699 s 开始，4.073326101 s 返回 `FRAME_DEADLINE`，未进入第三页独立重放。最后一次调用跨越原始截止时间，没有获得成功信用。

因此这份原始失败**不能描述成“七个合法提交完全被恶意提交饿死”**：七个提交已经成功，未闭合的是后续独立验证及确认路径。

## 哪一部分真正消耗资源

每个已完成包的 W1 replay 恰好执行 1,099 次完整 Host checkpoint。压力下两次 W1 的观察为：

| W1 replay | wall | 本调用线程 CPU | 嵌套 Host checkpoint CPU | checkpoint 数量 |
|---|---:|---:|---:|---:|
| page 1 | 699.267330 ms | 62.724798 ms | 59.790912 ms | 1,099 |
| page 2 | 999.740967 ms | 65.379020 ms | 62.314525 ms | 1,099 |

这些 Host CPU 已包含于 W1 CPU，W1 CPU 又包含于 page/import CPU；它们不能相加。第一页此外出现 400.271929 ms 的原始冷启动 CPU reservation wait；baseline 也存在该冷启动等待，不能单独解释攻击造成的差异。

原始测试在同一进程内启动 receiver、16 个攻击 client 线程和独立 verifier。Host before/after 记录将该进程绑定到同一个 `/trnmponpublic.slice/...service`。整个 parent 的限额为 `cpu.max=25000 100000`、burst 0、memory 2 GiB、swap 0、pids 256。由代码和实际成员关系可知，攻击生成端也消耗被测服务与独立验证端共享的 0.25 核物理额度。

完整 native suite 的前后读取间隔为 57.910288 s；parent CPU 增量为 13.853986 s；579 个 period 中 498 个发生 throttling，累计 `throttled_usec` 增量为 52.412739 s。该计数覆盖整个 suite，不只是这两个确认 phase。它不能被分配成某个 packet、某个线程或某个四秒窗口的精确延迟。

据此可作出的**有限推断**是：原 gate 同时测量网络请求压力和同机攻击产生器对共享 Host 额度的竞争；独立重放中大量 fresh Host syscalls 是已测得的主要线程 CPU 成本。尚未完成独立对照，不能将 wall 停顿完全归因于某一种 syscall、磁盘 I/O、内核调度或特定 receiver 队列。

也不能把 baseline 完整 CPU 加上另一个 phase 的攻击 CPU，称为四秒目标的数学不可能性证明：线程累计值在 join 后收集，部分调用跨过窗口，执行路径与 cache 状态不同，未来实现仍可优化，cgroup period 边界也影响可用量。这里没有建立未来实现的 CPU 下界。

## 已检查的实现与优化边界

审计的研究候选为 `36827a4cc7a36c8202de453a3b849f44d10e6f35`；它与原 main 在下面两个核心检查路径的语义相同。候选增加的 raw kernel CPU sidecar 是观察工具，不是已有失败的 source identity。

- [`public_v3_from_zero.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs) 的 `signed_confirmation_phase_with_builder`：所有线程共用原四秒 deadline，先提交七个包，再逐页进行独立 replay；没有 post-pressure drain 信用。
- [`history_import.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/36827a4cc7a36c8202de453a3b849f44d10e6f35/trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs) 的 `verify_history_work`：每个原生 W1 boundary 都执行当前 Host check；先前相邻且没有 intervening work 的重复检查已删除，当前普通路径不是两次检查。
- [`scalar_cpu.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/36827a4cc7a36c8202de453a3b849f44d10e6f35/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs) 的 `observe_with_control`：正常 checkpoint 一次资源检查；只有实际 CPU refill 等待还会执行下一次检查。
- [`host_kernel_parent.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/36827a4cc7a36c8202de453a3b849f44d10e6f35/trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs) 的 `checked_parent`：fresh boot text、fresh parent open/metadata、当前调用线程 cgroup、五个 fresh 限额文件及 EOF、最后路径 identity fence。五个文件已共享本次检查的 dirfd，并使用 stack buffer。父目录、限额对象替换和 FIFO/symlink/短读/错误次序控制仍然有意义。

跨 checkpoint 长期保留一个 FD 后只读取该 FD，会面临读取已替换的旧对象而遗漏当前 namespace 的风险；它不是可直接宣称等价的加速。若采用新的 FD 策略，必须证明当前路径与打开对象身份的连接、新鲜限额内容、线程成员关系和全部错误优先级仍成立，并实测总成本。此次没有找到可安全删除而足以闭合四秒目标的剩余重复检查。

## 后续闭合条件

1. 在候选的真实 committed source 上，做保持全部 fresh 检查、原始 packet、四秒 deadline、16 workers 和 Host ceiling 的实现优化；验证身份替换、限额变化、短读、EOF、取消和 deadline 负向控制。
2. 保留原 gate 的同时，增加独立诊断对照：把攻击产生器放到另一物理 Host，receiver 和 independent verifier 的各自资源边界明示；这只用于区分原因，不能替换或豁免原失败。
3. 用 candidate 的原始 native gate 重新观察成功/失败及完整证据。此前只能说“瓶颈范围缩小”，不能说 confirmation、公开网络公平性或 decentralized learning 已闭合。

该问题还独立于模型效用。一次完整 PoN/Host 验证、合法训练执行、有效 fee 支付或持有 checkpoint hash，都不能单独证明候选模型在独立任务上产生可归因的增益；useful-learning reward 仍不得由本次读取升级。
