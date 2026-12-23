# Trillionnium-Chain 全系统功能与架构审计

日期：2026-12-23（America/New_York）。主要基线 `8089632b9307882fdade69e20d951bcdcf6d3d15`；跨仓 Hepta 原测试基线 `17568f4011b1947a3731dbc764689244b6ef0ac5`，增量源码核对至 `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`。

## 1. 结论与范围

**项目已有实质性的协议、持久化、Cell 存储、模型迭代和 HIA 组件工程，尚未完成可由独立运营者部署的去中心化 Hepta 进化网络。** 它可以继续建设为 Hepta 的共享记录、版本、资源与结算基础设施；当前证据不足以将其称为完整可信执行层、公开 PoN 网络或已经闭环的持续模型进化系统。

详细技术文档确实存在：唯一开发计划约 1.86 MB、21,409 行，另有协议、状态所有权、字节格式、预算、错误和验收规范。问题是历史记录与最新能力导航不同步、普通产品接线及独立验收未完成。本轮修补 BEP52 导航和 V6 配置索引，仍沿用唯一开发计划。

本轮完成远端分支与跟踪路径清点，重点读取 Node 持久化、共识状态、Hepta Cell/learning、分布式权重、预算、标准密码库迁移及 CI。这不是全部跟踪路径的逐行审计。范围限于防御工程、功能正确性与标准库使用，不进行密码破解、密码算法数学弱点、困难性或量子攻击研究，因此不出具自定义工作原语的密码学强度结论。

| 对照 | 固定版本与覆盖 |
|---|---|
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`，2026-11-15 |
| Chain 开发线 | `feature/chain-hia-native`，`8089632b9307882fdade69e20d951bcdcf6d3d15` |
| Hepta 原测试基线 | `17568f4011b1947a3731dbc764689244b6ef0ac5`；67 项不同解析/关联测试 |
| Hepta main 增量 | `d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3`；9 提交、56 文件，增量审查与旧测试分开登记 |
| Hepta HIA 候选 | `0f3d844e0a8caa475af0a57076681a194d5a02e7`；仅顶层 manifest，非全树复验 |
| 分支 | 完整分页得到 235 个；未自动合并或删除 |
| Chain 跟踪路径 | 54,012；其中 evidence 35,236、hia 12,449、formal 2,608、trillionnium 1,881、scripts 856、docs 468 |

来源：[主线状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/consensus-mainline.json)、[唯一计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)。

## 2. 实际完成度

| 层次 | 固定源事实 | 解释 |
|---|---|---|
| 文档、原生组件、可执行契约 | M00–M17，18/18 三项均 true | 有实际开发成果 |
| 模块产品集成 | 0/18 登记为 native_product_integrated=true | 不能从组件测试推出产品完成 |
| 模块独立验收 | 0/18 登记为 independent_accepted=true | 未闭合独立运营资格 |
| 运行图 | 29 个 Cargo package、39 个登记职责 | 数量不是完成百分比 |
| 共识状态 | runtime_implemented/work_profile_qualified=false；active implementation=null | 选定协议尚未获运行资格 |
| 发布 | testnet/production candidate/activation/release 均 false | 不能宣布公开上线 |
| 基线 push CI | 6 工作流，2 success、4 failure | 历史绿灯不能覆盖当前提交 |

39 项 ordinary product entry 字段均空，说明注册表没有完整记录产品接线；不能推导为所有普通调用都不存在，当前已有局部真实 Worker/Node 调用。原 26 个待退役包与当前 29 个 workspace 包口径不同。九项系统开放出口涉及 system I/O、持久 Node、密码工程、Node 集成、服务预算、跨目标、模型闭环、共识研究和退役。

不提供任意“总完成百分比”，使用各自可检查的分母。[模块成熟度](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/config/pon/module-maturity-v1.json)。

## 3. PoN 与 Hepta 最后一层

当前 PoN 是 Nakamoto 式累计已验证工作量分支选择、目标调整和概率确认。历史 PoCO-BFT/QC/TC/三链最终性不是当前主线。另有开发态 release statement/委员会接口，但不会因此获得模型质量、长期可用性或 Hepta 执行权限。

实际 Node 已有 checked 数值、分支历史、延伸/重组、staging slot、持久 reorg intent、detach/attach、冷恢复与确认查询。确认明确保持 finalized=false、execution_authority=false。链重组不能清空本地操作、撤销和已发生外部作用的历史后再次付款或调用设备/API。

PoN 应协调四种分开的事实：任务确实执行、结果符合固定计算契约、更新对独立后续任务有价值、真实资源与保管义务可持续支付。一份计算回执不同时证明四项；训练完成不意味着必须接受更新，完整流程必须支持 NoUpdate。

Hepta 已有 Cell definition/compatibility/三组件 parameter bundle，绑定 encoder、tokenizer、normalizer、calibration、base/adapter/head、composition、数值/输出语义、state/lineage。shared terminal runtime 有实际 fit/artifact/load/predict 路线。Chain 已有 handoff 与 iteration join，但普通 agentd→真实训练→独立评价→资金/版本→P2P→原 CURRENT/FinalUse→下一普通任务仍未由本轮证据闭合。learning bootstrap 默认 None；在本轮精确符号搜索范围内，未找到普通 Agentd 自动安装完整 coordinator 的接线。

不同 run 但相同 principal/agent/Cell 仍是同一 actor；原代码记录独立消费者回执缺失。多 localhost 进程、多个 key 或同操作者设备不能当独立管理域。固定 encoder 的 Q24/i128 统计量组合有实际实现，不代表任意 Transformer 权重可相加。两个 V6 开发 profile 处理已登记 source 聚合/支付，但未知共同控制者发现和一般激励兼容性仍未验证。

详细源码与边界见 [Hepta 集成审计](hepta-integration.zh-CN.md) 和 [Node/经济边界审计](node-consensus.zh-CN.md)。

12 月 23 日增量 main `d7b8b2c` 新增联合经验模型、固定风险参数的 entropic 估值、最多 64 个候选动作的完整估值表和总体结构预算。Agentd、Neuron、learning-artifacts、learning-ledger 的源码树与旧审计基线完全相同；新原语保留 `DENY_ALL`，未接成普通模型采用流程。本轮另运行新版 checker 10/10，仓库所附 Rust 65/65 日志仅列为已有证据。旧基线的 67 项通过结果不计入新 HEAD。详见 [固定增量审计](hepta-latest-delta/delta-audit.zh-CN.md)。

### 目标闭环及其所有权

```mermaid
flowchart TD
    A["Hepta 普通任务与原 owner"] --> B["受预算约束的训练或编辑"]
    B --> C["独立评价及 NoUpdate"]
    C -->|接受| D["链上版本、权益与结算"]
    C -->|继续改进| B
    D -->|完整 release 身份| E["P2P 不可变 Cell"]
    E --> F["原 loader、CURRENT 与 FinalUse"]
    D -->|资格与撤销| F
    F --> A
