# 当前嵌入源码清单：完整输入核验与原生成器实际修复

此项已取得真实执行证据：在独立 DA 候选的唯一写入者任务中，先验证完整 Git/物化集合与实际对象字节，再执行仓库原生成器。原 check 从失败变为通过，实际改动只增加一个已经存在的配置条目，共7行。它不授予 native、生产或共识资格。

## 固定输入及实际执行

- 基线 HEAD：b96732a64989089fa2579e075025da82f9ec3f0e。
- 基线 tree：65d4b5fcd6fedf82964c3315ca72913adf55ae35。
- 唯一预先 staged 的 DA 文件：trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel/setup.rs；实际新 blob 877c765d07f97b62e0535f6f3470d6cc7b2828a5，SHA256 69d38df19663d3ce4e67c2b055d8a8355c2528c99ef62c0e8268beb827ddbd3c。
- 实际 owner 工作根：/Users/qianqi/trnm-6e512-da-socket-portable-01/chain。
- 原 owner source02 作业：1a260e82343-10ced-4fb7；由 storage_throughput 单写执行，原回执保留。
- 被执行的原 generator：scripts/refresh_distributed_source_inventory.py，Git blob 2db9c6a754d8f0d9a65aa329455856f35274fa8f，SHA256 6b2a785999e1117a95bbfd504053314f4a08c5cfb56d5e5ad780190163d277d9。

辅助审阅程序先从实际 Git tree 得到 config 与 trillionnium/crates 下全部 .rs/.json/.der/Cargo.toml，再加 workspace Cargo.toml、Cargo.lock 和 OUTPUT 自身；与实际物化文件作集合对照，不能接受缺项或额外未声明源文件。共1837路径。它继而读取真实index对象和cat-file blob，逐路径对照mode/OID/大小/SHA及工作文件字节，唯一允许的预先变更是已审阅且精确绑定的DA文件。原generator也必须与实际Git对象及已审阅SHA相符。

原generator的 --check 先实际返回1，错误是清单不同；随后原generator刷新返回0，再次原 --check 返回0。除OUTPUT之外的输入字节保持不变。reviewer只读owner结果和diff，没有在owner工作树并发写文件。

## 实际小差异

OUTPUT：trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs。

| 对象 | SHA256 |
|---|---|
| 更新前实际OUTPUT | 4e2a90d2314b2d2dea23542729490599f995e9fad93cd7a4daa6f0f8a9acc481 |
| 更新后原generator OUTPUT | 24bcf47a615d3c8855cd5cb1423b595af5757941370547c2ca38ed4ca0818402 |
| 原始实际Git diff | ef36616bdfa9499a0a306fd93f3347d5a9d32500099808d6e8f44f1a31649c30 |
| 原始RESULT.json | b5312c718597eb40a0950de20e5a2d24e2e11fc73815e264a0bef33b13847edd |

唯一加入的路径为config/pon/model-runtime-transformers527-cpu-candidate-v3.json。该配置已经存在于b967实际tree；修复使它进入当前嵌入清单。没有删路径，没有修改原generator、历史PQ corpus、存储schema或资格字段。

独立静态预期先从Mac原生任务实际读回的完整b967 ls-tree计算，预期1837条及新OUTPUT SHA都与owner真实执行一致。静态预期文件明确标为STATIC_EXPECTATION_ONLY，真实通过依赖source02原RESULT与原generator执行回执。

## 编译输入补齐的准确边界

owner另把41个实际已跟踪对象加入物化输入，其中包括cpq fixture、原generator、hooks和格式解析模块；source02实际读验输入总数1926。由真实Git对象、mode和内容SHA证明可读取，不把文件可用性当作native测试通过。原b967四消费者失败和早先缺fixtures失败保留；DA修复/清单更新应在新实际commit冻结后执行新的原生检查。

对盘点中单独列出的funded_owned_cost.rs函数局部source!宏，本审阅又完成限定静态解析：其source_bytes函数在381–391行恰有11个字面调用，固定拼接scripts/路径；对应11个真实b967对象已读取并核验。funded-owned-cost-literal-macro-inputs.json记录每个path/blob/SHA，funded-owned-cost-literal-inputs.pack是正常Git生成的11-object可选输入包，71319字节、SHA256 24cdb47510bd49349d991ea880d5077cf5d4c62a23f592fbb4af5640e5867f26。未执行这些脚本，不宣称通用Rust宏展开证明。这些输入属于pon-node的该测试，不要求为四消费者候选扩大测试范围。

所有qualification、production_activation保持false；本审阅没有运行native或漏洞复现。后续由owner保留独立commit与新作业身份，root审阅合并及CI结果。
