# Trillionnium-Chain：Cell 权重数据平面与吞吐审计

审计日期：2026-12-23（America/New_York）。审计对象固定为 `feature/chain-hia-native` 的 `8089632b9307882fdade69e20d951bcdcf6d3d15`。前文基线观察保留该固定版本，本轮新增 CLI 代码另为 `384220a665ef27bd830a0e873829c550fefea9b0`。本报告记录基线与续作结果，仍以仓库唯一开发计划为实施依据。

## 结论

**BT 式 Cell 权重分发在架构上可行，仓库也已实现相当多的真实组件；但目前仍是有界开发组件和受控研究路径，不能认定完整去中心化模型网络或普通 Hepta 自动升级路径已经完成。**

关键事实有四项：

1. 真实 BEP52 TCP、metadata、piece/hash 消息和多源分块获取已经存在；不能依据旧 `CELL_P2P_V1` 文档中 TCQ1 的说明，误判整个仓库没有 BitTorrent。
2. 当前 BEP52 **完整 release V2** 明确限于 **16 GiB、4096 个 storage chunks**。这不是整个网络的存储容量上限，但它是该现有完整版本传输入口的实质能力边界。
3. `8089632` 基线的普通 `trnm-cell` CLI 只直接暴露 TCQ1/2/3；本轮 C 已新增实验性 BEP52 complete-release CLI，实际候选及提交级结果分开登记于文末。M00–M17 的 product integration / independent acceptance 登记仍为 false，单一获取入口的完成不等于整个模块取得产品资格。
4. complete-version 原子**进程内**切换已实现；持久化 Hepta CURRENT、撤销、新任务实际使用、独立运营域的长期保管和真实续费/修复仍有独立出口。

这些结论来自固定提交源码与开发契约，未将函数存在、历史测试通过或本地研究 forward 视作当前部署通过。[源码目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell)、[当前实现登记](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/architecture/CURRENT_IMPLEMENTATION.md)、[发布就绪声明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/RELEASE_READINESS.md)。

## 本轮核查方法及实际执行边界

通过 GitHub 插件读取固定 SHA 的目录、开发文档和关键实现。选取 9 份原始源码保存到本目录的 `storage-evidence/source/`，重新计算 Git blob 身份，与远端树对象逐项匹配，**9/9 一致**。`storage-evidence/source_manifest.json` 列出每份远端路径及 blob；`storage-evidence/reproduce_capacity.py` 根据这些原件提取容量常量，执行受限整数表达式解析和容量计算，输出 `storage-evidence/capacity_observation.json`。

本分工初稿阶段**没有执行 Cargo 构建或 native 单元测试**；本轮后续原生执行及完整对照在文末列出。当前环境先满盘、随后断开；恢复后使用独立 `/tmp` 目录保存只读证据并运行上述 Python 核查。下述单元测试名称表示源码中存在的用例，历史 run 表示仓库保留的历史观察，二者均未冒充本轮 native PASS。初次审计只读；主代理随后授权的单文档修复见本报告末尾。该初稿不声称已经提交或推送；本轮发布状态见综合执行记录。

## 一、真实实现能力图

