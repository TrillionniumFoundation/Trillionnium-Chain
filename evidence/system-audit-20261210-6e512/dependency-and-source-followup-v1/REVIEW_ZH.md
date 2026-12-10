# 新依赖公告、实际默认告警与固定来源范围

日期：2026-12-10，America/New_York。本文记录防御性来源核对；资格保持HOLD，不包含漏洞复现。

## Ark 传递依赖

继续核对新正常证明工具链时，真实官方索引显示所选传递依赖 ark-crypto-primitives 0.5.0 已被 yanked，并已有 0.5.1。本轮进一步实际读取 RustSec 官方数据库，固定 commit b6bd079d7ce4e1ea314929f0f34728f9a4bef488、advisory blob ef3c27e85cdd094f1ed4be01777386a4500260b0，确认 RUSTSEC-2026-0664 于 2026-12-09 发布，补丁版本为 0.5.1 与 0.6.1。

公告限定在 MultiPath::verify 的 Merkle 多证明验证完整性；单路径和 R1CS gadgets 不在该公告影响范围。依赖图出现这个 package，不等于当前 W1 的选定 features 或实际调用路径触及受影响函数。当前记录的是需要处置和核对可达性的传递依赖问题，没有执行攻击复现，也未据此宣称当前 PoN 已被攻破。

处理方式是保留旧锁和原失败记录，用正常 Cargo 解析形成新候选锁，再对精确新图重新编译、生成和验证正常回执。版本字符串、non-yanked 状态及通过构建分别不等于新后端的完整 soundness/PQ 验收。

来源：[固定 RustSec 官方原文](https://github.com/rustsec/advisory-db/blob/b6bd079d7ce4e1ea314929f0f34728f9a4bef488/crates/ark-crypto-primitives/RUSTSEC-2026-0664.md)。网页抓取失败，以上事实来自实际取得的官方 GitHub 文件及固定 blob；未把第三方摘要或不可访问页面当作已读一手证据。

## 默认分支告警与候选来源

随后实际只读取得 GitHub 默认分支全部 48 条 open Dependabot 明细（4 high、11 medium、33 low），对应 38 个不同 advisory、9 个 manifest 路径，没有分页遗漏，也没有修改告警状态。48 是告警—路径记录数，不是当前候选的 48 个已复现漏洞。

| 包 | 平台记录数 | 已核对范围 |
|---|---:|---|
| filelock | 30 | main 固定为 4.2.4，fc98aad 普通 requirements 已为 4.4.2；这些记录的修补版本字段为 4.3.0，不能直接搬成候选仍在旧版本 |
| transformers | 5 | 4 high、1 medium；main 与候选普通 requirements 均仍为 4.57.3。另行 Runtime527/V6 的 32 项通过不自动更换此默认配置 |
| rsa | 3 | 分布于 W1 formal / 历史诊断 lock；同一 advisory 的多个路径记录 |
| ruint | 2 | 两个历史 guest lock；选定代码/feature/实际执行资格另核对 |
| tracing-subscriber | 8 | 八个 W1 / 历史 lock；同一 advisory 的多个路径记录 |

Rust 历史锁的存在、包版本受公告影响、当前可执行 profile 及受影响函数可达性是不同问题。冻结失败证据不删改，未批准的旧 W1 profile 仍不可启用；当前候选与新的证明图分别处置。上述明细没有证明所有列出的函数都能由当前产品输入触发。

来源：[main 依赖](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/scripts/ci/model-runtime-cpu-requirements.txt)、[fc98aad 依赖](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fc98aad550b2d562f5472cbbfe798156a8fabbe4/scripts/ci/model-runtime-cpu-requirements.txt)；本轮 dependabot_default_branch_observation_20261210.json 记录官方 API 命令、退出码、原响应摘要和 48 项身份，dependabot_scope_review_20261210.json 记录固定版本对应。


## 实际来源读取

FIXED_BASE_COMPLETE_READ.json 是使用 b797 reader 对948770dc真实Git对象进行完整读取的原结果：2676声明路径，2447独立blob，213471014字节；加preserved inputs后2680路径、2451独立blob。它验证了完整分批读取和PQ覆盖，未执行完整0.1.3来源门或Rust密码学。原byte明细gzip SHA与大小在 SOURCE_DETAIL_IDENTITIES.json 中，源文件/测试不因这次读取改变。
