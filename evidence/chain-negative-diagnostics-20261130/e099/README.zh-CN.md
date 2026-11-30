# e099 原始受压确认诊断：失败发生在 Work

## 结论与适用范围

本报告只分析 GitHub Actions run 46338978154 的原始产物，源码为 e0991042067e775e90ad9604a4bf1890b8cdc754，tree 为 0c46be992070170f9f40d12832287591eceeb163。两个架构的 attack-free-baseline 各确认 1 笔交易，from-zero-pressure 均确认 0 笔。x64 接受第 1 个 History page 后，第 2 页在 Work 达到原绝对 deadline；arm64 接受前 5 页，第 6 页同样停在 Work。失败页均未进入 Commit，最终独立确认步骤未执行。此分析没有重跑或改变原门。

这些结果与更早 d774、不同 runner 的诊断分开。旧 d774 某些失败停在 Commit，因此新增四个 Commit 持久化子区间有诊断价值；它不能被称为修复本次 e099 的 Work 瓶颈，也不能将不同架构、不同 runner 的 wall 差异归因为 curve25519-dalek 5.0→5.1 的变化。数据依据：原始 confirmation_report.json、PAGE_TIMELINE_v1.json 和 E099_PRESSURE_DIAGNOSIS_TABLE_v2.json。

## 原件身份

| 架构 | GitHub artifact | 原 ZIP 字节数 | ZIP SHA256 | confirmation/report.json SHA256 |
| --- | --- | ---: | --- | --- |
| x64 | 15341596639 | 10,217,297 | 73f1c20731d1c75edcde4cccbcd94286d1b96a1409a9091ed645f5328c690a8a | 68014b47323d415de8cf5ec58392bc3b457f8c66cd10978f8fedf3c46ded2a63 |
| arm64 | 15341536930 | 10,031,952 | dfa4bae732945f4b6e8ae3d9f1eaba9db25e191c04be76c504ae669d96b80276 | b85870c7e1d9291a88088e1a8a65a4087ba137631717fb1fb070446285ccac07 |

下载后实际复算 ZIP SHA256，逐一校验 manifest.source_before == source_after、精确 commit/tree、manifest.files["confirmation/report.json"] 与 confirmation_observation.sha256 均等于原报告摘要。x64 manifest SHA256 为 85b6ebc8074d72c8e39bec10a896e52737bedf0ec27fad50c02e3731c83e49d2；arm64 为 31834b49aa7449ce7bb3dea8457ab8f8f3be88469b7158b40fb1e0b964be1458。分析只读取经过验证的 ZIP 成员，未执行 ZIP 中的代码。

原始 run：[GitHub Actions 46338978154](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46338978154)。跨架构一致性 job 的 success 只表明其结构/对照检查通过，不等于原 4 秒确认目标通过。

## 原 4 秒时间线

时间以原业务窗口的单调钟起点计，不是 UTC 时间。下面的“第几页”是易读的 1-based 编号；原 history_call_index 从 0 开始。

| 阶段 | x64 | arm64 |
| --- | ---: | ---: |
| 业务开始 | 0.093447517 s | 0.004978043 s |
| 7 次诚实提交全部返回成功 | 1.398006270 s | 0.996326385 s |
| 第 1 页独立 replay 开始 | 1.493059594 s | 1.001665440 s |
| 第 1 页独立 replay 结束 | 3.692319494 s | 1.698521848 s |
| 最后一个成功 replay 结束 | 3.692319494 s（第 1 页） | 3.796563913 s（第 5 页） |
| 失败 replay 开始 | 3.697500053 s（第 2 页） | 3.799283865 s（第 6 页） |
| 原 deadline 失败返回 | 4.000798744 s | 4.000948556 s |

x64 第 1 页 replay wall 为 2.199259900 s、调用线程 CPU 为 96.359963 ms。其中 Work wall 为 1.497339483 s、CPU 为 83.439631 ms；admission_prepare wall 为 101.880138 ms、CPU 为 2.019853 ms；Commit wall 为 192.289220 ms、CPU 为 4.160953 ms。失败第 2 页 Work wall 为 300.229674 ms、CPU 为 16.004929 ms，返回 PUBLIC_REQUEST_DEADLINE。

arm64 成功五页的 replay wall 分别为 696.856408、493.745198、505.166083、407.914502、497.975827 ms。其 Work 调用线程 CPU 为 31.592640、32.429536、32.546024、32.665392、32.128848 ms；最后失败页 Work 为 198.515858 ms wall、18.012200 ms CPU。页与阶段是嵌套范围，不能把这些 CPU 数字重复相加。依据：各架构 PAGE_TIMELINE_v1.json 与原报告的 independent_history_page_replay。

