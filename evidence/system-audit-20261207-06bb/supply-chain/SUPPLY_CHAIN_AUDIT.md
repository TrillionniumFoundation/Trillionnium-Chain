# Rust 供应链补审与最小依赖修复

## 结论与适用范围

本专项实际发现并修复了当前候选两个完整 Rust 锁图中的 `serde_json 1.0.149` 已公开公告版本命中。最小修改为 native/fuzz 的两个锁文件及 fuzz 的显式版本 pin；没有删除依赖、feature、后端或 advisory，也没有缩减工程图。修复后，固定官方 RustSec 数据库的补充扫描为两个图各零项公告、零项警告。官方 sparse index 的独立完整读取也没有发现被撤回版本或校验和不匹配。

这不表示升级完全没有行为变化，也不代替工程原有的 `cargo-deny 0.20.2` 全 features/frozen、licenses/bans/sources 等 gate。149/157 在 `arbitrary_precision` 下确有 JSON 语义差异，详见 [JSON_COMPATIBILITY.md](JSON_COMPATIBILITY.md)。本次源码仍属于未激活的开发候选，不能据补充扫描授予生产、共识或模型安全资格。

### 源码身份

| 对象 | 精确身份 | 本次用途 |
|---|---|---|
| 公开 main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 两张原锁图的历史对照 |
| 真正远端最新 BT 候选 | `a1ec973d8be0927f2ad3ee877074f67cc8e27770` | 当前两个完整锁图、28 份 Cargo manifest、原始目标入口 |
| 本专项最小修复 | 上述 a1ec 加三文件补丁 | 仅 serde_json 149→157；没有合成一个已提交 SHA |
| 本地 66963f7a donor | 未发布的另会话工作树 | 不用作远端最新版或当前依赖图的身份 |

原锁、逐文件身份与 manifest 扫描在 [supply-chain/source-identities.json](supply-chain/source-identities.json)、[supply-chain/latest-manifest-feature-scan.json](supply-chain/latest-manifest-feature-scan.json)。这次不修改另一仓库 Hepta。

## 公告与实际可达条件

