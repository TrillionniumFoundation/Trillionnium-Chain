# Retained panel → clustered ledger：冻结的最小本地接口

范围：真实本地 native panel 完成接入已经发布的条件效用账本；不增加
Hepta Evaluation、独立样本资格、跨主机认证、结算或 PoUW 权限。

## 输入与事前承诺

1. 一个精确 pinned native ELF、现有 `LocalEvidenceLedger` 和一个新创建的私有
   run 目录。沿用已经生成的实际 target / panel，不接受预测、结果 JSON 或
   caller-supplied success 作为执行替代品。
2. 每个成员指定真实 target 目录、公开 panel commitment、完整候选/父模型
   identity，以及预先固定的损失、成本、样本簇规则。`member_id` 只由
   versioned domain + 完整 panel commitment 派生，不掺入 trial/cluster nonce；
   同一个 panel 不会因为更换 trial ID 获得第二个成员身份。
3. 在任何 `panel-run` 之前，将完整 execution manifest 以 exclusive create
   写入并 fsync，取其 digest。`commit_cluster` 用一个原子 SQLite 事务固定
   全部成员及顺序；`cluster_id` 绑定 manifest digest 和完整成员列表。
   事前 `panel-status` 只接受 ready、未撤销、无历史结果的 panel。
4. 先有完整 manifest，再有原子 membership commit，最后才可能启动任何
   native process。中间崩溃留下未执行的承诺；不恢复为新的 alpha 或新成员。
   这里只绑定该 panel 字节身份；同语义数据换 owner/target 的 Sybil 仍未解决。

## 实际执行与失败状态

每个已承诺成员只能执行一次 exact binary 的 `panel-run ROOT finish`。
启动前 durable attempt intent 必须成功；并发控制器用排他本地锁争用同一
run，已存在 intent 的冷恢复只返回保留状态，不重新启动 worker。
执行器保存完整 argv、binary/source identities、stdout/stderr、wait result、
时间以及可得的 native process observation。成员齐全且 outcome/commitment
完全匹配时才可能形成一份 aggregate `Measurement`。

不允许删除失败成员、缩小簇、重排成员、换 panel、重试取得第二次评分、从
冷结果 JSON 造一个新的 live grade，或退还已分配 alpha。失败/拒绝和进程
状态不明都先保留原始观测；不能用缺失成本=0 或仅计成功进程来完成簇。

## 成本边界：必须失败关闭

现有 native observation 明确只含 collector wait4 + 已回收子进程 CPU，
不含调用方准备、其他候选搜索、训练、网络、GPU，也不提供 signed 全树
纳秒上界。该 bridge 不能通过一个数值配置替这些来源创造可信上界。

- 记录每次成功、拒绝、未知尝试已经观察到的成本及其覆盖范围；未覆盖项
  必须有显式状态，不能默认为零。
- 只有事前声明的完整外部成本包络已给定，并与本次所有实际观测相容，才
  可向原条件账本提交 bounds。它仍是 caller-supplied conditional evidence，
  不是真实完整物理计量。该来源假设写进冻结 manifest 和 Terms 的规则 pin。
- 若尝试未知、全成本上界未给出、实际下界超过包络、grade 缺失或拒绝，则
  保持该簇 unresolved；永久保留 alpha/member intent 和所有失败观测。
  不计算越界的 e-value，不发资格/奖励，也不把未解决项伪装为零损失样本。

这给出真实原子 enroll → 实际 native worker → 条件账本的最小闭环；若缺
可靠全成本，本地协议会明确停在 unresolved。跨 owner Evaluation 与完整
计量下一步须在原 owner 的 live entry 内接通，不能靠更多 JSON 字段闭合。

## 有意义的回归

使用 freshly built actual binary，至少检验：单次正例的原始 counts 精确进入
一个 closed cluster；两个并发控制器只有一个 actual attempt；在 membership
commit 后、attempt intent 后、actual completion 后、ledger completion 前的
真实进程退出均不重取 panel/alpha；重复 panel 跨 trial 拒绝；混入负例/失败
不得删成员；成本缺失、CPU 下界越界、实际 process refusal 保留 unresolved。
所有原始失败与实际成本留在 evidence；只使用人工 fixture，不外推用户效用。

冻结前提：父 agent 先审接口和失败语义；实现只在新隔离集成分支，保留
当前 retained-panel draft 与 #1076 的可独立审阅性。
