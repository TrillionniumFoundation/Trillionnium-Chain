# BEP52 choke 服务子义务：两个原生缺陷、局部构造与边界

日期：2026-12-08 UTC。基线：`a1ec973d8be0927f2ad3ee877074f67cc8e27770`（PR #1082）。
状态：两个具体传输缺陷已通过相同原生 TCP 控制组作修复前后对照；完整 `complete-delivery` 和全部 13 项联合共识义务仍 OPEN / HOLD。

## 1. 原生映射与范围

`config/pon/joint-consensus-qualification-v1.json` 的 complete-delivery 要求同时界定数据可用性、传输、排队、完整验证、状态就绪和时间资格。其合同 `NATIVE_FORK_MAPPING_V1.md` 的 Delta_pub 也包含这些阶段。

本次只处理 M09 的显式 `fetch_cell_bep52_storage_parallel_v1`，以及调用它的 `CellBep52ReleaseSessionV2::fetch_member_parallel`。它们传输固定 manifest/context 下的 Cell 对象，未获得共识选择、执行或默认产品加载权限。该组件不是完整区块交付路径；下面的局部服务性质不能直接填入 Delta_pub，更不能把六后继确认为安全。

生产改动仅在 `trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs`。socket framing、完整 chunk/payload 校验、单一 caller session、既有 pending request deadline、取消和字节/消息/连接费用未改。

## 2. 两个原实现反例

### 2.1 一个保持 choke 的 peer 阻塞全部健康数据

两个真实 TCP peer 服务合法的 65536 字节对象。健康 peer 已完成 pinned metainfo、bitfield、interest/unchoke 并能立即回答 request；另一个 peer 也完成 metainfo，却始终保持 choke，只发送合法 keepalive。

原实现逐 peer 串行等待初次 unchoke，之后才进入公共数据调度。客户端原始截止时间到达时，整个调用返回 `BEP52 original deadline`，健康 peer 收到 **0 个**数据 request。第一次独立回归在 3.02 秒得到该结果；最终相同测试组再次复现。控制流不需要攻击数据哈希或伪造工作。

### 2.2 一个后续 choke 错用过期的初始时限

健康 peer 正常服务一个四叶 chunk；每个 request 都在其自己的 300ms 时限内完成，但整个 chunk 超过最初的 unchoke 等待时间。它在最后一个已发 request 尚未完成时发出 choke，随后交付最后 piece，再在本次 choke 的合理等待时间内发出 unchoke、继续服务 251 字节尾 chunk。

原实现只在没有 chunk 的分支记录新的 choke 转移。因此第一次 chunk 完成后，仍拿最初的过期时限处理这个新的 choke episode，错误返回 `BEP52 storage pinned chunks unavailable`。同一组最终测试在原始 #1082 生产字节上证明了这个失败，并保留了已经发生的传输与错误。

## 3. 修复与中间失败

所有 metainfo 已接纳的 socket 直接进入既有 nonblocking data loop，初次 unchoke 由正常 round-robin 处理。初次等待计时只在该 peer 首次实际获得 data-phase 服务时创建一次，始终受 caller 的原始全局 deadline 限制。

这项计时切面是必要的：第一版仅移除阻塞等待、却仍在 serial metadata admission 中启动每个 peer 的初始时限。一个后续 peer 的 metadata 超时会耗尽尚未被服务的健康 peer 时限。新增真实 TCP 回归在 0.41 秒复现 0 请求和拒绝；该中间失败未删除。

每次实际 `unchoked -> choked` 转移现在统一记录该 episode 的等待时限，包括当前仍持有 chunk 的情况。这个字段不修改 `ChunkStaging` 内任何已发或排队 request 的旧 deadline。keepalive 和重复 choke 也不创建新 episode。新 episode 仍不能越过原始全局 deadline。

四个新控制覆盖：
- choked peer 在两个 endpoint 顺序中都不阻塞健康提供者；
- 只有 choked peer 时仍按原全局 deadline 拒绝，费用和取消状态不重置；
- 后续 metadata 拒绝不使未服务健康 peer 误用过期初始时限；
- 最后 piece 尚未完成时发生的新 choke，跨 chunk 保留其自身的等待切面。