## Host 检查与配额

每个成功 Work 都实际执行 1099 次 Host checkpoint，全部接受。x64 第 1 页的 Host 检查 CPU 合计 79.471557 ms，处于同页 Work 的 83.439631 ms 内；arm64 五个成功页的 Host 检查 CPU 分别为 29.766992、30.548544、30.658216、30.765432、30.294208 ms，处于对应 Work CPU 内。失败页在 x64/arm64 分别完成 219/609 次 Host 检查后才因原 deadline 返回。Host checkpoint 自身没有返回拒绝。

精确源码中的 Work verifier 使用同步 FnMut 回调，当前原型没有把这些 Work checkpoint 分发给后台线程。因此这里可以比较同一调用线程上的包含关系；不能把它推广成所有多线程 Host bucket 都能与父阶段 CPU 直接相减。调用路径是 history_import::verify_history_work → WorkCheckedPacket::verify_with_progress → pon_work::verify_with_progress，以及原 progress.history_checkpoint/control.check。

kernel sidecar 校验的固定父域为 /sys/fs/cgroup/trnmponpublic.slice，cpu.max 对应 quota=25000 us、period=100000 us，memory=2 GiB、pids=256。x64 成功页 Work 区间包含 15 个 period，15 个均有节流，父域 usage 增量为 365338 us；该区间的 before/after 采样边界给出 elapsed 1.497019267–1.497336097 s。arm64 五个成功 Work 区间的 period/throttled 数分别为 2/2、4/4、4/4、4/4、3/3；失败页为 2/2。x64 失败页为 3/3。

这些原始观察与共享配额下的等待/抢占一致，但没有调度栈将每一段 wall gap 唯一归因。whole_parent_delta 包含同一父域的其他服务、客户端和工作线程；其 throttled_usec 可聚合多个 runnable task，不能当成单线程等待时间，也不能加到 wall 上。各 sidecar 区间原 qualification_error 均为 null，原 raw 值保留。

第一页面还保留原 CPU reservation 等待。x64 共 29 次 reserve 尝试，28 次 budget refusal/28 次实际 sleep，请求 sleep 合计 56 ms，实际 sleep wall 合计 333.395796 ms；整个该 CPU-wait span wall 为 399.063185 ms。arm64 对应第一页 reserve 为 152 次尝试、151 次 sleep，请求合计 302 ms，实际 sleep 合计 326.740423 ms。它们属于原 Node-scoped cold epoch 的保留额度/补充规则，没有新建页面额度、放宽 deadline 或改变等待间隔。

E099_PRESSURE_DIAGNOSIS_TABLE_v1.json 的 convenience 字段 budget_refusals/sleep_calls 并非原 schema 字段，投影为 null；v2 已改为原 reserve_budget_refusals、sleep_calls_started/completed，并保留完整原 span。v1 原件保留，原报告未改。v2 SHA256：57f61630d6dae206e5c965ea360dd54726d497978cb52234e8c1a62ecf9c9475。

## 已经工作的缓存，以及剩余 receiver 成本

原服务已在普通启动路径 install_default_w1_rejection_cache。真实 observations 显示：

| 原受压 phase 中保留的请求观察 | x64 | arm64 |
| --- | ---: | ---: |
| 全部 connection records | 453 | 543 |
| cache exact_fact_found 且 cached_rejection_returned | 386 | 461 |
| 冷失败完整校验并 retained | 16 | 16 |
| 诚实完整 Work 校验 | 7 | 7 |
| records_not_retained / measurement_failures | 0 / 0 | 0 / 0 |

缓存限制的实际观察为 256 slots、14400 retained software bytes、30 秒 lifetime。重复无效 proof 已绕过完整数学 replay；不能再次将“开启拒绝缓存”包装成新优化。数据覆盖原 phase 的保留请求及 cleanup，不应将这些计数全部声称为严格发生在 4 秒截止前。

x64 的 386 个 cache-hit 请求仍花费 195.869111 ms dispatch CPU，其中完整 Work 区间 CPU 为 24.519893 ms。其已记录的 Decode CPU 为 39.016479 ms、Context 为 63.594993 ms、BodyDecode 为 37.402080 ms、ResponseEncoding 为 17.303989 ms。这些 phase 与 dispatch 嵌套，不能把它们再次加到 dispatch 上。arm64 的 461 个 cache hit 为 160.185736 ms dispatch CPU、24.263896 ms Work CPU。依据：E099_RECEIVER_GROUP_ATTRIBUTION_v1.json，SHA256 4b6510b8e51c0162847bcb3e913aeefc1c671509f4a1bd9602bca84bbb66ada8。

