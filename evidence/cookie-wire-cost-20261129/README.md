# Cookie wire 复用与局部 id 复用：原 native 等价验证

本次候选消除了原 Cookie 签名消息构造中的整对象字符串复制，并把同一不可变 Stage::Solution 的三次直接 id 计算复用为一次。原 native PublicV3 控制与严格 Clippy 已通过。原四秒 pressure 确认目标仍未闭合。

## 变更与源身份

唯一生产源码路径是 [public_v3.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/244aa2d764b18e895d21bffceea033dcd2cde248/trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs)。

| 项目 | 值 |
|---|---|
| native 对照基线 head | `244aa2d764b18e895d21bffceea033dcd2cde248` |
| native 对照基线 tree | `f3fe732356affc3c1d05eb68ed73bec23ebe3c7b` |
| 独立 stacked draft 的父 head | `7b84a9b008bd8f2237b8b1edb086b88cbb14e050` |
| 独立 stacked draft 的父 tree | `4a3c18d7e5950a0b56bf9b2233436b45e22f42ae` |
| 原 public_v3.rs SHA256 | `adcb9ecd12ad17c885c44f987c6f3bf885a23d7aeb18729ef2fddcb30f86e89c` |
| 候选 SHA256 | `be1eb61720877f37e2ca9ad056966683887e4988a4d1c696a4faad464da6e3eb` |
| 候选 Git blob | `3cdaaeed37ee6bd7169ec49327fb609039cd300d` |
| 候选字节数 | 451,148 |
| 全 native 快照变化 | 已核 1,838 文件中仅这一源文件变化 |

原 unsigned() 内已有的二十字段借用表示被提升为私有 CookieWire。无省略符的 Cookie 全字段解构继续约束字段增补；字段顺序与类型保持原值。unsigned() 仍清空 MAC 和 signature；server_message() 只清空 signature，MAC 继续参与签名消息。两个原签名域、原散列函数、Cookie 的原反序列化约束均未改变。

Stage::Solution 先执行原 server.validate，再拒绝坏 magic，然后计算 id、比较 id、检查 winner、验证 caller、记录观察、执行 spent.reserve。三个直接 id() 调用使用同一不可变 Cookie。verify_caller 内部的原 id 绑定保持独立，没有跨请求或跨 Stage 缓存。

该源码变更没有调整 Host 读取、CPU 额度、冷信用、时间窗、排队、调用者特权、取消、拒绝计数或 FinalUse。

## 实际原生验证

原实现先加入独立 clone oracle；候选随后运行完全相同的控制。两侧均为 289 项通过，不能把这个数字描述成未加入新 oracle 的原生产源测试数。该 oracle 使用原 Cookie 自身的 Serialize derive，覆盖两个原签名域、全部二十字段的逐项扰动、转义/Unicode、标量 0/max 边界、MAC 继续受承诺、仅 signature 省略，以及原对象字节/id 保持不变。原 unsigned 字段顺序与原全部字段控制保留。

| 检查 | 原实现 + 新 oracle | 候选 |
|---|---:|---:|
| PublicV3 非 ignored 控制通过 | 289 | 289 |
| 失败 | 0 | 0 |
| 原 explicit cost experiments ignored | 2 | 2 |
| 其他 Node tests filtered out | 1,353 | 1,353 |
| 功能 suite 执行时间 | 19.68 s | 19.71 s |
| 严格 Clippy `-D warnings` | — | exit 0 |
| rustfmt 检查 | 格式化后执行 | exit 0 |
| 原 locked/offline Cargo graph | 原输入 | exit 0，26 workspace packages |

以上 test_seconds 是单次功能 suite 的执行时间，不能解释为性能收益。对应 Cargo 命令总墙钟（含编译和测试）分别为 374.42 s 与 333.35 s，编译缓存条件不同，也不构成速度比较。没有新增组件性能 benchmark。

原两个 ignored 控制分别是同二进制 body/Packet ABBA 和 paired PQ authentication complete cost；其原 ignored 原因和全部同名结果在证据中保留。

原 Rust/Cargo/Clippy 为 1.95.0。使用独立 Cargo cache 和 target、`--offline --locked`、`-j 2`，不改 Cargo.toml 或 Cargo.lock。此执行环境保留原 SQLite build script 的 loader-set **UNQUALIFIED** 警告，不能作为生产 I/O qualification。此 native 快照并非完整当前远端树；历史 example inventory 与父版不同。完整当前树的 source correspondence、required CI 和原 pressure 验收仍须在最终发布源上核对。

