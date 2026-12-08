# serde_json 149→157：规范字节与实际语义边界

## 结论

源固定实验表明，两个版本在 default features 下的 43 组输入、344 项观测完全相同。在 `arbitrary_precision` 下存在 **10 项差异**：7 项来自 `-0`，3 项来自 `Value→Value` 的数字中间表示。差异原样保留。不能称为“所有合法 JSON 完全兼容”，更不能推出混版本节点对任意 JSON 都有一致的接受判定。

把每个旧版本 `Value` 的实际规范序列化结果重新送入 1.0.157，两种 features 下都 **43/43 保持规范可读**；本组原直接状态序列化、响应签名预映像和 typed envelope 字节保持一致。这是有限固定 corpus 的单向字节兼容证据，不能替代整个 Node、真实签名或存量数据库迁移证明。原 `from_value` 的三项中间表示差异在这轮重放中仍然存在。

## 实验身份和方法

- 固定源码：`a1ec973d8be0927f2ad3ee877074f67cc8e27770`。
- 原类型摘取：`ingress.rs:306–317` 的 AuthSession、`329–340` 的 AuthenticatedResponse、`349–358` 的 ResponseAuthority；`account_archive_prototype.rs:86–91` 的 Account。保留原 derive、字段类型、顺序和 deny_unknown_fields。
- 类型所属原文件 SHA：ingress `27558e289630cd9692006a4f13f4bcbf4558ddf258414ebb08ede4096f3c82b1`；account `194abe80589fe23007780dd0ae2a0efd6c1c761baa5a3bb69e7410cce6d47766`。
- corpus 预登记 43 组，包括整型边界、超 u128 数字、小数/指数、Unicode 与 Display 128-byte 缓冲边界、深度至 120 的合法嵌套，以及 raw_value 关闭时的普通保留名称对象。预先登记 `-0` 为已知非等价控制。
- 每组记录 Value 编码/Display/pretty、from_value::<Value>、原 Account::deserialize(&Value)、BTreeMap 状态编码、原 ResponseAuthority 序列化、原 typed response roundtrip 八项。
- 两个 harness 的 11 个外部 package record 直接取自工程相应原锁闭包；serde 1.0.229，serde_json 分别精确 149/157。未以 Hepta harness 的另一组 transitive 版本代替。
- 真正 Rust/Cargo 1.95，`--locked --offline`，单 CPU 配额，各版本独立 target，四次执行约 5.23–5.39 秒，全部 exit 0、stderr 空、锁文件未改。
- 这是 codec 观测：固定 signature 字段是明确标注的占位符，**没有实际签名生成/验证，没有执行 Node、链上账户变更或 WAN 测试**。

注册、全部原输入、原源码及逐项十六进制输出在 [native/codec-control](supply-chain/native/codec-control/registration.json) 和原始归档内；[comparison.json](supply-chain/native/codec-control/comparison.json) SHA-256 为 `0c616f9e02902d514f8bbb3d67e389aa793ee3c2478c9ac74fa2b50b51c6881f`；[receipt.json](supply-chain/native/codec-control/receipt.json) SHA 为 `3aba9d7c39257b7319fa8d4776df647c711bb1b99fa1d57ba09f291009eaffea`。

## 实测差异

| 路径 / 输入 | 149 + arbitrary_precision | 157 + arbitrary_precision | 含义 |
|---|---|---|---|
| 从 raw `-0` 得到的 Value 编码、Display、pretty | `0` | `-0` | 原 raw `-0` 非旧规范编码；新版保留文本 |
| 原 Account::deserialize，balance 来自该 Value，nonce=0 | 接受，编码为 balance=0 | 拒绝 | 是真实 typed 接受集合变化 |
| 同一个 raw `-0` 构造的状态/响应预映像/envelope | 含 `0` | 含 `-0` | 不得称原始输入无差异；占位 envelope 没有签名有效性声明 |
| `from_value::<Value>`，输入十进制 `10^40` | `1e+40` | 原长整数文本 | 此数超 ledger 有界整数语法 |
| `from_value::<Value>`，输入 `0.000001` | `1e-6` | `0.000001` | 浮点不属 ledger commitment 数字语法 |
| `from_value::<Value>`，输入 `0.0000001` | `1e-7` | `0.0000001` | 同上 |

default profile 的原始 stdout 在两个版本都具有同一 SHA：`eeab76f4a5779413b6c5d28324cd82915c0893b4a9f92c8e5d16643dd4db90ca`。arbitrary_precision 两版 stdout 分别为 `5532baa238276a3734ada97fd32654700cf11a8c89848fb450c157313c874510`、`4fa5caf8699cfbef40fcf2a1db7d3371194171e090bcbbea2c4d10330431c663`，不能用相同 PASS 标签覆盖这两个不同输出。

直接 `src/ser.rs`、`src/value/ser.rs`、`src/value/de.rs` 原 crate 文件在两个版本字节相同；变化来自其他解析/Number/Display 路径。因此“serializer 未变”本身不能证明整体等价。本实验实际触发了 `de.rs` 对 `-0` 的处理变化，以及 `number.rs` 的 deserialize_any 分支变化。

## `-0` 是旧协议的合法字节吗？

必须区分 raw JSON、内存 Value 与已经签名/持久化的规范字节。