| 领域 | 源码确认的已有实现 | 当前边界 |
|---|---|---|
| 单 Cell 内容 | `CellManifestV1` 绑定 family、base/parent/tokenizer/layout/runtime、完整 payload、完整有序 chunk 列表；先校验声明覆盖与长度 | 一个 Cell 最多 64 GiB / 16,384 chunks；每 chunk 16 KiB–4 MiB；哈希与字节一致性不证明模型有效 |
| 多 Cell release | TCR1 同上下文集合、TCD1 文件/依赖闭包、TMR1 模型根、TCV1 完整模型及环境 union | 依赖的完整性仍来自独立 owner 的真实清单；摘要不能发现 owner 与 expected view 同时遗漏的动态库或设备依赖 |
| Tensor admission | TMT1/TMA1 对实际 safetensors header、tensor roster、dtype/shape/offset/完整 payload 做检查 | F32/F16/BF16、rank ≤8、dense；没有量化 codec、专家 ABI 或数值质量保证 |
| 完整快照 | CTS1 绑定 TCV1、TMA1、composition 配置文件及 composition profile | profile 是独立 pin；实际运行器仍须实现并验证 composition 语义 |
| TCQ 私有传输 | 显式端点、重试预算、原 deadline、verified-prefix resume、CAS、persistent reuse、rarest-observed-first | 这是自己的有界线协议；不能把 TCQ profile 称作通用 BT 客户端 |
| BEP52 内容传输 | 完整 infohash pin、BEP10/BEP9 metadata、request/piece/hash 消息、原 chunk 与完整 payload 验证 | 受限 `cell.bin` 布局，不是支持所有 torrent 功能的成熟通用客户端 |
| BEP52 storage V2 | 标准 16 KiB leaves 与较大 storage chunks 的独立映射；对实际 bytes 构造/核对两层表示 | 不能将普通 SHA256(chunk) 当作 BEP52 Merkle piece root；现有源码已明确区分 |
| BEP52 并行 | 64 个请求窗口、最多 8 个 peers；Unix 下非阻塞 setup 与有效 peer 数据交错；rarest scheduling | 32 MiB 是 private original-chunk staging 上限，不是 RSS；非 Unix 的 setup 仍保留有界串行路径 |
| DHT | 一跳 query helper；另有 opt-in、最多 8 查询的迭代只读 IPv4 lookup，最多收集 32 peer hints | 不 announce、不维护长期 routing table、不自动 dial hints、不运行 swarm daemon；不是开放网络服务已验收 |
| 完整 release 预算 | 非 Clone 的 owner 跨所有 members/retries 保留时间、连接、收发字节、messages 和完整回读预算 | 16 GiB/4096 chunks；连接 ≤1024；最终完整回读也计入原预算 |
| 本地版本切换 | 单一 tagged selection、expected-previous CAS、递增 revision、完整模型/环境先 admission 再一次 assignment；旧任务持借用 | 进程重启不恢复 selection；不代替持久 CURRENT、权限、撤销、GPU资源或 FinalUse |
| Retention / recovery | 内容复用、release duties、GC 引用保护、RS(6,4) 与受控恢复、paged 方案、付费原 owner 的研究组合 | 多个 key/slot/进程不等于独立运营域；新域替换、真实付款、持续保管和 WAN 原验收仍待闭合 |

核心代码来源：[manifest.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs)、[version.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/version.rs)、[tensor.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/tensor.rs)、[bep52_storage.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs)、[parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs)、[DHT lookup](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup.rs)、[完整 release session](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)、[本地完整切换](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs)。

## 二、具体可证实的剩余断点

### 1. 大模型容量与量化格式

从原始源码提取：

```text
MAX_CELL_BEP52_RELEASE_PAYLOAD_V2 = 16 * 1024^3 = 17,179,869,184 bytes
MAX_CELL_BEP52_RELEASE_CHUNKS_V2  = 4096
MAX_CHUNK_BYTES                = 4 * 1024^2
4096 * 4 MiB                   = 16 GiB
```

这个组合限制作用于整个 declared model+environment，而非仅模型权重。假设每个参数以 BF16 的 2 字节保存，下表只是容量和物理传输下界计算：

| 假想参数量 | 仅权重字节 | GiB | 单次完整 release V2 字节限额 | 1 Gbit/s 理想冷传输下界 |
|---|---:|---:|---|---:|
| 7B | 14,000,000,000 | 13.04 | 仅权重可容纳；其他约束另计 | 112 s |
| 8B | 16,000,000,000 | 14.90 | 仅权重可容纳；环境和元数据占余量 | 128 s |
| 70B | 140,000,000,000 | 130.39 | 超过该 profile 上限 | 1120 s |

该算术不说明任何真实模型已兼容。不能只把上限调大：还须设计 bounded chunk/page streaming、完整 aggregate accounting、分阶段但单一身份的模型 admission，以及明确 RAM/GPU residency。新的量化能力必须使用新的 codec/profile，并绑定 scale/zero-point/group-size/packing/shape 等实际解码契约；不能将量化权重以 BF16 字节声明蒙混通过。量化场景的真实显存、KV cache 和运行时支持须单独测量。

### 2. 库 API 与普通产品入口脱节

在原 `8089632` 基线，`trnm-cell.rs` 的 `run()` 命令表及完整 `USAGE` 没有 BEP52 fetch/seed/discovery 命令；普通 fetch 的 transport 选择是 single-request-v1、persistent-v2、persistent-rarest-v3。以下是当时的产品缺口；本轮 C 已实施其中的有界显式完整 release 获取入口，文末给出来源与实测边界。磁力链接自动发现、seed 和长期 daemon 仍未因此实现。

