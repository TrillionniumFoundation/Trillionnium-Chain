# Chain 取消与关闭的持久容量准入

## 问题与限定目标

固定基线是 `7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f`，叠加独立 G4 trial bridge 的 V2 Python 修订。原 owner 的 `completion_slots` 保留逻辑操作次数，但每次仍需在 512 MiB / 16,384 文件上限内写入不可变事件和完整状态。失败 CAS 的对象、断开的临时写入和历史请求均占空间；逻辑 slot 不能保证终止所需文件能够写入。

本增量只承诺一个窄的、由当前 owner 显式选择的路径：对本实现新准入的当前状态，先取消 pending trial，再关闭 study；没有 pending 时只关闭 study。全部路径对象在主操作 native CAS 之前已经 durable。它不保证任意未来 finish 的评价行、计量或结果都能写入，不解决全请求字典造成的累计二次存储增长，也不保证物理磁盘、native journal 或外部恢复保管人的可用性。

## 接线

`checkpoint_owner.py` 保留原 `TrialOwner` 和唯一 native checkpoint owner：

1. `_plan` 只用已读取的状态和完整请求计算原事件、状态和原 672 字节 checkpoint；不写对象，不推进 native head。使用既有 `checkpoint_bytes`，没有新格式或新 native CAS。
2. `_completion_plans` 用主操作的已知后继状态构造零、一或两个确定请求。pending 对应 `abort(reason="cancelled")`，随后 `close_study`。请求 ID 与控制意图 evidence root 绑定当前政策和对应前驱 head。它们仅是 owner 的拟议取消意图，不是假称执行失败、撤回、评价成功或已经提交的历史事实。
3. `apply` 先物化主操作以及整条取消/关闭路径，逐个调用原 `ImmutableObjects.put` 和原状态核验；所有成功后才调用原 native `compare_and_advance`。既有只读历史请求 replay 的返回语义不变。
4. `reserved_completion(expected_checkpoint)` 重新读取实际 head，核完整 expected，检查整条路径的全部对象已经存在且字节一致，再返回确定请求。缺失对象拒绝，不补写、不回收、不初始化新政策。
5. `complete_reserved(expected_checkpoint)` 是调用方显式选择后执行一跳的便利接口。pending 先真实提交 Aborted；下一次以实际新 head 调用才关闭 study。每一步仍走同一 `apply`、真实 CAS 和真实 readback。调用方可保留 `reserved_completion` 返回的原请求，在丢失 ACK 后按原规则精确重试；不能用另一个 ID 代替该重试。

旧 `close_study` 在 transition 内直接写 terminal object。本增量改成纯计算它的原 identity，由 plan 显式携带原 terminal bytes，统一在 CAS 前持久化。terminal 的原内容、原 identity、原事件与状态布局保持不变。`PERMISSIONS` 的六个字段继续全部 false。

## 容量论证与失败边界

设实际已提交 head 为 h。此次准入先物化 h 的选定完整退出路径 R(h)。每个路径状态的后继对象及相应原 terminal 对象均在 R(h) 内。执行 R(h) 的第一步时，其主对象已经存在，其新状态的退出路径就是 R(h) 的后缀。原 put 对已存在且字节相等的对象先返回，之后才检查新增容量。因此在对象集合不损坏、原 CAS 和 fsync 可用的条件下，这条路径不需要新的对象文件或对象字节。第二步同理。

这个结论不要求给未来任意结果预估压缩率，也不使用预算退款。它只对经过这次增强准入的 head 成立。旧版已提交 head 保持可读和原精确 replay；缺少完整 R(h) 时新接口显式拒绝，不把历史 head 伪装成已获新容量资格。

原物化锁仍只管理单次对象写入和容量，不选择状态。两个并发候选可以都写入自己的未来对象，但真正 head 仍由原 CAS 决定；失败方对象留存并继续占额，胜者路径在其 CAS 前已完整存在。若主 CAS 前进程退出，原 head 的先前退出路径仍在；若主 CAS 后退出，新 head 的退出路径已在。真实中断留下的 `.pending-*`、硬链接或未提交对象不被删除，也不被当作额度退款。

所有集合、对象大小、操作数、trial、source/group 和 lifetime alpha 约束保持原值。future 对象最多增加如下写集（已有相同对象会复用）：

| 主操作 | 主对象数 | 预物化退出对象数 |
|---|---:|---:|
| initialize | 2 | 0 |
| open_study | 2 | 3 |
| reserve / challenge | 2 | 5 |
| finish / abort | 2 | 3 |
| close_study | 3 | 0 |

文件数包含事件、全状态和关闭时的 terminal 对象；原存储还保留 lock/临时项的计数。这个增量增加前置存储成本，可能使新准入更早拒绝，不能被描述为存储效率或吞吐提升。任意 finish 的完整行数和实际 meter 仍有自己的尺寸与容量风险；当它不能物化时，增强准入保留的取消/关闭路线仍可供 owner 选择。

## 真实功能门槛

新增 `test_checkpoint_completion.py` 使用原真实 native checkpoint binary，缺失即失败，绝不模拟 CAS 或自动 skip。针对降低的测试配额覆盖：精确冻结写集、准入失败留下真实 orphan、任意 finish 空间不保证、成功 finish 后关闭、真实 journal 冷重开、缺失 future 对象拒绝、未获增强准入的旧格式 head、丢失 ACK 的原请求恢复、两真实并发 CAS、主 CAS 前后子进程退出，以及真实 os.link 后退出留下的临时/最终硬链接。

这些是单控制者的功能测试，评价分数和资源成本是合成夹具。没有模型训练或评价，没有实际付款，没有更改 native wire、签名规则、恢复保管人或 chain/生产资格。源级设计不等于执行 PASS；实际结果由独立 gate 记录给出。

正常命令先执行仓库 `bash scripts/project-preflight.sh`，然后在该资格目录使用现有已资格 native binary：

```sh
python3 -B -m unittest -v test_useful_learning_gate test_checkpoint_transport test_checkpoint_owner test_hepta_g4_trial_bridge test_hepta_g4_trial_native_owner test_checkpoint_completion
```

本次没有 Rust/Cargo 改动或第二项 Rust 作业；原 native binary 的独立身份与运行前后字节将保留。完整源码闭包、原失败、精确运行命令与实际 case ledger 分开封存。