## 4. 可证明的确定性局部性质

把切面放在所有 serial metadata admission 返回后。假设 session 全局 deadline 尚未过期，相关 peer 仍被接纳，必要的本地计算和 IO 操作能完成。

1. `ActivePeer::assign` 在 choked 时返回 false。保持 choke 的 peer 不占有未验证 chunk。
2. choked peer 的一次 `step` 最多推进一个 nonblocking incoming cursor；它不会阻塞等待 unchoke。完整 keepalive 结束本轮 step，下一帧留到后续轮次。
3. `position` 只在保留当前 peer 时递增；删除当前 peer 时下一个 peer 移到当前位置。每个保留 peer 每轮获得一次服务，不因别人的控制帧增加而失去轮次。
4. 所有 cursors 借用同一个非克隆 session。每次实际读写累积原预算；错误、重试和控制帧不退款、不新建预算。
5. 初次等待只创建一次。后续 episode 只由实际 false-to-true choke 转移开始。已有 request 时限由另一个字段持有，故 episode 更新不能更新它们。
6. chunk 仍先通过原 TCM1 SHA-256 与 BEP52 subtree 检查才写 CAS；全对象的有序 payload digest 仍为最终成功条件。

由 1--3 对循环轮次归纳，两个相邻健康 peer 服务轮次之间至多有 P-1 个其他保留 peer 的轮次，P<=8。若另给每 peer 轮次本地上界 q 和公共循环开销 a，则服务等待不超过 Pq+a+1ms；1ms 是原来无进度轮次的 polling sleep。q 和 a 需要独立的本地服务合同，不能从 Rust 代码自动推导物理时间数值。

该归纳同时说明：初次 choke 的远程等待不会再串行阻塞已接纳健康 peer；新 choke episode 不会被首次 episode 的过期时限替代。它不是一个无条件 WAN 完整交付定理。

## 5. 实测记录

证据目录：`evidence/bep52-choke-progress-20261208-7846/`。

| 同一最终测试代码 | 原始生产实现 | 最终候选生产实现 |
| --- | --- | --- |
| 19 项匹配 parallel_ 的原生测试 | 17 PASS / 2 FAIL | 19 PASS |
| 其中两个已确认原缺陷 | 都失败 | 都通过 |

另有 7 项 native_window 测试通过，其中一项也在 19 项组里；不能相加作独立测试数。all-targets Clippy `-D warnings`、全 workspace formatting 和 locked/offline metadata 通过。没有声称本轮执行了全部 977 个 library tests。

原生产文件 SHA256：
`776eee3d5f62f6d251ef48cd06058d75f6bae81afc05e4cce63da0667acb2be9`。

最终生产文件 SHA256：
`324929517dbc5f37dddf6afe2071c2173358de60773ad32058ae29e58e71e97b`。

`final-source-snapshots.json` 绑定实际生产/测试快照；原实现、第一版修复和最终修复均有完整源字节。所有实际命令保留退出码、超时状态和原日志。首次 compile 缺 sparse fixture、首次 workspace formatting 缺 fuzz support、以及中间 timer 回归失败均被保留；补齐固定输入后的通过不改写这些失败。

## 6. 仍然 OPEN

TCP connect、handshake、metadata admission 仍串行；它们能消耗原始全局 deadline。SQLite/hash 仍同步，需要真实服务能力上界。已 unchoke 的 peer 可以占有一个未完成 chunk 直到其原始 request deadline；peer 拒绝后该私有 chunk 丢弃而费用保留。

独立可用提供者发现、全对象/全历史保留、OS 调度、WAN 队列、完整 block/body/proof/state 服务、动态加入 bootstrap、时间资格、全局持久 admission 和共识最大有效链选择均未由本次修复证明。所有现有 HOLD、安全概率 null 和生产激活 false 字段保持不变。
