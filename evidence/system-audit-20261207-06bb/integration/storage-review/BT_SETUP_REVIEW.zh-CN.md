# BEP52 连接预算与 Unix setup 状态机独立审查

## 结论与范围

审查固定补丁 `budget-and-hol-reviewed-candidate.patch`，47,207 字节，SHA-256 `c349e35f80dca2f30079b5970654b4821140d8c7f5f1cedbba2f20b70d30b50e`。六个既有文件的补丁 old-blob 前缀均与 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 一致；另有两个新文件。原始身份见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

**本次独立静态审查未发现该补丁引入的阻断性正确性或预算越权问题。** 该结论只覆盖所列补丁及其当前调用边界，不替代最终 exact-commit 原生测试、全仓 gate 或跨平台运行证据。本子任务没有修改 root/storage 工作树，没有重新运行 Rust tests，也没有把他人的测试结果计作本次执行。

## 关键不变量逐项核对

| 边界 | 原语义与补丁行为 | 审查结果 |
| --- | --- | --- |
| 整体 absolute deadline | `session.check` 始终取局部 deadline 与原 `limits.deadline` 的较小值；`request_deadline` 不更改原 reservation | 未发现整体期限被重置 |
| Connect → handshake → extension | 旧 `connect_peer` 在 connect 前取得一份 request deadline，并将它用于握手和 extension。新 `PendingPeer::start` 同样在 socket/connect 前取得一份 deadline，直至合法 extension 完成才更换 | 阶段边界保留；部分握手与普通控制帧不续期 |
| Metadata | 旧代码在得到合法 extension 后，为 metadata request/reply 取得新的 request deadline。新 `ReceiveExtension` 只有在 `storage_metadata_extension` 成功后转换；metadata 的 partial header/body、keepalive、未知 kind 都不重设它 | 未发现进度驱动的 metadata 续期 |
| Interested → initial unchoke | 旧代码分别为 interested 发送和返回后的 initial unchoke 建立局部期限。新代码在 metadata 验证后设置 interested 期限，只在完整 interested frame 写出后建立 initial-unchoke 期限 | 与旧边界一致；不是逐轮循环续期 |
| Pending + active 连接总额 | 只有 `admit` 在拨号前调用原 `session.connection()`；active 由 pending 转移原 socket，不再拨号或计一次新的许可；TCP 与 DHT 仍合用计数 | 总连接数受原 owner 约束；上界八次，计数相加不会接近整数溢出 |
| 已准入 socket 的保留 | `admit` 已有 pending 且 `has_connection_allowance=false` 时停止招募，不调用会使整个 fetch 报错的下一次 connection admission；如果一项都没准入，耗尽的旧 owner 仍拒绝新操作 | 关闭原“下一候选预算耗尽却放弃已准入供应者”路径；没有创建新 session |
| Bytes / messages | Setup 握手复用 nonblocking write/read 的实际字节 debit；握手不冒充 length-prefixed message，与旧协议一致。普通 frame 使用原一次 admission；partial cursor 的状态防止每轮重复收费，已收/已发 bytes 和失败消耗不退款 | 未发现计费旁路或预算续杯 |
| Pending connect 错误 | `poll` timeout 为零；完成前检查原期限；OUT 不单独表示成功，代码读取 `take_error`，拒绝 ERR/HUP/NVAL，并检查实际 peer endpoint；之后才创建握手发送 cursor | 拒绝连接不会变成 Ready；没有阻塞等网络完成的循环 |
| Metadata identity | 握手仍检查协议、extension bit 和 20-byte 定位前缀；extension size 和 ID、metadata kind/piece/size、完整 SHA-256 infohash、`binding.verify_info_bytes` 均保留 | 完整内容 pin 没有被截断握手身份取代 |
| Setup → active 交接 | 同一 socket、`PeerState`、`IncomingFrame` 和 owner 延续；长度前缀和 body 按明确切片读取，不吞下一帧；Ready 只能在合法 metadata 及完整 interested 发送之后到达 | 未发现丢失 partial frame、跳过 pin 或提前发 chunk request 的路径 |
| 坏 peer 隔离 | setup 错误只记录并删除对应 pending；active 错误删除该 peer 的 chunk assignment，私有未完成 bytes 不发布，其他 peer 可继续；被拒绝地址由同一 owner 保留 | 不会因改为非阻塞就复活已拒绝地址或污染别人的 staging |
| 取消 | 原取消标志进入永久 latch；每次 socket step 前检查，实际 bytes 之后再次检查；全局检查让取消终止整个操作；pending/active 的所有权在栈内，无后台 worker 或 socket clone | 不会通过清除外部 AtomicBool 继续用同一 owner；错误退出依靠 RAII 关闭 socket |
| 完整 chunk / payload | unchanged staging 仍区分 queued 与 issued request，按 exact index/begin/length、最早 outstanding deadline 和内容承诺验真；完整 chunk 才入 CAS，结束仍调用完整有序 payload readback | 本补丁没有把收到单帧提升为完整成员成功 |

## 仍须明确披露的限制

1. **只给 Unix 路径新增 setup/data 交错。** 非 Unix 编译分支保留串行 `connect_peer` 和 initial-unchoke 等待；它得到连接预算的有限修正，但没有获得相同 setup 延迟保证。Linux 上的测试也不能当作所有 Unix 平台均已运行。最终报告不应将默认跨平台路径一概称为已消除 head-of-line 阻塞。
2. **坏 peer 隔离不等于诚实完成保证。** 所有供应者共享原 byte/frame 总预算；恶意但仍在预算内的流量可以消耗该预算，使整个操作失败。这是保持原 owner 限额的结果，补丁没有实现独立身份、全局公平服务或恶意网络下的 liveness 证明。
3. **“authenticated suppliers”措辞容易过强。** 新模块开头及一项测试名称使用 authenticated；实际做到的是 endpoint 连接状态和独立 metadata/content pin 校验，没有新增 peer 的数字身份签名或发布/执行许可。建议注释用 metadata-verified/pinned suppliers 表达，避免把内容真实性和节点身份授权混为一谈；这不是当前代码绕过 pin 的发现。
4. **时间与平台证据仍应以实际测试范围报告。** 新测试覆盖 slow-handshake 的两种 peer 顺序、八个 identity/metadata 反例、partial metadata/keepalive、17-byte 握手发送上限、取消 latch 和 refused connect；旧测试继续覆盖 active partial frame、关联拒绝、共享 allowance、乱序/尾块和完整 payload。尚不能由这些用例推出真实 WAN 黑洞 connect、任意 hostile 负载、所有 OS 或性能尾部分位数的保证。

## 观察到的风险与未发现的问题如何区分

上述第三项是注释精度问题，第一、二、四项是适用范围和未关闭的更大系统义务，不应记作已经复现的新漏洞。源码中没有发现 metadata 内容身份绕过、取消复活、将 setup 局部期限替换成新全局期限、pending/active 双计或漏计连接、或通过 partial frame 成功发布未完成 chunk 的可达路径。若最终代码或依赖改变，应以最终 commit 重新执行既定 gate，而不是把这份补丁审查自动扩大到后来修改。
