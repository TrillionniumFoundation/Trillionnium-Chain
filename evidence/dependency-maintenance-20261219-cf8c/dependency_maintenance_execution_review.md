# 依赖维护执行证据独立审阅（2026-12-19）

## 结论

现有执行证据支持固定 `7f8a1446177e9f39050548528f77f09feba1aec1` 加三文件依赖补丁的限定维护通过：两个 cargo-deny 依赖图实际执行，退出码为 `[0, 0]`，四类检查的错误数均为 0；六个不同的普通序列化、字段和线格式回归目标最终各执行并通过 1 个测试。首次第 5 条命令返回 0，但执行 0 tests，不能计作通过；这条历史观察原样保留。

本审阅仅验读已有执行记录、复核来源字节和只读取回冻结数据库归档。审阅者未启动 cargo-deny、Cargo 构建、原生测试或新的维护 gate，未修改历史准备文件、主审计报告或远端。完整结论及输入文件哈希见 `dependency_maintenance_execution_review.json`。

## 1. 执行身份和证据绑定

- 主机：`ai395`；job：`1a290b96ca5-774e-a1e3`。状态为 succeeded，exit 0，output_complete 和 output_durable 均为 true，无截断、超时或取消。
- 基线：`7f8a1446177e9f39050548528f77f09feba1aec1`。
- 三文件补丁 SHA-256：`1a0b840ef7440b456624beffaf260f598096fedbad670dd6cf8a725f5a71080e`。
- `dependency_dual_deny_request.json` 与 launch 回执中的 executable、完整 driver 参数、idempotency key、host 和环境变量键集合一致；status 的 job ID 与 launch 一致。
- command records 的 11,395 字节与 status 的 stdout 留存字节数一致。逐条 command records、report 内的命令数组、command records 最后一条嵌入 report 均一致。
- HEAD 输出行的哈希与上述基线加换行的精确字节相符。工具版本输出行的哈希与 `cargo-deny 0.20.2` 加换行相符。
- 记录中的 cargo-deny 文件 SHA-256 为 `d219410b98b7bd59dc6407b356e3dc80bf6aceab10dc49ff0c0cf4cd19f40dc9`。本审阅未另行下载工具二进制。

显式请求环境将 `CARGO_HOME` 设为 `/home/qq/chain-deps-cf8c-cargo`，将 `TMPDIR` 设为 `/home/qq/chain-deps-cf8c-tmp`，构建并行数为 2。归档命令使用的 advisory DB 路径位于该 CARGO_HOME 下。launch 回执保留环境变量键；本次没有取得完整的继承环境快照。服务返回的 request digest 原样留存，未将其表述为已独立重算的服务内部摘要。

## 2. 两个依赖图的实际结果

准备阶段分别对 workspace 与 fuzz 执行 `cargo fetch --locked`，随后执行固定工具的 `--locked fetch db`。两个检查命令均包含：

```text
--all-features --frozen --format json check advisories licenses bans sources
```

driver 分别收集两个图的退出码，第二个图不因第一个非零返回而被跳过。本次两个图都实际完成。

| 图 | manifest | exit | advisories errors | licenses errors | bans errors | sources errors | 保留的 warnings |
|---|---|---:|---:|---:|---:|---:|---:|
| workspace | `trillionnium/Cargo.toml` | 0 | 0 | 0 | 0 | 0 | 13 |
| fuzz | `tests/fuzz/Cargo.toml` | 0 | 0 | 0 | 0 | 0 | 12 |

workspace 的 13 条 warning 包括 8 条重复依赖和 5 条未遇到的许可 allow 项；fuzz 包括 8 条重复依赖和 4 条许可项。原始输出保留这些 warning，结果不能描述为完全无诊断。

两份原始 JSONL 分别是相应 command 的 stderr，文件哈希与 report 一致，stdout 为空：

- `dependency_dual_deny_check_0.jsonl`：46,414 字节，13 diagnostics 加 1 summary，SHA-256 `ee643508146da0f59c779254644d69fd428a05b4d6aaa776ade1c373edb1bf03`。
- `dependency_dual_deny_check_1.jsonl`：30,789 字节，12 diagnostics 加 1 summary，SHA-256 `7c4d63ebde92d3bf02ef7259f98e44503726087f9642bdb760d2b8f797f9eed0`。

## 3. 测试分母：首次实际 5／6，补测后实际 6／6

首次六条测试命令都返回 exit 0，但 index 4，也就是第 5 条，使用了 `pon_wire::tests::state_node_single_buffer_matches_original_wire`。其 stdout 明确为 `running 0 tests`、`0 passed`、`116 filtered out`，初次记录自己的 `all_six_passed` 也为 false。这一项不能计为测试通过。

后续 `--list` 发现正确名称为 `pon_wire::streamed_state_root_tests::state_node_single_buffer_matches_original_wire`。listing 只提供名称，不能增加通过计数。使用正确名称和 `--exact` 的补测 stdout 明确为 `running 1 test`、该名称 `... ok`、`1 passed; 0 failed; 0 ignored`。

