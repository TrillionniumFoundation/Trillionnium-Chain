# 分布式 Cell 可用性、版本一致性与吞吐量的条件推导

本节补充总体架构审计。以下命题是明确假设下的工程推导；它们不是当前系统已经完成接线、达到性能指标或获得生产资格的证据。源码基线为 `8089632b9307882fdade69e20d951bcdcf6d3d15`，本轮 Node 防御修复代码提交为 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`。

## 1. 全网 Cell 并集不能单独证明模型可用

令一个被原模型 owner 接受的固定版本为 v，R(v) 为它的完整必需对象集合，包括模型参数、encoder、tokenizer、normalizer、calibration、runtime/ABI 和其他显式依赖。R(v) 必须先通过同一版本的兼容性检查；它不是把不同版本的文件做并集得到的集合。

对固定任务 q，先限定一种读取方式：在一次固定的发现／读取计划中，每个对象 r 都从已声明候选集合 P(r) 内的某一个 provider 取得完整副本。记 A_r(t,D,B;q) 为在原任务及 owner 上下文下允许该次读取，并能从时刻 t 开始，在原截止时间 D 与资源预算 B 内交付可按原契约验证的完整 r 的 provider。在这个限定模型中，一个必要条件是：

\[\forall r\in R(v),\quad P(r)\cap A_r(t,D,B;q)\ne\varnothing.\]

各对象分别可读取还不充分；完整 release 还需要一个满足共享链路、磁盘、连接、截止时间及全体对象／重试／最终回读聚合预算的联合调度。声明本身不证明 A_r 的任何条件。若协议允许后续发现新来源、多 provider 拼接对象或纠删恢复，应按实际可用来源集合和恢复契约判断是否存在可执行的联合获取方案；上述“一个 provider 提供完整 r”的条件不再是这种一般方案的必要条件。

仅有 R(v) 包含于全网存储对象并集，只说明逻辑覆盖。它没有说明 provider 在线、仍承担保管义务、允许当前任务读取，或能在期限内提供数据。对象名称和内容验证也不能替代这些条件。IPFS 的持久性文档同样区分内容寻址与实际保留责任；本项目已有内容身份和保管 owner，应该继续沿用这些分工。[IPFS persistence](https://docs.ipfs.tech/concepts/persistence/)。

### 故障域复制的必要条件

先考虑完整副本，令 f 为非负整数，并假设一个故障域失效会同时失去该域内的所有副本。若要求任意至多 f 个域失效后仍至少保留一份对象 r 的副本，则 r 必须分布在至少 f+1 个不同故障域。

证明：若它只分布于至多 f 个域，允许的故障集合可以覆盖这些域，从而全部副本丢失。反过来，在至少 f+1 个域分别有完整副本、至多 f 个域失效且存活域仍保留完整副本的假设下，至少一个副本仍存在。后一结论只保证副本存在，不保证带宽、截止时间、权限或网络连通性。

因此，网络总共拥有三个运营者，不代表每个模型对象都覆盖了三个独立域。不同 key、进程、slot 或同一管理者的多台机器也不能自动当成独立故障域。对纠删码，应该检查每个允许的域故障集合移除后，剩余可用分片是否仍满足原恢复契约；不能把分片数直接当作域数。现行独立保管验收要求的至少三个独立管理域和至少 72 小时仍需真实实验。[原存储验收契约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)。

## 2. BT 改善分发分工，但不会消除必需字节

先固定压缩、编码、缓存复用和可用侧信息，并把一个消费者仍须接收的完整线上有效载荷大小记为 W_wire 字节；这里计的是这套固定表示下的 payload，不是解压后的模型文件大小。若 n 个冷消费者都必须取得这份 W_wire，且没有进一步可复用的侧信息或本地重建方式，则它们的接收端有效载荷字节合计至少为 nW_wire。改变压缩／编码、差分或本地重建策略时，应重新计算每个消费者的必需线上字节，不能把未压缩模型大小直接代入这个下界。

这也是接收端合计的口径，不是原发布者出口字节或共享链路上独特发送字节的下界；例如多播可以在共享链路只发送一次。P2P 可以让已经获取片段的节点继续提供数据，降低原发布者的出口负担、增加供应路径，并利用缓存；实际实验应分别记录发布者出口、全网链路流量和消费者接收量。

在固定表示下，任务仅需要完整 release 允许的兼容 working set，或者版本复用了已经缓存的不可变对象，都可能降低新增需求。设某节点在同一压缩／编码与复用口径下仍须接收的 payload 为 ΔW_wire，则其有效内容下载下界相应为 ΔW_wire。Metadata、请求、失败尝试、重传和控制消息另计网络开销；当前协议要求的本地最终回读另计磁盘／存储 I/O，不能直接加进网络必需字节。线路上只传新增内容，仍须重新确认完整目标版本。

这使三种工程路径有不同的测量对象：

| 路径 | 必须报告的主要成本 | 当前不能省略的环节 |
|---|---|---|
| 本地按需下载并执行 | 冷/热命中率、独特内容字节、磁盘、RAM/GPU residency、就绪延迟 | 完整版本及环境 admission、原 loader 和权限 |
| 跨节点分层或专家执行 | 层间/专家间消息、同步、排队、故障恢复、真实任务延迟 | 执行图及数值语义、请求预算、原任务 owner |
| 去中心化训练/编辑 | 真实计算、更新通信、评价、NoUpdate、可回读工件 | 数据/模型上下文、独立评价、结算与下一任务使用 |

Petals 和 SWARM 可分别帮助理解分布式执行与训练；它们不是仓内普通 Cell 下载、持久 CURRENT 或 FinalUse 的实现证明。[Petals, ACL 2023](https://aclanthology.org/2023.acl-demo.54/)；[SWARM, ICML 2023](https://proceedings.mlr.press/v202/ryabinin23a.html)。

## 3. 固定版本切换需要一个可识别的提交点

仓内已有 process-local release selection：在排他的 `&mut self` 入口内检查 expected-previous ticket 和 revision 上溢，完成整个 model/environment closure 的 admission 与最后期限检查后，一次赋值切换所选值。实际任务 handle 借用 pool；该借用仍存活时，safe Rust 不允许同一 pool 再次切换或逐出，因此这里没有证明“旧任务继续运行时，新任务已经并行切到新版本”的热切换能力。[实际 selection 实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs)。

对这个单一进程 owner，若所有观察者都通过一致的整体读取／排他访问规则访问 selection、所有候选在赋值前完成验证、失败路径保持原状态，而且该赋值是唯一切换点，则每次受该访问规则约束的观察属于切换前或切换后的完整候选。结论依赖访问与同步规则，不能仅凭“一条赋值语句”推导任意并发读者的硬件原子性或跨进程事务性。

该条件推导说明已有实现分工的价值，但它没有把内存 assignment 变成持久事务。要闭合跨进程模型采用，还需要原 Hepta CURRENT owner 确认完整 successor、writer epoch、原 operation 身份、撤销和最终使用权限；恢复后必须能够判断哪个 successor 已提交。缓存文件依然存在，只能支持重新读取内容，不能自行恢复选择资格。

逐 Cell 采用时同样需要版本边界。一个任务能否使用多个 Cell，取决于完整 release 所定义的图、顺序、数值语义和 ABI，而不是这些 Cell 是否都能被独立解码。固定 encoder 下统计量的合法组合，也不能推导为任意 Transformer/专家参数可以相加。

## 4. 共识记录、权重数据和有效计算有各自瓶颈

令 Bc 为控制平面的可持续字节处理容量上限，S>0 为每个完整控制记录的平均实际字节需求。在稳定工作负载和可忽略观察窗口边界项的长时间平均下，其记录处理率受 Bc/S 限制。令 Bd 为数据获取的有效带宽上限，W>0 为每次更新平均必需获取的线上新字节量，R 为本地回读带宽上限，V>0 为每次最终验证平均必需回读的本地字节量，则对应阶段的处理率分别受 Bd/W 与 R/V 限制。各分子与分母必须使用同一字节口径；某类任务的必需字节为零时，该资源不提供上述有限上界，不能除以零。

这些分式都是条件上界，不是生产吞吐测量。实际系统还受排序、状态访问、热点、计算、评价、资金与 provider 可用性约束。只有先把每个业务任务需要的控制记录数、下载量和回读量换算成同一成功任务分母，才能在各阶段均必需的稳态模型中取它们的最小完成率作为上界；记录/秒与更新/秒不能直接混用。多个阶段共享同一链路、磁盘或执行资源时，还须满足合计容量约束，因此单独阶段上界的最小值也未必可达到。把大权重移出链的排序路径，只降低控制平面的载荷，不会自动提高训练、评价或模型就绪速度。

因此，架构实验应同时保留以下分母：

- 按原确认规则完成的唯一控制事务/秒；
- 成功完成整个读取契约的独特内容字节/秒；
- 可回读并被下一普通任务实际采用的唯一学习更新/秒；
- 真实普通任务完成率，以及适用时的有效输出 token/秒。

失败、取消、超时、重试和未完成请求都保留在原观察窗口中。NoUpdate 应单独记录为保留原部署 bundle 的评价结果；评价阶段完成与完整 learning iteration 完成必须分别计数。在现有 Hepta coordinator 中，NoUpdate 后仍须完成原 Selection 与实际 NextUse／RetainedModelNextUse；不能仅看到 NoUpdate disposition 就登记整轮完成。它不计为新模型发布／采用，也不能自动列为失败或质量提升。更新数量不能单独作为学习价值；应在预先固定的任务群和观察窗口内，另按原评价契约比较未来任务效用、冻结基线与实际资源成本，并按可辩护的独立观测单位报告不确定性。接受一次更新本身不提供它的独立样本外效用证据。只统计最快成功样本或只评价被接受的更新，会改变测量对象；模型效用统计也不能把相同种子与数据的重复执行当作新的独立实验。重复固定输入可以用于测量运行时间变异，但不增加独立数据或训练实验数。[Hepta 原 iteration 状态机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)；[原 NextUse 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs)。

### 请求窗口的条件上界

先限定稳定的数据请求阶段：每个 peer 最多占用正整数 w 个请求 slot，每个请求至多交付 b>0 字节有效内容。以所有从 slot 退出的请求为同一统计集合，包括成功、拒绝和取消等终态；记其退出速率为 λ_req、从计入到释放 slot 的平均占用时间为 L_bar>0、平均占用 slot 数为 N_bar。若这些长时间平均存在且观察窗口首尾的占用边界项可忽略，则由累计 slot 占用时间计数可得：

\[\lambda_{req}\,\overline L=\overline N\le w,\qquad T_{payload}\le b\lambda_{req}\le\frac{wb}{\overline L}.\]

失败或重复响应不增加独特有效内容；请求排队、服务、接收完整响应以及协议实际要求的 slot 释放时点都影响 L_bar。只有另有依据保证 L_bar≥τ，才能进一步写 T_payload≤wb/τ；裸链路的平均 ping RTT 不能自动充当这个下界，有限窗口内的瞬时突发速率也不受该长时间平均式直接约束。

仓内显式 parallel storage 路径的窗口最多为每 peer 64 个请求，每个完整叶为 16 KiB；其 pending 包含已排队和已发出的请求。若假设 slot 平均占用时间为 100 ms，则每 peer 的容量上界为 10 MiB/s；在八个 peer 均可并行、原共享预算足够的假设下，上界之和为 80 MiB/s。达到这一理想值还要求窗口持续满载、完整叶请求充足且无其他瓶颈；小 chunk、尾片、缓存命中后较少的缺失 chunk 都会减少实际有效在途容量。八个 peer 共用同一 session 的连接、消息、wire bytes 和 deadline 预算；该倍数不能再按 release 成员数相乘。[窗口实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/window.rs)；[并行调度实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs)。

提高窗口时必须同步检查原连接、在途字节、解析、缓存、发送接收、期限及最终回读预算。现有私有 staging 上界来自至多八个 peer 各暂存一个至多 4 MiB 的原 chunk，合计至多 32 MiB；socket、frame、metadata、SQLite 及其他内存另计，该数值不保证整个进程 RSS 或 GPU residency。[BEP52 规范](https://www.bittorrent.org/beps/bep_0052.html)；[仓内 BEP52 规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_BEP52_PEER_V1.md)。

## 5. 链重组与外部效果必须保留不同历史

模型采用、付款和设备/API 操作可能产生链外作用。对有真实幂等接口的外部 owner，持久 operation 身份与结果查询可以支持去重和恢复；对无法确认完成状态的操作，应保留未知状态及其资源/资金负债，等待原 owner 对账。链上某条记录被重组移除，并不能证明该链外作用从未发生。

因此，链分支历史可以按协议回滚，本地操作、撤销和实际效果历史必须遵守各自 owner 的单调保留规则。不能通过清理旧记录来重新获得同一操作的付款或执行额度。当前 native-budget 的 128 条终身记录限制正体现了一个尚待真实 retention/effect owner 接入的工程出口；提高常量不能替代长期历史和实际结算设计。[Node/奖励边界审计](node-consensus.zh-CN.md)。

## 6. 对下一步实现的具体约束

优先保留现有 typed manifest、版本身份、跨所有 members/retries 的原预算、完整回读和状态 owner。第一条产品接线应以同一个真实 operation 的因果关系追踪普通任务、训练或编辑及独立评价。接受更新的分支按原 owner 约束完成版本确认、需要时的 P2P 获取、CURRENT/FinalUse 与下一任务实际采用；NoUpdate 分支保留原部署 bundle，但仍须完成原 Selection 和实际 NextUse／RetainedModelNextUse，不能在评价阶段直接冒充整轮结束。两条分支的已发生费用、退款和下一任务权限分别遵守原合同与 owner 检查。每个阶段独立记录输入身份、资源和结果，不让一份回执代表全部阶段完成。

先在该闭环上测量控制记录、State/History 长度、热点、网络 RTT、模型大小和冷/热路径，再判断是否需要更换排序结构。BitTorrent 式数据平面、并行准备与有界提交可以逐项比较；PoW 选举/排序分工或 DAG 排序属于另外的协议研究与实施选择。现行仓库的架构边界和生产激活条件继续有效。

## 7. 本轮 CLI 接线对上述推导的影响

代码 C `384220a665ef27bd830a0e873829c550fefea9b0` 将完整 release 的一次性获取接到普通实验性 CLI，保留所有成员、重试、网络流量和最终回读的共享 owner。它让第 1 节的固定版本对象集合与联合预算在一条实际调用中相遇；其成功只证明该次原预算内的完整交付，不证明所有未来节点或期限都可获取，也不增加长期 provider 责任。

当前 CLI 按成员顺序获取并使用显式 endpoints，所以第 4 节对 parallel storage API 的八 peer 窗口估算不能直接当该 CLI 的吞吐。实际标记发布也不是第 3 节的持久 Hepta 采用提交点；CURRENT、撤销、FinalUse 与 NextUse 仍保留原 owner。[CLI 规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/docs/development/specs/pon/CELL_BEP52_PEER_V1.md)、[实际验证边界](storage-architecture.zh-CN.md)。


### 单次完整回读 reservation 的不变量

从实际 `CellBep52ReleaseSessionV2::verify_complete` 可检查一个有限的不变量。对固定且正的完整 payload 字节量 W、chunk 数 K，令 A 为允许回读次数，B、C 分别为回读字节和 chunk reservation 上限。初始三个累计量均为零；每次实际读取前先检查剩余额度，再同时增加一次、W 字节和 K 个 chunk。读取失败后没有退款或重置该 owner。因此，在该 owner 的有效生命周期内，若已准入 a 次读取，则

\[
R_{bytes}=aW\le B,\qquad R_{chunks}=aK\le C,\qquad
0\le s\le a\le\min\!\left(A,\left\lfloor B/W\right\rfloor,\left\lfloor C/K\right\rfloor\right),
\]

其中 s 是完成次数。证明直接按准入次数归纳：初始成立；下一次仅在新累计量不超过上限时准入；成功只增加完成计数，失败保持已收取的 reservation。该结论以原 plan 不变、私有计数器只能经这些入口修改及原算术上限成立为条件。它约束的是登记的完整回读 allowance，不是全部 SQLite I/O、cache 命中读、CPU 时间、RSS 或 GPU 内存。

当前 CLI 将 A 固定为 1，但每次新调用都构造新的 Session；相同 operation 字节不会从持久存储恢复旧计数器。因此上述不变量属于一次调用，不能推出跨调用累计资源仍受一次 B/C 限制。长生命周期必须接回原 operation/资源 owner，恢复累计负债、截止时间和取消状态；不能通过给现有单次报告改一个名字来宣称已具备该能力。[原回读 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)、[本轮 CLI 的单次构造与报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/384220a665ef27bd830a0e873829c550fefea9b0/trillionnium/crates/trnm-data-availability/src/bin/cell_bep52/mod.rs)。

## 8. 下一组性能实验的固定测量协议

以下是实施顺序与实验设计，尚未执行，不增加任何当前 PASS 或吞吐数字。先固定源码提交、完整 release、客户端/服务端配置、原资源预算、请求集合与观察窗口；每次只改变已声明因素。原性能验收阈值和拒绝条件继续适用，局部实验不替代整链资格。

| 实验面 | 分开改变的因素 | 必须保持或记录的条件 | 能回答的问题 |
|---|---|---|---|
| Node 状态与确认读取 | State 大小、history 长度、batch 大小、热点比例、延伸/重组/冷恢复 | Legacy、AuthenticatedV1 与 Growth 分开；实际读行/字节、事务与索引代价 | 查询和状态更新成本是否随历史放大；不能直接称共识 TPS |
| 完整权重获取 | release 大小、冷/部分缓存/完整缓存、显式 provider 数、受控延迟、拒绝/失联/恢复 | 每个预先固定大小/target 组内，对比缓存、provider 和调度时保持相同 target；大小曲线使用分别固定的完整 manifests；保留所有失败/重试和原聚合预算 | 完整内容 goodput、提供者出口与消费者接收成本 |
| 调度实现 | 现有并行 storage API 与当前顺序 CLI 各自的配置 | 两条路径分别报告；比较时保持相同输入、资源和完成语义 | 调度是否改善就绪时间，是否只是移动资源成本 |
| 模型采用 | 接受更新与 NoUpdate 两条真实普通任务路线 | 同一 operation 因果关系、原 evaluator/Selection/CURRENT/FinalUse/NextUse owner | 被实际采用的更新率、保留原模型的任务表现与总成本 |
| 持续保管 | churn、保管到期、repair、renewal、重启与故障域失效 | 原至少三个独立管理域、至少 72 小时的契约 | 每个对象是否持续可取、修复是否赶在实际期限内 |

对一次权重请求分别记录 admission、首字节、网络获取结束、完整本地回读结束及完成标记发布时间。持久 CURRENT、FinalUse 与实际 NextUse 是后续独立事件；当前没有接线的事件保持缺失，不能复制完成标记时间来填满链路。完整缓存的请求仍记录实际最终回读及其磁盘成本；没有网络读取时，网络首字节时间记为不适用，不能补成零耗时。各事件须记录时钟域，同域耗时使用单调时钟；跨 owner 时间不能未经校准直接相减，涉及跨域比较时须登记时钟误差界。

每个观察窗口同时给出完成、拒绝、失败、取消与仍未完成的数量，保持原请求集合和墙钟时间分母。已完成请求的延迟分位数须与失败/未完成比例并列；尚未结束请求不能删除后声称总体尾延迟已达标。数据平面分别报告独特有效内容、全部线上字节、元数据/重试字节、发布者出口、消费者接收和本地回读量；并报告 CPU 时间、峰值 RSS、磁盘 I/O、连接/队列峰值，GPU 数据只在真实 loader/执行路径存在时记录。

重复固定输入可以估计运行时间波动；学习效用则需要原评价契约认可的独立任务或数据单位，不能用相同 seed 的多次重跑增加独立样本数。第一阶段寻找真实瓶颈及成本转移，随后才比较优化候选。任何放宽预算、减少最终回读、去除失败样本或替换模型表示的试验都须作为不同配置登记，不能悄悄替代原基线。[原性能验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md)、[原长期保管验收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)。
