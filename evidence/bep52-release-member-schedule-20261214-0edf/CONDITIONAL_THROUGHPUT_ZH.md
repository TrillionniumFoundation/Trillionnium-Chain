# 固定成员调度的条件吞吐模型与最小计量方案

本文针对 c7 基础及冻结实现 `6bd06da4afb8bb7e01fb17b9d9e43ab99ad0cca1410edda2b8d2829c9c2673f4`。它补充已有的[资源推导](retained-evidence-v2.zip)，不修改实现、实验输入、30 秒 owner、5 秒 request、4 MiB staging、6 对交替 AB/BA 或任何验收阈值。公式是有条件的源码分析，没有填入推测的 CPU 秒数、串行比例或网络吞吐。实际 A/B 的全部结果由独立实验工件报告。

## 1. 可以数清的工作量，以及不能由此推出的时长

设版本的总 payload 为 `B=16,777,837 B`，含 21 个唯一 chunk、5 个成员；16 MiB 是其中的 F32 权重。下表仅计 receiver 的 fetch、逐成员验证与紧接的完整版本 readback，尚未计随后独立 typed loader、元数据哈希、SQLite 管理工作或源端成本。

| 正常路径阶段 | CAS 返回 payload | 送入 SHA-256 的 payload 与内部 Merkle pair 字节 |
| --- | ---: | ---: |
| cold：接收完整 chunk、验证、写入 CAS | 0 | `3B+H` |
| warm：读取已有有效 chunk、验证 binding | `B` | `3B+H` |
| 两者：逐成员 finish 再读完整 payload | `B` | `4B+H` |
| 两者：显式完整版本 readback | `B` | `4B+H` |
| cold 小计 | `2B=33,555,674` | `11B+3H=184,773,935` |
| warm 小计 | `3B=50,333,511` | 同上 |
| cold 加 warm | `5B=83,889,185` | `22B+6H=369,547,870` |

这里 `H=72,576 B`：两个 tensor 成员合计18个 chunk（16个1 MiB块和两个88 B尾块），按照各自 binding 的共同 piece 长度补齐为64叶，每个内部节点输入64 B；3个单叶元数据 chunk 没有内部 pair。因此 `H=18×63×64`。cold 的 `3B` 是 binding 的 TCM1 检查、BEP52 叶哈希、CAS 写入前再检查；warm 的 `3B` 是 CAS 读取检查加 binding 的两个 payload 扫描。finish 与显式 readback 各再加有序完整 payload hash，故各 `4B`。实际函数对应：`store.rs::{chunk_with_deadline,put_chunk_with_deadline}`、`bep52_storage.rs::checked_chunk_levels`、`bep52_storage/peer.rs::{prepare_fetch,verify_complete}` 和 `bep52_peer/release.rs::verify_complete`。这些源码的精确身份已经由[资源 ledger](retained-evidence-v2.zip)绑定。

以上是**逻辑字节量**，不能称为物理磁盘 I/O，也不能直接除以设备广告带宽得到运行时间。OS page cache、SQLite 页布局/WAL、复制、分配、SHA 实现、调度和 CPU 频率都会改变单位成本。SHA-256 的 padding 和压缩内部轮次也不是这个字节计数的含义。旧源端 `352,321,536 B` read credits 是保守 reservation，不能与 receiver 的物理读量相加。

显式 readback 账户在 cold/warm 合计只记录 `2B`；fetch 的 cache preparation 和 member finish 的 `3B` 不属于该账户。后续 `prepare_cached`、admission、逐元素 `read_f32` 的成本也另计。故不能用这一个预算计数表示完整消费者的 I/O 总量。

## 2. CURRENT 检查变化的准确边界

`fetch_member` 进入时调用一次 `current`。固定 A 顺序取 5 个成员，fetch 部分共 5 次。B 的一次 `fetch_members_scheduled` 在 batch 前后各调用一次，fetch 部分共 2 次。`current` 包括同一 session 的 deadline/cancellation 检查、plan pin 比较，以及 `version.verify_for_loader`；它不是零成本字段比较。

紧随 fetch 的原 `verify_complete` 在前后仍各调用一次，两组相同。因此只数 receiver 的 fetch 加显式 readback，**A 是 7 次，B 是 4 次**。源端检查、plan 创建及 typed loader 自己的版本检查不在这个计数内，且不能声称已被删除。其他必需的原数据验证和所有独立 expected context 仍保留。

设 A 的 5 次 fetch 检查实际成本和为 `Q_A`，B 的两次为 `Q_B`，新增调度成本为 `O_B−O_A`。即使两者具有相同载荷、应用 wire 字节和最终输出，整体差异也同时含有：

`检查成本差 + socket 等待重叠差 + 调度/缓存/系统干扰差`。

