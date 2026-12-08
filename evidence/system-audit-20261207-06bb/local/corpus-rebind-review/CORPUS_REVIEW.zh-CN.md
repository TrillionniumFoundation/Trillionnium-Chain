# 31 项 current-source 重绑的独立只读复核

**结论：PASS，未发现超出已声明范围的改动。** 在 a1ec 原 Git map 上独立重建新 map，只允许列出的 31 个 current entries 变化，其中 29 项更新、2 项新增，没有删除。逐一读取所有 2,670 个声明路径的实际完整字节并重新计算 Git blob；134 个 current overlay 的 SHA-256 也逐一与实际字节匹配。

新 map 的整个 JSON 对象和规范序列化字节，都与这份独立重建结果一致。原 4 个 frozen 输入的实际字节仍等于 a1ec 及原 SHA-256；全部资格字段保持原值，包括 `actual_lifetime_failure_bound: null`、其他七个 false 和顶层 HOLD。原 historical/frozen 对照不被改写。

唯一新增路径为 `cell/bep52_storage/peer/parallel/setup.rs` 和 `cell/bep52_storage/peer/tests/window/parallel_setup_controls.rs`，均位于原 `trnm-data-availability/src/` 下。新 map 保持旧的所有路径，新增数量恰为 2。

reader 的完整 Python AST 在仅归一化下列四个顶层赋值后，与 a1ec 完全相同：`EXPECTED_REPLACEMENT_PATHS`、`EXPECTED_ADDED_PATHS`、`EXPECTED_MAP_SHA256`、`EXPECTED_CURRENT_BLOBS_SHA256`。两个 roster 被检查为无重复的纯字符串 frozenset，且精确等于新 map 的路径集合；两个 hash 对实际 map 字节与完整 current blob 映射重新计算。没有变动 reader 的 schema、拒绝逻辑、资格处理、路径检查或预算。

## 固定身份

| 对象 | SHA-256 |
| --- | --- |
| 原 map | `354059ddb8b94877bd38569adeb5074ac30c7ebc60d16b645ae15c216c88dcdb` |
| 新 map | `1312430a67608b46f059089902afef7750b0aa06fe2c7ea9ec96812b16e82825` |
| 原 reader | `d2048297a050a6e146516f7c172caab547115534d055d054e2aede176e7f25cb` |
| 新 reader | `d56d514721b9f9cbd1ce495b32e8b545c3ca12334312514ae652469d953d2896` |
| 完整 current Git blob 映射 | `9a41f076a24ce57a2c914d7293c796f2378895f101e378f4349d750262449039` |
| 根重绑收据 | `e362cbcf4b15ec5f4b14c8887053a2bcc37e94e4628a9dfd9b6987c4ad88fad3` |

本 agent 在重绑之前已独立核对 old map/reader 的完整字节等于 a1ec。原脚本起初只固定 HEAD，未直接固定 old map/reader 工作树字节；提出意见后，root 已在实际执行前加入这两个明确的 Git BASE 字节相等断言。它因而不会将未审的预先工作树改动当作旧输入继承。

复核脚本 `review_corpus_rebind.py` 只读 root，输出仅写入它自身所在的独立证据目录。它使用自己明列的 31 项清单，不从待审脚本导入或执行更新函数；新 map 的 expected 对象从原 Git 对象重新生成，reader 以 AST 校验而不是复用更新脚本的正则 scrub。

## 资格边界

这是精确源码对应关系与派生 reader 的验证，不能替代 native 执行、第三方 parser 各 feature 下的安全实验、所有源的语义证明或 PQ 定理实例化。原 current guard 因实际改动的 `chain_hepta_qualification.py` 返回 REFUSE 的日志继续保留；本次 source 重绑不抹除该历史拒绝。更新后的实际 positive/negative guard 执行及最终 workspace gate 由其各自的原始日志证明。

完整结果见 `corpus-result.json`，精确两文件 diff 见 `reviewed-corpus-map-reader.diff`。该结论仅绑定上述快照；后续任一被声明 source、sole-plan、lock 或 reader 继续变化，都需重新检查对应关系。