x64 cache-hit 请求的 reactor Body wrapper 共返回 3854 次，其中 3050 次无进展，调用线程 CPU 合计 21.664771 ms；Solution wrapper 共 3396 次，其中 3010 次无进展，CPU 合计 6.328862 ms。这些是 wrapper 返回计数，不是系统调用次数；不覆盖 wrapper 之间等待、完整 reactor 调度或认证成本。该观察提示可继续审查纯协议解析/调度开销，但它尚未证明一个可保留全部原语义的性能修复。

## 已排除的优化假设

1. **把请求 CPU 误算为全进程 CPU：不成立。** ServiceMutationCpuDomain::begin 使用 ThreadCpuStamp，worker 注册、finish 和 residual 都来自该请求的 calling thread/scoped worker。16 个攻击客户端线程不会被这个 sampler 当成该 importer 的 worker 重复收费。
2. **拒绝缓存尚未开启：不成立。** 当前源码及数百次真实命中同时否定该假设。
3. **普通输入仍反复分配完整 JSON/矩阵：已有优化。** decode_task_body 使用 CanonicalPacketText 对 paid body 的借用；checked_proof_statement 在 cache lookup 前借用 proof bytes，只有真实 replay 才 decode 输入矩阵。不能把这些既有工作重复发布。
4. **Host 文本读取仍完全依赖堆分配：已有优化。** 当前 read_context 正常短输入使用栈 buffer/Cow::Borrowed，长输入才保留原完整读语义；五个 limit 使用固定小 buffer。
5. **复用旧 cgroup FD 即可保留同等约束：不成立。** 每次检查必须重新验证当前路径 inode/device/owner/mode、调用线程 membership、五个完整 limit 和结尾路径 fence。只保留旧 FD 会错过路径替换等拒绝条件。先前独立反例已保留。
6. **metadata 原语的微小差异可直接解决成本门：无证据。** 先前独立 fresh-read 对照的完整读取收益仅约 0.66%，未发布生产补丁，不转移成当前服务性能优势。

## 可继续实施的方向与严格验收

原门仍保持 4 秒、16 workers、共享 0.25 CPU、原 200-row/相关状态保护及原确认判定。当前没有一个已验证的生产性能补丁可以闭合它。

后续若尝试纯字节解析、协议编码或不可变算术中间结果复用，必须先精确证明重复的是同一输入的纯计算，不携带旧 Node context、cookie、截止时间、Host、CPU 额度或成功校验权限；继续执行所有原 authority/progress callback，保留原错误优先级、256-slot/原内存上限、取消与并发边界。测量必须包含构造、查找、失效、当前 source binding 和部署依赖开销，使用同一精确源码对原 gate 做两架构 before/after；成功与失败都保留。仅用独立 helper 或降低压力运行不算过门。

如果要降低每个数学边界的 Host freshness 成本，需要一个新的、明确版本化的预算/信任合同，证明新的有界执行区间、取消与迁移检测如何满足安全要求，再单独审计。不能将这种合同变更悄悄混入原 gate。攻击客户端自己的 CPU 也属于原共享父域，单纯优化 receiver 的一段代码未必能兑现整个确认时限。

## 精确代码入口

- [history_import.rs（e099）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e0991042067e775e90ad9604a4bf1890b8cdc754/trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs)
- [host_kernel_parent.rs（e099）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e0991042067e775e90ad9604a4bf1890b8cdc754/trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs)
- [scalar_cpu.rs（e099）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e0991042067e775e90ad9604a4bf1890b8cdc754/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs)
- [work_rejection.rs（e099）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e0991042067e775e90ad9604a4bf1890b8cdc754/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/work_rejection.rs)
- [public_v3_from_zero.rs（e099）](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e0991042067e775e90ad9604a4bf1890b8cdc754/trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs)

最后这条是原资格入口，不是在分析主机运行的替代测试：

    python3 scripts/ci/run_from_zero_host.py -- \
      python3 scripts/ci/run_from_zero_native.py --out ABSOLUTE_OUTPUT_OUTSIDE_CHECKOUT

本报告不授予 proof、付款、共识、生产部署或 foundation-model 科学成效资格。
