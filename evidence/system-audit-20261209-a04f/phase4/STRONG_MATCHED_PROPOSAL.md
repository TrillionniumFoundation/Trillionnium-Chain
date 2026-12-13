# 强内容并行入口匹配实验：执行前方案

状态：`PROPOSED_NOT_EXECUTED`。准备者仅完成源码审阅与方案；尚未改动任何 Rust 文件、启动构建或远端测量。

## 1. 问题、基线与可证明范围

基线是根集成提交 `bf8121942397043195a1f82e295786f668668b0b`，其强内容入口已完成单成员真实 TCP、缓存及否定控制。这里仅测同一非阻塞实现上，显式 `fetch_cell_bep52_storage_parallel_with_content_v2` 相对原 `fetch_cell_bep52_storage_parallel_v1` 的**完整入口开销**，以及相同入口从一名供应者到两名供应者的收益。

新入口既执行原 SHA-256/BEP52 检查，也增加 TCV2 的实际 chunk 和完整 payload 检查；其中含重复的 legacy SHA-256 和 SHA-512 工作。因此不能把差额写成纯 SHA-512 成本。旧 `1461` 的性能数字不替代本次测量。

## 2. 冻结矩阵

一次独立新实验，32 MiB 合成有效 F32 tensor，4 MiB 原始 chunk，W64；2 个 API × 2 个 peer 数 × 3 个配对重复，共 **12** 行。所有行启用原有 source work owner，不再混入 budget-off 或旧阻塞入口。固定模式：

| 模式 | API | 最大 peer | 重复 |
|---|---|---:|---:|
| `parallel_1_w64` | 原 parallel V1 | 1 | 3 |
| `strong_parallel_1_w64` | 显式 TCV2 parallel V2 | 1 | 3 |
| `parallel_2_w64` | 原 parallel V1 | 2 | 3 |
| `strong_parallel_2_w64` | 显式 TCV2 parallel V2 | 2 | 3 |

按 repeat 旋转两种 peer 数的顺序；同一 peer 数内按 repeat/peer 交替 old→strong 与 strong→old，使比较时间相邻。固定次序写入预注册 JSON，不在看结果后挑选。保留所有失败行，失败不得换新 owner 或刷新总 deadline 后续跑。

沿用同机 loopback TCP 延迟代理：每方向 10 ms release timestamp、16 KiB segment、64 段有界队列；没有配置带宽或丢包，不宣称 WAN。每行新的空 destination SQLite；source page cache 是 warm/unspecified，不宣称冷盘。完整 fixture 的 release metadata 和 tensor 都实际验证。

## 3. 一次性预算与所有者

原默认观察器共有每个 source-work arm 的 peer0=12、peer1=3 连接。本矩阵只使用 budget-on，peer0 需 12 次、peer1 需 6 次。采用新的显式实验 profile，从矩阵**执行前一次性**计算这两个连接上限及关联配额；这不是延长旧 campaign。旧无参数 observer 的矩阵、预算、namespace 和运行路径保持原样。

保留当前公式：`loads = 2 * chunks * connections`；`network_bytes = connections * payload + 16 MiB`；`messages = connections * (2 * blocks + 32) + 512`；`read_bytes = loads * 2 * MAX_CHUNK_BYTES`；`hash_bytes = loads * 32 MiB + 1 MiB`。32 MiB / 4 MiB 给出 8 chunks、2048 个 16 KiB blocks：

| 每个 owner 的 cap | peer0 | peer1 |
|---|---:|---:|
| Connections | 12 | 6 |
| Received / sent bytes（各） | 419430400 | 218103808 |
| Messages | 50048 | 25280 |
| Chunk loads | 192 | 96 |
| Reserved logical read bytes | 1610612736 | 805306368 |
| Reserved chunk hash bytes | 6443499520 | 3222274048 |
| Source thread CPU | 10 s | 10 s |

总 cap 预注册为两者之和；每个逻辑 peer 的同一个 persistent owner 跨所有 12 行保留，绝不重建、补充、退款。显式实验使用新的操作 ID 域，逐行输出并核对 network/work before→after 连续性，最后核对总次数 12/6。

