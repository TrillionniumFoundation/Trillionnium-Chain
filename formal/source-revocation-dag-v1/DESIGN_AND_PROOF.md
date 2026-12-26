# 完整来源 DAG 的撤回参考模型

状态：独立研究候选；不是 Hepta/Chain 生产格式，也不是已部署撤回服务。

本研究模块不操作 hepta-private-ci、CURRENT、运行时权限或真实模型；它只保存独立研究状态。它定义完整声明依赖上的状态转移，给出条件化正确性论证，并用普通有限图、随机 DAG 和独立遍历实现验证。

## 1. 源码动机及迁移边界

审计基线为 hepta-private-ci `bd4c3f3983af6286d70384cab26d1afeb68faba5`：

- [`dataset_revocation.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd4c3f3983af6286d70384cab26d1afeb68faba5/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs) 的旧批处理按 V1 `support_digest == dataset_digest` 查找直接目标。
- [`owner_host.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd4c3f3983af6286d70384cab26d1afeb68faba5/codex-rs/hepta-learning-artifacts/src/owner_host.rs) 的 V2→V1 投影把 V2 manifest digest 放入 `support_digest`；多父列表无法完整放入单一 predecessor 字段。
- 现有 V3 admission 和 persistent withdrawal 实现应当保留。本候选讨论的是其间仍需明确的完整来源/多父传播契约，不把已有机制重新标为未实现。

生产迁移必须从原 owner 留存且验证过的完整 V2 manifest 重建索引，绑定真实 snapshot/head/scope；不能从旧 V1 的模糊 `support_digest` 猜测所有数据集，也不能重写历史 hash。缺少原 manifest 的项目应保留 provenance-unknown 状态，拒绝赋予完整来源资格。这里的新 `trnm.research.revocation.*` schema 不兼容且不替换任何现行 wire schema。

## 2. 数学对象

令有限保留图为 $G=(V,E)$，边 $(p,v)\in E$ 表示 $v$ 显式依赖父工件 $p$。每个不可变 manifest $v$ 包含实际 payload digest、完整直接来源集合 $D(v)$ 和完整父集合 $P(v)$。所有父必须在该已固定 inventory 中；图必须无环。

传递来源定义为：

$$S(v)=D(v)\cup\bigcup_{p\in P(v)}S(p).$$

同一撤回作用域中的 frontier $F$ 是一个带前驱 hash 和连续序号的事件前缀。每个事件包含 operation identity、dataset digest 和外部证据 digest。令 $W(F)$ 为其全部已撤回数据集的集合。

正确的受影响集合是：

$$R(G,F)=\{v\in V\mid S(v)\cap W(F)\ne\varnothing\}.$$

这里“受影响/撤回”仅表示 **按声明来源不再具备采用资格**。它不表示文件被删除、模型已完成 machine unlearning、真实训练来源已经被证实，或已完成外部效果能够撤销。

`parent_ids` 必须表示真实来源/参数依赖，不能把仅用于版本排序的“上一个发布版本”混入同一语义。否则相对于真实数据依赖可能出现不必要的传播。子工件也不能仅声明一个空直接来源列表就减去已继承来源。撤回后独立干净重训应由外部证明建立新的干净来源根；若要表达已经验证的 unlearning 依赖消除，需另行版本化该语义及证据，本模型不实现任意清除继承来源或恢复资格的例外。

## 3. 完整索引与验收

直接来源反向索引：

$$I_D(d)=\{v\in V\mid d\in D(v)\}.$$

父到子反向索引：

$$I_C(p)=\{v\in V\mid p\in P(v)\}.$$

`ValidatedDAG` 由完整 immutable manifest inventory 推导预期索引，检查所有父、无环、实际 canonical identity，然后要求输入索引与预期索引 **逐项完全相等**。父索引必须包含每个节点，包括空 children 的叶节点；来源索引不能加入不存在的关系。输入 snapshot 缺少索引时拒绝，不把缺失条目解释为“没有后代”。

`graph_root` 是固定域中实际 canonical manifest ID 集合的 SHA-256。每个 manifest ID 又绑定其实际 canonical 字段。hash 是一致性承诺，**hash 相等本身不是索引完整性证明、发布者认证或整个 P2P 网络的 inventory 完整性证明**。外部恢复还必须提供独立保留的 inventory pin，不能从待验文件本身生成“expected” pin。

完整性只相对于这个已固定声明图。真实训练数据可能未被声明；在缺少独立 provenance 验证时，本算法无法发现这种信息。

本研究用 SHA-256 计算实际 reference identity，并未选择或认证整个系统的抗量子安全 profile。若生产协议采用不同摘要长度/算法，必须使用新的版本域并重新审查所有上下游绑定，不能把这个研究格式直接当成全系统 PQ 方案。

