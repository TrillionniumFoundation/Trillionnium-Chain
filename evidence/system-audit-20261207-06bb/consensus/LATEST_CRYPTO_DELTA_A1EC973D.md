# 远端最新 BT 候选的 PoN／密码学语义补审

本补审固定比较：

- main：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。
- 主代理已核对的远端最新 BT 候选：`a1ec973d8be0927f2ad3ee877074f67cc8e27770`。
- 先前参考的 `66963f7a` 是其他会话的本地未发布 donor，**不能代表远端最新分支**。

从真实Git对象重新比较此前密码学表的27个文件：21相同、6不同。除了6个直接diff，
还审阅了新增noise framing和nonblocking模块、工作oracle、work profile、共识计算及
workspace Cargo/lock。原始diff与逐文件SHA256在`latest-crypto-delta/`。

**结论：最新候选保留完整验真与原有HOLD边界，没有把工作硬度、量子安全、当前RISC0
profile或生产资格提升为已完成。它确有新实现和依赖修复，不能写成与main整体相同。**
这是源码语义补审；本次没有额外执行此候选的native测试或构建，不借用main的实验作为
候选二进制执行证明。

## 1. 六个文件的变化与影响

| 文件 | 实际变化 | 对结论的影响 |
|---|---|---|
| `trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs` | 新增私有`noise_frame`模块；默认`FULL_LIMB` transcript kernel在1036–1046行改用预拼接噪声输入，其余reference保留原路径 | 是相同SHA-256输入组装优化，没有删除完整hash、噪声采样、回调或完整proof验证；不是新训练证明或硬度下界 |
| `config/pon/pq128-lifetime-composition-current-v3.json` | 只更新current correspondence、snapshot和root输入清单的3个SHA256 | `actual_lifetime_failure_bound=null`、`composition_coverage_proved=false`、`whole_chain_pq_qualified=false`完全不变，仍在2、8、404行 |
| `config/pon/w1-qrom-implementation-current-v2.json` | 更新source-base、相关源/lock/manifest pins，local closure145→146，新增noise_frame；记录noise及Curve25519依赖修复说明 | 127–134行的6个资格布尔值全部false、`security_bits_quantum=null`；旧`risc0-3.0.6`研究profile不变，没有新证明或current-use批准 |
| `config/pon/w1-upstream-security-v1.json` | mapping contract字节数50313→52806及其SHA256更新 | 40行仍选历史profile，46行`approved_current_profile_ids=[]`；只是与源清单绑定同步 |
| `trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs` | 28、35、41–42行新增nonblocking cursors及release parallel/source exports | 旧完整metadata、TCM1/TCV2内容验证与session账本逻辑未改变；新parallel/source路径必须按其实际实现和测试单独审查，不能只据exports获得资格 |
| `trillionnium/crates/trnm-pon-node/src/lib.rs` | 39–51行新增PFT loader/readout/selected inspection/selected readout及disposable process CPU ceiling模块导出 | 既有DEV key、任务签名及账户逻辑不变；新增研究入口不是自动获得模型adoption、支付、共识或PQ权限 |

## 2. W1完整验真与新noise framing

候选 `pon_work.rs:710` 仍进入checked statement；751行cheap ticket仅过滤；841行才进入
完整算术重放；871行仍比较trace，897行仍拒绝product错误，901行才构造private
`VerifiedWork`。这段接受逻辑在diff中没有变化，仅因顶部新增模块整体后移一行。

新 `pon_work/noise_frame.rs:5–17` 构造66字节：

`TRNM-PON1\0 || LE16(5) || noise || LE32(32) || challenge || LE32(1) || label || LE32(4) || LE32(counter)`。

它与原 `hash(b"noise", &[challenge, label, LE32(counter)])` 的域/长度顺序一致。
新模块30–45行仍保留：128-counter上限、原`VerificationProgress::Noise`回调、
每次完整SHA-256、little-endian字段解码和`value<Q`拒绝采样。
每次调用重新建立输入frame，没有保存hash状态、已验证结果或授权类型。
函数用于固定`N×R=512`条目；旧ER/FL的`R×N`与它相等。

