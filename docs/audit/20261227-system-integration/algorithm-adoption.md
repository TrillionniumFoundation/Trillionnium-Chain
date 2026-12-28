# Chain / Hepta 算法采用与用途清单

## 固定来源和证据边界

- Chain：`66585be5b018df47fcc005ea9cb9ef544dd3e88d`。
- 配对 Hepta：`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。
- 范围：Packet、Cell/chunk/release、artifact/selection、持久状态完整性及相关传输入口的直接源码调用、模块装配、依赖和 feature。下表“普通源码”表示未被测试条件排除的已装配实现；不表示本轮重新编译、实际部署或完整闭环验证。
- 本清单仅记录采用与配置；不把标准算法采用解释成模块资格或端到端抗量子证明，也不评价工作原语或密码数学基础。

## Chain：直接采用的算法与边界

| 用途 | 实际算法和编码绑定 | 源码范围与正确解释 |
|---|---|---|
| 通用域哈希 | **SHA-256**；`hash_domain` 对 domain 和各 part 使用长度前缀 | 普通库入口，`trnm.domain.hash.v1` 与 PoN wire 的另一种编码分别保留，不能仅凭同算法名认定两者兼容。[C1] |
| Packet / block 标识 | **SHA-256**；`Packet::id` 取得 trace 后调用 `Header::block_id`，后者以 `block` tag 绑定编码 header 与 trace | 当前 Node 普通实现；只登记身份调用链，不审查工作原语。字节承诺不授予执行权限。[C2][C2a] |
| Cell payload 和 storage chunk | **SHA-256**；分别流式覆盖完整 payload、单个 chunk 的实际字节 | 当前 Cell store 普通实现；接收后重新比对 chunk digest。[C3] |
| Cell / release / dependency closure 标识 | **SHA-256**；TCM1、TCR1 和 closure 使用各自域前缀及规范编码 | 已装配 Cell 库路径；合法内容身份仍需既有 release、loader 和 FinalUse owner。[C4][C4a] |
| BEP 52 storage binding | **SHA-256**；16 KiB transport leaf、piece/root、info bytes 与 mapping 各按所属格式计算 | 普通 Cell 模块中的显式 profile；storage chunk digest 与 BEP 52 piece root 是不同字段与计算格式，不能互换。[C5] |
| Release bundle V0 | **SHA-256**；`Digest32V0::hash` 对 domain 和各 part 作长度编码，另有 bundle/SBOM/provenance 的规范摘要 | 普通 release 库合同；该库明确不凭摘要宣称 reproducible build、发布或 release readiness。[C6] |
| TPQ1 payload 与 key identity | payload commitment：**SHA-384**；ML-DSA-65 DER SPKI key ID：**SHA-256** | 显式 TPQ1 命名空间；preflight 只检查帧和绑定，后续仍需签名 verifier 与 state/nonce owner。[C7] |
| CCH1 / TCM2 / RAC1 完整内容承诺 | **SHA-512**；完整内容字节连同 kind/context/长度进入新承诺；RAC1 同时核对旧 SHA-256 locator | 候选命名空间，虽有普通库模块接线，却不自动升级 TCM1 依赖、CURRENT、安装或恢复权限。[C8][C8a][C8b] |
| 原有签名 helper | **Ed25519**，`ed25519-dalek` 的 sign / strict verify | 普通库仍保留；PQ 库可用不代表现有签名消费者全部迁移。[C9] |
| PQ message / Cell publisher | **Pure ML-DSA-65**；`PqNativeVerifier` 的 exact-message 路径与 Cell release authorization 实际相连 | RustCrypto verifier 为普通依赖；OpenSSL signing adapter 需要 `pq-native-openssl`。通用 `verify_ml_dsa_65` 另显式接收 context，不能把所有函数都统称为无 context。[C10][C10a] |
| TUF TAP 21 窄适配器 | **SHA-512 + Pure ML-DSA-65**；对规范化 `signed` 内容摘要后，签 `tuf` 版本前缀与摘要组成的消息 | 普通导出 adapter；不是完整 TUF client，不拥有 threshold role、root rotation、freshness 或 activation。[C11] |
| V3 恢复根 | commitment：**SHA-512**；固定 **ML-DSA-87 2-of-3 AND SLH-DSA-SHA2-256s 2-of-3** | native verification 受 `pq-native-openssl` 控制，release owner 模块另受 `pq-root-v3` 控制；ML-DSA 使用 RustCrypto，SLH-DSA 使用 OpenSSL EVP。未验证部署资格。[C12][C12a] |
| 显式 PQ TLS profile | **TLS 1.3**；group `X25519MLKEM768`，signature `mldsa65`，cipher suite `TLS_AES_256_GCM_SHA384`；CA DER pin 使用 SHA-256 | `pq-native-openssl` 下的独立入口，原 PNQ2 仍是 signed plaintext。固定 TLS 配置不证明实际公网协商；其 key schedule 委托 OpenSSL，本次未独立追踪 provider 内部 KDF。[C13][C13a] |

Chain 的直接 `sha2 = "0.10"` 在固定 lockfile 中对应 `0.10.9`；lockfile 还含 `sha2 0.11.1`，不应把传递依赖版本直接写成所有协议调用的版本。`ml-dsa = 0.1.3`、`ed25519-dalek = 3.0.0`、可选 `openssl = 0.10.81` 均有固定依赖证据；`openssl-sys = 0.9.117` 不等同于部署主机的原生 OpenSSL/provider 版本。[C14]

`pq_candidate` 另外导出 ML-DSA-65 / ML-DSA-87 参数候选；这里只登记名称和模块边界，不据候选 API 推断协议激活，也未审阅其研究实验。[C15]

## Hepta：普通 owner 与其他传输入口

| 用途 | 实际算法与绑定 | 源码范围与正确解释 |
|---|---|---|
| 通用内容、artifact、selection 摘要 | **SHA-256**；`Digest32::of_bytes` / builder，`canonical_digest_v1` 为规范化编码后计算 | `hepta-types` 普通库；artifact owner 对实际 payload 比对 `manifest.bytes_digest`，selection 摘要绑定 signing bytes 与 signature。[H1][H1a][H2][H4] |
| 普通 Agentd effect payload / receipt | **SHA-256**；`Sha256Digest::for_bytes`，发送前检查 wire payload，HTTP contract 使用明确 payload digest header | 当前 Agentd `HttpProviderEffectAdapter` 路径；摘要仍不能重建丢失的原始 packet，也不等于 Chain durable-submit 接线完成。[H3][H3a] |
| Artifact current-head / selection 验证 | **Ed25519**，`ed25519_dalek::VerifyingKey::verify_strict` | 普通 artifact owner / selection 实现；Agentd Cargo 直接依赖该库。没有把这些调用归为仅历史代码。[H2][H4][H4a] |
| Runtime 持久状态与数据库行校验 | **HMAC-SHA-256**；算法标签 `hmac-sha256-v1`，domain 与 payload 分别长度编码；key ID 使用 SHA-256 | `hepta-runtime` 的普通读取/验证路径；所读 `protect_row` 写入辅助函数受 `cfg(all(test, unix))` 控制，未把它当作生产 writer。[H5] |
| 本地 secrets 文件 KDF | **scrypt**，由 `age::scrypt::Recipient` / `Identity` 调用 age encrypt/decrypt | 当前 `LocalSecretsBackend` 普通实现；密钥口令从 OS keyring 取得/创建。只确认采用与调用位置，未验证已部署参数、恢复流程或所有 secret consumer。[H6] |
| 远程 exec-server relay | 显式 **`Noise_hybridIK_X25519+MLKEM768_AESGCM_SHA256`**；实际泛型绑定 X25519、ML-KEM-768、AES-GCM、SHA-256 | `exec-server` 普通模块和依赖已接线；这是远程 exec relay 的另一路径，没有证明 Agentd HTTP effect 或 artifact selection 使用它。没有新增握手/互操作试验。[H7][H7a] |
| 普通 HTTP client 的 TLS | 可选 transport-default / rustls；rustls helper 安装 aws-lc-rs provider，并检查支持 `ECDSA_NISTP521_SHA512` | provider 支持检查不是某次连接已采用该证书算法。HTTP builder、route 和 native-tls/rustls 路径分别存在；本次实际协商的 TLS 版本、KEM、证书 suite 和 KDF 参数均未观测。[H8][H8a] |

Hepta workspace 的算法依赖声明包括 `sha2 = "0.10"`、`hmac = "0.12.1"`、`ed25519-dalek = "3.0.0"`、`clatter = "2.2.0"`（启用 ML-KEM / 25519 / AES-GCM / SHA features）、`rustls = "0.23.46"`（aws-lc-rs）。`age = "0.11.1"` 还有本地 `third_party/age-0.11.5-i18n` patch；这里只报告依赖声明与替换来源，没有把它们冒充新生成的完整 resolved dependency graph。[H9]

## 仍需独立验收的边界

这份清单闭合了上述入口的算法名称、用途和启用范围，不闭合部署配置、实际协商、跨实现向量、模块验证或全系统迁移。Packet 身份、Cell 内容身份、发布签名、当前撤销头、selection 和 FinalUse 仍是不同 owner 的合同。没有在已读 Chain owner 路径确认独立的项目级 KDF 调用；TLS/Noise 内部 key schedule 与其他传递依赖算法留作未核验范围，不能靠库名称补写具体参数。SHA-256、SHA-384、SHA-512 的不同域和编码应分别保留，不能只更换一个算法字符串宣称迁移完成。

## 固定源码链接

[C1]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/lib.rs#L12-L25
[C2]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/lib.rs#L305-L309
[C3]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/store.rs#L503-L520
[C4]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs#L112-L263
[C5]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs
[C6]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-release-bundle/src/lib.rs#L1-L40
[C7]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-protocol/src/pq_frame.rs#L86-L112
[C8]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-protocol/src/content_commitment.rs#L246-L291
[C9]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/lib.rs#L127-L143
[C10]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs#L152-L348
[C11]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_auth/tuf.rs#L1-L18
[C12]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3.rs
[C13]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/pq_network/tls/context.rs#L103-L158
[C14]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/Cargo.lock
[C15]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_candidate.rs#L1-L40
[H1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-types/src/digest.rs#L7-L41
[H2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/selection.rs#L308-L344
[H3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/automation_effect_host.rs#L431-L433
[H4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L577-L653
[H5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-runtime/src/lib.rs#L694-L736
[H6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/secrets/src/local.rs#L237-L385
[H7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/exec-server/src/noise_channel.rs#L14-L41
[H8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/http-client/src/client_builder.rs#L305-L342
[H9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/Cargo.toml
[C2a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-protocol/src/pon_wire.rs#L19-L28
[C4a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/closure.rs#L257-L261
[C8a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/content_v2.rs#L1-L23
[C8b]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-release-bundle/src/content_v1.rs#L80-L107
[C10a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-data-availability/src/cell/pq.rs#L287-L307
[C12a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-release-bundle/src/lib.rs#L9-L16
[C13a]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/pq_network.rs#L1-L6
[H1a]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-types/src/canonical_digest.rs#L85-L97
[H3a]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/model-provider/src/provider_effect.rs#L42-L92
[H4a]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/Cargo.toml#L55-L68
[H7a]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/exec-server/src/lib.rs#L24-L25
[H8a]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/utils/rustls-provider/src/lib.rs#L1-L38
