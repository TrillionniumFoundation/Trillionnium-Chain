# Stage 1 静态复核记录

状态：只读源核对与 AST 解析；没有导入目标模块，没有执行 producer、reader、测试、训练或模型选择。
本材料是在根代理要求“先交付 contract + producer + 独立 scalar/recompute，严格 log 门可分阶段”的边界内编写。

## 固定来源与范围

- Chain 既有 candidate fresh head：996a9d7221a8d4b662844d2e873db42f8a71720f，分支 dot/pft-raw-statistics-synthetic-relation-20261226。
- 根 AGENTS 已读；本地 project-preflight --dev 返回 PASS、26 packages、remote_policy_mutated=false；这不是全 Rust/Clippy/HIA 构建或运行证据。
- 原九产品对象逐个 SHA256 匹配既有冻结值，旧 profile 仍为 d7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9。
- 新 profile 精确字节 SHA256 cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c；stage1 独立身份，不向旧 CONTRACTS 添加分支。
- 实际 producer 引用 private-ci blob a1b24c83ca29bf317094c6b7c6e59a453e822a13；每个实际调用按其现有参数与返回字段编写，保留 NumPy/SciPy 运行依赖。
- 没有修改远端 branch/tree/ref；未来执行与发布须由根代理继续审阅当前冻结材料。

## 必须独立的两个计数对象

参考计数从所有绑定的原始行和当前 B0 重新计算；g 是独立 scalar math 实际返回的 binary64 对象。
精确 responsibility 与全局权重归一后的贡献以 128 位 dyadic 向外取整，完整保留 gate bytes 的规范 JSON 表示与 shard/global 区间。
此对象只证明给定参考 gates 下的来源一致性和误差；不认证理想 exp，也不直接充当生产更新的舍入包络。
保存的生产 Ctilde 另走 row-total 加法误差包络，再逐项验证独立 RNE 操作序列。
该序列由当前生产源码的五个分离浮点步骤确定；候选不可以仅靠宽 stationarity 残差接受。
保留界 gamma 使用最终保存系数的 exact Fraction；与 count-source、更新、查询检查分开。

## 真实效用与效果边界

严格 log/NLL 接受门尚未接入；反映在 profile、manifest policy、readback 与说明中，不能把 verified 读成 NLL 已证或训练完成。
无 encoder/外部数据 provenance 认证；无原生载入、实际消费、付款或共识权。
Chain 既有 native funded-service 是别的 owner 路径；本入口不调用它，也不将参考 receipt 当支付凭证。
producer 的日志与 source hash 不是设备执行认证；reader 的计时与算术检查点也不是账单或收益。

## 静态核对项目

已逐项核对 producer API/SCHEMA/NUMERIC_PROFILE、base 规范化 hash、所有 report 精确字段、原始权重与分片合并次序。
检查每轴与结果证据预估预算在分配前拒绝；实际编码再检查；无缩减数据、换精度、换 c 或隐蔽重试。
检查 payload/class/domain/source pin、未知字段、bool numeric、非零 JSON literal 下溢、partition 完整覆盖和 zero-row 路由。
检查查询 raw pB/Z 的语义；normalized decoder 保留界不改变所声明的原 BSDE。
检查 API 序列化拒绝携带已经完成的 producer receipt，CLI 文件写入失败也保留此前观察；文件输出使用 exclusive create。

## 待根代理首次执行的六组规格

1. Evaluate + 冷进程禁止 producer/NumPy/SciPy import 的独立读回。
2. 单 basis 手算不等权 raw 合并 + 两个正质量 Gaussian component 的完整生产/读回。
3. 原行/分片/类别/身份/pin 与字段拒绝。
4. 伪造本地归一统计、改 parent；在伪造查询已与候选相符时仍检查来源拒绝。
5. 零总权重、零质量全局零行、活跃未观测列、破坏零行保护。
6. 保存候选微扰、经济字段注入、JSON 非法项、行预算与算术检查点拒绝。

静态路径计划：execute_task 8 次（1 Evaluate、7 Update），verify_result 12 次（含 1 次独立冷进程）。
实际是否达到这些次数、通过/拒绝数量、耗时和故障只能由未来首次运行记录，不能从本文件推定。
没有使用此前 waterfill/gap/probability 模块的通过结果替代本集成的首次测试。
