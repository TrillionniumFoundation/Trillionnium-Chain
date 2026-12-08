# Trillionnium-Chain 密码学使用表与安全边界

审计固定源码：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`，日期：2026-12-07（America/New_York）。
以下行号都属于该 main 提交。近期吞吐候选的局部相同文件不使整条候选自动获得同样结论。
本表核对真实调用，不把依赖包存在、profile 名称或一个签名成功当作全链部署证明。
远端最新BT候选 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 的21相同/6不同文件及
新增noise framing、nonblocking和Curve25519修复见[最新语义补审](LATEST_CRYPTO_DELTA_A1EC973D.md)。
`66963f7a`只是本地未发布donor，不代表远端最新。

## 1. 哈希、签名、传输和内容校验

表内 `crates/` 均指仓库的 `trillionnium/crates/`。

| 组件与实际用途 | 已有实现与精确源码 | 所支持的结论 | 不能由此推出的结论 |
|---|---|---|---|
| PNW1 工作域 SHA-256 | `crates/trnm-crypto-primitives/src/pon_work.rs:164–173`：`TRNM-PON1`、LE16 tag 长度、每段 LE32 长度；`:212–227` 任务身份；`:374–376` 独立 transcript 域；`:747–752` ticket 是 challenge 与 trace 的 SHA-256 | 工作、任务、transcript、ticket 有具体且可重现的域和字节格式；ticket 通过仍须全量重放 | 256 位输出不是全链 256 位或量子 128 位安全证明；哈希命中不证明真实工作，更不证明模型训练进步 |
| 通用开发哈希 SHA-256 | `crates/trnm-crypto-primitives/src/lib.rs:12–24`：另一套 `trnm.domain.hash.v1` 与 BE64 长度格式；`crates/trnm-protocol/src/lib.rs:387–421`：任务结果承诺和对象键 | 实际有域分隔和长度前缀 | 不可混用为 PNW1 的编码；“同用 SHA-256”不意味着相同协议域或授权语义 |
| ML-DSA-65 公钥身份、QTX1 上下文 SHA-256 | `crates/trnm-protocol/src/pq_frame.rs:98–112` 严格 DER SPKI 前缀/长度再作 key ID；`pq_transaction.rs:65–70` network、sender 上下文 | 防止把任意 DER 格式或算法重新解释成这个 profile 的 key ID | key ID 只标识公钥；函数明确不证明公钥数学有效性、当前所有权或授权 |
| TPQ1 payload、QTX1 operation 身份 SHA-384 | `crates/trnm-protocol/src/pq_frame.rs:84–95` 对实际 payload 作域和长度绑定；`pq_transaction.rs:108–117` 逻辑操作 ID 包括 body 与 key ID；`pq_native_accounts_v2.rs:662` 对规范 core 作 SHA-384 | 签名随机性不会使同一 QTX1 操作绕过账户 nonce；实际 payload 有 48 字节承诺 | payload 哈希不替代 sender、generation、sequence、expiry、实际账户状态和签名检查 |
| CPQ1 参数候选的 SHA-512 profile 与分用途承诺 | `crates/trnm-protocol/src/crypto_profile.rs:234–248,250–278`；`:564–585` 将 profile ID、用途、长度、完整字节写入 SHA-512 | 有 64 字节参数身份和显式 hash-purpose 绑定；legacy/candidate 被区分 | `WorkChallenge`、`WorkTicket` 返回 `ExternalNativeWork`，该 API 明确拒绝修改 PNW1；候选不能把现有所有 32/48 字节路径自动升级 |
| 原生 ML-DSA-65 签名 | `crates/trnm-crypto-primitives/src/pq_auth.rs:109–136,152–170,322–344`：RustCrypto 的真实密钥和签名解析、Pure ML-DSA、空 FIPS context、完整消息验签；`:235–257` 为签名实现 | 不是占位 Boolean；未知格式/坏签名拒绝，所读代码没有 Ed25519 OR fallback | FIPS 算法名不证明该运行实例拥有可信随机数、密钥托管、侧信道防护、所有权注册和所有效力路径；调用者仍可错误地把 digest 当完整消息，所以必须审计调用链 |
| ML-DSA-65 / ML-DSA-87 参数研究 | `crates/trnm-crypto-primitives/src/pq_candidate.rs:1–26,124–186`；`pq_profile_auth.rs:62–72`；`crypto_profile.rs:218–231` | 两个参数确有不同 verifier 和固定长度；算法与公钥须由可信调用者给出；65 的公钥/签名是 1952/3309 字节，87 为 2592/4627 字节 | 87 是候选，不是全网已激活 profile；更高参数不能弥补错绑定、过期授权或经典回退路径 |
| Ed25519 开发账户与任务签名 | `crates/trnm-crypto-primitives/src/lib.rs:64–111,127–138` 严格点/签名验证；`crates/trnm-mvcc-fee/src/pon_executor.rs:1703–1708` 实际交易验签；`crates/trnm-pon-node/src/lib.rs:772–799` 的任务/开发身份从公开 `DEV-ONLY-KEY` 派生 | 开发链存在真正的经典签名授权和状态转换；公开身份被清楚命名为测试身份 | 这些路由不抗足够大容错量子机的离散对数攻击，也不是生产秘密密钥托管；它们存在不代表 PQ verifier 自己有 downgrade 漏洞 |
| 账户开发范围的实际硬拒绝 | `crates/trnm-mvcc-fee/src/pon_executor.rs:1209–1245` 强制 `production_activation=false`、`not_mainnet=true` 和无市场价值测试单位；缺失、错类型、孤立 PQ 标记拒绝 | 当前普通账户模式受真实执行边界约束；无法只靠将 JSON production 标志翻转为 true 而获得该实现批准 | 开发 flag 不能构成生产升级机制；不存在由此证明的全链 PQ 发布资格 |
| release-finality-v2 只读证书 | `crates/trnm-pon-node/src/release_finality.rs:1–15,219–244,253–281`：SHA-256 身份、严格 Ed25519 投票、独立 committee/context pins、`n>3f` 等交集条件 | 读取和验证给定证书的实际组件已实现 | 不是已运行的 BFT 协议：该 reader 没有投票、持久锁、pacemaker、网络、安装或外部效力；也不是 PQ 证书体系或去中心化操作者证明 |
| TLS 1.3 混合 KEM 和认证 | `crates/trnm-pon-node/src/ingress/pq_network/tls/context.rs:141–167` 固定 TLS1.3、`X25519MLKEM768`、`mldsa65`、`TLS_AES_256_GCM_SHA384`；`:45–61,103–105,124–129,214–229` 对证书/公钥严格固定 | 有真实混合密钥建立、ML-DSA 认证、AES-256-GCM 和 SHA-384 套件配置；未知算法构造失败，没有 classical-only retry、0-RTT 或 session resumption 路由 | 不能只因握手成功推断应用账户也使用 PQ；CA/key ID 仍有 SHA-256 身份层；加密传输不证明模型正确、保留或当前授权 |
| TCM1 Cell 与旧版本描述符 | `crates/trnm-data-availability/src/cell/manifest.rs:119–141` 提交 chunk 的 SHA-256 与 manifest SHA-256；`cell/version.rs:183–190` 对规范版本元数据作 SHA-512 | 旧 manifest 和完整版本元数据均有明确绑定 | 外层 SHA-512 包住旧 SHA-256 摘要，不会把旧 payload/chunk 碰撞安全升级成 SHA-512；代码自己明确承认此边界 |
| TCV2 实际 Cell 内容 SHA-512 | `crates/trnm-data-availability/src/cell/version_content.rs:256–273,486–491,502–541` 对实际 chunk 和完整有序 payload 加域、长度作 SHA-512；`version_content_closure_v3.rs:128–151` 绑定实际元数据和这些强内容承诺 | 有真实的“完整字节”承诺，且保留旧 SHA-256 校验；不能用缓存成功标记替代本次实际读回 | 必须由当前可信 owner 预先固定 64 字节 pin；单文件校验不是完整模型的全部依赖闭包、权限、持续可用性或 FinalUse |
| BEP52 / magnet / DHT 的定位身份 | `crates/trnm-data-availability/src/cell/bep52.rs:20–39,52–59,108,128–135`：v2 SHA-256 infohash，严格 `btmh:1220`，不接受 SHA-1；`bep52_peer/dht.rs:27–42,101–108` DHT 使用前20字节；`bep52_peer.rs:919–935` 握手也用前20字节 | 符合此实现的 BT v2 定位与握手格式；20字节值是 SHA-256 前缀，不是 SHA-1 算法被启用 | DHT 找到 peer 或握手前缀匹配都不证明内容身份、publisher、当前版本或权限；不能把截断定位键作为最终内容授权 |
| BEP52 完整获取后的内容权威 | `crates/trnm-data-availability/src/cell/bep52_peer.rs:626–635` 比较完整32字节 metadata infohash和规范 info；`:393–474` content 路由每 chunk 与最终完整实际 payload 的 SHA-512；`bep52.rs:184–194` 检查完整 metainfo/piece layers | discovery hint、完整 BT metadata、TCM1/TCV2 pin 各自承担不同职责；正确取得字节后仍按独立内容 pin 校验 | `fetch_cell_bep52_with_content` 与旧 fetch 是不同路由；不能因新路由存在就声称所有旧调用者都强制 SHA-512 |
| 经典 Cell provider 广告 | `crates/trnm-data-availability/src/cell/discovery.rs:1–8,164–165,237–258` 是 Ed25519 签名的有限开发 rendezvous | 广告身份、上下文、序号与有效期可检查 | 广告不证明端点实际控制、可取回字节、独立保管、保留期限、模型选择和安装许可；不能将此路径计作全链 PQ |

## 2. 抗量子判断应如何成立

标准化 ML-DSA 和 ML-KEM 分别处理签名和密钥建立；它们的安全依赖各自的数学与实现假设。
这不是 PoN 挖矿公平性、可用性、难度调整或 Hepta 模型改进的证明。参见 NIST 的
[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) 和
[FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)。

对于哈希，应对每个真实用途分别定义抗原像、第二原像、碰撞、多目标、Fiat–Shamir
以及整个运行寿命的查询预算。理想量子原像搜索的平方根规模和通用量子碰撞算法的
立方根查询规模是不同问题；后者还涉及空间/时间假设，不能合并成一个无条件的
“SHA-256=128位全链PQ”结论。BHT 的原始研究是
[Quantum Algorithm for the Collision Problem](https://arxiv.org/abs/quant-ph/9705002)。

BT v2 本身选择 SHA-256 的 infohash 和 Merkle 数据结构，官方协议还要求正确的
piece layers；对应定位、内容与模型授权三个层面应分开设计。
[BEP52 原文](https://www.bittorrent.org/beps/bep_0052.html)。

本次 main 的 `config/pon/pq128-lifetime-composition-current-v3.json:2,8,404`
仍保持真实寿命失效界为 null、覆盖证明为 false、全链资格为 false。
读到的 `docs/security/ACCOUNT_AUTHORIZATION_DEVELOPMENT_BOUNDARY_20261110.md:84–93`
也明确生产合格集合为空。此处的正确结论是“有真正 PQ 组件，尚无完整 PQ 系统保证”。

## 3. RISC Zero 漏洞的精确范围

`config/pon/w1-upstream-security-v1.json:40–46` 保留历史研究 profile
`trnm-w1-risc0-3.0.6-poseidon2-join-v2`，当前批准集合为空。
[上游 GHSA-g6qg-9j8p-7j87](https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87)
于2026-11-11披露的具体攻击是：已有有效 Groth16 receipt 的证明者可以利用
claim digest 输出 limb 的欠约束/非规范分解，使另一个攻击者选择的 ReceiptClaim
被相同 control root 接受。recursion 的 BIT_AND_ELEM 模素数重组以及 Groth16 wrapper
输出 limb 缺少范围约束是公告列出的两个原因。

公告的受影响范围是 `risc0-zkvm <3.1.0`、`risc0-circuit-recursion <4.1.0`、
`risc0-groth16 <3.0.6`。修复包含重新生成 rv32im/recursion 电路、更新 control identity、
修复 Poseidon254、采用新的 Groth16 setup/verifying key 和重新生成旧 receipts。
不能把“顶层 SDK 显示新版本”视为完整修复。

这是具体实现与证明组合漏洞，不是已经证明“所有 hash-based STARK 理论被破解”，
也不是本次已在 Trillionnium 原生 PNW1 重放路径成功伪造有效工作。
当前原生 PNW1 full replay 与该研究 profile 需要分别审计。

本次 `w1_upstream_security.py --require-current` 真实执行首先遇到 sparse 工作副本缺失
历史 `succinct.bin`，该原始失败保留在 `main-probe/`。因此本次不能声称已经通过真实旧
receipt 到达 current-profile 拒绝分支；源码 `scripts/ci/w1_upstream_security.py:291–296`
明确拒绝旧 profile 的 current-use，独立 fixture 控制通过，二者证据范围不同。

## 4. 补齐 PQ 发布资格需要的交付

1. 固定所有产生效力的真实入口与 owner：账户、任务、provider、版本发布、升级、
   迁移、恢复、撤销、FinalUse 和外部效果，禁止将未验证 descriptor 直接提升为 owner。
2. 为每个入口固定当前算法、参数、完整消息语法、独立 key pin、generation/sequence、
   有效期与可恢复单调状态。保留 legacy 开发研究路由，但不能把它们算进生产 PQ 资格。
3. 将候选 SHA-512 内容和参数路由接到实际消费者，明确旧路径何时退出；对错误类别、
   缓存、冷重启、reorg、撤销和算法协商做独立验证。
4. 建立按用途与寿命计算的密码学失败预算和实际实现映射，保持未知量为未知；不能让
   JSON flag、一次 TLS 握手或单机签名 benchmark 代替这份组合证明。

本表相应源文件的 SHA-256 记录在 `crypto-source-identities.json`；表内行号和主线 SHA
构成可审阅的依据，表本身不等价于经过形式化验证的全系统调用图。
