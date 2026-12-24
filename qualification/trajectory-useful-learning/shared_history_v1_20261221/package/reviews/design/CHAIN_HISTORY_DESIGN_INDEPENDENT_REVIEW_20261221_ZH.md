# Chain 961a 共享历史设计独立静审

状态：只读设计/固定源码；0源码修改、0功能/原生运行、0 Cargo，不读退休target。

## 读取身份

- 设计全文：CHAIN_INCREMENTAL_HISTORY_DESIGN_20261221_ZH.md，24163B，SHA256 c5f5b5191a7d7c635afed6a8fc095820384c404ab35b46cad960730b7b61c492。
- owner原件24952B，SHA256 3b2bdb65eaf6f0ec1e70bc456c3b48b52bd752a2848a72a1f1fc24ab3e0c4906；实际完整函数 _plan/_completion_plans/_materialize_plan/_verify_materialized_plan/apply/_transition。
- transport原件13471B，SHA256 2466f8da4590e61b32ea077f023f9bc443e06cec3f161776fcd667e31664f743；实际 ImmutableObjects.get/put。
- SOURCE_PINS.json，13053B，SHA256 0ee4a5a52aaa575fd2d4cca1e56675b132d0aa3cc28dada569a4938820b4fae6。

原件根 main:/private/tmp/hepta-chain-history-design-d01ae8c518bc-v1/；源码在 source/qualification/trajectory-useful-learning/。固定commit 961a67c380841b82f90af3824a0f7a157fae578f。未声称全仓全文审计。

## 核心结论与必要实施约束

暂未发现设计阻断。单前驱typed delta与固定terminal投影可消除owner重复保存未变历史；不能宣称常数追加CPU或线性冷读。空间界按全部物化计划、原始payload、orphan/预留/临时文件计，不能仅按成功提交数。

原961a已在native CAS前物化主计划与确定abort→close后缀。新方案必须保留全部传递依赖在CAS前durable，尤其close的terminal view不能临时分配；旧69门不能给新实现授资格。

公开get必须保持原decode返回独立JSON容器的语义，内部共享exposure/cache不能泄露别名。只允许目标叶确实不存在进入miss路径；目标存在而base/event缺失不能被原put宽FileNotFoundError吞掉后修补。

closed codec须核base为真实state/generation恰减1、event.before_state与generation一致、after.last_event和唯一request插入对应该event；terminal只投影已验证且非空base.current。它们是codec一致性，不替代原_plan/_transition业务检查。

作者后续拟将“多表示逐一验证等值”收紧为“发现同key多种表示即拒绝”，须独立addendum记录，不覆盖设计V1。该选择可接受，但兼容范围变成单一已知表示。退出可用性还需持续没有旧writer在reserve后添加raw副本；否则closure虽然存在，reader仍会因双表示拒绝。必须升级/quiesce所有writer，并测试该边界，不能承诺混合writer容错。

同真实store/native owner继续原672B/scope/alpha/exposure和完整请求重试；新suffix不是新owner或重置预算的手段。先复用有效既有对象再查新增quota。已满旧目录不能凭格式切换无删除迁移，失败/损坏不得初始化或返还预算。

真正实现仍需raw/new逐字事件/状态/terminal/672B对照、原native CAS/reopen、quota冻结后退出、公开返回mutation隔离、缺依赖拒绝、双表示冲突、orphan保留。以上是静态验收约束，不是PASS记录。
