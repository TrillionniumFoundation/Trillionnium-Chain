# PoN 与密码学专项的公开依据及本次执行索引

主线源码固定为 `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。以下固定提交URL不随
未来main变化。先前参考的 `66963f7a` 是其他会话的本地未发布donor，不代表远端最新。
对真正远端最新BT候选 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 已完成
[独立语义补审](LATEST_CRYPTO_DELTA_A1EC973D.md)：27文件21相同/6不同，并复核相关新增
模块、构建配置和依赖。这不覆盖整条候选、不将未合并工作当main，也不认证原生运行。

## 1. 已公开的真实源码、规范和历史证据

| 依据 | 公开路径 | 对本专项的用途 |
|---|---|---|
| 唯一开发计划 | [TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md) | 项目研究状态、阶段、真实验收门和未解决义务；不能用文件长度计算完成百分比 |
| 工作约束 | [AGENTS.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/AGENTS.md) | preflight、版本隔离、证据/声明边界和运行权限 |
| PoN 共识定义 | [CONSENSUS.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/CONSENSUS.md) | Nakamoto型分叉选择、required-work、时间与retarget规则 |
| 原生共识计算 | [consensus.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/consensus.rs) | 512位计权、零target拒绝、上中位MTP、上限时钟、branch-local retarget |
| 原生W1 verifier | [pon_work.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs) | 完整private checked类型、cheap ticket与full replay、prepared算法 |
| 原始Python W1 oracle | [work_oracle.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/formal/pon-nakamoto-v1/work_oracle.py) | 本地和独立云的source-pinned数学复现；不等于原生节点服务 |
| W1 明示边界 | [WORK_PROFILE.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/details/WORK_PROFILE.md) | 伪trace接收成本、固定AB输出、准备摊销与未证明硬度 |
| 联合安全义务 | [joint-consensus-qualification-v1.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/joint-consensus-qualification-v1.json) | 13项open、18个null输入、HOLD和null安全界；仅所列文件的source binding |
| parent单调反例 | [历史native原始证据索引](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/evidence/pon-monotone-daa-20261111/README.md) | archive、source、逻辑时钟、原始成功和失败均公开；本次独立重放只采用两个monotone profile |
| DAA 独立reader | [pon_monotone_daa_reader.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/scripts/pon_monotone_daa_reader.py) | 完整114proof与实际packet ancestry、目标、MTP和计权重放，明确不执行原生owner |
| 开发任务需求 | [qualified-work-task-v1.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/qualified-work-task-v1.json) | source-attestation不等于硬度；有界开发供给不等于长期permissionless liveness |
| 评估和演化fixture | [public-evaluation-model-evolution-v5.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/public-evaluation-model-evolution-v5.json) | four controlled development keys，独立操作者和外部有效性仍需证明 |
| ML-DSA 真正实现 | [pq_auth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs) | strict实际FIPS204数学验签、完整消息、无经典ORfallback |
| 账户路由边界 | [ACCOUNT_AUTHORIZATION_DEVELOPMENT_BOUNDARY_20261110.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/security/ACCOUNT_AUTHORIZATION_DEVELOPMENT_BOUNDARY_20261110.md) | 经典开发账户、显式PQ账户、PQ TLS三者分离；生产合格集合为空 |
| PQ终身组合 | [pq128-lifetime-composition-current-v3.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/pq128-lifetime-composition-current-v3.json) | 实际总失效界null、coverage false、whole-chain qualification false |
| W1上游撤销 | [w1-upstream-security-v1.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/w1-upstream-security-v1.json) | 历史RISC0 profile保留、approved_current_profile_ids为空 |
| BT定位/内容权威 | [bep52.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-data-availability/src/cell/bep52.rs)、[bep52_peer.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs) | BEP52全infohash、DHT/握手前缀、TCM1/TCV2独立内容pin的不同作用 |

## 2. 本次新执行记录

所有以下路径相对本证据目录，原始stdout/stderr、命令参数和失败都保留。没有采用
别的会话的原始观察作为本次运行，也没有把历史日志重新标记为新运行。

| 文件/目录 | 本次观察 | 关键限制 |
|---|---|---|
| `run_consensus_probe.py`、`main-probe/report.json` | 8组从零假trace，13次hash尝试；8次cheap通过、8次full拒绝；4个有效fresh challenge对应4trace/1AB | 选定Python关系实验；没有原生Node入块、WAN或实际攻击share；不把零/identity任务假定为所有当前owner都允许 |
| `main-probe/test_work_precheck.*` | 5/5通过 | Python边界，不是native二进制测试 |
| `main-probe/test_native_consensus_reference_v1.*` | 13/13通过 | 独立Python oracle针对native输入域，不是native执行 |
| `main-probe/guard-results.json`及对应stdout/stderr | PQ claim/lifetime checker exit0且保持HOLD，actual bound=null | exit0只说明检查器一致，不是生产或全链PQ通过 |
| `main-probe/w1_current_profile.stderr` | exit2，缺失本地历史`succinct.bin` | 这次没有到达真实历史receipt之后的current-profile拒绝分支；工作副本缺失不证明GitHub缺失 |
| `main-probe/upstream-suite.*` | 14项：13通过、1 ERROR | 实际证据项因相同缺失报错；没有减分母，fixture通过不能替代历史证明 |
| `main-probe/execution-scope-notes.json` | 明确上述missing-input和Python/native限制 | 是对真实观察的限定，未替换原失败 |
| `cloud_probe.py` | 独立stdlib源包，嵌入exact main work oracle及H，16组预注册、两种task和target、保留所有失败、240秒上限 | SHA256 `84ec304654f18038dad314258bd574bd58bcfba4c6eaf1563bd618aa70ce32b8`；不声称native/WAN/硬度/PQ资格 |
| `cloud-local-check/result.json` | 本地preflight：16/16预期边界，348hash尝试，4trace/1AB，2.67秒 | 独立云原始结果由主代理归档；本文件不改写成Kaggle/Colab结果 |
| `run_daa_controls.py`、`daa-replay/report.json` | 5个必要模型控制和两个monotone reader均exit0 | reader source是main，历史native source另为d23488c5；本次无原生build或执行 |
| `daa-replay/replay-pnh1-authenticated.stdout` | 114完整W1；4改头full拒绝；65/130与64/793；12.09秒 | 114个保留proof，不是114次独立真实攻击；未重放失败nonce |
| `daa-replay/replay-pgh2-growth.stdout` | 114完整W1；5改头full拒绝；114witness hash；11.18秒 | 没有AAM1数学验证、M06执行或SQL cold reopen |
| `daa-replay/input-identities.json`、`source-before.json`、`source-after.json` | 230输入和12源码文件前后完全一致 | 固定字节范围，非全repo构建/host认证 |
| `daa-replay/retained-native-run.tar.gz` | 本次从已发布main Git blob完整取回的原始4,657,951字节archive | SHA256 `6c33da56842862608e365acb7c69d72175538556a2a76b74254f7b0357de9c81`；原始native执行source为d23488c5 |
| `crypto-source-identities.json` | 27个密码学相关源/文档/配置文件SHA256，全部与固定提交Git blob相符 | 不是全系统形式化调用图或密码学独立review |

云probe的预注册SHA256为
`425591455a49048ba2a0b34826e84235107b4843de9a8a48e9c4e6f13cdbe83d`；
嵌入work oracle SHA256为
`2b90584fc4f102e9eb40ed5ab138746f4a4b3748544cd287f076a8804c955c18`；
嵌入contract wire SHA256为
`cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6`。
它们是源码和实验身份，不是对工作成本的密码学承诺或全算法下界。

## 3. 一手外部资料

- [矩阵有用工作，固定arXiv v4](https://arxiv.org/abs/2504.09971v4)
- [动态难度Bitcoin Backbone](https://eprint.iacr.org/2016/1048)
- [量子难度/时间戳攻击研究](https://arxiv.org/abs/2403.08023)
- [Fiat–Shamir QROM研究](https://www.iacr.org/archive/crypto2019/116940247/116940247.pdf)
- [BHT量子碰撞算法](https://arxiv.org/abs/quant-ph/9705002)
- [NIST FIPS204 ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)
- [NIST FIPS203 ML-KEM](https://csrc.nist.gov/pubs/fips/203/final)
- [NIST FIPS205 SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final)
- [NIST IR8547 final迁移指南](https://csrc.nist.gov/pubs/ir/8547/final)
- [RISC Zero官方GHSA](https://github.com/risc0/risc0/security/advisories/GHSA-g6qg-9j8p-7j87)
- [BEP52 BT v2官方协议](https://www.bittorrent.org/beps/bep_0052.html)

外部研究用于提出适用的理论条件与实现审查责任，不替代本仓库的参数映射、具体代码
验证、真实环境测试和独立审查。最终用户报告若使用网页来源，应由主代理重新打开
相应页面并按实际支持的声明引用。
