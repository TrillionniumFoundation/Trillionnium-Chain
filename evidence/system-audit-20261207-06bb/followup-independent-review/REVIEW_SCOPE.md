# 当前来源映射修复：独立范围审阅

本材料比较真正远端 BT 基线 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 与本轮首次冻结候选 `34890752f3a6ca87af7b3f571e6143dec72ff093`。所有原始源文件均由指定 SHA 的 `git show` 抽取；审阅不修改生产文件。这里的成功只表示被声明路径的来源一致性，不能证明 Git 历史、构建闭包、调用图、部署身份、密码安全定理或网络运行资格。

## 一、必须分别归责的两类问题

`cell.rs` 的旧身份为 15,173 bytes / SHA-256 `e017968bf65b9f47605b9235a17f56b61c3c5c7a7e6a888528b1e9aa58b89d3c`，a1ec 与 3489 的实际身份为 15,730 bytes / `064110049d278b0aeded402590cdcd9e54b8ae0b400952caef939c033726328a`。main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` 到 a1ec 的差异全部位于 `pub use` 声明；a1ec 到 3489 此文件无差异。声明扩展导出已有 windowed、source owner、parallel profiles/types/constants，未改本文件已有函数或哈希消息构造。

`pon-node/src/lib.rs` 的旧身份为 38,394 bytes / `b58502defcf490f6844d1e775de8cd2dc14b6ab2dbbcb0b7c078b55830fa4fdb`。现文件 38,498 bytes / `1be3446c4bb9344a1628392ad1cf5244fd4c7525adddf6fa8a317e892ea80d17`。精确移除唯一 104-byte 声明块 `/// Absolute kernel CPU ceiling for an explicitly disposable process only.\npub mod process_cpu_ceiling;\n` 后，完整文件哈希回到旧身份。该模块的新 API 不因此获得原 19-use 哈希清单的覆盖资格。

上述两处导出漂移在 a1ec 已存在。本轮 3489 又更新了 serde_json 对应的锁文件及其部分父来源行，却遗漏三个 reader 的独立聚合摘要：hash-use、root-dependency 和 joint-consensus。这是本轮引入的派生身份传播遗漏，必须单独记录，不得归咎于旧分支。

## 二、原 reader 的实际拒绝顺序

| 原 reader | a1ec 原始读取结果 | 3489 原始读取结果 |
|---|---|---|
| `scripts/ci/hash_use_contract.py` | rc 2；`reviewed source bytes differ: trillionnium/crates/trnm-pon-node/src/lib.rs` | rc 2；`source map differs from reviewed identity; automatic repinning refused` |
| `scripts/ci/pq_root_dependency_register.py` | rc 2；`source hash mismatch: trillionnium/crates/trnm-pon-node/src/lib.rs` | rc 2；`source map differs from the frozen reviewed snapshot` |
| `formal/pon-nakamoto-v1/joint_consensus_qualification.py` | rc 2；`SOURCE_DIGEST_MISMATCH:trillionnium/crates/trnm-pon-node/src/lib.rs` | rc 2；`REVIEWED_SOURCE_MAP` |

原命令、完整 stdout/stderr、源文件 SHA 和耗时分别在 `hash-use-replay-*`、`root-dependency-replay-*`、`joint-replay-*`。joint 的前两次精简抽取分别缺少 `bounded_process.py`、`contract_wire.py` 的两个导入期配置；这些是审计抽取不完整的失败，全部保留。补齐相同原提交的文件后，第 3 次才得到上表中的真实 reader 拒绝，不能把前两次缺件错误报成仓库缺陷。所有读取均未进行原生共识、服务压力或密码运算实验。

## 三、摘要链与范围

### 21 路径 current lifetime

`pq_lifetime_current_v2.py:87–175` 逐个读取固定 21 路径、保留 frozen 模型和 source-lock 的原始身份，明确 `declared-event-paths-only`、`source_revision_bound=false`。21 路径中仅 `cell.rs` 不符。修复允许改变 current JSON 的这一源身份及 `current_source_snapshot_sha256`，再改变 reader 的两个独立常量。

