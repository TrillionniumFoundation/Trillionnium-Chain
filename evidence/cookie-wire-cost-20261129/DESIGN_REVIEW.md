# Cookie 序列化重复成本：窄变更审查

状态：原 native 旧实现控制正在运行；候选尚未应用。此文件记录预先冻结的变更理由和边界，不是验收完成报告。

## 已核实的源与执行环境

目标父研究为 Trillionnium-Chain #1031 的原 head `244aa2d764b18e895d21bffceea033dcd2cde248`，tree `f3fe732356affc3c1d05eb68ed73bec23ebe3c7b`。待其并发的因果特征证据更新完成后，出版时只把本次 delta 投影到最新父树，不能覆盖其他人的 metadata。

原 `trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs`：447,207 字节；SHA256 `adcb9ecd12ad17c885c44f987c6f3bf885a23d7aeb18729ef2fddcb30f86e89c`；Git blob `90335b04efaddd304b8c1e38e1485d22a71c5b34`。ROG 独立副本与该源完全一致。原 PFT json/tests 也与该父版本一致，但取用的历史 example inventory 与父版不同，因此本轮只报告实际 library 原生控制，不冒称完整远端树验收。

ROG 独立目录为 `/home/qian-qi/work/cookie-wire-cost-481716a03823`；完整源快照 1,838 文件，独立 Cargo cache，独立 target。26 个原 workspace package 的 project-preflight 已通过。Rust/Cargo/Clippy 为原 1.95.0 工具链，锁依赖全程 offline + locked，`-j 2`，原 Cargo.toml 和 Cargo.lock 不改。保留了原 SQLite build script 的 loader-set UNQUALIFIED 警告。

## 两项允许的生产变更

1. 将原 unsigned() 内既有的二十字段借用表示提升为私有 CookieWire。字段顺序、类型和值不变，仍以无省略符的 Self 全字段解构绑定 Cookie。unsigned() 继续把 MAC 与 signature 两字段设置为空字符串。server_message() 只将 signature 设置为空字符串，保留 MAC，沿用原经典/PQ 签名域与原 hash 算法。Cookie 的原 Deserialize/deny_unknown_fields 不动。
2. 同一 Stage::Solution 持有不可变 Cookie 时，在原 magic 检查之后计算一次 id，复用于原 id 比较、winner 和 spent.reserve。原 verify_caller 不改，内部自己的 id 绑定也继续重算。没有跨请求或跨 Stage 的缓存。

第一项删除整 Cookie 的 String 克隆。原调用点包括服务器签发与客户端验证 challenge；服务器签发时 signature 原为空，客户端验证时 signature 已存在。这里不把理论上省下的分配数换算成未经测量的速度。第二项只在成功走完该 Stage 时把三次直接 id 计算减少到一次：两次 JSON 构造和两次相同 id 哈希不再重复执行。

## 拒绝顺序为何保持

原 combined condition 是 magic && id_match。新代码先原 magic ensure，再计算 id，再原 id_match ensure，因此坏 magic 不会提前触发序列化。原 server.validate 仍在它们之前。nonce 解码、winner、caller signature、authenticated_caller 观察、spent.reserve 与其原 tick/expiry 参数依次保留。Cookie 全部为拥有的 String/标量；这些步骤持有不可变引用，没有可使 id 在两次调用间改变的内部可变字段。

所有 Host 采样、冷 verifier 账户、CPU refill、grants、deadline、取消、队列、错误计数和 FinalUse 拒绝保持原语义。完整既有 TCP/签名/过期/资源控制将作为实际回归入口。

## 冻结的验证

先在原实现上仅增加一个独立 clone oracle 控制，再用完全相同的控制验证候选。新增控制覆盖两个原签名域、全部二十字段的逐项扰动、空值/转义/Unicode、各标量的 0/max 边界，以及原 Cookie 字节与 id 不变。MAC 必须继续影响签名消息，只有 signature 被清空。原 unsigned 字段顺序与所有字段控制保留。

原完整 `ingress::public_v3::` library 测试过滤器、严格 Clippy、格式检查、Cargo graph/lock 及全源逐字变化检查纳入本轮验证。冷编译与后续热编译的耗时只记录过程，不能解释为运行时或训练加速。原 source、baseline+controls、candidate、完整 stdout/stderr、各 command manifest 均保留。未完成的 source correspondence 和 hosted required CI 保持未完成。

## 与原四秒失败的关系

原 #1030 required artifact 中 baseline 确认 1 笔、16 攻击客户端的 pressure 确认 0 笔，CONFIRMATION_TARGET 仍失败。此前审查发现独立 verifier 的 Host checkpoint CPU 占比较高、冷启动账户以及同一物理 25000/100000 CPU 额度内的其他负载；这里的 Cookie 变更没有解决那些问题。

本次候选只有消除可证明重复计算这一窄目的。即使等价控制与 Clippy 全通过，也不能报告四秒目标闭合、同质量学习加速、模型能力提升、PoUW 可奖励、部署或生产 qualification。后续验收仍须原 4 秒、原 25000/100000、原 16 压力客户端、原冷账户和全部原 guard。

