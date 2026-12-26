# Chain 主线、研究候选与有用工作验收

截至 2026-12-26 10:37 UTC，主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。只读登记和实测分开。当前结论是继续开发并保留拒绝状态。

## 覆盖和复现

[目录盘点](inventory.json)来自按页列举分支及逐子树读取主线。429 个分支名对应 427 个提交，主线 41,872 个文件路径、29,470 个不同 blob，evidence 占 36,222 个路径。按 UTF-8 对文本行排序，分支摘要行是分支名、提交以制表符分隔，主线文件摘要行是路径、字节数、Git blob，以制表符分隔，均以 LF 结束，对拼接字节取 SHA256。目录单列。翻页期间活动分支可能前进，清单是非原子观察。未逐行检查所有历史分支。

[模块绑定](main_bindings.json)覆盖 M00 至 M17 的 39 个操作、259 个运行符号引用、80 个不同文件。所有文件都读回并与固定主线 Git blob 比对。259 个末级名称均能在对应文件中找到声明形式。正则匹配不能证明同名方法的接收类型、可达性或运行时语义。18 个模块均标记有原生部件与可执行契约，0 个标记已集成产品，0 个标记通过独立验收。可在完整固定检出根目录重算。

~~~sh
bash scripts/project-preflight.sh
python3 -B qualification/cell-routing-20261226/check_bindings.py . | cmp - qualification/cell-routing-20261226/main_bindings.json
~~~

本轮以 GitHub 固定对象构成稀疏源码副本。实际运行原项目开发和推送预检，26 个 Cargo 成员均通过边界检查。未重建 Cargo 依赖图、Rust 套件、Clippy 或全仓 CI。仓库通道选用已授权的 ProfHepta GitHub 插件，独立分支，不改 main。

## 直接影响训练的判断

| 链路 | 现有证据 | 未具备的授权或证据 |
|---|---|---|
| M01、M02 | 工作校验与分支选择的受限部件 | [主线登记](../../config/consensus-mainline.json)中的 runtime、work qualification、testnet、release 仍为 false |
| M09、M10 | 数据工件和受限候选发布 | 来源许可、用户独立性、跨所有者可用性与连续的改进代次 |
| M11、M12 | 固定集合评价、申领与配额的组件 | 前瞻评价、功能复制归属、资源机会成本和外部交付对账 |
| M14、M16 | 查询、消费、训练候选和弃权的受控入口 | 常规 Hepta 消费者、安装后版本、延期结果与生产采用 |
| M17 | 详细合同与既有执行证据 | 独立多方、异质设备、持续运行和全流程验收 |

[模型评估说明](../../docs/protocol/pon-nakamoto-v1/details/MODEL_EVALUATION.md)中的主要任务为公开 Rust 片段归属预测。该结果不自动外推到工具选择和完整任务成功。

## 候选分支核对

- [#1107 的固定代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f1c354e86cd016b27ef607189ad21142ce8a0ef1/qualification/trajectory-useful-learning)和 [e814 的固定代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/3f08b7e71cc40441c076e5adb14d348aa3b02f24/qualification/trajectory-useful-learning)分别取出 useful_learning_gate.py、test_useful_learning_gate.py，执行 `python3 -B -m unittest test_useful_learning_gate`，各 22 通过。测试文件相同，不能相加为 44 个独立测试。实现 blob 分别为 874493d7 和 ebce7b5e。测试不验证实际经济来源。
- [有序证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f08b7e71cc40441c076e5adb14d348aa3b02f24/qualification/trajectory-useful-learning/public_step.md)给出本地候选推进和恢复的并发、重试与冷读历史。保留过的版本不保证现在仍在使用。[同一材料容量检查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f08b7e71cc40441c076e5adb14d348aa3b02f24/qualification/trajectory-useful-learning/public_fit_next.md)在固定排除条件下至多匹配 31/60，新增分支不会自动补足外部材料。
- [e175 固定证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3b879f767118d648b58954c12299dfd7f6678b2e/qualification/trajectory-useful-learning/circuit_transfer/EXACT_EDITS.md)核对 72 个整数改动，不能由此推出留出有效。该分支在复查时已前进到 [745f1e44](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/745f1e44edcbed1ecebe09f93b3b0eaa13d56984)，属于后续计价设计。
- [#1118](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1118) 为独立整合候选。观察时其 31 项工作流排队或等待，#1107 仍有 8 个失败运行。详见固定快照，不将其作为此分支的测试结果。

本分支的[新复算](README.md)保留 7 个失败折。无论该指标是否提高，均不向现有共识或奖励路径写入。