## 4. 传播算法与条件化证明

算法先求种子 $Q=\bigcup_{d\in W(F)}I_D(d)$，再沿精确 $I_C$ 对后代做一次广度优先遍历，每个节点至多进入队列一次。

### 前提

1. $G$ 是有限不可变 DAG，所有声明父节点存在；没有把 unknown parent 当作 root。
2. $I_D,I_C$ 与完整 manifest inventory 精确一致；运行期间该 graph/index snapshot 不变。
3. 身份 hash 在所讨论执行中无碰撞，canonical encoding 和 parser 按本 schema 工作。
4. $F$ 属于同一作用域，事件链合法；要赋予真实撤回效力，notice 的外部认证与当前性必须另外成立。
5. 结论只覆盖声明的来源与依赖；把它推广到真实世界需额外证明声明完整且真实。

### Soundness（不多报）

任一初始种子 $q$ 由于完整来源索引而有 $d\in D(q)\cap W(F)$，所以 $d\in S(q)$。每个后来访问的节点 $v$ 都经已访问父节点 $p$ 的真实依赖边到达。由 $S(p)\subseteq S(v)$，已撤回来源也属于 $S(v)$。对 BFS 访问次序归纳，算法输出的每个节点都在 $R(G,F)$ 内。

### Completeness（不漏报）

若 $v\in R(G,F)$，则存在 $d\in S(v)\cap W(F)$。由传递来源定义和有限 DAG 性质，存在某个祖先或自身 $u$ 满足 $d\in D(u)$，且有路径 $u\leadsto v$。精确来源索引保证 $u$ 是种子；精确子索引保证该路径每条边都被遍历；有限队列最终访问 $v$。因此 $R(G,F)$ 的每个节点都被输出。

两者合并得到输出集合恰为 $R(G,F)$。该论证不依赖单父假设，也不需要复制每个节点的完整传递来源集合。

### 终止

只向队列加入尚未访问的节点，最多 $|V|$ 次；每个已访问节点的有限 children 列表最多扫描一次。图验证的 Kahn 遍历拒绝不完整/有环图。有限容量上限是研究原型资源约束，不是生产吞吐量保证。

这是明确假设下的数学论证，并未通过 Lean/Coq/TLA+ 等工具进行机器检查。有限测试是实现一致性证据，不能替代无限域定理或生产安全认证。

## 5. 单调 frontier、未来准入和重组

### 5.1 单调 frontier

