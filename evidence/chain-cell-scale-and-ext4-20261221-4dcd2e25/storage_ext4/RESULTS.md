# Storage R4：显式 ext4 条件的完整正常矩阵

## 结论

原矩阵在显式 ext4 条件下完成：**36/36 业务 PASS、36/36 诊断 PASS、42 JSON 行、180 次 publication、1,620 次子调用**。仅执行一次，自然完成于 **42.438706868s**；没有重跑、删失败、修改预算或耐久策略。独立复算 **6,330 项**通过；取回后本地三份复算 JSON 与冻结远端结果逐字节一致。

本组补齐 R3 默认 tmpfs 条件缺少的实际文件系统 I/O 证据，仍不证明断电恢复、硬件控制器缓存可靠性、WAN 性能或全链生产资格。

## 来源与不变条件

测试源仍为 `2c5b53886fd5b93c0333986ecd67ad6ed45f875b` + R3 五源码观测 patch；patch SHA256 `4f8f18a550bbb58d554dcd3788ad5e7bbfb9d83f6f1d76f5f1c02dcca1c827d9`，同一 binary SHA256 `5b9a0c5ff600c51d1368bebd1073e897a57719f1e3accca7a951335aec6ab039`。没有重新编译或修改 R3 源码、预算、原始日志、冻结归档。

唯一工作负载环境变化是新进程 TMPDIR 指向 `/home/qq/chain-storage-r4-ext4-4dcd2e25/tmpdir`。运行前确认 ext4，设备 **259:2**、st_dev **66306**，自有目录权限 0700，可用空间 299,736,391,680 bytes。

原 8/32 MiB × window/parallel_1/parallel_2 × budget off/on × 3 repeats、10ms 单向延迟不变；每 Owner CPU 10s、每 payload 原绝对截止 500s、请求 5s，以及原 read/hash/wire/connection 上限均不变。源码、binary、lock 前后检查一致，project-preflight 26 packages PASS、remote_policy_mutated=false。

## 真实目录与 I/O

检查了锁定 tempfile 3.27.0 源码，并独立观察实际原生子进程 PID 806650 的打开文件。只读 fd 元数据探查在 **4 次扫描、约 0.301s** 后看到首个 destination.sqlite 即停止；捕获首个 source.sqlite、destination.sqlite 及各自 WAL/SHM/锁文件共 8 个真实路径，全部位于指定 TMPDIR，fd stat 均确认设备 259:2。没有读取 payload，也没有仅凭环境变量就假定落点。这不是对每一行分别追踪全部文件，额外外部探查开销已预登记。

| 原生进程 I/O 差量汇总 | 数值 |
|---|---:|
| `rchar` | 3,058,361,106 |
| `wchar` | 1,370,929,536 |
| `syscr` | 747,304 |
| `syscw` | 519,156 |
| `read_bytes` | 37,646,336 |
| `write_bytes` | 1,373,007,872 |
| `cancelled_write_bytes` | 0 |

每条原始 `/proc/self/io` 前后值均重新做差验证。36/36 cgroup io.stat 仍不可用，保留 null 与错误，没有当作 0。write_bytes 是 I/O 记账，不能称已完成耐久写入或某一阶段的排他设备 I/O。读取受 OS 缓存影响，本组没有清缓存或冷盘吞吐宣称。结束后自有 TMPDIR 为空。

## Publication 内部归因

| 实际调用阶段 | 调用数 | wall 合计 ms | thread CPU 合计 ms | 父级 wall 占比 |
|---|---:|---:|---:|---:|
| `input_full_validation` | 180 | 315.608914 | 315.271483 | 1.7565% |
| `writer_permit` | 180 | 0.772637 | 0.749110 | 0.0043% |
| `prewrite_file_checks` | 180 | 2.289703 | 2.265321 | 0.0127% |
| `pager_policy` | 180 | 7.707575 | 7.681745 | 0.0429% |
| `wal_checkpoint_wrapper` | 180 | 10701.686759 | 521.513584 | 59.5602% |
| `begin_immediate` | 180 | 3.074815 | 3.037414 | 0.0171% |
| `sqlite_operation` | 180 | 192.190761 | 169.156269 | 1.0696% |
| `commit` | 180 | 6740.228219 | 505.443297 | 37.5127% |
| `postwrite_sidecars` | 180 | 2.271558 | 2.237372 | 0.0126% |

父级 publication wall **17.967859211s**、CPU **1.530016298s**；子阶段覆盖 wall **99.9887%**、CPU **99.8261%**。残差 wall **2.028270ms**、CPU **2.660703ms** 明确保留，未抵扣、退款。外层/内层以及 wall/CPU 不得相加。

checkpoint 包装与 FULL commit 合计占本次 publication wall 的 **97.0729%**；publication 占 complete-transfer wall 合计 39.281815592s 的 **45.7409%**。这为后续研究提供具体测量目标，不能把 wall−CPU 直接称为 fsync 等待，也不能据此删除 checkpoint、降低 FULL、跳校验或偷偷改变旧 API。

## 有效吞吐范围

以下是各组 3 次已验证 goodput 的中位数（MiB/s）。全部样本保留；两个 logical peers 仍在同一物理主机。小样本或 budget on/off 差异不能直接解释为因果开销，也不与 tmpfs 作加速比值。

| Payload | 模式 | budget off | budget on |
|---|---|---:|---:|
| 8 MiB | `window_w64` | 24.940670 | 24.758968 |
| 8 MiB | `parallel_1_w64` | 23.853293 | 24.612063 |
| 8 MiB | `parallel_2_w64` | 36.831776 | 36.588360 |
| 32 MiB | `window_w64` | 16.194074 | 16.590476 |
| 32 MiB | `parallel_1_w64` | 13.479081 | 15.595181 |
| 32 MiB | `parallel_2_w64` | 24.269008 | 18.531887 |

## 复核与交付

原 Owner/结果 1,681 项、子阶段 3,277 项、路径/I/O 1,372 项，共 **6,330 项**。本地再次计算与远端结果逐字节一致。R4 无丢弃的失败或补跑；R3 先前只读 rg 缺失与开发计划 EOF gate 失败仍保留在其归档。

- 完整包 `storage-r4-ext4-evidence-20261221.tar.xz`，296,228 bytes，SHA256 `8581bf2b69404e4a5a6e904d5e2974b900779b4a42fe1c3d4b84330f107c0e72`。
- 41 个归档前文件全部校验，1,862,759 bytes；manifest SHA256 `15609df76be42b7f1e254d849a42a4853070a5135ec1c7aafd278637479ea65d`。
- 原始日志 `frozen/evidence/native-run/native.stdout`，SHA256 `75444458b3b6d2f094b3307a5fda55db040bcfc629be429b508daabf8bc86fdf`。
- 实际路径证据 `frozen/evidence/native-run/actual-tempfile-paths.json`；完整 prereg、source manifest、前后 filesystem/I/O、job states、三个复算脚本和结果全部归档。
- R3 归档 SHA256 仍为 `76bacec3d25f8425468106f0f2298241ae08eadc66edb04471dab0ec22e61e4d`。
- 发布由 root 统一处理，本报告不声称 R4 已在 GitHub 落地。
