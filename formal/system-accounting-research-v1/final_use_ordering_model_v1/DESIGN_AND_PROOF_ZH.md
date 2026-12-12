# 撤销、实际开始与可并行操作：条件化语义模型

状态：独立研究候选，不是 Hepta/Chain 的已部署 authority。不调用项目代码、模型、网络或密码证明器。有限计算不是生产、Byzantine 或后量子资格。

## 已有实现与本项增量

固定 Chain C=`af8b20c44b51415907fac52a4ac4ab39e7953e33` 的 `formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md` 已正确区分声明来源与真实来源、图索引与网络库存，并明确不发放 FinalUse。`ReferenceState.revalidate` 只检查传入状态，`EligibilityObservation.authorizes_final_use` 永远为 false。这个已有模型不包含跨进程持久提交点，不应把它重新算作未实现的图算法。

当前 Hepta `2b1e941e1fd4570b469ace4c824a092e01ba327d` 的 CURRENT reader/service 也仅检查读时点。Chain 已有 `REVOKE_CURRENT_OWNER_MAP_ZH.md` 提出独立 authority、唯一 Commit、12个中断边界和24项未执行合同。本项只收紧最终使用的语义，并分析安全的并行条件，不把既有设计写成实现。

## 1. 三个不同事件

- **观察/准备**：下载校验权重、读取状态、构造请求，不产生开始权。
- **实际开始提交**：真实效果接收者在与撤销共同的原子顺序中检查条件、记录第一次开始。本文安全性质针对该线性化点。
- **完成**：真实结果按独立完成合同持久验收。Start记录、dispatch ACK和上链均不等于完成。

本文选择“撤销阻止新开始，已先开始任务不自动消失”的明确策略。合作取消、限时停止、撤回输出另需协议。完成未知继续使用原 operation ID 调和。已公开的明文权重不能由此收回。

## 2. 抽象状态

固定经认证的作用域和不可变模型版本。W是已提交撤销集合；U是operation ID到不可变开始记录的耐久映射；D是完成记录集合。开始记录绑定请求摘要b、执行者、artifact/Cell版本根、loader/ABI、预算、完整声明传递来源S和开始位置。S的完整性仍不证明真实训练来源已经如实声明；unknown依赖应拒绝。

实际系统还需authority epoch、签名profile、独立防回退floor、请求期限和权限验证。有限模型把这些作为固定前提，没有实现密码学或时钟；程序里的binding是可精确比较的抽象符号，不冒充真实摘要或签名。

`Revoke(d)`在authority原子顺序中令W:=W∪{d}，并保存原notice身份。`Start(q,b,S)`先查询耐久U[q]：相同完整绑定返回原记录而不再开始，不同绑定拒绝；未存在时，必须在**实际开始的同一原子事务**中检查S∩W为空，再新增U[q]。真实预算/账户/权限读写也必须进入该事务。

`Complete(q)`只能完成已有开始，不能产生新开始。`Read/Prepare`只改变易失知识。`Crash/Recover/ViewChange`只能重置易失知识或视图，必须从独立耐久authority恢复同一个单调W/U/D。authority自身回滚不在此假设内。

Start不能用发送者签发token、发送RPC或排队ACK代替。远端接收者若没有共同原子提交和持久去重能力，这个抽象模型尚未落实。

## 3. 归纳不变量

前提：全部有效Revoke与Start具有共同线性化历史；真实接收者强制执行该历史；持久状态不回滚；请求绑定和声明依赖准确且不可变。

**撤销先于开始则拒绝新开始。** 若d∈S(q)且Revoke(d)先提交，由W单调性，Start检查时d仍属于W，故交集非空而拒绝。返回旧记录不产生新效果，旧记录的开始位置更早。这是开始时点的安全性质，不是网络分区下的活性或任务终止界。

**每个operation至多一个实际开始。** 初始U为空，只有Start可新增；它在同一原子状态先查exact ID，同绑定重试不新增、不同绑定拒绝，其他操作不删U。对历史长度归纳，每个ID至多新增一次。只有记录与真实效果开始在同一事务边界时，记录性质才成为效果性质。

**崩溃、ACK丢失和视图变化不恢复权限。** 这些步骤不改耐久W/U；恢复后按原ID查询。它们不能缩小撤销集合或删除已开始身份。独立存储单调性是前提，不能用同一回退域里的另一个JSON文件、自签名hash或旧备份证明。

这些是一般有限历史上的条件归纳论证，没有Lean/Coq/TLA+机器证明。程序穷举不代替无限域证明，也不证明前提由当前Hepta满足。