| 包 | 最终目标 | 实际执行 | 通过 | 失败／忽略 |
|---|---|---:|---:|---:|
| `trnm-types` | `tests::task_metadata_roundtrip_with_schema_core_fields` | 1 | 1 | 0／0 |
| `trnm-types` | `tests::task_metadata_settlement_alias_deserializes_into_threaded_settlement` | 1 | 1 | 0／0 |
| `trnm-types` | `tests::task_metadata_settlement_alias_yields_to_canonical_settlement_when_both_are_present` | 1 | 1 | 0／0 |
| `trnm-protocol` | `tests::identifiers_and_decimal_values_are_canonical` | 1 | 1 | 0／0 |
| `trnm-protocol` | `pon_wire::streamed_state_root_tests::state_node_single_buffer_matches_original_wire` | 1 | 1 | 0／0 |
| `trnm-protocol` | `pon_wire::tests::every_header_field_binds_its_wire_bytes_challenge_and_block_identity` | 1 | 1 | 0／0 |

最终口径是：7 次测试执行命令中完成 6 个不同目标；另有 1 次名称发现 listing。实际通过的不同测试为 6，失败 0，忽略 0。最初的零测试观察仍然保留。这六项覆盖所选普通数据结构和线格式行为，没有覆盖完整 Node 生命周期、全工作区测试、模糊测试 campaign 或吞吐量实验。

## 4. 源码、策略与依赖解析的适用范围

执行前后记录的六个文件哈希全部一致。三个依赖候选文件同时与本地候选字节一致；`deny.toml` 和 `run_supply_chain.py` 与固定基线缓存字节一致；`tool-versions.env` 与 GitHub 固定 7f8 获取的 blob `6b7d4459a5e8ae69ac6ad36a0376443138e7b474` 一致。

这里的 before／after 指已经应用依赖补丁后的维护执行前后。该证据表明此次检查没有改变这六个文件，不能扩展为整个工作区每个文件都经过快照验证。

补丁只有 `trillionnium/Cargo.lock`、`tests/fuzz/Cargo.lock` 和 `tests/fuzz/Cargo.toml`，未修改 deny 策略、供链检查脚本或工具版本文件。两个锁文件的静态结构比较确认：serde、serde_core、serde_derive 的 version/checksum 从 1.0.229 升为 1.0.230，serde_json 从 1.0.149 升为 1.0.157；四个目标 package 的其他字段及所有非目标 package 条目保持一致。

workspace 保留 191 个 package entries，其中 187 个非目标条目不变；fuzz 保留 155 个，其中 151 个非目标条目不变。两个 `cargo metadata --all-features --locked` 命令均实际 exit 0；记录的图规模与目标版本符合候选锁文件。metadata 当前导出保留 stdout 字节数与解析摘要，没有保留完整 stdout，因此完整依赖图原始 JSON 不在这份导出内。其 diff stat 与双图执行记录中的对应输出哈希一致。

## 5. Advisory 数据库与完整归档回收

- origin：`https://github.com/RustSec/advisory-db`。
- commit：`c5d0516f42507460e57f18636b3dccc07e4344cb`。
- tree：`2c64a2ae782e2c42d238bcc867704dcf2101ec20`。
- commit_time：`2026-12-19T15:52:15+01:00`。

已绑定 driver 要求隔离 CARGO_HOME 下恰好一个 advisory DB，校验 origin 和执行前 clean，归档精确 commit，并在两个图检查后断言 HEAD 未变且 clean。成功状态与无错误 report 支持这些 driver 断言通过。独立 git-status stdout 没有保留在此次本地 command records 导出中，因此 clean 状态的证据层级应写为“由已绑定 driver 的成功断言支持”。

归档从以下 ai395 路径只读取得：

```text
/home/qq/chain-deps-cf8c-20261219-observations/dual-deny/advisory-db-c5d0516f42507460e57f18636b3dccc07e4344cb.tar.gz
```

每次 `h_binary_read` 固定 `expected_version`，分块上限 64 KiB，最多两路并发。10 块各自的 SHA-256、连续 offset、最后 eof 均经过复核；组装后的完整文件再次计算 SHA-256。

- 固定 version：`66306:49214691:648978:1797724419913296198:1797724419913296198`。
- 本地归档：`observations/dependency_advisory_db_20261219.tar.gz`。
- 完整大小：648,978 字节。
- 完整 SHA-256：`252e505878531b318708406ef01c82a907f0c70457ef9caf076d888ab4fc7f39`。
- 逐块传输回执：`observations/dependency_advisory_db_transfer_review.json`。

完整哈希同时匹配任务指定值和执行 report 的 archive_sha256。审阅只组装二进制并验证哈希，没有解包、执行或研究归档内的攻击细节。