规范聚合是 `SHA256(json.dumps(current_source_files_sha256, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8"))`。修复后的聚合应为 `004837ae7717a6aeb452427aca75fd0b2de52aab4cb6e5cc53691f30db88fd09`。保留原键顺序、两空格缩进和结尾换行时 current map 文件 SHA 为 `28b01258d9034cee5a4c816a4a7b3699e2d8520c0c81afd5f1536bbcd24e67da`；若格式不同必须按实际字节重新审阅，不能把预期 SHA 强套上去。

`pq128-lifetime-composition-current-v3.json.current_lifetime_correspondence` 与 `pq_lifetime_composition.py.CURRENT_CORRESPONDENCE` 各需传播 current map 的 raw SHA 和 snapshot SHA。不能修改 `pq128-lifetime-budget-v1.json`、`pq128-source-lock-v1.json`、`pq128-lifetime-composition-v2.json` 等 frozen 输入。

### 31 路径 hash-use

`hash_use_contract.py:326–329` 先核 source-map 与 19-use 语义的独立摘要，`:353–366` 再逐源核 byte length 和 SHA。原 CI `ci_job.sh:66–67` 真正运行其测试和 reader，这个入口不能被当作只读历史叙述而忽略。

| 身份 | SHA-256 |
|---|---|
| a1ec 声明 map，同时等于旧 reader literal | `9bc3c36e87e10fccdea567f3cefdafb74c2f9cc827d49ff6aa798f2c2c3346e4` |
| 3489 声明 map，已因 proof-profile 来源行改变而不同 | `e8f283eeca16c8cdfe847a63ef0368a0db1d304b62eb2c50436b268944d08b33` |
| 按 3489 实际 31 路径修复两个导出来源后 | `b65fc730f5a5a97302815a3939f015598ec5b5b269066f75874147167bea33bf` |
| 原 19-use 语义摘要，a1ec/3489 相同且不得改变 | `29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b` |

只允许修改 JSON 内 `cell.rs` 和 `lib.rs` 的 bytes/SHA 以及 reader 的 `REVIEWED_SOURCE_MAP_SHA256`。若其他被声明源文件也改变，应另审变化并重新计算依赖链，不能复用上面的目标摘要。29 个其余来源在 3489 均已匹配。

### 46 路径 root dependency

该 reader 的聚合输入包含 review-base：`{"review_base_revision": REVIEW_BASE, "source_files_sha256": files}`，不能误用仅对 source map 求摘要的公式。a1ec/3489 中，46 个来源只有 `lib.rs` 保留旧导出身份，其余 45 个各自与该提交匹配。

| 身份 | SHA-256 |
|---|---|
| a1ec 声明聚合及旧 literal | `ec3e249662ee9ad8492b37e327f9d95c11cc2d798003847686a619f9b62ff8d7` |
| 3489 声明聚合，包含新锁但旧 lib | `60086c67840f376d907295bef8124b009997a38273ef19c06e5fea4feb7526af` |
| 3489 修复 lib 行后真实聚合 | `59c66e42d409ed49d4cab914835325354ab87ef669ce333ed5f0eb85e71278a2` |
| 排除 source map 的语义，a1ec/3489 完全相同 | `769f7a38e812cc177cff172c9a650247461002aa7dab4e6e5197f199b3151a69` |

最小新增修复是 JSON 的 lib 行及 `pq_root_dependency_register.py.REVIEWED_SOURCE_SNAPSHOT_SHA256`；其 raw JSON SHA 会改变，必须继续传播到 current composition 的 `input_manifests.root.sha256` 和 composition reader 的 `INPUTS["root"]["sha256"]`。保留 root review-base 作为原先声明的历史审阅上下文，不能改称新的完整源码、构建或部署身份。保持 46 路径集合、六角色、全部操作期限/预算、unknown/null、proof obligations、qualification false。