只有另加“每次检查的独占成本相同且为 q”的实验条件，才可以把第一项写作 `3q`。当前没有测得 q；不能从 A/B 的总差值反推出 q，也不能把全部收益归于跨成员并发。B 的事后检查也不会使同步 I/O 获得硬实时保证。

## 3. 为什么不能把 warm 当作 cold 的串行比例

warm 的 CAS payload 读量比 cold 多 `B`，cold 则包含实际传输及 CAS 写入；两者的缓存、源线程状态和请求路径不同。`11B+3H` 的逻辑 hash 输入相同，也不说明单位成本或 metadata 成本相同。两种策略的 CURRENT 次数又不同。typed loader 在两个阶段都从新的 residency owner 进入，但不能假设它与网络阶段的缓存热度或系统干扰相同。

因此 `T_warm/T_cold` 不是 Amdahl 的已测串行比例，`T_cold−T_warm` 也不是纯网络耗时。旧 Kaggle 的 cold/warm 数字既不是这轮 desktop 的 A/B 数据，也不适合被移植为新机器的串行比例。当前 6 对实验的主指标仍是预注册的 cold pipeline 配对比，warm 只按原规则检查回退。

## 4. 一个可检查、不过度承诺的模型

把一次 cold phase 表示为带资源约束的执行图。顶点是具有明确输入和完成条件的操作：CURRENT、cache prepare、握手、请求/响应、chunk 校验、CAS publication、member finish、最终 readback、typed prepare/admission/forward。边表示真实依赖；资源边还表示 receiver 的单线程顺序、SQLite 操作、endpoint/chunk 冲突及 caller-order admission。B 只允许满足原 cap 的独立成员部分重叠。不能仅把五个成员的平均时长除以二。

对某一给定环境，令 `W_r` 为操作在资源 r 上所需的实际服务量，`C_r` 为该资源在此环境下的可用服务率，`L(G)` 为同一成本模型下执行图最长依赖路径。任何满足这些假设的完成时长至少满足：

`T ≥ max(L(G), max_r(W_r/C_r))`。

这里的 `W_r` 必须采用一致单位：实际 receiver CPU 秒、已测 CAS 服务量或应用链路字节等。不能拿逻辑 CAS 字节配物理磁盘峰值带宽；不能把同一段 hash CPU 同时当作两份独立可并行工作。若把 CPU/SQLite 服务串在一个线程，其先后边必须留在 G 中。loopback 下 source 和 receiver 共享同一主机 CPU/内存带宽，不能假定两份无竞争的独立硬件。

还可给出更便于解释的宽松下界。将无任何中间网络可重叠的前后缀成本记为 `P_B`；中段 receiver 的互不重叠服务时间总和记为 `E_B`；中段网络/源端/冲突关键路径所需的最低时间记为 `N_B`。在这些操作确实可按此划分的条件下：

`T_B ≥ P_B + max(E_B, N_B)`，从而 `speedup ≤ T_A / (P_B + max(E_B,N_B))`。

这个式子保留了 receiver 同步 hash/cache 与源端或内核传输可能发生的重叠：不能无条件改成 `P_B+E_B+N_B`。完整依赖图通常给出更强的下界。它也没有凭空规定 E 或 N 的值；当前只能从源码确定任务与字节计数，必须实际测量相关服务时间。

若进一步给出互不冲突、服务率固定且足够、每成员中段的独占网络服务时长 `n_i`，两槽调度的理想网络跨度仍至少是 `max(max_i n_i, sum_i n_i/2)`。本实现还会让共享 endpoint 或 chunk 的成员排队，且不越过 caller-order 队头，所以实际跨度可能更长。这个理想式不证明 B 有两倍吞吐，也不是服务终止时间的通用上界。

**条件上界需要额外假设。**要承诺一个完成时间上界，至少须给出每次同步缓存/哈希/系统调用的最长服务时间、source 的供给与连接上界、scheduler 的调度上界、各请求在原期限内完成的条件，以及 cleanup 上界。现有30秒绝对 owner 是协作式检查；没有上述界时，它不证明30秒硬返回。外部570秒 worker 只负责有限实验管理，不能替代协议的时间证明。

## 5. 现有数据能回答什么，下一轮最少补什么

冻结 A/B 已记录 pipeline、fetch、显式 readback、loader prepare/admission/forward、完整 payload/output identity、应用收发字节、连接数、成员区间与 B 的活跃/staging峰值。它足以判断这一个正常 loopback 输入是否完成、是否维持原语义，以及预注册的整体收益标准是否满足。成员 elapsed 含 preparation/验证，多个区间会重叠，不可相加当作 batch 时间；峰值两个 socket 也不单独证明两个 payload 同时传输。

若要解释瓶颈，最小的**后续独立计量**如下，不能回填本轮冻结实验：