## 6. 总报告可以采用的准确表述

“三文件依赖维护 overlay 在固定 7f8 基线上完成两个图的 cargo-deny 0.20.2 冻结检查，两个 exit 均为 0；所选六项普通回归最终实际执行 6、通过 6、失败 0、忽略 0；首次错误 selector 的零测试观察保留。该限定执行前后六个来源和策略文件的哈希一致，advisory DB 的精确归档已取回并核对完整 SHA-256。”

结论仅覆盖上述维护范围。执行 report 中 `full_required_baseline`、`acceptance_granted`、`production_activation` 均明确保留 false。不能据此声称整个 GitHub CI、新提交全部门禁、产品验收或生产激活已经通过；也没有新增完整共识、密码学安全资格或系统吞吐结论。

## 7. 固定来源与原始记录

JSON 独审逐项列明 11 份输入文件的精确字节数和 SHA-256，并保留各项命令、结果分母、来源哈希、归档身份和限定条件。历史准备文件与失败观察没有被修改。

- [固定基线 run_supply_chain.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f8a1446177e9f39050548528f77f09feba1aec1/scripts/ci/run_supply_chain.py)
- [固定基线 deny.toml](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f8a1446177e9f39050548528f77f09feba1aec1/deny.toml)
- [固定基线 tool-versions.env](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f8a1446177e9f39050548528f77f09feba1aec1/scripts/ci/tool-versions.env)


## 8. 后续补收集：完整 metadata 原始字节现已取得

本节是首次独审完成后的补充。第 4 节“当次导出未包含完整 metadata stdout”的观察仍然保留，不能回写成原始导出当时已有完整文件。原 metadata 执行 job 仍为 `1a290ac640e-774e-a083`；本次没有重新运行 metadata、构建、测试或维护 gate。

在获追加授权后，仅于原任务观察目录有界确认两个既有文件，并新建一份派生 gzip/tar 归档。归档仅包含 `workspace-metadata.json`、`fuzz-metadata.json` 与列明大小及 SHA-256 的 `manifest.json`。归档 job 为 `1a290c94408-774e-a39b`，exit 0，输出完整且持久。首次独审关于“没有远端写入”的描述对应当时范围；这次追加任务的唯一派生产物写入，是上述同目录归档。两份原文件的版本身份在归档读取前后保持一致。

归档经固定 version 的三块只读传输回到本地；逐块与完整文件哈希均匹配。只读取三个白名单普通成员的字节，没有执行 metadata 内容。

| 完整原始文件 | 字节数 | SHA-256 |
|---|---:|---|
| `dependency_metadata_raw_workspace.json` | 877,233 | `ae961ae0cf4581c0d06d4ac82252edae7c50a15a05722606857f1edf813cf1d5` |
| `dependency_metadata_raw_fuzz.json` | 737,388 | `e0c4e6b7e7fbd529b3b7688f6599c32e9230a066bf05efbd730fdc44d05a901e` |

两个文件的精确字节数分别匹配原 command records 的 stdout_bytes；文件 SHA-256 建立于此次补收集，不冒充原 job 当时已记录的哈希。完整数据已分别解析并与候选锁文件核对：

| 图 | packages | resolve nodes | 依赖引用 | workspace members |
|---|---:|---:|---:|---:|
| workspace | 191 | 191 | 445 | 29 |
| fuzz | 155 | 155 | 332 | 1 |

两图 package ID 和 resolve node ID 均无重复，resolve 节点集合等于 package ID 集合，全部依赖端点及 workspace members 均存在；所有 package 的名称、版本、来源三元组与对应候选锁文件一致。serde、serde_core、serde_derive 均为 1.0.230，serde_json 为 1.0.157，符合之前保留的解析摘要。

本次补充关闭完整 metadata 原始字节的导出缺口，增加了完整源图结构的可核验性。它没有新增 CI 或测试通过结果，原六项测试分母、双图维护结果和所有产品／生产限制维持原结论。

补收集文件均在 `observations/`：

- `dependency_metadata_raw_20261219.tar.gz`：133,215 字节，SHA-256 `e154e6141c53e4bf27d397098098bb002329facea7f3dc37df32d50c9d34a06a`。
- `dependency_metadata_raw_manifest.json`：归档内原始 manifest 的精确字节。
- `dependency_metadata_raw_collection_review.json`：分块与归档身份、原始成员身份和完整图核验结果。
- `dependency_metadata_raw_archive_execution.json`：归档请求、launch、status 和原始输出回执。

JSON 独审仅追加 `later_metadata_raw_collection`，初次所有字段和值保持不变。初次 JSON SHA-256 为 `3b605350c109a744e5506ab221a8914942b3bb4bc4863163b119825f3401c448`，初次 Markdown SHA-256 为 `cf380ba3c7527931f59242538bec01354f522d0ad225cd62238d57785c7354c9`，用于明确补收集前后的证据时间顺序。