## 当前源绑定与保留的原控制

独立出版以实际已发布的 `7b84a9b` 为父；其新增因果特征证据及原 selected-readout builder 完整保留。除唯一生产文件外，更新唯一 development plan 与六个既有 current lifetime/composition/corpus map 或 reader 的派生身份。21 个 lifetime 声明源路径里只有 public_v3.rs 的身份改变；2,647 个 corpus 声明路径及其固定成员集合保持原样。所有 frozen model/source lock、原规则/测试、资格字段和拒绝条件不变。

原四套 `test_pq_lifetime_current_v2`、`test_pq_lifetime_composition`、`test_pq_corpus_current_v2`、`test_pq_chain_claim_guard` 共 **160 项**真实通过，0 失败，没有新增或删改这些测试。逐项原输出与执行身份在 [当前源验证回执](INTEGRATION_CONTROLS.json) 和 [原控制日志](integration-controls.zip) 中。此验证核对当前声明源和负例拒绝，仍不提供原 4 秒确认目标、冻结安全定理或模型能力的成功证据。

## 完整证据

[原始证据胶囊](cookie-wire-native-controls-481716a03823.tar.gz) 为 499,342 字节，SHA256：

`ed9b87bf98db06cc55ba06461f647d70b420d68a596485462280329eb6ff5a33`

61 个成员全部在 Mac 独立解包并按 manifest 核验。manifest SHA256 为：

`9481a2809c9a60cb8dd33cccdee827adff03741fc8370cad27ece427c9ec616f`

胶囊保留原 source、baseline+controls、candidate、差异、所有 native stdout/stderr、源快照 pins、原 Cargo 输入、逐命令记录、结果逐项对照、原始执行 runner 与封存器。baseline ELF 在候选重编译前未单独封存，因此其二进制 hash 不存在；完整原执行源、命令与原始输出仍保留。候选 ELF 的实际 hash 另记于 OBSERVATION。

[独立审查](INDEPENDENT_REVIEW.json) 由另一 agent 只读完成，没有代替实际测试。[封存验证回执](VERIFIED_NATIVE_RECEIPT.json) 与[执行环境限制记录](ENVIRONMENT_LIMITATIONS.json)保留范围和失败边界。DESIGN_REVIEW.md 是执行前冻结的设计记录，其“正在运行”状态描述的是写入当时。

## 四秒目标继续保持原条件

最新已审阅基线是原 head `244aa2d` 的 [原 workflow run 46205395932](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46205395932)，包括 head 和 prospective merge 两个 lane 的 original/fresh 运行。四组 baseline 均确认 1 笔，四组 pressure 均确认 0 笔。原 original 子程序返回 0，但业务 reader 明确拒绝 `CONFIRMATION_TARGET`；fresh 子程序返回 101，记录 `FRESH_NATIVE_TEST_FAILED`。两 lane 的 Host 错误列表均为空；native 二进制 SHA256 在执行前后及两 lane 均一致。这是实际业务截止失败。

四组 pressure 的 7 次诚实 Submit 全部成功，最后一次分别在 1.003、1.698、1.201、1.887 秒结束；独立 History replay 随后遇到原 `PUBLIC_REQUEST_DEADLINE`。第一轮冷信用等待约 0.303–0.401 秒，后续已成功取得信用的重放仍有截止失败。原内核观察同时显示共享父 cgroup 的配额限流；这些全父组计数不能解释成某一个线程的独占延迟。完整路径、四份报告身份、原始失败和范围见 [当前压力基线分析](CURRENT_244_PRESSURE_PATH.md)、[原执行源与 Host 回执](CURRENT_244_SOURCE_AND_HOST.json)及[只读派生胶囊](read-only-critical-path-evidence.zip)。分析没有运行新的 native 测试。

本次消除冗余复制与重复 id 计算没有提供该目标已改善或已通过的证据。下一次实际验收必须保持原 4 秒、CPU 25000/100000、16 压力客户端、原冷账户、原所有 Host/guard/FinalUse 检查。独立 stacked PR 使用原 `pull_request` required workflow 自动验收，不另发重复 dispatch；不能在工作站伪造原 CI Host 身份。

组件等价通过不能授予模型学习收益、PoUW 奖励、生产激活或全系统 blocker 闭合。封存时 `confirmation_gate_closed=false`、`full_required_ci_pass=false`、`final_use_verified=false`。最终发布身份与后续原 required CI 结果须使用独立回执确认。