| 范围 | 最少记录 | 解决的问题 |
| --- | --- | --- |
| CURRENT | 次数、包含/独占 wall、同线程 CPU | 实测5→2的检查成本，不从总收益猜测 |
| cache prepare、member finish、final readback | 各阶段 wall/thread CPU，CAS返回字节、miss/hit、hash输入字节 | 识别重复读/hash，区分显式账户与真实调用 |
| chunk完成与publication | 校验CPU、写入API字节、SQLite调用wall | 判断hash/写入是否占据共享线程 |
| setup、服务轮询、等待 | 连接区间、有效payload进度、idle时长、最大相邻service间隔 | 区分socket存在、payload进度和公平性 |
| typed prepare/admit/forward | 保留当前阶段指标，另计实际读量/thread CPU | 避免把消费成本归到网络 |
| 每个source | preparation/serve线程CPU、实际CAS调用字节与原reservation并列 | 不把保守预留值当实际I/O |

使用单调时钟；线程 CPU 采用原平台支持的 thread CPU clock。嵌套 scope 同时保留 inclusive/exclusive 定义，不能重复相加。跨线程直接相加 wall 没有意义。进程 `/proc/io` 或 RSS 可以做附加环境观测，但它们包含其他阶段和系统缓存影响；不把它们标作精确CAS物理字节或4MiB payload cap。

建议在后续单独构建的计量版本中用有界内存计数器、阶段结束集中输出，避免逐piece日志扰动。先量计时器/计数器开销，再保留原二进制对照；两种二进制都绑定源码与工具链。该计量版本尚未实现或执行，不改变当前12个trial的失败分母、顺序或通过标准。

## 6. 可用性抽样与完整模型取回的条件区别

BitTorrent v2 用完整 infohash、文件 Merkle root 与块校验绑定内容；官方规范也描述请求流水化。但内容正确并不承诺某个将来的时间一定有节点继续提供全部数据。[BEP52](https://www.bittorrent.org/beps/bep_0052.html) 本身不能替本项目产生存储保留期限或修复保证。

Al-Bassam、Sonnino、Buterin 的[原始数据可用性研究](https://arxiv.org/abs/1809.09044)将概率抽样与数据传播/编码条件放在一起。这不是“若干块校验通过，所以任何完整模型均可获取”的无条件结论。下面仅是一般概率推导，不是该仓库已实现的协议或本次运行的实验。

假定某个固定、正确承诺的 n 份分片在观测窗口内有固定的 u 份无法取得，客户端从全部位置独立于可达性地均匀抽取 s 个不同位置，且网络观测能准确区分窗口内可达与不可达，则全部样本都可达的概率为：

`p_miss = C(n−u,s)/C(n,s) ≤ (1−u/n)^s`。

如果是固定并正确验证的 `(n,k)` MDS 编码，且可获得任意 k 份就足以重建，整体不可重建至少需要 `u=n−k+1`。这种“不可重建必须缺失一个不小比例”的结构，才让少量随机样本具有较强判别力。编码正确性、分片位置与长度、共同版本根、至少 k 份的实际可取性，以及重建后再次检查原始 Cell，都仍是单独条件。

对无冗余的 n 个原始 chunk，只缺一个就可能使完整模型不可加载。此时无放回抽样有 `p_miss=(n−s)/n`。例如 n=4096，抽30个只能以30/4096的概率发现这一项缺失；要让漏检概率≤0.001，需要至少4092个不同位置。这是固定集合下的组合概率，不是性能测量，也没有对网络执行任何异常输入。

即使一次抽样接受，也只支持其时间窗口和上述条件下的概率观察。要让节点随后按需加载完整 Hepta Cell 集，还需要版本闭包一致、每个必需对象实际可取、长期副本/纠删码维护、失效域分散、修复供给与检索时限。任意多次抽样、任意多版本的错误概率应按明确事件范围合成，不能将单对象单轮概率冒称整个网络的终身可靠性。

## 7. 仍未闭合的工程问题

本轮可以用既定 A/B 判断可选 API 对一个固定正常输入的效果。一般 WAN、不同 Cell 大小、共享来源、缓存混合、多客户端和模型热更新性能仍未测。receiver 的累计读/hash/CPU总预算、同步cache/hash的最大service gap、持久可用性和真实Hepta FinalUse 也没有由这次并发调度自动闭合。

若整体收益不足，保留失败结果并维持 API 默认关闭；不得把增加预算、删除完整验证或放宽阈值当作同一实验的成功。下一项实现候选是保留同一owner的有界cache/finish推进与显式receiver工作计量，首先需要证明字节视图寿命、完整版本检查和原deadline/cancellation语义，随后另行预注册正常输入对照。本文并未实现该候选。
