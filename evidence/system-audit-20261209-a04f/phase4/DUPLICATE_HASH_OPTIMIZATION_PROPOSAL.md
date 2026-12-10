# 只读方案：删除接收端同一 byte borrow 上的重复 legacy SHA-256

**状态：方案，尚未实现，尚未重跑。** 基于 `bf8121942397043195a1f82e295786f668668b0b` 的源码及本目录真实 12 行矩阵。根代理正在协调完整强内容 release owner 的新 base；本方案不编辑其工作区或生产源。

## 1. 精确可删项与不能删的项

当前 `bep52_storage/peer.rs::verify_pinned_storage_chunk` 顺序是：

1. `binding.verify_storage_chunk_until(index, bytes, Some(deadline))`。
2. 如果有 content pin，`content.verify_chunk(binding.manifest_id(), index, bytes)`。
3. 检查原 deadline。

第 1 项进入 `bep52_storage.rs::checked_chunk_levels`，调用 `store::verify_chunk_with_deadline` 校验长度和原 TCM1 SHA-256，并计算/核对同一 bytes 的 BEP52 subtree。第 2 项进入 `version_content.rs::CellVersionContentV2::verify_chunk`，核对 exact file/index/length、SHA-512 chunk digest，然后调用 `store::verify_chunk`，**再次对相同 immutable byte slice 计算同一个 legacy SHA-256**。

仅最后这一次重复 legacy chunk hash 可研究删除。现有公开 `PinnedCellVersionContentV2::verify_chunk` 会独立对不受信任 bytes 校验 SHA-512 和 legacy SHA-256，必须保持原语义及错误顺序。

| 检查位置 | 处理 | 理由 |
|---|---|---|
| fetch 入口、任何 cache/socket 前的完整 `content.verify_manifest(manifest)` | 保留 | 旧 locator 相等不能替代元数据精确相等 |
| binding 的长度、index、原 SHA-256 和 BEP52 subtree | 保留 | 这是生成 checked-byte 见证的前提 |
| 同一 helper 内 content 的 chunk SHA-512、index、length、expected strong digest | 保留 | 强内容实际字节检查，不能由 SHA-256 或 plan hash 替代 |
| helper 内已经被上一项 binding 证明的同一 bytes 的第二次 legacy SHA-256 | 只在内部见证路径删除 | 重复确定性函数校验，不增加碰撞安全性 |
| 公开 `PinnedCellVersionContentV2::verify_chunk` 的 legacy SHA-256 | 保留 | 公开调用方未必提供先验验证 |
| `CellStoreV1::put_chunk_with_deadline` 的 CAS 写入检查 | 保留 | 独立存储边界及其他调用方仍需完整契约 |
| `chunk_with_deadline` 的真实数据库读取、长度限制、SHA-256、自身 deadline 和坏行处理 | 保留 | 一个旧验证结果不能替代现在真实 cache bytes |
| 最终 ordered payload 的完整 SHA-256 和 SHA-512 | 保留 | chunk digests 无法替代顺序、长度和完整内容根 |
| 最终重新读取每个 chunk 后的 binding/BEP52 和 strong chunk 验证 | 保留 | 新 read 不是之前 receive borrow；不能缓存验证状态跨越重读 |
| session 的取消、累计 wire/connection/message、refusal、绝对 deadline | 保留 | 提速不能通过重置或放宽 owner 达成 |

成功的无重试 32 MiB 冷获取中，每个 chunk 在实际接收阶段与最终 ordered cache re-read 各经过一次 helper，理论上可少读入 legacy SHA-256 **2 × payload = 64 MiB** 的输入。全缓存成功路径同样在 prepare-cache 与 final-readback 各经过一次，因此也为 2 × payload。该数仅描述删去的重复 hash 输入量；不是实测 CPU 节省量，也没有涵盖拒绝、重试或所有其他哈希。

## 2. 推荐：不能由外部构造的轻量 immutable borrow