小步工程出口应先复用现有 `CellBep52ReleasePlanV2` / `SessionV2`，做一个明确实验性入口，把独立 version/mapping/loader pins、原 deadline、全体收发与回读预算作为必需输入；从 acquisition 返回的结果仍只进入原 Hepta owner。不要另造 CURRENT、付费账本或成功 fallback。实际完成这个接线后，还需跑正常 CLI 的 cold/warm、失败重试、无网络 cache-only、错版本和取消控制，才能将其登记成“已接入”。该建议的受限获取部分已在本轮续作中实现；完整 Hepta owner 接线与长期生命周期继续单独登记，不能从 CLI 成功推出它们已经完成。

### 3. 路由发现与长期 swarm 生命周期

当前 DHT helper 比旧的一跳 seam 更进一步，确实可以按 XOR distance 访问受 policy 限制的后继节点。但最多 8 查询、32 hints、IPv4-only 的一次性查询，并不实现长期 peer discovery、上传服务、端口可达性、NAT/relay、再发布或 routing-table 维护。

`8089632` 基线当时的 `CELL_BEP52_PEER_V1.md` 尾部只描述 one-hop / no iterative public DHT，导航没有覆盖新增有界 lookup。本轮已增加 profile 对照，保留一跳 helper 的原契约，另行导航到 iterative lookup API，明确过滤、选择、拨号、保管与导出的责任；具体修复见本报告后文“续作：定向文档修复”。该修复没有把新 helper 标成开放网络 DHT 已完成。

### 4. 原子一致性已经做了一半

现有 `select_local_release_snapshot` 做法合理：验证 exact previous ticket；递增 revision；对整个模型和环境完成 admission；最后 checkpoint 后只做一次 selection assignment。旧 A ticket 在 A→B→A 后不会变成有效，任务借用也阻止调用者在使用中切换/驱逐。

剩余的是**真实 Hepta 的持久 CURRENT owner**：原操作和 writer epoch、完整 successor、撤销与 FinalUse 的检查、崩溃恢复和下一任务的消费。缓存重开后 bytes 还在，不等于选择状态仍被授权。已经存在正确的 process-local 机制应保留，不能因缺持久集成而重新发明一个平行指针。

### 5. 可恢复性与持续可用性不能互换

RS(6,4) 的任意四个正确 shards 可以用于对应数据恢复，前提是它们能在当前时限和资源内真实读到。六个本地 slots 仍可能共享电源、网络、磁盘或管理者；不能据此声称可容忍两个独立运营方长期退出。

仓库的完整版本验收契约明确要求至少三个独立管理故障域以及至少 72 小时的实际 campaign，保留 cold/warm、loss、churn、repair、renewal、restart 等分母，并保留原 4 秒服务契约与单独 30 秒压力窗口。这些是仓库现行门槛，不能用本轮的快测、多个 localhost 进程或一个长 sleep 代替。[完整版本网络验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)。

## 三、BT/IPFS 借鉴方向与边界

