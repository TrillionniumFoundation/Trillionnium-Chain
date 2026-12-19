# 完整模型分布式存储：容量、恢复与截止时间的条件推导

- 日期：2026-12-18（America/New_York）。
- 审阅对象：Trillionnium-Chain，固定源码版本 a5ddf8550c82248b027ba2ab20128adf86131e28。
- 文档身份：主审计报告的独立理论与架构补充，供第 6.4 节及证据包引用。
- 状态：**THEORETICAL_DERIVATION_NOT_IMPLEMENTED**。本文没有实现调度器、新协议、公共网络服务保证或生产验收；没有新增测试或重新运行历史枚举；没有修改仓库。
- 证据分层：第二节为仓库已有定理及其明确前提；其余数学判据为本次在明示假设下的推导。当前实现事实均附固定 GitHub 源码链接。理论可行条件、历史证据与当前实现不互相替代。

## 核对结论

**“全网总容量足够、全网总带宽很高”不能证明一个完整模型可恢复，更不能证明它能在原截止时间内恢复。** 完整模型需要同时满足三类约束：

1. 每个必需 Cell 的完整依赖闭包都存在，且其版本、编码和执行语义相容。
2. 对每个必需 stripe，在同一个实际故障集合下，都能取得足够的正确、不同编码行。
3. 必需数据所在的 provider、网络路径、请求窗口及本地验证/存储资源，能在同一个原 deadline 和预算内完成全部工作。

下面严格区分 **仓库已有结果** 与 **本次在明确假设下推导的工程判据**。本文仅作理论和源码核对，不把传输成功当作模型正确、执行授权、质量改善或完整学习闭环。

## 一、先固定“完整模型”的范围及六种字节口径

令 \(V\) 为一个不可变、由独立 owner 固定身份的版本；\(U^*(V)\) 是实际执行所需依赖闭包，包括权重、必要的 base/parent、tokenizer/router、张量布局、执行代码、环境与实际外部依赖。

必须首先确认：

\[
U_{\mathrm{declared}}(V)=U^*(V).
\]