## 4. 吞吐优化必须遵守的交换条件

先定义观察投影π：保留最终W、每个operation的完整请求绑定、是否已开始/完成；省略各条记录在不同合法线性化中的位置和当时撤销revision。所谓交换指π中的准入结果相同，**不是完整日志字节、全局head或证书相同**。真实证据仍保留实际顺序，不能把已签历史重新排序。

对上述**简化授权记录状态的π投影**展开操作函数，可得：

1. 两个Revoke可交换，因为集合并可交换。
2. 两个不同operation的Start，在没有共享预算、账户、nonce、资源或动作对象时可交换：它们写不同U键，W不变。真实动作可能不交换，额外读写依赖必须加入冲突图。
3. Revoke(d)与新Start(q,b,S)在d不属于S时可普遍交换：前者不改变后者交集谓词。若d属于S，二者的先后可能改变能否开始，必须共同排序。若d早已撤销或请求已有相同终态，个别状态仍可能交换；不能反向宣称“相关依赖必定不交换”。

因此可探索按**完整实际冲突关系**分区；不能仅因模型ID或Cell不同就断言无冲突。同一公共数据源会连接多个模型，形成真实热点。多来源请求跨多个authority分区时，需要一致原子切面或跨分区提交，依次读多个“最新head”不够。独立来源、账户、权限等都不冲突的请求，才有可验证的并行空间。

这不是分片实现或实测TPS提升。依赖索引维护、跨分区消息、签名、耐久写入以及失败调和都要计入accepted-goodput。batch可以摊薄部分成本，但每个operation仍要有精确绑定和独立完成结果。

## 5. 任意外部效果不能由sender单方补齐exactly-once

发送者看到“已发送、没有结果”时，远端可能已执行而回复丢失，也可能尚未执行。远端若不提供可查询的持久operation结果，这两种执行对sender不可区分。盲目重发可能重复前者；永不重发可能使后者永不发生。token签名或链上发送记录不能消除这个信息缺口。

实现必须由效果接收者参与持久去重/事务提交，或明确限制为幂等接口和可查询结果。对不支持事务的任意外部动作只能承认更弱语义、调和或补偿；补偿不等于原效果从未发生。这里没有针对当前项目的利用步骤。

Raft论文第8节讨论客户端序号与重复请求，其故障模型为非Byzantine，不能直接转授给开放PoN。[1] Gray–Lamport将事务安全、稳定存储和满足时间条件后的进展区分，并说明经典两阶段提交可能阻塞。[2] 本文的Hepta接线与依赖交换条件是本轮推导，不是这些论文已证明本项目。

## 6. 固定有限计算范围

程序只使用标准库与整数/集合：四个数据集的全部16种W、16种S和每个撤销对象；两种操作的全部依赖对子；八个具名事件的40,320种排列（两个观察、两个开始、两个撤销、两个完成）。另一个只看事件次序的oracle给出开始/完成集合；每条轨迹插入易失知识丢失、同ID重试与冲突绑定请求，核对它们不会额外开始。

Start直接检查authority当时状态，不把旧Read当作授权。有限模型没有跨版本模型变更、密码认证、资源账户、数据库、网络、真实进程崩溃、磁盘持久性或外部执行者。实际数量和耗时由RESULT记录；在运行前不填成功数字。原有模型和现有项目不会被本程序调用或更改。

## 7. 尚待工程实现

真实版本必须把registry Commit、独立floor、withdrawal revision、operation history和真实接收者接到同一个被验证的authority协议；之后执行已有24项合同和多进程/多机恢复验收。认证、Byzantine quorum、成员变化、PQ签名与真实来源仍有独立义务。有限数学结果不关闭B04/B05/B06/B07/B12。

## 原始来源

[1] Ongaro and Ousterhout, *In Search of an Understandable Consensus Algorithm (Extended Version)*, 2014, §8与故障模型：https://raft.github.io/raft.pdf

[2] Gray and Lamport, *Consensus on Transaction Commit*, ACM TODS31(1),2006；作者修订稿：https://lamport.azurewebsites.net/video/consensus-on-transaction-commit.pdf

固定项目来源：

- https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/af8b20c44b51415907fac52a4ac4ab39e7953e33/formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md
- https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/af8b20c44b51415907fac52a4ac4ab39e7953e33/formal/source-revocation-dag-v1/revocation_model.py
- https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/af8b20c44b51415907fac52a4ac4ab39e7953e33/evidence/system-audit-20261209-a04f/phase7/hepta-source-native/REVOKE_CURRENT_OWNER_MAP_ZH.md