规范 `docs/protocol/pon-nakamoto-v1/details/LEDGER_WIRE.md:39–41` 要求 commitment 中使用 ASCII、排序、紧凑 JSON，仅允许有界整数，拒绝 floats/NaN/out-of-range。它没有授予普通 JSON 解析器所容忍的每一种拼写独立的协议身份。M06 `pon_executor.rs:228–246` 用 `n.is_u64() || n.is_i64()` 检查数字，`:298–313` 才进行 canonical 编码；root 也先做完整语法检查（`:327–332`）。因此三项科学记数法中间变化不属于上述有界整数域。

原 `account_archive_prototype.rs:1042–1056` 的 account_row 读取已经在内存里的 Value，并调用 `Account::deserialize(value)`；这个 helper 不接收 raw bytes，也不自行证明 raw canonicality。149 arbitrary 模式先把 raw `-0` 变成 Value(0)，helper 再接受为 u64=0，属于解析与转换的容错，不能据此宣称旧账本的持久化字节 `-0` 合法。

实际持久入口有独立字节检查：`store.rs:3281–3286` 先从真实 BLOB 解析 Value，再编码并要求与 BLOB 完全一致；`authenticated_state_archive.rs:274–292` 对 typed 记录执行同样的 encode/decode 相等检查。149 arbitrary 模式把 `-0` 编码为 `0`，所以旧 `-0` 原字节不满足这道检查。旧版本实际产出的规范 `0` 在升级后仍是 `0`，这是单向重放控制所检验的对象。

157 允许泛型 Value 保留 `-0`，从而扩大了泛型 serialize-roundtrip 的接受边界；typed u64 Account 则拒绝该表示。这个新组合不能被忽略。若将来协议允许外部提交任意 JSON、从泛型记录扩展出新的 signed/state 路径，必须以明确的数字规范和端到端拒绝测试处理，并遵守 fresh namespace/参数承诺要求。当前补丁没有偷改旧规范、修改测试预期或把这个风险包装为已关闭。

## 原 signed / persisted 路径是否经过 Value→Value？

本次追踪的原核心路径如下，均指精确 a1ec：

| 路径 | 实际行为 | 对本次差异的约束 |
|---|---|---|
| `ingress.rs:448–458` response_authority_digest | 原 ResponseAuthority 引用 response.value，直接 to_vec，再喂入原 domain hash | 中间没有 `from_value::<Value>`；本 corpus 的旧规范预映像字节相同，因此同一未改 hash 对这些字节的输出必相同 |
| `ingress.rs:628–645` verify_authenticated_response | raw→typed envelope，要求 typed 编码与 wire 相等，再验签 | 原 `-0` 不具旧 canonical 身份；本 harness 只检验 codec，没有声称验签已跑 |
| `ingress.rs:511–533` authenticate_request | raw→typed Request/Session/nonce，canonical equality 后才验签 | Request 是固定 enum，含字符串/查询数组；不是任意 Value 数字承诺 |
| `authenticated_state_archive.rs:274–292`；`store.rs:3281–3286` | from_slice→原 typed/Value→直接编码与真实 BLOB 比较 | 没有先 Value→Value 再哈希的转换 |
| `ingress.rs:2957` 等 History reader | from_value 到原 Page | Page 字段为字符串、Vec<String>、bool，不存在这三类浮点/超界数字 |
| M06 `tasks_v4.rs:35–53,74–78`、`tasks_v5.rs:37–60,81–85` | from_value 到固定 Record | 字段为字符串/有界整型，先受 canonical/记录规则约束 |

其他 material/policy/model-evidence 的 from_value 调用也使用独立固定类型，例如 Tensor 的 shape/offset 为 u64，模型证据 Task 的 features 为 i16。这些局部静态排查不宣称整个未来扩展接口没有风险。`43/43` 是有限重放证据，不能升级为对所有合法输入的形式化等价定理。

## Cargo feature 合并的实证

`trnm-data-availability/Cargo.toml:37` 的 dev dependency 开启 `arbitrary_precision`；workspace resolver 是 2。Cargo 官方[feature unification 文档](https://doc.rust-lang.org/cargo/reference/features.html)明确：构建 tests/examples 等开发目标时，dev-dependency features 可以参与合并。`--all-features` 也不是自动开启每个外部库的所有 feature。

真正使用完整工程 manifests/锁图运行 Cargo tree 的结果：

| 解析命令范围 | serde_json 生效 features | 结果 |
|---|---|---|
| native `--workspace --all-features -e normal,build,dev,features` | arbitrary_precision,default,std | exit 0 |
| native `--workspace --all-features -e normal,build,features` | default,std | exit 0 |
| fuzz `--workspace --all-features -e normal,build,dev,features` | default,std | 首次缺离线 crate exit101；补齐三个原锁 checksum 包后 exit0，原失败保留 |

这意味着不能只读普通生产 manifest 就声称同次 all-targets 构建产出的 binary/example 一定不受 arbitrary_precision 影响。最终原 workspace lane 的真实 serde_json fingerprint、binary/example 依赖身份由 integration 另行回收；本专项没有把 Cargo tree 冒称完整构建。所有三种图都未开启 raw_value，需与供应链公告的具体条件区别。

## 交付与剩余义务

保留这个最小版本维护升级并记录开发边界是可审阅的候选；它不是混版本协议兼容声明。最终发布前仍需要固定数字/byte grammar、对旧真实签名与持久化 fixtures 作 exact-source gate，并禁止无证据地把泛型 JSON 的新接受集合当作既有共识规则。已证明的有限相同性、已观测的差异、未验证的全域性质应同时保留。
