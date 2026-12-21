# Storage R3：真实 publication 子阶段观测与完整矩阵

## 结论

已在独立固定 `2c5b53886fd5b93c0333986ecd67ad6ed45f875b` 源码上完成 5 个 Rust 文件的观测增量，并跑完原 36 项正常矩阵。业务与诊断均为 **36/36 PASS**；180 次 publication 的九阶段合计 1,620 次子调用全部满足计数、互斥、时钟有效性及父级 wall/CPU 边界。该增量补齐本次正常路径归因，不是性能优化，也不是全链安全、模型训练或生产资格证明。

**介质边界必须保留：**原 observer 与 fixture 使用 `tempfile::tempdir()`；运行后同主机只读检查显示默认 `/tmp` 是 tmpfs。原 36 行 `/proc/self/io` 的 `read_bytes`/`write_bytes` 增量均为 0，全部 cgroup `io.stat` 不可用。不能把本轮 checkpoint/commit 耗时当作持久磁盘 fsync 延迟。后续 ext4 条件将是另一个预登记 cohort，冻结 R3 保持不变。

## 来源和最小改动

- 测试身份：精确 2c + 实际补丁；完整补丁 SHA256 `4f8f18a550bbb58d554dcd3788ad5e7bbfb9d83f6f1d76f5f1c02dcca1c827d9`。
- binary SHA256 `5b9a0c5ff600c51d1368bebd1073e897a57719f1e3accca7a951335aec6ab039`。
- 3,408 个已物化条目逐项核对；42,706 个 sparse 未物化条目明确未验证。
- 仅 lib.rs 的 feature 宏、normal_phase_observer.rs 的 opt-in bank 接线、新 publication_subphases.rs、cell/store.rs 的原表达式包装、原 example phase.rs 采集适配；另向唯一开发计划追加说明。
- 默认 feature 展开为原表达式。旧 Collector 入口的输出结构和判定保持，但 feature 开启下存在新增 TLS 分支开销，不能声称数值性能完全相同。
- 原验证、FULL commit、checkpoint、SQL、permit/transaction 生命周期、错误返回、Owner 和数值预算未改。

## 门禁与实验合同

原 CAS 正向等价测试 1 项通过；7 项新旧 Collector/时钟/生命周期/真实 SQLite 持久化后重开读回测试通过；4 项 selector 测试通过；默认与 observer feature 的严格 Clippy（`-D warnings`）、全工作区格式、锁定离线依赖图、前后 preflight 和最终 source/binary guard 均通过。

唯一 native 执行保持 8/32 MiB × window/parallel_1/parallel_2 × budget off/on × 3 repeats，即 36 观察、42 JSON 行、4 final source 记录（8 个 arm-owner 状态）。保持每 Owner CPU 10s、每 payload 原绝对截止 500s、请求 5s、10ms 单向注入及全部原 wire/read/hash/connection 上限。单次运行 exit0，自然完成于 22.649199602s，无自动重跑、删失败或上调预算。

原始 Owner 连续性/结果复算 1,681 项，加子阶段复算 3,277 项，共 4,958 项通过。取回后本地再复算，两份结果与冻结远端 JSON 逐字节一致。

## 本次 publication 内部归因

下表按全部 180 次顺序 publication 汇总；wall 与 thread CPU 分开，不能再把子阶段与外层 publication 相加。

| 实际调用阶段 | 调用数 | wall 合计 ms | CPU 合计 ms | publication wall 占比 |
|---|---:|---:|---:|---:|

| `input_full_validation` | 180 | 307.817595 | 307.666855 | 32.0311% |

| `writer_permit` | 180 | 0.712704 | 0.690161 | 0.0742% |

| `prewrite_file_checks` | 180 | 2.197193 | 2.174882 | 0.2286% |

| `pager_policy` | 180 | 6.866607 | 6.842481 | 0.7145% |

| `wal_checkpoint_wrapper` | 180 | 252.401294 | 252.257678 | 26.2645% |

| `begin_immediate` | 180 | 1.436408 | 1.411690 | 0.1495% |

| `sqlite_operation` | 180 | 140.653014 | 140.486341 | 14.6362% |

| `commit` | 180 | 246.614692 | 246.273806 | 25.6624% |

| `postwrite_sidecars` | 180 | 1.014987 | 0.990560 | 0.1056% |


外层 publication wall **960.996151 ms**、CPU **960.420555 ms**；子阶段覆盖 wall **99.8666%**、CPU **99.8307%**。未覆盖残差分别为 **1.281657 ms** 与 **1.626101 ms**，包含原 deadline 检查、busy-timeout setter、permit 析构和父区间内观测记账，未抵扣或退款。

输入完整校验、checkpoint 包装、commit 和 SQL 操作是这一 parent 内的主要项。相对完整传输，publication 只占 21.545755094s 汇总 complete-transfer wall 的 **4.4603%**；消费者 no-progress sleep 为 11.133s，socket read 为 7.153s。不能把“publication 内最大项”直接当作整个传输的最大瓶颈。原始阶段计数虽互斥，socket/syscall elapsed 仍含内核和调度；这里没有排他的 fsync 计时，也没有对历史尾延迟作因果解释。

## 保留的失败与限制

- 首次只读 `rg` 启动失败：ai395 无 `/usr/bin/rg`，exit127；用 Python 只读源码检索完成定位。
- 首个 gate driver 因开发计划 EOF 多空行，`git diff --check` exit2、driver exit1；已保留所有成功门禁与失败日志。只删除文档末尾额外空行，验证所有编译源码、lock 和 binary 字节未变后，diff/preflight 通过。
- 无效 wall 时钟原先可能被饱和为有效0，静态 review 发现后修成 checked interval、独立 fault 与 null；纯功能回归覆盖合法0/1ns、逆序和 inner/parent None，不改系统时钟。
- 原始汇总行可独立复核各项和父级的算术一致性；逐父级 bounds 计数来自已测试的 runtime，不提供每次调用的独立原始时间戳重放。
- 本轮仅同一共享主机的正常合成 tensor member，保留原验证策略与重开读回；没有断电、WAN、大模型全量加载、攻击或生产激活证明。

## 可复核交付

- `storage-r3-subphases-evidence-20261221.tar.xz`：376,348 bytes，SHA256 `76bacec3d25f8425468106f0f2298241ae08eadc66edb04471dab0ec22e61e4d`。
- 106 个归档前文件全部长度+SHA校验，6,280,695 bytes；manifest SHA256 `23e647814033ba505960ea5f5d191518a15660fab5d8f6c030c6e7fa5601e42c`。
- 原始 JSONL：`frozen/evidence/subphases-full-matched-v1/native.stdout`（531,827 bytes），SHA256 `a66275f550bfdcb314c67d0c582acf5d8d1de5e97f9619034e3acc6c8a935dfe`。
- 完整 patch：`publication-subphases.patch`；仅五源码的等字节 patch：`publication-subphases-source-only.patch`；可直接用于发布的五个实际文件在 `frozen/evidence/executed-source/`。
- 当前独立 workspace：`/home/qq/chain-storage-r3-subphases-4dcd2e25/repo`；最新 preflight 在 `frozen/evidence/latest-preflight/receipt.json`，26 packages PASS，`remote_policy_mutated=false`。
- 发布仍由 root 统一处理；此报告不声称 GitHub 已有 R3 commit。
