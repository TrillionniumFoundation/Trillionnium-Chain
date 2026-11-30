# Context SQL 准备复用：独立工程观测

## 结论与范围

这一新实验只检验两处 SQLite SQL 编译复用是否保持真实 Node 的 header 检查行为，并测量该组件的调用线程 CPU。原五项取消、事务和状态 epoch 控件，加两项新控件，实际 **7 / 7 通过**。默认语句缓存容量 16 时，普通状态与 authenticated 状态的平均 CPU 分别减少 **3.94%**、**4.97%**；关闭缓存的负对照分别慢 **9.02%**、**2.20%**。

这些结果不足以宣布原四秒压力目标已解决。实验使用已有旧 **curve25519-dalek 5.0.0** 源投影、debug/unoptimized 构建、计数回调；没有运行共享 0.25 CPU / 16 worker / 4 秒 hosted 原门，没有为新 5.1 依赖授予资格，也没有修改冻结的 40 文件发布材料。此处没有发布生产性能补丁。

## 实际改动

候选只在 store.rs 的两个位置将每次 SQL prepare 改为 prepare_cached：

- 读取 STORED_PACKET_SQL。
- 执行 PRAGMA data_version。

每次仍重新执行 SQL、读取当前结果；没有缓存数据行、epoch、authority、Host 计数或取消结果。header 中原两次 epoch 观察和全部回调顺序保留。record / recent 原本已使用缓存，未把已有优化算成本次成果。

为配对测量，同一新编译二进制中加入仅 cfg(test) 可见的原函数副本；副本只改名字和对应 epoch 调用名，写入前做了逐字反投影校验。生产提议单独存放于 PROPOSED_TWO_SQL_SITES.patch；包含测试副本的完整独立实验见 EXPERIMENT_SOURCE.patch。

## 控件和观测

原五项控件验证每个原取消位置、target/time 的同一当前窗口、same/foreign connection 在各位置变更、资源拒绝优先级，以及不替换或关闭调用者事务。

新增正确性控件实际执行 foreign CREATE/INSERT、foreign rollback、同连接写入和 blocks 表 ALTER。缓存与未缓存路径均重新观察 data_version / total_changes，schema 改动后的结果与回调次数一致。新增测量控件使用真实 Node、三块已入库的链及同一新 packet，两种状态、两种缓存容量、每组四块 ABBA 顺序、每条 64 次 header 检查，共 **64 条样本 / 4096 次调用**。每条样本都实际经过 384 次原回调位置。

| 状态 | 缓存容量 | 原路径 CPU / header | 候选 CPU / header | 聚合 CPU 减少 | 配对块中位数减少 |
|---|---:|---:|---:|---:|---:|
| 普通 | 0 | 258.207 µs | 281.502 µs | −9.02% | −21.183 µs |
| 普通 | 16 | 171.244 µs | 164.495 µs | 3.94% | 6.696 µs |
| Authenticated | 0 | 262.979 µs | 268.769 µs | −2.20% | −10.185 µs |
| Authenticated | 16 | 168.930 µs | 160.531 µs | 4.97% | 8.968 µs |

这是固定四块配对观测，没有把 4096 次重复调用当作 4096 个独立统计样本，没有做显著性或 release 模式推断。容量 0 对照说明新增缓存管理本身有成本，收益依赖真实语句驻留。完整服务中的缓存竞争、Host 和压力调度仍未覆盖。

CPU 起点先于 wall 起点，wall 终点先于 CPU 终点。64 条样本中 41 条 CPU 数值大于 wall；保留原始值，将二者关系标为 **UNQUALIFIED_SAMPLE_ENDPOINT_ORDER**。没有伪造容差、截断差值或据此报告 wall 加速。调用线程 CPU 的前后差用于上述同口径配对，未归因为进程级或内核父域 CPU。

## 总成本、资源和身份

原 native 命令为：

```text
/home/qian-qi/.cargo/bin/rustup run 1.95.0 cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib store::admission_header_tests:: -- --nocapture --test-threads=1
```

实际 native 墙钟 **488.543312072 秒**，子进程 user **882.805459 秒**、system **22.760016 秒**；测试自身日志为 2.24 秒，冷编译约 486 秒。全部源复制、原 preflight、格式化、构建及测试阶段墙钟 **500.245228902 秒**，子进程 CPU 合计 **916.718115 秒**。这些工程成本没有从组件收益中消失。后续只读审计和包装成本另记，不属于这一个 native 计时。

实际约束为 CPU affinity [0,1]、cargo jobs 2、nice 10、**每进程** 8 GiB address-space 限制和 native 600 秒墙钟上限；它不是共享 8 GiB cgroup 限额。记录的 child maxrss 3,974,872 KiB 是资源接口累计最大值，不是多个并发子进程 RSS 求和。环境为共享主机，不声称独占或压力资格。

1841 个输入文件逐一绑定，除 store.rs 与其 header 测试文件外，其余 1839 个文件字节未变；所有输入在命令后重新校验。独立 target 的实际 ELF 为 618,914,832 字节，SHA256：

```text
45bacddc5b412abeca6b11d8600f8dfa30b1377dc3580b5b8f418112a7fd2547
```

实际 .d 记录包含本实验 source 绝对路径，不包含旧 candidate 源路径。ELF 原件保留在该独立工作目录；便携证据包保存身份及 .d，不复制 619 MB 二进制。

关键证据：

- SOURCE_MANIFEST.json：ae5f9660e08ea0b5132af9c70d08fd24a2bbed057b81fa5aea4b02595c67f009
- NATIVE.json：15da72524d9093dd87cf9b6cd61a8c7983925527c10acb709ecb59b5933363f0
- SUMMARY.json：d6ecd5188a82df482105ccc1487c0dcc8f9931772acf633d3a057f76918522de
- RAW_OBSERVATIONS.json：4a83b936a75895471357d03ad61da59a3f88c76e45b23db371c66ef9c5e3f1be
- 旧 Cargo.lock：86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e

audit_context_query_prepare.py 读取实际 native 输出，核对源与结果摘要，逐组用有理数独立复算配对值；显式拒绝 python -O。它验证证据的一致性，不把本组件观测升级为原 hosted 原门成功。

## 后续判据

先保留这一小收益和负对照。若继续生产候选，必须在精确当前依赖与 release/原 hosted 路径重新验证，保留同一 4 秒、16 worker、0.25 CPU、200-row guard、所有新鲜观察与判定；应报告真实整体完成数、总 CPU、源码身份及全部冷启动成本。当前新 e099 失败在 Work 阶段，不能用这个 header 实验或另一路 Commit 观测替代该失败的闭合证据。