保留总实验绝对 deadline=500 s、请求 timeout=5 s、每行 source/proxy accept deadline=min(now+60 s, 原始 deadline)。没有单独延长 strong 行时间。保留原 staging 和 client wire/message cap。content fixture 从真实原始源 bytes 抓取并独立在 caller 固定，不能由下载的未信任内容选择 expected pin。

## 4. 最小工程改动

独立新 worktree 从上述基线建立；不修改根集成 worktree、不做 GitHub 写。计划只改实验观察器及其 source helper，并增加一个显式 `--strong-content-matched-v1` 分支/模块：

1. 默认无参数执行原矩阵，保留全部既有 mode 和结果字段。
2. 增加明示 content 参数及一 peer parallel 分支，旧默认行传 `None`；strong 分支强制 `Some(pinned)`，缺 pin 拒绝，不能 fallback。
3. Source policy 引入内部按连接数构造入口；原 `Policy::new` 继续使用 12/3，旧 `start` 保留；新 profile 在开始前确定 12/6 和全新 operation IDs。
4. 新 profile 在计时前从完整原始 fixture 抓取 TCV2 并记录该准备时间、内容 commitment 和原始 manifests。所有 12 行共享同一固定声明；不把准备排除后声称 end-to-end model latency。

如为清楚隔离需要新增 `strong_matched.rs`，它只属于这个 observer；不改 production transport、预算 owner、密码学或接受规则。根代理另行负责最终计划/库存/source-current correspondence 和证据合并。

## 5. 计时、计数及验收

主比较指标是 `complete_transfer_wall_ns` 对应的 verified MiB/s：native fetch + source 完成回执 + proxy 清空；native API 中完整实际 payload 验证在其间。观察器额外的独立 `destination.verify_complete` 位于 transfer 计时之后（沿用旧定义），须另记 validation wall/CPU，不把它隐藏成测得总端到端耗时。分别记录 client fetch wall/thread CPU、whole-process complete-transfer CPU、source thread CPU、source work CPU/read/hash delta、client/source/proxy 字节总数。

每行必须满足：实际源/代理/client 双向 wire 相等；fresh destination 下载字节等于 32 MiB、completed_fetches=1；完整原 payload 独立验证；strong API 成功通过实际 TCV2 检查；两个 peer 的模式供应者数/peak 必须真实达到 2，否则是失败或不合格观察，不宣称双供应者性能。保持原始 before/after owner counters 连续，所有 cap 内、所有 refusal false。不得加入 barrier 或调整服务行为以制造更高吞吐。

验证 collector 应拒绝：重复/缺失 tuple、wire 不一致、owner reset、payload 未验证、wrong expected strong commitment、source final 不连续。验证只覆盖本实验数据契约，不新造安全资格。

输出 12 raw 行、1 预注册、2 source-final、实际 native supervisor terminal receipt、源码/lock/executable hashes、schema/原始命令。以配对 old/strong ratio 和每组 median/range 报告，n=3 不输出总体 p99、统计确定性或服务 SLA；原始失败不能删除。

## 6. 执行限制

父代理审查并明确授权后才启动远端。现有 ROG 原生 Rust 1.95.0 缓存 runner，CPU quota 200%、memory 8 GiB、nice 10、Cargo jobs 2、`--locked --offline`。先 preflight、fmt/check、精确 example 构建/严格 Clippy；构建与执行独立稳定 idempotency keys。实验进程 timeout 600 s（内部仍 500 s）；只需这一次有界矩阵，不以长挂任务代替工作。输出/timeout UNKNOWN 时先核对原 job，再决定任何后续。

当前 Colab 已真实探测无 Rust，formal04 无结论且 runtime 已不在库存；不能把它写作新实验资源或通过结果。没有申请新付费资源、修改运行中的服务、改动 controller 或释放他人 kernel。所有结论保持 `HOLD_NO_GO`、`production_activation=false`。
