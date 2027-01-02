# NLL 验收报告 v1：作者静态复核

尚未运行新增测试、验收函数、log engine import 或任何新数值；AST parse 不等于执行结果。

- 原 Stage1 13 文件和原九个产品文件不变；新增 profile/report 使用并列命名空间。
- 输入必须是原完整 manifest/payload/result bytes，fresh pinned Stage1 source 重算所有数据行与 partition。
- provenance consistency、实际保存 Ctilde 的 binary64 更新顺序、reference count 误差与 NLL 不等式分别绑定。
- 逐项 delta 由 fresh Stage1 shard/global dyadic intervals、保存 counts 和 exact global W 重新推出；
  没有 caller epsilon、caller readback 或 source-authenticated 布尔值可替代这一重算。
- 实际 scalar math.exp 输出被精确解释，未升级为理想 Gaussian exp 区间证书。
- 使用实际 B0/B1 的精确 row sums，包含 log(min row mass B0 / max row mass B1) 修正。
- S 的上端只界充分 functional；S_high<0 不推导真实 NLL 恶化，跨零明确 inconclusive。
- B1=B0 用独立恒等性证明相等；W=0 均值不定义、只保留原样更新事实。
- 外层先 exact range reduction，再向外 dyadic bracket，以原公共 log_interval 包络端点；
  未改 engine MAX_PAIRS/MAX_INPUT_BITS，未把 check_update 256 项限制扩大到 2048 项。
- 固定精度/项数/bit/调用/输出预算，拒绝保留；没有自动加精度或修改门槛。
- interval import 已包含 log(2) 初始化算术，单列阶段；不伪报零数值工作。
- log endpoint request、入场拒绝、原始 invocation/return/raise 与返回后校验拒绝分开记账。
- 私有 module aliases 保持 Stage1 dataclass 身份一致，禁止 producer/NumPy/SciPy import；
  每请求重新读源、重新参考计算，清理 aliases，不跨请求缓存。
- 外层验收返回中的原 Stage1 readback 与 profile 保留 strict_log_nll_gate_implemented=false。
- 结果序列化故障撤销成功状态，保留已完成原调用/拒绝/阶段计数；无自动 retry。
- 六组合成预期，包括真实 producer 的近零非单位 row mass 案例，仍待根节点首次执行。
- 该层不做 BP、ridge、SVD、QR、encoder、更换模型或质量选型；所有经济/原生授权为 false/0。

静态限制：没有验证依赖版本兼容矩阵，没有执行 cold 程序或故障演练，没有观察实际耗时。
首次运行应先固定源与规格，完整记账后再评价是否通过；本审阅不替代首次运行证据。
