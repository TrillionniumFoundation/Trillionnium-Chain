# 已共同交付 chainwork 附录：根审查

审查目标是 hepta-private-ci Git blob df3da0348d8c333a1e03ada2c94f13da8dc87773。附录沿用 Chain 已发布 f80400e25aa5f5cb7f2e14d3b1f82ccc3a880f43 的条件 pacer 合同，不改变资格字段，也没有执行新数值实验。

已复核定义使用同一个完全共同交付前缀 q，而非任意已收到块的集合；G_del 是各条已交付完整链的 score 最大值，不求和，不重复记公共祖先。首次竞争前，原 score 归纳使 G_del >= J_del。只有 C0 已共同交付且当前视图仍保留足够的含 b 候选时，才能使用共同屏障。初窗分支仍采用原固定门槛，未从 q=0 推导空候选集的下界。

(S1) 的相减和 (S2) 的条件 Ville 归约成立于原合同范围；G_del 中可能存在攻击者提供的祖先，因而不需要、也不能暗示该进度与 A 独立。相同全分支 A 仍保留这部分资源记账。通过 G_del 改善 m_G 必须另证同过滤、同起点的条件全程资源桥；不能从观测量的定义或平均 honest throughput 直接获得。

根审查另读固定 f8 原生 census 的字段及构造：blob 13f6e5c4914a5e69fb8d6c783ed9255df4746bdf 中 private Serialize-only OwnerCensusBlock；required_work、parent_work.checked_add(weight)、target_from_recent 与实际 record.work 的绑定。附录也准确保留了本地 snapshot 不等于全网交付、共同时间、honest-ready 身份或全分支资源账本的范围。此次根审查没有重复运行 census，也不声称覆盖未读取的整个源码仓库。

通过的是这一条件解析附录的发布。13 项资格仍 open，HOLD_NO_GO、actual_lifetime_failure_bound=null 与 production=false 不变。