在 `bep52_storage.rs` 中增加仅在 `crate::cell` 内可见的轻量 token，例如 `CheckedStorageBytes<'a>`，私有字段只持有 binding 引用、storage index 和 `&'a [u8]`，不包含复制的 payload、不持久化、不序列化，不实现任意构造、Deserialize、`new_unchecked` 或公共字段。唯一生产构造路径是同一模块内部的 `checked_storage_bytes_until`：先完整执行现有 `verify_storage_chunk_until` 成功后才返回 token。

这是设计示意，不是已经写入仓库的代码：

```rust
pub(super) struct CheckedStorageBytes<'a> {
    binding: &'a CellBep52StorageBindingV2,
    storage_index: u32,
    bytes: &'a [u8],
}

// Private constructor, visible to the storage module's children only.
fn checked_storage_bytes_until<'a>(
    &'a self,
    index: u32,
    bytes: &'a [u8],
    deadline: Instant,
) -> CellResultV1<CheckedStorageBytes<'a>> {
    self.verify_storage_chunk_until(index, bytes, Some(deadline))?;
    Ok(CheckedStorageBytes { binding: self, storage_index: index, bytes })
}
```

只读访问器的可见性限制在 `crate::cell`，让 sibling `version_content` 能读取已经绑定在一起的 manifest/index/bytes。不要把三个独立参数或一个 caller-supplied `already_verified: bool` 当作见证。

现有 `CellBep52VerifiedStorageChunkV2<'a>` 也具有私有字段和 immutable bytes borrow，但它专为重复 leaf serving 保留 Merkle levels，公开工厂当前使用 `None` deadline。为避免新接收路径无意继承无 deadline 的构造或多保留 Merkle 内存，建议使用上述轻量内部 token，不改变现有 serving API。若选择复用旧 token，必须先增加受原截止时间约束的内部工厂，并证明没有将 public 无期限构造当成本次 owner 的工作资格；这通常比轻量 token 更难审阅。

在 `version_content.rs` 中，将现有 private `verify_chunk` 的前半部分提取为仅校验 strong 声明的内部函数，返回对应的 legacy chunk 声明引用：

- 原 public 路径仍先调用 strong 检查，再调用 `store::verify_chunk(declared, bytes)`，完全保留原检查顺序和语义。
- 新内部 pinned-content 方法只接收 `CheckedStorageBytes`，首先对 token 的完整原 manifest 执行 `verify_manifest`，随后执行同样的 strong file/index/length/SHA-512 检查，**不重复 legacy SHA-256**。

内部方法再次核对完整 manifest 的理由是将它自己的前提写完整，而非依赖远处 caller “应当已经调用过”入口检查。这个元数据核对不能取代原 fetch-before-cache 的 guard；若实测这项小成本显著，再考虑单独证明和私有绑定，不在这一版同时优化。

在 `peer.rs::verify_pinned_storage_chunk`：无 content 时维持当前调用；有 content 时创建 token，立即调用内部 strong 方法，再执行原最终 deadline check。`parallel.rs` 三个调用位置、received private buffer、CAS 写入、prepare 缓存检查和完整 ordered scan 均保留。

## 3. 局部等价性依据与边界

设 binding 的原声明为 `(index, length, H256(bytes))`，content 内相应声明为 `(index, length, H256(bytes), H512-domain(bytes))`。在两份**完整 manifest 相等**、相同 index、相同 immutable bytes borrow 下，binding 成功已蕴含 `H256(bytes) == declared.sha256`。原 content 最后的重复条件于是是同一确定性命题再次成立；在新内部路径保留 strong 条件后，可删除它。

这个推导依靠同一 bytes 和同一声明，**不依靠 SHA-256 的碰撞困难性**。攻击者即使能找到 SHA-256 碰撞，重复计算同一个 SHA-256 也不会排除它；实际独立 SHA-512 检查仍然必须执行。

Rust borrow 负责将这些前提保持在一次同步调用内；不能用可变切片、外部可写映射、先 hash 后重新打开的路径或全局“已验证”集合替代。现有 staging/store read 返回受本次调用拥有的 Vec，可立即建立 immutable borrow。token 不跨越下一次 SQL read，不替代 current authorization，不产生模型/执行权限。