### 23 路径 joint consensus

`joint_consensus_qualification.py:32–38` 已明确历史 anchor 不证明当前来源身份；`:326–342` 先检查独立 source-map literal，再检查源文件。源集合与模型 unknowns 不得通过本次修复改变。

| 身份 | SHA-256 |
|---|---|
| a1ec 声明 map及旧 literal | `8959272f34dff04bf660ed3a47390a1e84f4fe7ca5359c052cd1f09f3c4b194f` |
| 3489 声明 map，包含新锁但旧 lib | `457cde96a18bed1ebbdb90c700bd94784cd605322d55c798d7b92cced9f19681` |
| 3489 修复 lib 行后真实 map | `c1484cdd446f4823d749d76175d3915c313a601a591118811a5fd01da8c12516` |
| 排除 source map 的语义，a1ec/3489 完全相同 | `82e92a092128bc11314f436f981bda895207a0714bfa15c494f3017ecbedadcb` |

只需 JSON lib 行与 reader `REVIEWED_SOURCE_MAP_SHA256`。`reviewed_native_source_commit`、23 路径集合、10 秒/16 块/11 时间中位数/6 后继确认等模型参数、PoN 成本未证假设、common-prefix/growth/quality/business-liveness 的 unknown/false/null、`finalized=false` 和 `execution_authority=false` 均须保持。

### current corpus 传播

上述被修改的配置和 reader 都已在 3489 `pq-corpus-current-source-v2.json.replacements` 中，无需扩大或缩小 roster。更新各行的 `current_git_blob` 与 `current_sha256`；`frozen_git_blob` 保持不变。开发计划只追加本次真实审阅/失败归责，随后更新该计划的 current row。

重算“frozen pinned_blobs + reviewed replacements + additions”的 canonical map SHA，更新 JSON `current_git_blob_map_sha256` 与 current-corpus reader 的 `EXPECTED_CURRENT_BLOBS_SHA256`；最后按实际 JSON bytes 更新 reader 的 `EXPECTED_MAP_SHA256`。不得修改原 frozen corpus/guard 身份，不得自动扫描后全局重写任何历史摘要。

## 四、修复仍不解决的责任

这些 map 的 reader 明确限制到声明路径。hash-use 的新导出 API、46/21 合并后的 66 路径外的依赖、实际部署调用图、密钥托管独立性、各类量子 oracle 资源计数与 lifetime error bound，不会因 pin 对齐得到证明。current composition 的共同安全实验仍未实例化，`actual_lifetime_failure_bound` 仍为 null，`whole_chain_pq_qualified`、`pq_128_qualified`、`production_activation`、`composition_coverage_proved`、`theorem_applicability_verified` 等仍为 false。原操作拒绝上限不可变成攻击者全生命周期查询上界。

独立静态审阅不能替代修复后的原命令测试，更不能覆盖真实 `protocol-contract`、from-zero 原服务窗口或正式 GitHub Actions 所有 lane。最后应按冻结候选的实际 SHA 执行原 gates，保留 3489 原始失败，不把新提交结果重新标为 3489 结果。

## 五、证据索引

- `independent-source-correspondence-3489.json`：21/31 个来源全量逐 blob 核验和对应 corpus 行。
- `root-joint-canonical-delta.json`：a1ec/3489 两版本 46/23 路径聚合及语义对比。
- `original-hash-use-readers.json`、`original-root-joint-readers.json`：未修改 reader 的初次运行，包含 joint 抽取缺件失败。
- `original-joint-readers-attempt-02.json`、`original-joint-readers-attempt-03.json`：缺件补齐过程和最终真实拒绝。
- `hash-use-replay-*`、`root-dependency-replay-*`、`joint-replay-*`：原文件、命令与未经裁剪的运行记录。所有成功/失败都原样保留。
- `review_current_pin_delta.py`：最初 21/31 修复范围的候选审阅器草案；尚未执行，尚不覆盖后续新确认的 46/23 修复，不可引用为最终候选已通过。