| 官方公告 | 原 main 两锁 | a1ec 两锁 | 影响边界 |
|---|---|---|---|
| [RUSTSEC-2026-0620](https://rustsec.org/advisories/RUSTSEC-2026-0620.html) | `curve25519-dalek 5.0.0` 版本命中 | 已是 5.1.0，未命中 | 需要有问题的 AVX-512 backend 实际编译并选中；serial/fiat/AVX2 不因此受影响。官方对 Ed25519 路径描述的是合法签名可能被错误拒绝，不能扩大为通用伪造签名。a1ec 已有该升级，本补丁不再修改 dalek。 |
| [RUSTSEC-2026-0649](https://rustsec.org/advisories/RUSTSEC-2026-0649.html) | serde_json 149 命中 | 149 命中 | `raw_value` 特性及特定 Map→RawValue 反序列化路径可绕开验证。不能把版本存在当作项目已有可用的注入入口。 |
| [RUSTSEC-2026-0650](https://rustsec.org/advisories/RUSTSEC-2026-0650.html) | serde_json 149 命中 | 149 命中 | `raw_value` 特性下，保留字段触发 Value 递归重解析，可能绕过常规深度限制并导致栈溢出。 |

两个 serde 公告是 **12 月 6 日报告、12 月 7 日公开**；最低修复版本为 1.0.157。官方说明及原漏洞讨论是 [serde-rs/json #1383](https://github.com/serde-rs/json/issues/1383)。没有把所有 parse/serialize 路径归为受影响。

本专项读取完整的 28 份 native/fuzz manifest，并对两锁中 serde_json 的所有直接外部父包 `wit-component 0.244.0`、`wit-parser 0.244.0` 校验了原 crate 归档和 feature 声明。未发现 `raw_value`、`RawValue` 或 `unbounded_depth` 被声明/使用。serde 源码中相关分支又有 `#[cfg(feature="raw_value")]` 条件。实际 Cargo feature 解析进一步显示：native 包含 dev dependencies 时为 `arbitrary_precision,default,std`；排除 dev 时为 `default,std`；fuzz 为 `default,std`。均没有 `raw_value`。

因此，对本次固定图的适当定性是：**公开漏洞的条件性版本命中，已做最小维护升级；未证明这个工程当前存在可利用的 raw_value 路径。** 这与 cargo-audit 根据版本报告命中并不冲突。原 Hepta wire harness 固定的 serde_json 1.0.154 同样是条件性版本命中；其 exact manifest 的 features 仅为 default，不含 raw_value。该 harness 只证明原 WireAck excerpt 的 11 个依赖身份，不能代表整个 Hepta workspace 的 feature 合并图。

integration 另观察到原规定 `cargo-deny 0.20.2` 安装图使用 serde_json 1.0.150；这是 gate 工具自身依赖的条件性版本观察，不是本项目锁图的一部分，也没有证明工具的危险分支可达。本专项没有擅改规定工具版本。

## 官方扫描如何执行

使用官方发布的 `cargo-audit 0.23.0` musl 预编译包，放在独立任务目录，没有安装到全局环境。它是补充审查工具，不冒充原 rust-baseline gate。

- 发布包 SHA-256：`4f01c74ed84b2dffd0b1d37012a62cdf2a92c96e25bdf8eec7fcc0d4d3eb7811`，与 GitHub 官方 release API digest 一致。
- 实际工具 binary SHA-256：`ae133cc7bdfc6d61d1f9d000da3259423f1a232e6275e9ade45b4b4c67207b64`。
- 官方 RustSec advisory-db commit：`b5747e8b3a855e37e7667a550df07110e553de13`；tree `7ac5ac3d8535889fd9f67bb7b78016c7fb53585f`；工具报告 1,627 条公告。
- DB origin、HEAD、tree、时间及 clean status 单独留证。工具 JSON 的 `last-commit=null` 不能替代这个外部核对。
- 命令是 `cargo-audit audit --file EXACT_LOCK --db PINNED_DB --no-fetch --no-yanked --deny warnings --json`，没有 ignore ID、目标 OS/arch 筛除或 severity 过滤。

| 固定输入 | 全图包数 | 原扫描 exit | 公告条数 | 修复后 exit / 公告 |
|---|---:|---:|---:|---|
| main native | 188 | 1 | 3 | 不修复历史 main |
| main fuzz | 155 | 1 | 3 | 不修复历史 main |
| a1ec native | 188 | 1 | 2 | 0 / 0 |
| a1ec fuzz | 155 | 1 | 2 | 0 / 0 |

全部原始失败保留。修复后的两个图 warnings 均为空，输入锁 SHA 前后不变。证据：[原扫描 receipt](supply-chain/native/scan-receipt.json)、[修复后 receipt](supply-chain/native/after-audit-receipt.json)、[native JSON](supply-chain/native/after-native.json)、[fuzz JSON](supply-chain/native/after-fuzz.json)。

原生 yank 检查先因空 sparse cache 无法查到 crate，后续在线尝试也有 HTTP 超时；这些输出不被改写为完整通过。为闭合该读取缺口，独立脚本直接读取 `index.crates.io` 官方记录，采用四个有限并发读取、12 秒单请求超时、零自动重试，覆盖 main/a1ec/fixed 六张图的并集：**153 个 crate 名、167 个精确版本，全部找到，所有 checksum 相同，零 yanked**。每个完整原响应以 gzip 保留，并绑定 response SHA、ETag、Last-Modified、取回时间。它只证明这个时间点的 registry 状态，不替代 cargo-deny 的 policy checks。

证据：[官方 index 完整报告](supply-chain/native/official-index/report.json)、[原生在线失败 receipt](supply-chain/native/online-yanked-receipt.json)、[执行脚本](supply-chain/scan_official_index.py)。

## 最小修复及图一致性

[serde-json-1.0.157-minimal.patch](supply-chain/serde-json-1.0.157-minimal.patch) 只含：

1. `trillionnium/Cargo.lock` 中 serde_json 版本与 checksum。
2. `tests/fuzz/Cargo.lock` 中相同两字段。
3. `tests/fuzz/Cargo.toml:23` 的精确 pin 从 `=1.0.149` 改为 `=1.0.157`。

补丁 SHA-256：`880153c4ddfc2ee76a1018b0b691d364f9777079a14a086beb021265374742dd`。

官方 index 中 1.0.157 未 yanked，checksum 为 `debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc`，MSRV 1.71，小于项目指定 Rust 1.95。两个完整图经真实 Cargo 1.95 resolver 更新，188/155 包数不变，其余每一个 package record 及 serde_json dependency edge 完全相同。实际解析耗时约 31.35 秒和 26.52 秒，非手写修改锁后冒称 resolver 成功。

| 修复后文件 | SHA-256 |
|---|---|
| native lock | `ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da` |
| fuzz lock | `00d729611b9d2314630863472321e69c5cb7c7cdde643e4c0901c036d4e25694` |
| fuzz manifest | `f79cc9c81e3e6d449a8288d4b676994b655e82eca842c71b5197e4f52423abe5` |

解析 snapshot 包含真实 a1ec 的 28 份 manifest 和 501 个原目标入口；没有 stub，没有跑 project 编译。原 resolver receipt 写入的 `compiler_invocations:0` 并非插桩计数，专门的 [scope correction](supply-chain/native/resolver-receipt-scope-correction.json) 已保留：只可说没有请求 cargo build/test，不能排除 Cargo 调用 rustc 作版本探测。

root 正按已有 current-source 机制重绑新 lock 及派生身份；历史 inputs、old map、HOLD/null 和证明责任不应被全局替换。最终精确提交上的完整构建、Clippy、source-integrity 与 cargo-deny 由 integration lane 独立承担，本专项不预报其通过。

## 完整证据与未关闭边界

原始扫描、后扫描、官方 index、源固定 codec 控制、Cargo feature 解析及相关官方公告原件保存于 [supply-evidence-bundle-v1.tar.gz](supply-chain/supply-evidence-bundle-v1.tar.gz)，1,984,683 bytes，SHA-256 `a14b0021480033bfe62430f982075633ad6f9d29aef4e465dd53e5f5cf8485e9`。回收时逐项检查了全部 1,880 个成员的大小与哈希，271 项非 advisory-db 文件同时解出供直接审阅。[成员清单](supply-chain/supply-evidence-bundle-v1-manifest.json) 与 [回收记录](supply-chain/recovery-manifest.json) 保留。

本补丁关闭的是固定候选锁图的已知公告版本维护缺口。任意 JSON 的混版本一致性、全工程 gate、未激活网络的共识安全下界、QROM/生命周期证明以及模型进化效用资格，均不能由它推出。签名预映像与持久字节的具体证据和剩余兼容边界必须连同下一份报告阅读。