删除计算会改变靠近截止时间的实际完成时间：以前因慢而过期的请求可能现在在原 deadline 内完成，这是性能优化允许的行为。必须保留全部原 checkpoint；不能声称严格墙钟 trace 等价，也不能删除计费或借此刷新 deadline。同步 hash/SQLite 仍然是合作式检查，不能宣称硬实时取消。

## 4. 预计改动范围

生产最小范围为三份已有文件：

1. `cell/bep52_storage.rs`：内部轻量 token 与受原 deadline 约束的唯一工厂；原 public 方法不变。
2. `cell/version_content.rs`：提取同一 strong check 实现，保留公开 dual-check；增加接收内部 token 的方法。
3. `cell/bep52_storage/peer.rs`：共同 helper 的 strong 分支改用 token。共享 helper 已覆盖 cache、wire 和 final-readback，无需改调度器。

控制优先追加到已有 `cell/version_content/tests.rs`、`cell/bep52_storage/peer/tests/strong_content.rs`，必要时 storage binding 自身已有 tests。不新增协议 wire/schema/domain，不改变签名输入；源对应/库存/计划/证据按新 source 正常更新，不能静默改冻结旧证据。

与完整强内容 release owner 会在 `version_content` 和 `peer` 附近相交，必须等待根代理给出整合后的新 base，再实施，避免同时覆盖。

## 5. 必须保留与新增的验证

保留现有 12 个强内容真实 TCP/cache 控制、原 cache/transport/index/长度/BEP52/预算/取消/deadline 控制及相同 DA 全目标、doc、fmt、strict Clippy/locked graph 门禁。不得修改原否定输入、接受阈值或缩小样本分母以使优化通过。

针对新内部边界，只增加能区分错误实现的控制：

- **公开语义回归**：构造 strong SHA-512 正确而 legacy SHA-256 声明不符的声明，公开 `verify_chunk` 必须仍拒绝。需要真正到达 legacy 检查，不能让前置 metadata 解码先失败而得到真空通过。
- **内部强验证未被跳过**：legacy/BEP52 正确、独立 strong chunk digest 错误；token 生成能成功，但内部 strong 方法拒绝，cache 不新增接受内容，completed_fetches 不增加。既有 wrong-strong-wire/cache 控制可覆盖主链路。
- **token 不可挪用**：合法 token 配另一份 content manifest（含声明 index/完整 metadata 不符）必须拒绝；不得仅比较 old locator。工厂 out-of-range、wrong length、wrong legacy digest、wrong BEP52 root 必须拒绝。
- **最终真实重读**：保留和必要时加固“成功 receive 后、final scan 前篡改 cache”或已有等价因果控制，确保最终重新取出的 bytes 重新执行完整 binding + strong 检查，不能拿 receive token 替代 final readback。
- **原资源边界**：token 工厂继承过期 original deadline 的拒绝；原 cancel-after-first-real-piece、charged retries/no-refund 和最后完整 payload 错误控制不变。

不建议仅加一个“helper 被调用一次”的镜像测试来证明性能。生产代码没有插入计数器的必要；验证安全等价后，用实测 CPU 支持收益。

## 6. 性能证据和停止条件

当前完整矩阵是 baseline，原生 raw SHA256 `24f2b6219da1fa913ff581237c1834e1150e06a968edb40a47692fc7da1bcef9`。新实现先通过上述实际功能/拒绝门禁，再在同样资源、同样 12 行 profile、同样原始预算下执行一轮。source identity、ELF、原 raw 与全部失败分别保留。

应分别报告新版本内 strong/old 的配对 wall、完整 CPU 和 client CPU，以及相对 baseline 的条件变化；两个独立 campaign 之间的主机噪声不能当作严格因果估计。若 source 调度、供应者数、wire、owner continuity、截止时间或任一负控制变坏，则优化不成立，不能借调宽预算或更换分母宣布完成。

预期只减少一项重复 legacy scan。当前 client CPU 从约 148 ms 增到约 264 ms 的全部差额包括 SHA-512 和多项强校验，不应预测为可全部回收；也不能先声称“零成本 PQ”。本方案是否真正提高吞吐，仍需新 exact-source 原生结果。