**当前 TCV1 代码能检查声明的 model/environment union、逐 manifest 覆盖、上下文和预算；不能发现 owner 在 manifest 和 expected view 中同时遗漏的依赖。** 这是源码明确写出的边界，并非本次推测。当前环境成员的 Configuration role 也不会自行加载可执行文件。[version.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version.rs#L1-L30)

完整模型预算至少应分开记录：

| 量 | 含义 | 不可混同的原因 |
|---|---|---|
| \(B_{\mathrm{ref}}\) | 每个声明 manifest 的完整 payload 字节求和 | 同一个 CAS chunk 被多个 manifest 引用时可能重复计入 |
| \(B_{\mathrm{uniq}}\) | 可复用、去重后的正确内容字节 | 不等于实际编码存储量 |
| \(B_{\mathrm{encoded}}\) | 分片、复制及相关元数据实际占用 | 受编码、padding、复制和去重影响 |
| \(B_{\mathrm{wire}}\) | 本次操作实际发送/接收的协议字节 | 包括协议开销及尝试消耗；仓库计数不含 TCP/IP 额外开销 |
| \(B_{\mathrm{IO}}\) | 实际物理读写字节 | warm cache 下可与逻辑 readback 很不相同 |
| \(M_{\mathrm{peak}}\) | 下载、重建、readback、sealed handoff、加载时的峰值内存 | 32 MiB staging 上限不是整个进程 RSS 或模型驻留内存 |

当前 complete-release V2 的 admission 用的是 \(B_{\mathrm{ref}}\)，不是全网唯一字节数；verify_complete 仍逐 manifest 读取实际内容、验证 chunk 并重新计算完整文件 hash。跨 manifest 去重并没有取消这些完整文件语义检查。[bep52_peer/release.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)

若未来采用按需加载，必须额外证明某项任务实际只需要工作集 \(U_q\subset U^*(V)\)，并计入之后缺页/缺 Cell 的取回成本。**不能把未来稀疏按需加载的成本模型套到当前 complete-release 验证路径上。**

网络拥有完整模型权重也不证明任意单节点有足够的 CPU/GPU、内存、执行环境与授权。若将执行分布到多个节点，还需单独计入计算图切分、激活值通信与执行一致性，不能只使用权重分发成本。

## 二、仓库已有的精确恢复定理

以下属于仓库已有规格，本次重新核对了公式和适用条件；本次没有重新执行其历史枚举。

对于固定 stripe \(s\)，设它采用正确认证的 MDS\((n_s,k_s)\) 编码。编号 \(i\) 的支持域集合为 \(A_{si}\)，允许故障集合为 \(F\)。定义：

\[
\ell_s(F)=\#\{i:A_{si}\subseteq F\}.
\]

该 stripe 可恢复当且仅当：

\[
n_s-\ell_s(F)\ge k_s.
\]

对统一的 \(D\) 个共同故障域、容忍任意至多 \(f\) 个域失效，完整版本的条件为：

\[
\forall F,\ |F|\le f:\quad
\bigwedge_{s\in U^*(V)}[n_s-\ell_s(F)\ge k_s].
\]

这里 \(s\in U^*(V)\) 表示遍历实际依赖闭包所需的全部编码 stripe。未故障域能够提供其声明持有的完整、正确分片，是这个静态模型的前提。

同一个全局故障模型下，可以逐 stripe 检查这个条件；不需要假设不同 stripe 的失败相互独立。普通线性码应检查实际编码矩阵的秩，不能直接把“\(k\) 个不同编号”当作充分条件。

仓库还给出了总放置关联数 \(m_s\) 的两个必要下界：

\[
m_s\ge
\left\lceil\frac{Dk_s}{D-f}\right\rceil,\qquad
m_s\ge
\left\lceil\frac{n_s(f+1)}{n_s-k_s+1}\right\rceil.
\]

若要求全部编号都有存储，还需 \(m_s\ge n_s\)。这三项取最大值，**不能相加，也不是具体布局可行的充分条件**。

来源：[CELL_REPLICATED_DOMAIN_BOUND_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md)，尤其第 7–41、43–69、107–153 行。

需要保留两个限制：

- \(m_s\) 的单位是“编码编号与故障域的关联”。只有等长分片、独立物化、没有相关去重/压缩等假设成立，才能换算为 \(m_s q_s\) 个物理字节。
- 这一定理没有证明真实 provider 当前持有内容、故障域身份可信、期限内能下载、长期保留、维修资源充足或模型能执行。规格第 153 行明确列出了这些未覆盖内容。

## 三、容量的必要条件：必须落到具体内容和具体 provider

以下为本次工程推导。

设实际 provider \(p\) 的可用存储容量为 \(C_p\)，物化内容单位 \(u\) 的长度为 \(q_u\)，\(a_{up}\in\{0,1\}\) 表示它确实在该 provider 上保留，则至少需要：

\[
\sum_u q_u a_{up}+\text{该 provider 的必要元数据/保留空间}
\le C_p.
\]

这里必须使用真实物化与去重后的口径，同时保留每个编码编号、完整版本、矩阵和内容承诺的独立绑定。仅共享内容 hash，不能抹掉编码行身份。

另外还须同时满足：

- 每个 stripe 的恢复条件。
- 本地 CAS、retention arena、历史目录及单 operation 的容量限制。
- 所需旧版本尚未退役时的重叠容量。
- 客户端实际的峰值 RAM、磁盘和加载资源限制。

**最小的正常情况反例：** 模型需要 A 和 B，所有节点都只保存 A。无论全网空闲磁盘或 A 的副本有多少，都不能恢复 B。另一个情况是 B 仅由一个可用的慢 provider 持有；其他节点的闲置带宽不能用于发送它们没有的 B。

因此：

\[
\sum_p C_p\ge B_{\mathrm{encoded}}
\]

至多是一个很弱的必要条件。真正限制完整模型的是各个必需对象的内容覆盖、编码秩和相应路径资源。

当前相关实现边界仍然适用：TCV1 至多 512 manifests；complete-release V2 单 operation 至多 16 GiB、4,096 个 chunk 引用。这些是当前路径的 admission 边界，不能通过“其他节点还有存储”消除。直接来源为 [version.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version.rs) 和 [bep52_peer/release.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)。

## 四、延迟的必要下界：看必需数据经过的资源及网络割

令原 operation 的剩余时间为：

\[
\Delta=D_{\mathrm{original}}-t_{\mathrm{now}}.
\]

恢复、重试、readback 和后续阶段均使用这一剩余时间；不能分别领取新 deadline。

对给定工作计划，设某种资源 \(r\) 必须完成工作量 \(W_r\)，该资源在所建模型中的最大服务速率为 \(R_r^{\max}\)。则：

\[
T\ge \max_r\frac{W_r}{R_r^{\max}}.
\]

这是工作量守恒下界：若某资源在 \(T\) 时间内最多提供 \(TR_r^{\max}\) 的服务，完成该资源的全部必要工作即要求 \(W_r\le TR_r^{\max}\)。

资源至少包括接收端 ingress、各 provider egress、共享网络链路、CPU、实际磁盘读写和必要 IOPS。多个阶段共享 CPU 或同一块磁盘时，必须把工作量合并后计算，不能分别假设各阶段都独占全部资源。

网络尤其需要按必经路径计算。对于把某些必需内容与消费者分开的网络割 \(K\)：

\[
T\ge
\frac{B_{\mathrm{must\ cross}\ K}}{C_K^{\max}}.
\]

其他不在这些内容传输路径上的节点带宽不能增加 \(C_K^{\max}\)。

三个容易误计的地方：

1. 完整 readback 必须处理的逻辑字节可能是 \(B_{\mathrm{ref}}\)，但不能因此断言必须从物理磁盘读取同样多字节；OS cache 可能满足读取。
2. BEP52/TCM/CAS/full-file 检查可能产生多次哈希与内存扫描，应按真实调用成本记录，不能预设“只做一次 hash”。
3. 上述最大值只是资源下界。如果某些阶段实际串行，关键路径还需要相加。当前并行接收循环内会执行 chunk 验证和 store.put_chunk_with_deadline，不能直接假设网络、哈希、SQLite 写入完全重叠。[parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs)

这些公式中的速率上限是建模前提。一次 benchmark 的平均值或最高样本，不自动成为现实系统的严格上限。若以物理链路速率计算，须与包括 TCP/IP 等开销的物理 wire 口径匹配，不能直接混用仓库的应用层计数。

## 五、请求窗口和 RTT 的有限时间约束

当前源码限制为：

- 一个 parallel member call 至多 8 个 endpoint。
- 每个 peer 至多 64 个 outstanding requests。
- 每个 wire leaf 至多 16 KiB。
- 同一个尚未完成的原始 chunk 不在多个 peer 之间共享。
- complete-release wrapper 的调用入口接收一个 index，即一次选择一个 member。

来源：[release/parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/parallel.rs)、[peer/parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs)、[peer/window.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/window.rs)、[bep52_storage.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs#L33)。

由此可作如下**有条件推导**。

设 provider \(p\) 在连接建立时间 \(a_p\) 后开始请求；初始没有在途请求；每个槽位每次至少占用 \(\rho_p^{\min}>0\) 时间；窗口为 \(w_p\)，最大 leaf 长度为 \(L\)。则在时间 \(T\) 前，完成响应的 payload 不超过：

\[
B_p(T)\le
Lw_p\left\lfloor
\frac{(T-a_p)_+}{\rho_p^{\min}}
\right\rfloor.
\]

证明只需把 outstanding 槽位看作至多 \(w_p\) 条服务链：每条链在给定时间内完成的请求不超过右侧取整项，每个请求 payload 不超过 \(L\)。还需同时受链路容量上界约束。这个式子计算完整响应；可供完整 chunk 验证和模型使用的字节只会更少。

常见的 \(w_pL/\mathrm{RTT}\) 是稳定状态的窗口尺度估计，不能用一次平均 RTT 当作严格有限时间界。例如 8 peers、每 peer 1 MiB 窗口、100 ms 周转，对应理想的 80 MiB/s 窗口尺度，前提是这 8 个 peer 都持有当前必需 member 的合适内容并持续服务。它不是当前程序的实测吞吐，更不是任意全网节点数可线性累加的吞吐。

若 chunk 太小、只剩少量 leaf、某个 peer 没有所需 chunk，窗口也无法填满。有限样本中的平均 RTT 不足以证明本文需要的严格最短周转或服务时延上界。

## 六、最小的 provider / 恢复子集选择模型

这部分是**本次提出的分析模型，未实现求解器或新协议**。

为保留完整分片、原始 chunk 与去重语义，可定义：

- \(z_{si}\in\{0,1\}\)：是否选择 stripe \(s\) 的编码编号 \(i\)。
- \(J_{si}\)：该编码编号所需的规范化完整传输单元集合。
- \(y_u\in\{0,1\}\)：是否需要单元 \(u\)。
- \(x_{up}\in\{0,1\}\)：是否从 provider \(p\) 取得完整单元 \(u\)。
- \(A_{up}\in\{0,1\}\)：给定时间模型中 provider 是否有正确、可获取的该单元。已验证本地内容可以作为一个特殊 provider，但仍计入本地 readback 成本。

对于 MDS 编码：

\[
\sum_i z_{si}\ge k_s.
\]

对所选编号的全部依赖单元：

\[
y_u\ge z_{si}\quad(u\in J_{si}).
\]

对每个需要的单元：

\[
\sum_p x_{up}=y_u,\qquad x_{up}\le A_{up}.
\]

这允许同一个正确内容单元复用，但不合并不同编码行身份。\(u\) 应选择当前接口允许一次完整验证的原始 chunk 粒度，不能让一个未完成 chunk 被多个 peer 各送一部分后，假装当前实现支持这种组合。非 MDS 编码需另加实际行秩或合法基底选择约束；上面的计数约束不能替代它。

然后加入给定 horizon \(\Delta\) 的资源约束，例如：

\[
\sum_u q_u x_{up}+O_p\le C_p^{\max}(\Delta),
\]

以及接收端 ingress、共享链路、CPU、磁盘、峰值 staging、消息数、连接数、wire bytes、readback 次数和原始 operation 预算约束。\(O_p\) 表示适当口径的协议开销，\(C_p^{\max}(\Delta)\) 表示所建模型给定的有限时间服务上限。必要性判断要求这里使用有效上限，不能把较低的经验均值冒充硬上限。实际执行还必须划分成合法 member calls，每次 endpoint 数不超过 8。

这首先是**混合整数可行性模型**，因为完整的不同编码行和原始 chunk 不能任意分数化。把整数限制放松为 \(0\le x,y,z\le1\)，可得到 LP/流量松弛：

- 松弛不可行：在给定资源上限与静态可用性模型下，原问题不可行。
- 松弛可行：只能说明尚未被这些必要条件排除；“取得半个这个 shard 和半个另一个 shard”不保证原生恢复可行。

provider 只在部分时间在线、不同 member 具有先后依赖、共享资源发生排队时，需要加入时间槽或时间展开网络。**仅有静态字节总量约束的可行解，不是 deadline 保证。** 当前源码也没有实现本节的求解器，或证明某个求解结果与现有 rarest-chunk 调度行为逐步一致。

## 七、怎样得到一个真正有条件的完成时间上界

有限上界需要比“历史平均很快”更强的前提。

假设已经选出合法的恢复子集和实际可执行的传输计划，并且：

- 所选内容正确、完整，服务期间不会失去超过模型允许的副本。
- provider 的保留/服务期限覆盖该次取回。
- 连接建立、响应延迟及主机调度具有已给定上界。
- 每个请求批次有明确的服务保证，而不只是链路标称带宽。
- 本地验证、解码、写入、完整 readback、sealing/加载等必要工作有可用的时间上界。
- 当前 owner、预算及 use authority 在相应检查点仍允许该操作。

例如，假设一个批次的服务契约为：

\[
t_{\mathrm{batch}}
\le \rho_g^\uparrow+
\frac{B_{\mathrm{batch}}}{b_g^\downarrow},
\]

其中 \(b_g^\downarrow>0\) 是保证提供的 payload 服务率，\(\rho_g^\uparrow\) 覆盖该批次的非传输等待。对组 \(g\) 内原始 chunk \(c\)，需要 \(N_c\) 个 leaf 请求、窗口 \(w_g\)，保守地串行计费可得到：

\[
T^\uparrow =
T_{\mathrm{metadata}}^\uparrow+
\sum_g\left[
h_g^\uparrow+
\sum_{c\in g}
\left(
\left\lceil\frac{N_c}{w_g}\right\rceil\rho_g^\uparrow+
\frac{B_c}{b_g^\downarrow}
\right)
\right]
+T_{\mathrm{local}}^\uparrow.
\]

其中 \(h_g^\uparrow\) 是组内所需连接/握手等固定工作上界；\(T_{\mathrm{local}}^\uparrow\) 包含指定终点要求的全部本地工作。此式是把每个 batch 的假设上界按合法串行执行相加得到的构造性上界，没有推断标称带宽自动提供上述服务契约。

这里刻意没有假设网络与本地工作能够完美重叠，也没有假设窗口可以跨越当前原始 chunk 边界。用于当前程序时，需先证明这份计划符合实际可调用接口与其调度约束；本文不声称当前代码已经实现任意优化计划。

只有当：

\[
T^\uparrow\le\Delta,
\]

且每个请求自身的 timeout、全部原预算、内存、保留期限都满足时，才能得出：

> **在所列服务与调度假设成立时，该合法计划能够在原 deadline 内完成指定终点。**

终点必须明确是“完整 readback 完成”，还是包括 host handoff、加载、FinalUse 和下一次实际消费；不能把前者自动计作后者。

**仓库目前没有为公共网络 provider、普通操作系统调度和完整模型加载建立上述统一服务保证。** 因而不能从当前 loopback observer 或均值推导生产完成时间上界。历史样本可以帮助估计和设计实验，不能替代这些前提。

## 八、retention 与维修必须是整个时间区间内的条件

静态时刻可恢复，不代表整个保留区间可恢复。

令 \(A_{si}(t)\) 表示时间 \(t\) 已实际完成、内容正确并处于有效保留责任中的支持集合，\(\mathcal F_t\) 表示允许的**总故障集合**。持续保证需要：

\[
\forall t\in I,\ \forall F\in\mathcal F_t:\quad
\operatorname{rank}
\bigl(\text{时间 }t\text{ 在 }F\text{ 之外可取回的编码行}\bigr)
\ge k_s
\]

对所有必需 stripe 都成立。这是时间索引模型中的条件要求；有限次观察不能证明无限未来始终满足它。

这里不能把 planned repair、尚未完成的复制或单纯承诺计为已存在的完整副本。维修完成后，需要真实内容验证和相应持久化确认，再进入可恢复集合。实际域映射改变、已有内容丢失及新版本发布时，也必须重算相应条件。

对维修任务 \(j\)，设释放时间为 \(a_j\)、恢复 deadline 为 \(d_j\)、消耗资源 \(r\) 的工作量为 \(w_{jr}\)。任何时间区间 \([u,v]\) 至少要满足：

\[
\sum_{j:\ a_j\ge u,\ d_j\le v}w_{jr}
\le
\int_u^v c_r^{\mathrm{spare}}(t)\,dt.
\]

这是本次从工作量守恒得到的必要条件：窗口完全落在该区间内的维修任务，其全部该资源工作只能在此区间完成。它不依赖维修任务可以抢占；不可抢占及多资源依赖会增加约束。\(c_r^{\mathrm{spare}}\) 必须扣除普通模型获取、验证、推理及其他已保留负载，不能给前台加载和维修同时分配“全部带宽”。

长期平均维修工作到达率不应超过长期可用维修服务量；即使均值满足，也不能保证突发丢失、共同故障及短 deadline。实际方案需要冗余余量、维修时间和域变动记录。平均负载严格小于服务能力可以提供工程余量，但本文不把严格小于宣称为所有确定性工作负载的普遍数学必要条件。

当前代码已经明确：

> Pending、Active，以及过期但尚未显式退役的责任，都会继续保护依赖；只有显式退役移除引用。

因此，新版本可取回不是删除旧版本的充分条件；旧合同和运行中使用也必须结束或完成合法转移。[version_retention.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs#L1-L11)

## 九、供主报告采用的工程判断

> 分布式完整模型方案在条件上可行，但可行性单位必须是“一个被完整固定版本和实际依赖闭包约束的任务，在指定共同故障模型、原 deadline、原预算和真实 provider 服务条件下，完成每个必需 stripe 的恢复、完整验证及实际消费”。全网总磁盘、总带宽、总副本数或 BT 能发现地址，均不足以证明这一点。

下阶段判断可行性真正需要的数据是：**逐版本依赖清单、逐 stripe 正确编码行与真实 provider 映射、有效保留区间、每条相关路径的服务与窗口数据、本地阶段成本、原预算消耗、维修时限及实际消费终点。** 上述 MILP/流量约束可以用来筛除不可能的计划；条件时间上界则需要这些数据背后的服务保证。两者都属于待实现与待实测的工程方法，不应计作仓库当前已完成的生产能力。

## 来源与状态核对表

所有源码和规格链接均固定到 a5ddf8550c82248b027ba2ab20128adf86131e28，不使用会移动的 branch 链接。

| 内容 | 来源/身份 | 本文状态 |
|---|---|---|
| 完整 model/environment union、owner pin、实际依赖须自行盘点 | [version.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version.rs) | 当前源码实现与明确边界 |
| complete-release 容量、原 deadline、readback 预算和完整文件 hash | [bep52_peer/release.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs) | 当前源码；本轮元数据缓存改动不改变本文所列 payload 与预算语义 |
| 单 member 并行入口 | [release/parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/parallel.rs) | 当前源码实现 |
| 8 peers、原始 chunk staging、同步验证与入库 | [peer/parallel.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs) | 当前源码实现 |
| 64 requests 与固定 request deadline | [peer/window.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/window.rs) | 当前源码实现 |
| 16 KiB leaf | [bep52_storage.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs) | 当前源码实现 |
| 复制故障域恢复条件、关联数下界、完整版本联合条件 | [CELL_REPLICATED_DOMAIN_BOUND_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/docs/development/specs/pon/CELL_REPLICATED_DOMAIN_BOUND_V1.md) | 仓库已有条件定理；历史枚举未在本文重跑 |
| Pending/Active/过期未退役责任继续保护依赖 | [version_retention.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs) | 当前源码明确规则 |
| 资源下界、窗口有限时间界、MILP/流量松弛、条件时间上界、维修需求区间条件 | 本文明确模型及工作量守恒推导 | 本次条件推导；没有实现调度器或公共服务保证 |
