# STARK route current-source guard：语义边界与最小修复

## 结论

**本次需要显式审阅后同步现有 current-source guard，不需要新增 registry schema、路径或协议 namespace。** 建议采用 [reviewed-route-guard.patch](reviewed-route-guard.patch)：只改 `scripts/w1_stark_route_audit.py` 的一个固定 hash 和一条说明注释。保留原始 source+JSON pin 同改拒绝测试、所有 schema/profile/wire/domain、历史 baseline、完整资格拒绝状态和四个 frozen corpus 输入。没有修改 root 工作树；补丁仅在自有投影中验证。

候选以 `34890752f3a6ca87af7b3f571e6143dec72ff093` 为原输入，补丁 SHA-256 为 `29c723820e0656ff8472a03586c15a92ec3eba9fbedb08ebcd0643ae3a3ae991`，1,085 字节。新 reader SHA-256 为 `de2008fb34277754decf33d483bc4913fa823ecb2fc765443386195599baf99b`，Git blob 为 `47654c7b7327383f6e7861b471f30c9afd1afc48`。[独立结果](review-result.json)。

## 为什么不用新 namespace

当前 reader 第 39–44 行明确把此独立 guard 定义为「不能静默同时改 source 和 JSON pin；不同 source roster 需要 separately reviewed mapping update」，并说明 `BASE_COMMIT` 保留为 historical/literature baseline。`SCHEMA=TRNM-W1-STARK-ROUTE-REGISTRY1` 与 `REPORT_SCHEMA=TRNM-W1-STARK-ROUTE-AUDIT1` 是这套研究源码映射/输出结构，不是此次换掉的共识签名域。`audit()` 第 553–581 行重新从输入推导 routes/literature，仅输出 source identity 与 HOLD；没有生成或接受 native proof、签名权限、准入 capability 或持久 Node authority。

这不只依赖措辞。已有 [fac333f1ba9c0c376a0987f65bb2a8181a437130](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/fac333f1ba9c0c376a0987f65bb2a8181a437130) 在同 schema/path 下为审阅后的 Dalek lock continuation 更新过相同 guard 和注释：`f3bf25a5… → a3c0e1d0…`；它保留历史 baseline、原资格及拒绝控制。该 GitHub 原始 commit/history 响应保存在 [prior-reviewed-continuation.json](prior-reviewed-continuation.json)。`docs/security/W1_QROM_CURRENT_SOURCE_MAPPING_V2.md` 第 69–71 行也明确记录 route registry 只重绑当前 mapping / V2 lock，route、receipt format、approved profile、资格和预算不变。

本次 `34890752` 对 QROM current map 的递归 JSON 差异只有 `local_path_closure/files/24/sha256`（native Cargo.lock 的 serde_json 修复）和新增 `reviewed_changes/serde_json_security_20261207`。对 route registry 的差异只有其 18 行 source_inputs 中第 0 行 current QROM mapping 的 `bytes` 和 `sha256`；其余 17 行、routes、literature、schema、source_base_commit、source_scope 与资格完全相同。[派生链与精确差异](derived-references.json)。

在本仓库检索到的实际消费链中，route audit 由 Python CI 与 P3 sampler reader 调用；原 Rust example 的 `distributed_source_inventory.rs` 仅嵌入 registry 原字节作为实验来源记录。未发现把 `TRNM-W1-STARK-ROUTE-AUDIT1` 本身当作共识 wire、签名 domain 或持久 authority 的生产消费者。这不是声称外部系统从未保存/签名任何报告；旧报告仍必须保留原 source-set 和 registry identity，不能被新结果覆盖或继承。故应更新**明确审阅的新当前输入承诺**，而不是机械地因错误消息含“new source map”就新增文件格式。

## 原 gate 与先红后绿

本轮从固定 Git 对象物化自有 26 文件投影：18 个 reader 输入、原 reader/field helper、原 route tests、P3 sampling reader/tests 及其两个 vendor archives，共 808,802 字节。root 当前缺少三个历史 evidence 文件；它们从原 Git blob 恢复到自有投影，逐字核验 Git blob、SHA-256 和长度，没有修改 root 或伪造 fixture。投影是这两个 Python reader 的完整输入集合，不是完整 Rust checkout。[来源清单](projection-sources.json)。

| 实际执行 | 原 348 输入 | 仅固定 guard+注释后 |
|---|---|---|
| route CLI | exit 2，`frozen source roster/pin changed; a new source map is required` | exit 0，`ROUTE_MAPPING_REPRODUCED_SECURITY_HOLD` |
| 原 route suite | 28 tests，8 errors，exit 1 | **28 PASS**，0 fail/error，exit 0 |
| P3 sampling CLI | 本轮未对 348 原 guard 单独运行；其调用原 route 已定位 | exit 0，仍为条件模型/SECURITY_HOLD |
| 原 sampling suite | 本轮未运行原拒绝态 suite | **13 PASS**，0 fail/error，exit 0 |