```

图是目标流程，不能当所有边已产品化。链排序共享状态；实际计算、持有与最终使用分别由原执行/资源 owner 承担。native_budget reservation 是本地负债记录，chain_funds_locked/payment_executed/execution_authority=false；128 条终身记录上限也要求接入原 retention/effect owner，不能删除操作历史后宣布持续运营。

## 4. BT 式去中心化权重

**不可变 Cell 加完整 release 依赖闭包是可行方向，且仓库已有真实 BEP52 实现。** 包括 TCP handshake、完整 infohash、BEP9 metadata、16 KiB 叶子与最高 4 MiB 存储 chunk 映射、64 请求窗口、8 并行 peers、Unix 非阻塞 setup、缓存续传以及全 release 统一预算/完整回读。

DHT 有 opt-in 的最多 8 次迭代查询、32 peer hints 和 IPv4 policy；尚无长期 announce、routing table、自动拨号或 swarm daemon。普通 trnm-cell CLI 只有 TCQ 三种 transport，没有 BEP52 产品命令。process-local 完整版本选择已有 previous ticket、revision、双 closure 校验与单次切换；缓存重开不等于持久选择或 Hepta FinalUse 恢复。

全网共同持有模型的必要条件是：对固定版本的每个必需对象，都有当前可访问、获准且可在预算内恢复的持有路径。节点存储集合并集覆盖对象，只证明逻辑覆盖，不证明期限、带宽、可用性或执行权。tokenizer、encoder、adapter、head、ABI 和数值语义必须绑定同一完整 release，不能随意混装版本；跨版本可复用不变对象，delta 必须指向完整 target，不能无界回放历史。

当前 complete-release V2 总上限 16 GiB/4096 chunks，model+environment 一起计入；TMT1 支持 F32/F16/BF16、rank≤8，没有一般量化 codec。

| BF16 假想模型 | 仅参数 GiB | 当前 V2 release | 1 Gbit/s 理想冷传输下界 |
|---|---:|---|---:|
| 7B | 13.04 | 仅参数可容纳，其他另计 | 112 秒 |
| 8B | 14.90 | 剩余空间有限 | 128 秒 |
| 70B | 130.39 | 超限 | 1120 秒 |

这些是容量/物理下界，非实际测速或模型兼容证明。扩大模型需版本化 streaming/分页、aggregate accounting、真实量化 packing/scale/shape 契约及 RAM/GPU 移交，不能只提高常量。BEP52/magnet 提供定位与传输，不选择被授权的版本；IPFS CID 同样不保证永久保存，仍需 pinning 和保管责任。

参考：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[IPFS persistence](https://docs.ipfs.tech/concepts/persistence/)、[Petals, ACL 2023](https://aclanthology.org/2023.acl-demo.54/)、[SWARM, ICML 2023](https://proceedings.mlr.press/v202/ryabinin23a.html)。分布式存储与这些分布式执行/训练工作是不同层次。细节见 [存储架构审计](storage-architecture.zh-CN.md)。

## 5. Throughput 与架构取舍

至少分开报告：满足原确认规则的唯一事务/秒、成功完整读取的独特内容字节/秒、被接受且可回读的学习更新/秒，以及真实 Hepta 普通任务/有效 token 完成速率。拒绝、NoUpdate、超时、失败、重试和未完成请求保留在原 cohort；单算子速度、逻辑 block spacing 或论文 TPS 均不能替代。

源码中的具体成本：Legacy/AuthenticatedV1 的确认 batch 虽限于 1–256，仍完整读取 State 并走 active ancestry 至 genesis；普通 confirmation 已分派独立 Growth 路径，不能把所有后端归为全 State 扫描；fork staging 有整状态 INSERT SELECT；预算源校验可能重复历史重建。有限请求预算不等于总历史增长成本消失。应分别测 State/History/热点/RTT/模型大小和冷/热/重组，再优化历史索引、批量读取、冲突集合并行准备和有界提交。

在途窗口的条件上界为 Wb/RTT：16 KiB 叶子、64 窗口、100 ms RTT，约 10 MiB/s/peer；8 peers 理想和约 80 MiB/s。还受链路、供应者、磁盘、校验 CPU 与调度限制。这是算术模型，不是实测吞吐。优化不能省略最终完整回读来制造高 goodput。

| 研究 | 可借鉴分工 | 约束 |
|---|---|---|
| Bitcoin-NG，NSDI 2016 | 选举与交易排序节奏分离 | 不自动使任意训练成为合格共识资源 |
| Conflux，ATC 2020 | 并发块的 Tree-Graph 处理 | 需重新明确排序、冲突执行和恢复 |
| Narwhal/Tusk，EuroSys 2022 | 传播/存储与 ordering 分离 | 可参考 receipt/reference 数据平面 |
| Mysticeti，NDSS 2025 | DAG commit 与消息路径 | 比较基线，非当前 PoN 兼容替换 |

当前 PROJECT_BOUNDARY 不允许外部/fallback 共识，比较不等于本轮切换引擎。保留内容身份和状态 owner，将大权重分发移出共识关键路径；等相同 workload 证明 ordering 为主要瓶颈，再考虑协议替换。论文数字必须保留原硬件、载荷、网络与故障条件。

来源：[Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Conflux](https://www.usenix.org/conference/atc20/presentation/li-chenxing)、[Narwhal/Tusk](https://discovery.ucl.ac.uk/id/eprint/10172331/)、[Mysticeti](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/)。

## 6. 抗量子组件与工程迁移

本节检查标准组件、功能与授权迁移。FIPS 203/204/205 分别规定 ML-KEM、ML-DSA、SLH-DSA；KEM 与签名用途不同，使用一个新组件不自动迁移全部账户、任务、网络、版本与恢复权限。

| 组件 | 真实代码状态 | 不能据此推导 |
|---|---|---|
| 原签名路径 | ed25519-dalek、64-byte wire 仍存在 | 默认链全面 PQ 迁移 |
| ML-DSA-65 | ml-dsa=0.1.1、canonical Rust verifier、严格 SPKI、版本域 | verify 成功等于授予资金/nonce/FinalUse |
| OpenSSL adapter | 可选，仍由 canonical verifier 复核 | 失败后允许传统签名 OR fallback |
| PQ frame | 签名 3309 bytes、pubkey 1952、SPKI 1974；SHA-384 payload、SHA-256 key ID | 旧 2048-byte 交易无需新 profile 即可容纳 |
| TLS 开发 profile | TLS1.3、X25519MLKEM768、ML-DSA-65、AES256-GCM-SHA384 | controlled loopback 已是公共 WAN 验收 |
| 工作/其他哈希 | 多版本并存，资格字段 false | 自定义原语已获密码学强度结论 |

后续应完整登记 authorization inventory、实际默认请求、旧新 profile 升级、密钥轮换/撤销、历史验证、冷恢复与硬件密钥边界。用标准库功能/互操作和普通路径证据闭合；不把单个 verify 当整链验收。本报告不开展量子攻击或密码困难性分析。

来源：[pq_auth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs)、[pq_frame.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-protocol/src/pq_frame.rs)、[FIPS203](https://csrc.nist.gov/pubs/fips/203/final)、[FIPS204](https://csrc.nist.gov/pubs/fips/204/final)、[FIPS205](https://csrc.nist.gov/pubs/fips/205/final)。

## 7. 本轮执行记录

原 CI workflow 为 489,946 bytes；非法 context 样例加 59 bytes 后先触发 490,000-byte 限制，使原 16 个测试出现四个诊断失败。修复保留完整真实 workflow 检查与四阶段/四 context 组合，从原 job bodies 构造有余量样例，并增加 UTF-8 字节 490,000/490,001 边界。修复后 17/17 通过；validator 与原 workflow 字节未改。这没有被当成另外三个失败工作流已修好。

Hepta 跨仓原解析/关联测试 67 个不同测试通过；预算参考模型 23/23；纯数值与时间域 10/10。这些分别是受限功能证据，不是完整原生产品、公开经济或共识安全验收。

Active State 的新契约基线4项测试为1通过/3失败；三类最后回调变更在Legacy/Auth两后端都被原实现接受。现已应用4行epoch fence防御强化。初步候选已通过15项 account-query、4项原 readback/错误分类、2项 active-state integration，共21项方法；该轮末尾严格 Clippy 因两份原 binary fixture 未物化而中止，不能记录为 lint 通过。按原 Git 对象恢复 fixture 后，重新生成和安装 HIA 来源绑定：两份归档机器码保持不变，来源数分别为498和31。发射与安装成功尚不等于最终 Native 资格通过；最终提交上的验证结果单独登记。它不证明State内容损坏或远端数据库写能力，也不是吞吐优化。Node 初次编译因 sparse checkout 缺原 compiler-binding fixture 中止，未运行测试，按固定 Git blob 补齐后重跑。其他连接的同值 UPDATE 可能不改变 SQLite data_version，因此测试改用真实 generation +1/-1 autocommit 并检查 epoch 已改变；原测试输入和编译失败均保留。

BEP52 默认并发初跑 140/147，7 项 deadline/线程相关失败；现行存储 CI 明确要求串行。保持所有源码、期限和断言不变后，147/147 全部通过，测试名称集合完全相同、ignored=0，内部多 peer 并发仍执行。两次 libtest 时间为28.17/99.40秒；运行条件敏感性不等于运行时协议缺陷，也不等于高负载或 WAN 验收。原失败及两次原始收据完整保留。独立工作树 preflight 29 packages PASS；早期仅有提取源码、无 .git 的目录 preflight 失败另存。

## 8. 保留、重构与闭合顺序

保留不可变内容身份、typed manifest、显式版本、跨重试原预算、完整回读、单一状态 owner、持久重组意图、本地效果历史和失败记录。重构重点是普通入口、持久 CURRENT/FinalUse、历史访问成本、权重数据平面、持续 provider 资源/资金闭环。

| 次序 | 工作 | 完成出口 |
|---|---|---|
| P0 | 已复现功能/CI 修复与能力导航 | exact-source 回归、fmt/Clippy、来源/链接检查，保留失败 |
| P1 | 一条普通 Hepta 闭环 | 原 agentd/worker→训练/编辑→独立评价/NoUpdate→版本/资金→P2P→原 CURRENT/FinalUse→下一任务 |
| P1 | 资金、资源、撤销与重组 | 真锁资/退款/回执，不重复外部作用 |
| P2 | 分离负载曲线 | 完整 cohort、状态/历史/热点/RTT/大小/冷暖/故障分母 |
| P2 | BEP52 普通入口及长期 owner | CLI 实际 cold/warm、错版本、取消、重启、原预算 |
| P3 | streaming/量化大模型 profile | aggregate 限额、codec、RAM/GPU 与完整 target |
| P3 | 独立长期保管 | 至少三个独立管理故障域、72 小时，cold/warm/churn/repair/renewal/restart |
| P3 | 标准 PQ 全授权迁移 | 默认实际请求、轮换/撤销、恢复与互操作 |

72 小时和独立管理域来自现行仓库契约，不能由 20 小时计算、多 localhost 进程或同操作者设备代替。Colab/Kaggle 适合其生命周期内的计算对照；持续 provider 需真实部署验收。本轮查过 HeptaRuntime cloud launcher 已知路径后，使用已授权独立 desktop checkout 做数据库/网络回归；不把未找到这些路径泛化为全部云资源不可用。

本轮改动留在 `fix/chain-functional-audit-20261223-0fcd` 审计修复分支。仓库既有 `feature/chain-hia-native` → main 的草稿集成 PR #949 保持原状；本轮不合并或激活公开链。当前 PR 工作流含本轮范围外的密码困难性研究，因此不由本轮新建或触发该类 PR；这也意味着不能宣称已获得完整远端 CI 或合并资格。未完成项继续标未完成，也不把尚未实际经过的持续时间写成已完成。[存储验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)、[性能验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md)。
