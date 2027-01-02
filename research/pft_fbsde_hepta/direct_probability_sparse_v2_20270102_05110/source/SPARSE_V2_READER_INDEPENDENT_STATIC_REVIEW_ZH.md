# Sparse v2 独立 reader 源码审阅

审阅者：producer/query作者；不参与本 reader 的KKT、来源/风险实现。
范围：10个源文件全文静读，未导入、未调用科学函数、未运行测试。
结论：当前逐字快照未发现首次冻结前必须修复的实质数学或接口阻塞。
这不是运行通过、质量结果或任意输入均可在预算内完成的声明。

## 1. 本次实际读取的身份

目录：/tmp/pft_sparse_reader_05110/source/direct_probability_sparse_reader_v2。

| 文件 | SHA256 |
|---|---|
| __init__.py | 7091b2883ca931c4e0ff97310ba1d7ddfaec9c068e0d4a10996be1b617042f1d |
| sparse_independent_reader.py | b118e173a5fbf9bd92662f89cbef946a42d8257105c5c7cea48c1e227c7a698a |
| sparse_reader_codec.py | 8a5d36ea164fb7fb5257d8c2aad5c91029a258f89282d1ffa0dff3c41106df82 |
| sparse_reader_inputs.py | 1982c8ba191945dfa0aca6c0f64cd71a6023a6b2e41db379a0af3914ec5d0fd4 |
| sparse_reader_rebuild.py | 8fc4296954bdd5449b2a09f9ad4f0e47821871b33c5bcaa3a5d94e3a3ab5ea83 |
| sparse_reader_candidate.py | 58c8d44657ffbf55be669db74db0b91611034de34c3e17018984fca3ea37fbd4 |
| sparse_reader_source.py | a3af3ddce66a2e4b2ab64352fb7a0ca189c98c84b386c931dab0afc1f1510792 |
| sparse_reader_acceptance.py | a62ccd1a423e8054ab44b6e9926ae990af5c5f210aee99328038d5ef857801fd |
| sparse_reader_hand_fixtures.py | e396b3e8404754bc9caa739ccc0efe0dfb45260f5daeefda841f031e5a8ceb44 |
| test_sparse_independent_reader.py | d921d2fbce49f0ab2cbcded2d7420858b17ec225a565fcd1667dbbe226c8b4af |

共同wire为Chain immutable blob49587827c01c1378a2a3e668d03557465036a1df。
审阅未把任何尚未收到的reader冻结清单当作已检查对象；最终首跑须比对这些实际SHA。
共享budget/log/exp及两个init的规范路径与原字节另由冻结清单绑定。

## 2. 独立性与接口

reader没有import producer的types、codec、KKT、Neumann或LR。
支持按原始精确状态建独立字典，KKT采用非自由坐标消去，
与producer的排序阈值搜索不同。
共享的是Fraction、OracleBudget和已冻结严格exp/log基础，不宣称基础设施无共同故障。

verify_sparse_field_bytes接受4份实际bytes，返回accepted/inconclusive及5个来源身份。
这与本包sparse_load的调用路径和字段完全匹配。
传入外部OracleBudget时不重置；不允许超过任务声明的bits/work。
输出不授予生成历史、真实外部数据、磁盘读回、native或经济资格。

## 3. 数学核对

_floor_kkt保留V-len(free)个地板项，未把V改为C。
严格大于阈值的自由集合单调消去；边界等于阈值归入floor仍给相同p_star。
最终逐坐标核验floor、对偶斜率和自由坐标等号。

Qt从active目标约分分母独立求LCM，只有C<V才纳入beta。
候选实际QB/z0、完整active+inactive质量、原ID顺序、所有目标值与原件绑定均检查。
N1专门约束k=L0，N>1保持原尺度/误差门和3^(L+1)>=3/t。
不以规划充分误差e_suff代替实际保存A的来源误差。

Gaussian来源从原状态/a严格exp区间归一化，不调用producer gate。
包络lo=l/sum(u)、hi=u/sum(l)虽比可进一步收紧的区间宽，但正确。
对角正锚保证sum(l)>=1；N1来源退化为精确1。
逐项端点最大偏差求L1并截到2，足以支付实际保存列span/2。

实际AZ整数乘积和QtAZ-QgQB Cq残差从原保存Z重算。
风险对所有原正计数标签保留有符号log，不把负项截0。
globalW只除一次。
lower_bound_on_computed_comparison明确不是理想模型风险下界；
只有严格log上界低于epsilon才accepted。
source误差、观察到的收缩和Neumann/LR生成历史并未混为同一证明。

## 4. 来源、预算和成本口径

完整manifest逐ID、base64、身份验证，返回小报告。
parse_inputs也只保留小vocabulary报告；底层decode内部有完整解析dict。
普通codec、vocabulary codec、numeric分列；类别工作不是CPU指令计数。

reader的JSON扫描按整次有界扫描记类别，
producer按byte记类别，二者类别数不能直接作相同单位的速度比较。
真实wall/CPU/读取bytes须由未来外层记录。
数值限额保留原异常和scope_accounting，精度不足不自动重试。
固定32-term log可能因512/65536位临时预算拒绝；测试显式覆盖窄预算拒绝。
源文件帽、工作帽和位帽不能推出全部最大形状都同时可运行。

## 5. 固定检查的纸面核对

7组15个公共reader调用：4返回（3accepted、1inconclusive），11异常。
这仅是源码静态枚举，不是实际运行记录。
N1/V8的p_star=25/32、beta=19/512、Q_tau=379/512相互一致。
full-support的Qt32排除不存在的beta分母128，
log比64/63与32/33的第二项严格为负，符合有符号风险定义。
N2的L6满足3^7>=3*256；actual A=I不被称作理想Gaussian精确单位阵。
常数Z1/2的原硬标签比7/4给风险>1/2，预定为inconclusive。
候选比例缩放Qt、坏z0、floor/row mass、真实bytes摘要、缺失词表、
非规范base64、4MiB+1、工作/位宽/log_terms都覆盖到拒绝路径。

## 6. 尚需根节点完成的门

冻结首跑必须绑定最终reader快照，保留15次原API结果与完整异常。
需将reader与本包20个新py、原5依赖一起装入一致的模块类身份。
实际once的原件保存、对象表join、OS时间、provider回执另行验收。
本审阅未执行科学调用、修改reader源码或移动Git引用。