BitTorrent 的 metadata、piece、多源上传和内容寻址正适合不可变 Cell 工件。BEP52 定义独立的文件树与 16 KiB leaf 布局；BEP9 允许从 peers 获取 metadata，支持以 magnet 引导加入 swarm；BEP5 保存/返回 peer 联系信息。这些协议提供传输和定位机制，并没有选择哪个模型版本应成为 Hepta 的当前版本。[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、[BEP9](https://www.bittorrent.org/beps/bep_0009.html)、[BEP5](https://www.bittorrent.org/beps/bep_0005.html)。

本项目最应保留的分离是：链/原版本 owner 决定被接受的完整 release 身份与状态；数据网络回答“这些 exact bytes 目前在哪里”；loader 证明当前任务拿到的确是该模型、配置、tokenizer、runtime/ABI 所要求的组合；实际任务结果决定是否满足用途。任一环节完成均不能自动替代另外三项。

直接换成 IPFS 不会自动闭合当前缺口。IPFS 官方资料同样要求对所需数据做 pinning，并解释缓存会被垃圾回收；CID 不等于免费永久保管。Bitswap 是 content-addressed block exchange，兼容实现必须支持至 2 MiB blocks，消息有 4 MiB 上限。若为现有 4 MiB storage chunks 增加 Bitswap transport，需显式 block/chunk mapping；不能直接照搬同一 chunk 限额并宣称互操作。[IPFS persistence](https://docs.ipfs.tech/concepts/persistence/)、[Bitswap specification](https://specs.ipfs.tech/bitswap-protocol/)。

因此建议先把现有 M09 作为稳定 content store + manifests + budgets + loader admission 核心，transport 维持可替换接口。成熟 BT/libp2p 实现可以承担长期网络 owner，但仍必须映射到现有 operation、bytes、connection、deadline 和 export policy。libp2p 的连接管理与资源管理是不同职责，前者的水位回收不能替代后者的硬资源 admission。[libp2p resource manager](https://github.com/libp2p/go-libp2p/blob/master/p2p/host/resource-manager/README.md)。

对于“全网不同节点共同持有一个完整模型”，应定义同一 release 的完整有向依赖闭包，而非简单合并任何 Cell 集合。对每个必需对象必须有明确可恢复路径、兼容性、存储期限和读取预算。不同版本可以复用未变对象；delta 必须指向完整 target，不能让 loader 无界回放历史。源码已采用这些方向，下一步应修复接线和覆盖，不应推倒其已有身份体系。

## 四、吞吐判断：先定义测量对象

至少分别报告四种指标：

| 指标 | 可接受的分母及成功条件 |
|---|---|
| 内容 goodput | 实际完整校验成功的独特 payload bytes / 整体 elapsed；同时报告所有收发、重传/坏数据/metadata、CPU、磁盘与失败 |
| 确认事务吞吐 | 满足已选择确认规则的事务数 / 整体 elapsed；记录 payload 大小、finality 延迟与失败节点 |
| 学习更新吞吐 | 完整训练/编辑、独立评测、接受且可回读的更新数 / elapsed；NoUpdate、失败与拒绝保持在原样本中 |
| 下一任务有效吞吐 | 真实普通 Hepta 路径使用指定版本完成的任务/有效 tokens / elapsed；同时报告质量与完整运行成本 |

不能把四者统称 TPS。尤其即使数据传播变快，训练候选生产、evaluation、版本 activation 或首个推理仍可成为主瓶颈。

### 从当前窗口得到的条件性能上界

令每个 peer 的请求窗口容量为 W，每个成功完整请求最多带 b 字节，实际 slot 的平均占用时间为 L̄。对于同一稳定请求集合，平均占用满足 `λ_req × L̄ ≤ W`，因此请求 payload 速率受 `W*b/L̄` 限制。slot 从排队占位起计算，不能把 ping RTT 直接当作 L̄。多个 peer 的理想和还受接收链路、供应者上传、磁盘写入、校验 CPU 与共享预算约束。下表仅假定 slot 平均占用分别为 20/100/200 ms，且请求为完整 16 KiB 叶。

| 假设 slot 平均占用 | 1 请求 / 1 peer | 64 请求 / 1 peer | 64 请求 / 8 peers |
|---|---:|---:|---:|
| 20 ms | 0.78125 MiB/s | 50 MiB/s | 400 MiB/s |
| 100 ms | 0.15625 MiB/s | 10 MiB/s | 80 MiB/s |
| 200 ms | 0.078125 MiB/s | 5 MiB/s | 40 MiB/s |

这是并行库路径的条件算术模型，**不是网络测速结果，也不是本轮顺序获取 CLI 的速度**。要接近上界还需窗口持续满载、足够完整缺失叶及其他资源无瓶颈；八个 peer 的原预算不能再按 release 成员数倍增。选择窗口时应测实际占用时间、排队、内存和共享资源，而非只增加线程。

当前 `verify_complete` 对每个 manifest、每个 chunk 做 fresh readback 与完整 payload hash；metadata caching 仅能避免重复不可变元数据检查，不能当作端到端加速。优化顺序应是测出阶段 CPU、read/write bytes、SQLite/WAL、hash、copy、network wait，再在不改变原身份与错误语义下减少重复工作。禁止省略最终完整回读来制造高 goodput。

以 7B BF16 为例，1 Gbit/s 的理想冷下载已经至少 112 秒；无论改 PoW 还是 DAG 共识，都不会消除这部分物理字节。若要低延迟任务，应预取并 pin 热 Cell、提前准备完整 release、复用已验证的不可变本地内容、保持原子版本选择，并对 cold miss 给出单独 SLO。分布式远程执行又是另一条路线：Petals 展示了协作推理/微调，SWARM 研究异构不可靠设备上的模型并行训练；二者说明工程可行方向，不能证明本项目当前已满足相同结果。[Petals, ACL 2023](https://aclanthology.org/2023.acl-demo.54/)、[SWARM Parallelism, ICML 2023](https://proceedings.mlr.press/v202/ryabinin23a.html)。

## 五、可借鉴的共识体系结构

| 研究 | 值得借鉴的分工 | 对本项目的适用条件 |
|---|---|---|
| Bitcoin-NG, NSDI 2016 | 把 leader selection 与交易 serialization 分离 | 保留 PoW 方向时可研究 control cadence 与 payload cadence 分离；不能直接把任意神经训练得分当作已验证的选举资源 |
| Prism, CCS 2019 | 分解 proposer/voting/transaction 的职责，让 bulk transactions 不挤占所有共识步骤 | 可作为 PoW 吞吐架构参照；换 fork-choice/确认规则属于独立协议升级，需要完整状态机与故障验证 |
| Conflux, USENIX ATC 2020 | 并行 blocks 的 Tree-Graph 处理与确定排序 | 可减少纯线性处理对并行传播的限制；带来 DAG 状态、排序与执行冲突成本 |
| Narwhal/Tusk, EuroSys 2022；Bullshark, CCS 2022 | reliable dissemination / storage 与 ordering 分离 | 很适合批量分发 receipt 与 artifact references；委员会资格、reconfiguration、DA 和执行语义仍必须独立明确 |
| Mysticeti, NDSS 2025 | 低延迟 DAG commit 与减少显式认证轮次 | 适合作为 BFT latency/资源基线；不是当前 PoN 的直接兼容替换 |

参考一次来源：[Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism](https://doi.org/10.1145/3319535.3363213)、[Conflux](https://www.usenix.org/conference/atc20/presentation/li-chenxing)、[Narwhal/Tusk](https://discovery.ucl.ac.uk/id/eprint/10172331/)、[Bullshark](https://research-explorer.ista.ac.at/record/12229)、[Mysticeti](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/)。论文的吞吐数字依赖其机器、事务大小、网络、故障比例与实现，不能迁移成 Trillionnium-Chain 的指标。

优先建议是**保留现有正确的内容身份和 owner 分界，先将大权重从共识关键路径隔离**：链上排序小的任务、评测、版本、资金及可用性状态；链下训练/编辑与数据分发并行；各节点按照自己任务需要预取完整 compatible working set。是否把 Nakamoto ordering 整体换为 BFT/DAG，应在相同 receipt workload 上测到确切 bottleneck 后决定，不能仅因论文 TPS 更高就改链。

## 六、已有测试证据如何解读

源码中可见 release session 的 7 个直接单元测试，覆盖九个实际 TCP members 共享 reservation、失败最终回读持续计费、版本 pins、缺少/重复/外来成员、V1 八连接限额不变、源准备失败计费和 cached continuation 不延长原 deadline。DHT lookup 的 12 个直接测试覆盖第二跳、XOR 排序、循环去重、node-id correlation、拒绝数据后的继续、public endpoint policy、累计 peer 上限、原预算、transaction reuse、取消、第二跳 deadline 与 IPv4 profile。完整 selection 的 8 个直接测试覆盖完整双 closure 切换、ABA/foreign tickets、缺环境与 tensor mismatch、预算/取消、显式升级、错误上下文、任务取消及重启不恢复 selection。初稿对上述用例进行了源码审阅。随后本轮固定 `8089632` 的 `cell::bep52` 串行复验实际覆盖其中 7 个 release tests 和 12 个 iterative lookup tests，均通过；另以保留的同一旧源码 ELF 单独列名单并执行上述 8 个 local selection tests，结果为 8 pass / 0 fail / 0 ignored，4.48 s。两次选择分别执行，原默认并发失败和完整串行对照继续保留；旧 ELF 身份、精确方法名单及补证边界见文末和[8 项执行收据](cache-and-selection-v1/release-selection-original-808-v1/receipt.json)。

仓库还记录历史本地研究操作 `bf34a669...`：固定 runtime `031d442...` 运输 30 members、279,627,268 bytes、95 chunks，原 grouped M12/CGJ3 和恢复路径后完成两次 forward；外部进程观察为 77.268108463 秒。该记录说明比“仅 mock 字节”更进一步，但仍是该历史固定源的一次受控本地模型观察，不是当前 `8089632` 的复验、WAN SLA、持续学习质量或 TPS。[BT owner convergence 记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_BT_OWNER_CONVERGENCE_V1.md)。

## 七、建议回填唯一开发计划的执行顺序

1. **先修文档与能力发现的实际漂移。** 在现有 registry/派生 view 内明确 TCQ CLI、BEP52 library、iterative DHT helper、complete release、local selection、ordinary Hepta product 的区别；保留每个 profile 的容量和平台边界。这可小步完成，不需要协议修改。
2. **接通一个 bounded 普通 Cell transport 入口。** 使用现有 manifests、预算 owner、错误分类、缓存和完整回读，不增加隐式网络 fallback 或新的 authority。给出端到端的“独立 owner pin→实际下载→typed loader→原 Hepta CURRENT/FinalUse→下一任务”同一 trace。
3. **在原限额内先跑真实模型端到端。** 固定源码、实际 executable、模型 payload、原始 run roster、请求和故障集合。冷/热、第三方 client、多个真实故障域与实际撤销都单列观察；对更大模型暂时明确 refuse。
4. **再做大模型 profile 与真实量化 codec。** 对 aggregate bytes/chunks、streaming admission、RAM/GPU 移交和量化数据含义进行版本化，保留旧 profile 兼容和完整 reject controls；不要只改数字。
5. **执行独立 72 小时保管/修复/续期验收。** 多台同一管理域主机可以做工程故障测试，但不能代替独立管理域。Colab/Kaggle 可以运行数值和性能对照；其生命周期、出口网络及节点身份不等于持续 storage provider 的服务保证。

本轮尚未发现并复现一个可据此宣称“已修复”的新的 runtime 缺陷；上述容量边界是有意 profile 限额，CLI 接线在该基线是产品缺口（本轮已完成受限获取入口），长期网络 owner 继续开放，文档导航遗漏已在后续修补。把这些分类写清，能避免新增重复组件和未经验证的完成度膨胀。

## 续作：定向文档修复

主代理授权后，在本地固定 `8089632` 工作树的 `docs/development/specs/pon/CELL_BEP52_PEER_V1.md` 末尾追加 65 行，列明离线 binding、V1 peer、V2 storage、window/parallel、complete-release、DHT helper 与普通 CLI 的现行能力和限额。另行说明 one-hop 与 opt-in bounded iterative lookup 的不同 API、8-query/32-peer/IPv4-policy 约束及共享原 session 预算。

修改前 `scripts/project-preflight.sh` 通过。原文完整字节前缀保持不变；全部 14 个新增相对链接都在仓库内解析为实际文件；`git diff --check` 通过。运行源码、wire 和 schema 未由本分工修改。没有为此文档改动运行 native 测试。patch 和精确验证记录分别保存在 `storage-evidence/bep52_documentation.patch`、`storage-evidence/bep52_documentation_validation.json`。此续作只闭合文档导航遗漏，不闭合 CLI、Hepta product 或长期独立可用性出口。


## 续作：BEP52 原始失败与同源码 native 串行复核

2026-12-23，在固定 8089632 Rust 1.95.0 debug 构建下，原默认并发 `cell::bep52` 实际结果为 147 项中 140 pass / 7 fail；保留原始 stdout/stderr/JSON。等待同宿主节点编译退出后，保持源码、所有 deadline 和断言不变，以 `--test-threads=1 --show-output` 完整执行同名 147 项：147 pass / 0 fail / 0 ignored，99.40 s。关键源码前后无 diff、preflight PASS；原 7 个失败均对应 ok。测试内部的多 peer 线程和真实 TCP/UDP 对照仍执行。

这是本轮追加的实际 native 功能证据，不是整仓所有测试通过，也不覆盖默认并发负载、WAN、独立管理域、72 h 或生产性能资格。串行 observation 的 qualification 仍为 HOLD_NO_GO。没有因此修改或放宽运行时 deadline。详见同目录 `storage-evidence/bep52_failure_investigation.md`、`storage-evidence/bep52-comparison.json` 及六份原始/串行日志。

## 续作：旧 `8089632` ELF 的完整版本切换补证

2026-12-23，作业 `1a2a2c56fa3-d253-12c93` 先核对原 147 项串行执行收据中的完整 ELF SHA-256，再从该保留 ELF 列出 `cell::residency::release_selection::tests::` 的精确 8 方法名单，并直接以 `--nocapture --test-threads=1` 执行。实际输出为 **8 passed、0 failed、0 ignored、0 measured、995 filtered out，4.48 s**。本次没有调用 Cargo，没有重编译或替换 ELF。完整[名单输出](cache-and-selection-v1/release-selection-original-808-v1/commands/000-original-elf-roster/stdout.raw)、[测试输出](cache-and-selection-v1/release-selection-original-808-v1/commands/001-original-elf-execute/stdout.raw)、[原始执行收据](cache-and-selection-v1/release-selection-original-808-v1/receipt.json)与[权威作业终态](cache-and-selection-v1/jobs/1a2a2c56fa3-d253-12c93/status.json)均已归档。

该 ELF 的来源仍为 `8089632b9307882fdade69e20d951bcdcf6d3d15`。其完整 SHA-256 与原串行收据相同，执行前后未变：

```text
7aee7e1778fe2b525b77d121a16d8afff214ac166dfbf1f435a4285bad34cfc0
```

本次前后实测文件长度均为 **162,619,568 bytes**。原历史收据只记录了完整 SHA-256，没有单独记录 ELF 长度；新收据如实保留 `historical_elf_size_recorded=false`，以历史全文件 SHA-256 绑定旧产物，不补造历史长度测量。执行时宿主 checkout 已是 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`，本结果仍标记为旧 `8089632` 二进制的功能补证，不代表 a5 新构建或全部 native profile 已取得资格。

这 8 项实际执行补齐了前文完整快照切换测试的证据，覆盖双 closure、共享内容复用、ABA/foreign tickets、缺成员或实际 tensor 不符、预算与取消、显式升级、上下文 pins、旧 task id 和重启行为。重启测试验证的是“缓存字节恢复不会恢复 selection 权限”；持久 Hepta CURRENT、撤销与下一任务实际消费的产品接线仍需独立完成。此次没有改变 deadline、测试断言或原失败记录。该证据与后续 Node 资格流程所需的锁定 Cargo 缓存准备分别归档，完整范围见[补证归档说明](cache-and-selection-v1/README.md)。

## 续作：完整 release 的实验性普通 CLI

本轮代码 C `384220a665ef27bd830a0e873829c550fefea9b0` 将现有 `CellBep52ReleasePlanV2` / `SessionV2` 接到普通 `trnm-cell` 命令，profile 为 `cell-bep52-complete-release-tcp-v2`。输入须独立 pin TCV1 版本、CBM2 mapping 和上下文；每个成员最多八个显式 endpoints。一次调用中的所有成员、失败尝试、重试和 metadata/网络传输共用同一 Session 与不续期的 deadline；网络 usage 与最终完整回读 reservation 按各自字段累计，readback_usage 不覆盖全部 cache/SQLite I/O、RSS 或 GPU 资源。它使用现有组件的顺序获取/fallback 路径，不宣称暴露了 parallel storage API 的全部性能。[实际 CLI 模块](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/trillionnium/crates/trnm-data-availability/src/bin/cell_bep52/mod.rs)、[原入口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs)。

输入 admission 在打开缓存和拨号前完成；限定普通文件、规范化现有父目录，并拒绝完成标记与 cache/WAL/SHM/journal 的目标冲突。目标目录须由调用方控制且在调用期间保持稳定；当前路径式 hard-link 发布不保证抵御任意并发父目录或私有临时名替换。完成标记用不覆盖既有 owner 文件的发布方式写出；读取并核对完整 release 成功才可生成 TCV1 标记。标记记录此次内容获取完成，不授予 model selection、CURRENT、资金或 FinalUse；重启后也不会自动恢复这些权限。

CLI 没有连接 `cancellation_handle` 或同进程可观测的取消 owner，不能把这项缺口只描述为跨进程取消尚未闭合。代码也明确规定新调用就是新 reservation；即使 operation ID 相同，usage、refusals、readback 和取消状态也会重新建立。持续任务的预算与取消生命周期仍须由原产品 owner 跨调用管理。

当前命令获取的是声明的完整 release；更多 provider 不会放宽 16 GiB/4096 chunks 的总限制，也不会使缺失的 model/environment 成员变为可忽略。未来按需加载 Cell 必须由原模型/loader 契约明确定义获准的完整工作集合。若改成远端节点各执行一部分模型层，需另行计量中间数据通信、调度与执行结果，不能把权重可下载当成分布式推理已完成。

七个真实 CLI 集成方法分别覆盖：完整获取和 cache-only 完整回读、仅 metadata 缓存拒绝、所有成员共用连接预算、拒绝端点及重试共同计费、全部 owner 输入先于 I/O 拒绝、descriptor/输入读取 deadline 与既有标记拒绝、发布竞态保持 owner 文件和已完成内容。输入拒绝用例内的 27 个子场景不能冒充 27 个独立测试方法。源码还检查了 hard-link 发布之后的 fsync/清理/晚失败分支：`content_verified`、`marker_linked` 与整体 `success` 分别登记，发布之后的错误可能与已经可见的标记同时存在，调用方不能仅凭返回错误推断没有发生发布。文件系统调用采用协作式期限检查，不提供任意阻塞 I/O 的硬实时返回保证。本轮未做这些点的动态故障注入，不能写成已测覆盖。[七方法源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/trillionnium/crates/trnm-data-availability/tests/cell_bep52_release_cli.rs)。

候选 V1 因 sparse 物化准备拒绝，V2 因测试 fixture 使用了 private 构造函数编译失败，V3 的七方法先通过但严格 Clippy 随后拒绝一次不必要分配比较，V4 完成原 14 阶段、七方法 7/7、workspace fmt 及 scoped strict Clippy。V4 libtest 时间为 6.10 s；这是 B 工作树加精确补丁的实测，不冒充 C 的提交级结果。所有原始失败和修复差异保留。

固定提交 C 的独立 Native V4 现已完成，job `1a2a377ac82-d253-13d3a` 的权威终态为 **succeeded / exit 0**，23/23 阶段通过，输出完整持久，无取消、超时或自动重试。它在 C 上重新生成两份实际 CLI Cargo ELF，逐名核对清单后运行全部七个方法，结果为 **7 passed / 0 failed / 0 ignored / 0 filtered out**，并完成 scoped strict Clippy；六份 Node ELF、原 Node 资格及 42 次附加执行也在同轮独立完成。输入的 2,394 项来源在运行区间内保持一致。原摘要为 106,038 bytes、SHA-256 `4c2c10d09469a4352f10143bbe4fe1c50b86a0c3680034b5f027f0155d2f9959`。[C Native 原件及完整方法范围](native-cli-final-c/README.zh-CN.md)。

这些 CLI 实测使用 loopback TCP；它们闭合普通命令的受限获取、预算、拒绝和发布行为，没有测量公共 WAN 吞吐，也未注入 hard-link 发布后 fsync 的晚期故障。此前 C V3 的取消仍单独保留：10/23 阶段完成，六份 capture 在后续观察中与原身份一致，六份 Cargo 原路径缺失；这与更早 A 的 12 个记录路径均缺失是两组不同证据，不能用 V4 新产物补填原件。

C 的 source carrier 另外把 current 9,035 份源码和 frozen donor 2,197 份源码写入实际 native 载体并逐字/模式读回，共 211,647,619 bytes，原七阶段和 24 方法全部通过。这里传输的是源文件；旧 FILES 消费者迁移、当前 Worker/Node 产品资格、整链与生产资格均继续为 false。V1 对安装工具硬链接的过严外层检查、实际工具身份、donor 首次缺失对象与精确恢复记录也保留。[Carrier 原件](evidence/carrier-final-c-v2/README.zh-CN.md)。

持久 Hepta CURRENT/FinalUse、下一普通任务实际采用、长期上传和 discovery owner、跨进程取消/恢复、独立管理域保管与大模型新 profile 仍未闭合。本轮新增 CLI 是可以复验的窄工程进展，不能折算为“全链已完成”或新的 TPS 数字。
