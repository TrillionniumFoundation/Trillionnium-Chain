# Chain 共享历史 Core V1 独立静审

结论：对下列已冻结源码，未发现确定静态阻断。该结论只覆盖源码和既有接口关系；本审阅没有导入执行生产模块、没有运行功能测试或 native/Cargo 门槛，也不赋予新实现运行资格。

作者目录为 `/private/tmp/hepta-chain-shared-history-d01ae8c518bc-v1/core-v1`。比较基线为已发布 `961a67c380841b82f90af3824a0f7a157fae578f`，作者元数据也明确实际局部 checkout HEAD 为 `7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f`，没有冒称整库 checkout。清单为 1,698 字节，SHA256 `34f9545ad167bec841b8ef998b124ca58d1512774c270a8d4dfa584e2bfb6b71`；候选 patch 为 35,318 字节，SHA256 `67a9c5ad56fbedd80db2b95712acb337c10d4261dc883ff2e7e36ea4ecfb8f71`。

## 实际读取身份

以下三个文件均在 `after/qualification/trajectory-useful-learning/`，已全文阅读，本审阅 `sources/` 保存原字副本。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| checkpoint_history_codec.py | 22,125 | 658027632ac0df987072fc3d39b1c906fdbd1c8327be117b62ad2e56b0d46c67 |
| checkpoint_history_objects.py | 11,103 | ba26099e04118aff4eb4a823ed9d4fce716f7f7620ee2b520604e8151e81cec6 |
| checkpoint_owner.py | 25,391 | 23b3f1521fa20b1eafe6e5037e2fe331ecf1f2d21d586ad6e320daf74f4af2b1 |

另核原 961a `checkpoint_transport.py` 的 canonical/decode、对象目录身份、materialization lock、容量、get/put 和 no-replace 写入合同：13,471 字节，SHA256 `2466f8da4590e61b32ea077f023f9bc443e06cec3f161776fcd667e31664f743`，原件位于 `/private/tmp/hepta-chain-history-design-d01ae8c518bc-v1/source/qualification/trajectory-useful-learning/checkpoint_transport.py`。未对其密码原语作分析。

## 已核主线

1. `build_delta` 只存单前驱及新增字段；`apply_delta_in_place` 先核前驱逻辑身份、相邻 generation、event 前驱和唯一 request，再按封闭操作重建，末尾重新核整份逻辑身份。已有 policy、alpha、曝光和历史请求保持原累计语义，不退款。
2. `build_view/apply_view` 只接受非空且没有 pending 的 current，绑定实际 base generation 与完整 terminal 逻辑字节。close 不能靠复制整段累积曝光再次形成隐蔽的全量历史副本。
3. `get` 使用迭代前驱链、深度/输入字节上界及 cycle 拒绝；重读每个物理 frame 时比较先前记录的身份，再应用对应原始 event。每步验证并不是只核最终叶子。返回经原 `decode(canonical(value))` 形成独立容器，不暴露内部重建 alias。
4. `_persist` 只在目标 leaf 确实不存在时新建。目标存在而其 base/event 缺失会传播失败，不被当作 cache miss 修补。任一逻辑 key 出现多个已知表示即拒绝，不任选副本。
5. 原容量与锁未放宽；临时文件采用当前尝试独有名称，正常结束只删除本次临时文件；崩溃遗留与孤立对象仍计入容量。现有完整表示在容量判断前复用，这保留了已物化退出路径不需新分配的前提。
6. `TrialOwner._materialize_plan` 使用可选物理策略后仍执行原逻辑字节和状态回读；`apply` 在唯一 native CAS 前物化主请求及完整确定 cancel→close 后缀。历史 ACK、当前 checkpoint、授权字段仍由原逻辑层区分。不存在新本地 HEAD 或另一个采用/结算 owner。

## 必须保留的范围

这是物理表示替换。codec 验证历史逻辑字节及类型关系，不重新计算 finish 的统计效用、认证执行者或授予 disclosure/reward/consensus/activation。新接口不能把成功解码解释为当前模型使用权限。

物理历史共享降低重复保存字节，不保证常数时间：重建仍遍历祖先；每步 canonical、全状态验证、调用者重复读取可能累积成二次 CPU 工作。代码的输入字节上界不是 RSS 或墙钟硬保证。也没有保证任意 finish payload 的容量，仅保留既定确定退出路线。

所有活跃 writer 升级并持续禁止旧 writer 混写是外部部署条件；构造器本身没有证明 quiescence。旧 writer 若在已物化 key 旁增加第二表示，会按当前策略使其不可读。不得据此声称对任意混合部署仍有退出保证。旧 raw 对象可读及新目录启用不等于实现了自动迁移、GC 或孤立对象回收。

后续真实门槛应以作者实际候选和测试结果为准；原 69 项资格不能直接转移给本次新增表示。上述限制与作者已冻结 V1 设计及独立实施补充一致，本次没有要求更改冻结源码。