新增文件包含字节frame、采样/callback/budget、每处取消边界及fresh challenge控制。
本次只审阅这些控制的源代码，**不将控制存在计作本次native执行通过**。
`formal/pon-nakamoto-v1/work_oracle.py`、`config/pon/work-profile-v1.json`、
`trillionnium/crates/trnm-pon-node/src/consensus.rs`对main均完全相同。
`pon_work/`的唯一新增差异是此noise模块；此前prepared producer的其他模块没有变化。

因此，固定AB的有用输出摊销、合法工作成本下界未证、cheap假trace接收成本，以及
DAA/参与/传播/终身风险组合的结论均没有因该优化被闭合。main Python探针仍基于同一
oracle关系，但它不替代候选Rust路径的独立运行验证。

## 3. 新BT frame游标没有把定位升级成内容权威

`bep52_peer/nonblocking.rs:20–68` 的IncomingFrame先按同一session扣frame次数，再按
实际socket读入量累计received bytes；先约束frame大小和剩余额度才分配body。
每个新frame重置的是局部解析cursor，不是session计数器。
`:79–119` 的OutgoingFrame也共享同一发送计数器，实际写入才累计bytes。
deadline和cancellation继续由原session检查。未看到clone owner、预算退款、
renew deadline或“前缀匹配即verified”的变化。

候选 `bep52_peer.rs:636–639`仍检查完整32字节metadata infohash；478行仍要求完整
实际payload SHA-512匹配；握手仅前20字节的边界移到923–939行。
新parallel、source预算与既有SQLite缓存并发仍须分别验证。本次另受委派审查storage
agent的4项并发失败；这不是由本补审宣布闭合的问题。

## 4. 实际依赖安全修复与测试构建变化

`trillionnium/Cargo.lock:262–265` 将`curve25519-dalek`从5.0.0改为5.1.0并更新registry
checksum；对应原生lock没有其他包版本或dependency edge变化。
[RustSec RUSTSEC-2026-0620](https://rustsec.org/advisories/RUSTSEC-2026-0620.html)
确认5.1.0修复AVX-512后端处理攻击者选择的Edwards/Ristretto点时的算术错误。
适用性要求相应编译和运行CPU特性；其他serial、fiat和AVX2后端不在这项漏洞范围。
不能把main锁定5.0.0直接说成所有构建都可伪造签名；公告对Ed25519列出的最坏影响是
特定有效签名可能被错拒，而不是已证明的通用验签绕过。

这是真实且值得保留的候选依赖修复；当前main仍需按实际构建后端评估这一条件风险。
它并未使Ed25519成为抗量子签名，也没有修复旧RISC0研究profile的不同问题。

`trillionnium/Cargo.toml:83–101`另给固定版本ML-DSA、module-lattice、SHAKE和Keccak
设置test-profile `opt-level=3`，保留debug assertions和overflow checks。
这改变测试构建优化，不改变这些算法的参数或安全资格；测试性能数必须标明此构建条件，
不能与未优化main数字无条件比较。

## 5. 审查范围与保留证据

- `latest-crypto-delta/comparison-and-flags.json`：重新计算的27文件21/6分布，7个追加
  文件身份，以及实际资格字段的逐项相等结果。
- `latest-crypto-delta/six-files.diff`：main至远端候选的6文件完整diff。
- `latest-crypto-delta/noise_frame.rs`、`nonblocking.rs`：所读新增模块的原始固定提交字节。
- parent的`crypto-candidate-comparison.json`与本次独立比较一致。

本补审不修改root工作树，不把donor当远端版本，不把source-pin更新当新的数学证明，
不把已存在或历史执行的测试重新包装成本次candidate验证。