原红日志原样保留。28 个 route tests 与 13 个 sampler tests 均未编辑，包括实际 source 被改而 manifest 不改、source+JSON pin 联改、非法资格提升、bool/int 混淆、历史 PDF 改标、dependency archive 改字节、symlink/missing source 等控制。原 tests 在 green 态实际通过，避免以所有输入都提前拒绝掩盖负控失效。执行解释器为本地 Python 3.12.16；exact executable hash 与平台记录在结果中。这不是 native Rust / STARK proof / 全 CI 执行证据。[before-receipt.json](before-receipt.json)、[after-receipt.json](after-receipt.json)。

此外，用 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 的原 reader、原 registry、原 QROM map 重建前一合法投影，两 CLI 均实际 exit 0。将其与本次 green 输出逐字段比较：

- route 报告只变 `source_set_sha256`、`registry_sha256`。
- sampling 报告只变 `route_audit_registry_sha256`。
- 三个 route 的全部参数/指纹、有限域结果、文学/义务状态、native 未执行声明、所有 false/null/HOLD 资格完全相同。

这证明本次采纳的是新精确来源身份，未把算法、证明或安全资格的变化塞进 hash 刷新。逆向替换新固定 pin 和新注释后，reader 字节与原文件完全相等；AST 只在该 pin literal 上变化，其他 predicates 保留。[preceding-receipt.json](preceding-receipt.json)。

## 固定值与必须完成的派生引用

| 项目 | 旧值/当前值 | 本次值 |
|---|---|---|
| source_inputs canonical SHA-256 | `a3c0e1d013e2b5675c9b0f8bad11512b90b43adc217540c6b345788608fbadba` | `90508b040b4c2d3650d657a9eb32a46556edb498b6d16c562f48720411a8cff0` |
| reader raw SHA-256 | `4515b248cc7d240a123ed453c1472d4d0302902bd96a0f0da6a8ff5ccab93f34` | `de2008fb34277754decf33d483bc4913fa823ecb2fc765443386195599baf99b` |
| reader Git blob | `420be62f4bd9a767fa3fb2f3789c2b8dd3b333d3` | `47654c7b7327383f6e7861b471f30c9afd1afc48` |
| 当前 registry raw SHA-256 | `7348e648ee173aa342c49ff0e9742f3c7bdce5dd373141237b05a73b73595058` | 已在 348 中，补丁不再修改 |
| 当前 registry canonical JSON SHA-256 | `316581693c9da44e82a09bf92fe544d5ca65d5c6b6b03142623717da37c0f86b` | 新报告的 registry identity；不同于 raw file hash |

集成方应在 sole-plan 记录本次漏掉的二级 guard 及红绿证据，再把 `scripts/w1_stark_route_audit.py` 放入最终 current-source 显式重绑 allowlist。它已经是 current corpus 的 replacement，**没有新增 roster 路径**，只更新该行 `current_git_blob/current_sha256`，保留 `frozen_git_blob=c295217c30cae549a4658e092528115cac400400`。

随后在全部已审修改完成后重算 `config/pon/pq-corpus-current-source-v2.json` 的 `current_git_blob_map_sha256`，并同步 `scripts/ci/pq_corpus_current_v2.py` 的 `EXPECTED_MAP_SHA256` 与 `EXPECTED_CURRENT_BLOBS_SHA256`。不要把我这条 isolated guard 改动的 map digest 与其他同时进行的 lifetime 修复混用；最终 map 必须绑定最终实际字节。

以下无需因本补丁改 schema/path/roster：`scripts/w1_p3_sampling_audit.py`（运行时调用 route audit 并记录新 canonical registry hash）、`scripts/ci/ci_job.sh` 及 exact CI command checkers（原命令不变）、原 route/sampling tests、Rust distributed source inventory（原 registry 路径已列入）。若实验 ELF 嵌入已改的配置字节，应从正确的最终 source 构建并保留其新身份，不自动转移旧 ELF/结果资格。

**以下四个 frozen corpus 输入的实际字节已独立确认保留，绝不重写：** `config/pon/pq-cross-branch-corpus-v1.json`、`scripts/ci/check_pq_research_integration.py`、`scripts/ci/test_pq_research_integration.py`、`scripts/ci/pq_source_reader.py`。历史 V1 QROM contract/reader、saved proof/PDF/upstream snapshot、文献与 route security obligations 也不因本修复重写。完整消费边保存在 [derived-references.json](derived-references.json)。

## 交付与重放范围

`source-projection.tar.gz` 保留 green 的 26 文件精确输入；`projection-sources.json` 保留修改前来源身份；`reader-before.py` 与三个 `preceding-inputs` 原字节保存于 `preceding-sources.tar.gz`。补丁仅包含上面一行 literal 和一行注释。原始 stdout/stderr、每次真实 exit/time/hash、前一合法 map 的对照结果和 GitHub 先例均在交付包中。最终 root 仍需执行它自己的整体原 lane，本局部 PASS 不覆盖 full repository 或任何 cryptographic qualification。