允许的更新是同 scope 的精确前缀扩展：$F\preceq F'$。于是 $W(F)\subseteq W(F')$，由定义直接得到 $R(G,F)\subseteq R(G,F')$。

同 operation ID 的完全相同 notice 返回原状态；同 ID 的不同 dataset 或 evidence 是冲突。新 notice 可以再次指向同一个 dataset，此时 frontier head 继续前进，但受影响集合不缩小。短前缀、同长度不同分叉、scope 变化均拒绝。

每个 `ReferenceState` 返回值不可变。性质适用于线性应用的状态序列；它本身没有提供跨进程 CAS、持久 writer fence 或分布式序列器。两个调用方从同一个历史状态各自计算 successor，不会因此自动得到真实系统的单一当前状态。生产 owner 必须按 expected-current-head 序列化发布，再执行上述前缀检查。

### 5.2 未来准入

新增 $v$ 只有在所有父已知、所有父尚不受影响、且 $D(v)\cap W(F)=\varnothing$ 时准入。按 $S(v)$ 定义，这与 $S(v)\cap W(F)=\varnothing$ 等价：若任何祖先含撤回来源，某个直接父已经受影响；反之所有父和直接来源干净，则完整传递来源干净。

因此提前撤回一个当前 inventory 中不存在的数据集也有效：受影响集合暂为空，但稍后声明该数据集的新候选会被拒绝。缓存命中或完全相同 manifest 的重试也不能重新准入已经受影响的候选。`admit` 仅保留候选，**不会自动把它加入当前视图或执行它**。

### 5.3 重组与恢复

`with_chain_tips` 只替换显式声明的可见集合，并自动取完整祖先闭包；它保留完整 $G$、所有索引和相同 $F$。所以任何该 API 表达的 chain view 重组，都不能使 $W(F)$ 或 $R(G,F)$ 回退。它不是 PoN fork-choice 实现，也不证明这些 tips 真实 canonical。

反向切回旧分支不恢复撤回资格。恢复旧磁盘 snapshot 只有在它的 frontier 扩展了独立保留的 `minimum_frontier` 且 inventory 匹配独立 `required_graph_root` 时才能被该 parser 接受；索引和受影响集合重新计算后逐项比对。

如果操作者同时恢复旧 snapshot 和旧“独立”floor，或者 floor 的可信持久存储本身被回滚，这个 Python 模型无法识别现实世界的最新状态。需要外部 witness/硬件单调状态/独立服务等单独设计和验证。一个 hash 文件不是 anti-rollback oracle。

## 6. 为什么这里不能发放 FinalUse

`EligibilityObservation` 只描述某个不可变 snapshot，永久带 `authorizes_final_use=false`；`revalidate` 仅比对当前传入状态并返回 None，不生成 capability/token。

参考模型可以证明：在当前传入的完整声明图、frontier 和视图下，某个工件的声明依赖是否受撤回影响，以及旧 observation 是否与一个新的传入状态相同。

要在真实系统保证“撤回先于 effect 线性化时，effect 不再进入”，至少还需要：

- 经认证且独立保留的当前 source/withdrawal head、scope、发布身份、时间与 key revocation；
- 实际模型/Cell 版本根、tokenizer/runtime/ABI 和 loader 的准确 identity；
- 真正的单 writer/epoch fence，或与撤回/使用共同线性化的 owner 协议；
- 把最后检查与实际效果入口绑定，不能检查后释放保护再异步加载/调用；
- 对分区、离线节点和尚未送达的撤回定义明确语义：fail-closed 或可验证、有限的过期窗口；
- 独立签名授权、nonce/幂等身份、持久 use ledger 和不确定结果恢复。

一份“刚签过的最新 head”若不与真实撤回/使用事件共同排序，也只能支持有界陈旧性，不能单独消除竞争窗口。已经发生的外部效果不能由后续撤回倒转；已公开复制的明文模型权重也不能靠 hash 或签名收回。

本原型没有这些外部机制，因此不能声称 durable authority、真实模型加载、训练数据已清除、不可回滚或 FinalUse 已完成。

## 7. 复杂度及测量边界

令 $L=\sum_v|D(v)|$。直接来源与子索引的存储规模为 $O(|V|+|E|+L)$，不存储可能膨胀为 $O(|V|\,|D|)$ 的全部传递来源集。

在已验证且不可变的索引上，闭包查询的预期 hash-table 操作规模为：

$$O(|W|+|Q|+|R|+|E_{out}(R)|).$$

图/索引初次构建和每次外部导入必须扫描完整 inventory；本 Python 代码还进行 canonical 排序、hash 和无环检查，所以不能把预处理成本归为零。单次 `admit` 在这个清晰性优先的参考模型中重建整个已保留图；`ReferenceState` 也重新计算完整当前受影响集合，尚无增量磁盘索引或原子批处理优化。

`oracle.py` 有两个不使用反向索引的实现：

1. 对每个目标独立遍历所有祖先的朴素 oracle：简单、容易复核，最坏可达二次复杂度。
2. 迭代式、带 memo 的 parent traversal：每个节点/边一次，是 $O(|V|+|E|+L)$ 的独立单次全图 baseline。

保留第二个 baseline，避免把“比一个刻意简单的重复遍历快”包装成普遍性能突破。实测分别记录 index build、完整 index validation、indexed query、两种 oracle、访问节点/边和序列化 index 字节数。它们是本机内存 CPU 图算法测量，不是 Chain TPS、WAN 性能、真实模型访问速度或 GPU 训练吞吐量。

## 8. 有限验证与可复现执行

单位测试覆盖多父 diamond、直接/间接/无关来源、缺失父与缺失/多余/陈旧索引、严格 schema、真实 canonical hashes、单调/幂等/冲突、未来准入、重组、独立恢复floor和 observation 失效。

固定 seed `20261210`：128 个 DAG，每图 8–96 个节点、最多4个父、12个候选来源；每图12个撤回集合，分别与两种独立 oracle 对比，共每种 oracle 1536 次。另有1536步累计撤回的单调性检查。报告保留计划分母、实际尝试、匹配、每张图的节点/边/graph root，失败不会从分母中删除。

复杂度实验：chain 和 sparse_dag 两类图，128/512/2048节点，撤回 root/leaf/absent 三类来源；18组，每组1次未计时比较和3次计时比较，两种 oracle 都保留。CPU任务无需训练框架和GPU。

```sh
python3 -B run_validation.py --output evidence/NEW_RUN
python3 -B build_cloud_task.py
```

`cloud_task.py` 是上述五个实际源码模块的自包含副本；启动时核对每个 embedded source hash，运行相同 finite suite，写普通 JSON/CSV/text。不发网络请求、获取凭据、启动模型或签发资格。云 provider/job 的真实身份、硬件和终态需要外部 runtime receipt，脚本不会自行宣称已经在 Colab/Kaggle 执行。

所有生成数据使用实际输入字节的 hash；没有把常量占位符当作真实模型或云执行证明。JSON Schema 仅描述语法；canonical排序、hash、图完整性、索引、frontier与floor等语义由 Python 验证器执行。
