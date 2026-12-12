# Hepta 真实来源 bridge：原生接线验证

## 本次结论与资格边界

固定 Chain `da605300b1c8c6810b27805236e3aedb00a3c519` 与 Hepta
`7b19b2269f57776d464d0f5364dd601a2765ba2b` 的真实依赖，新的独立 integration crate
在 Linux x86_64、已安装 Rust 1.96.0 上完成原生编译、22 / 22 合同测试、严格 Clippy
和格式检查。运行在任务私有源码、Cargo cache 与全新 target 中；执行前后 2,058 项输入、
combined lock 与工具链二进制保持冻结一致。[最终原始结果](native-evidence-03/result.json)
与[完整原始归档](native-result-03.tar.gz)保留了逐条命令、测试 ID、stdout/stderr、工具及源码摘要。

关闭的是旧 `INT-REAL-SOURCE-BRIDGE` 下的 workspace 继承、真实依赖编译和这组来源/完整字节
合同验证阻塞。它没有关闭实际 dataset/artifact Revoke 持久发布到 CURRENT、FinalUse、
真实模型推理、训练收益、默认 daemon 自动进化接线、分布式共识或公网吞吐验收。
所有 `qualification`、`production_activation`、`consensus_authority`、`final_use_authority`
仍为 false。这些结果不是重新执行整个 Hepta 仓库测试，也不是把旧 DA 测试数累加到新分母。

## 真实结果，保留原失败

| 阶段 | 实际结果 | 原始证据 |
|---|---|---|
| 旧 nested workspace prepare | Hepta crate 被外层 integration workspace 吸入，无法继承 `workspace.package.edition`；0 测试 | 旧 phase6 prepare 结果继续保留于其原证据位置 |
| 本次 sibling projection | 实际 Cargo 分别识别 integration 自有 root 和 Hepta 原 `codex-rs/Cargo.toml` | [integration](preparation/prepare-evidence/locate-integration.stdout)、[artifacts](preparation/prepare-evidence/locate-hepta-artifacts.stdout)、[types](preparation/prepare-evidence/locate-hepta-types.stdout) |
| 空锁离线解析 | serde 1.0.229 已 yanked，Cargo 拒绝新选；0 测试 | [原 stderr](preparation/prepare-evidence/offline-lock-resolution.stderr)、[exit 101](preparation/prepare-evidence/offline-lock-resolution.receipt.json) |
| 原始 Chain lock 作为正常 Cargo seed | Cargo 正常扩展锁，后因离线 cache 缺 bitflags 2.11.0 停止；0 测试 | [seed 身份](preparation/lock-seed-evidence/original-lock-seed.json)、[原 stderr](preparation/lock-seed-evidence/offline-metadata-resolve.stderr) |
| 精确锁定 archive 获取 | 67 / 69 下载成功、21,364,041 字节；两个 Windows GNU archive 超时。Linux 过滤图不需要它们 | [完整获取结果](archive-acquisition-result.json) |
| native01 | 真实依赖都编译；fixture 调用 crate-private `CellManifestV1::new`，E0624；0 测试 | [原结果](native-evidence-01/result.json)、[完整原始归档](native-result-01.tar.gz) |
| native02 | 22 / 22 测试通过；随后严格 Clippy 拒绝 `.err().expect()`；整体阶段仍 FAILED | [原结果](native-evidence-02/result.json)、[原 Clippy stderr](native-evidence-02/strict-clippy.stderr) |
| native03 | 原生编译、22 / 22 测试、严格 Clippy 与格式检查全部通过 | [原测试 stdout](native-evidence-03/contract-tests.stdout.gz)、[原结果](native-evidence-03/result.json) |

native01 的最小修复只改变候选 fixture：将 bytes 写入真实临时文件，调用原有公开
`CellStoreV1::pack_file` 生成并持久入库 manifest/chunks。没有扩大上游构造器可见性，也没有复制
或替换 manifest 编码器。native02 的最小修复只将断言改成等价 `expect_err`，没有禁止 lint、
删测试、减少分母或改变失败条件。六个候选 Rust 文件先经实际 1.96 rustfmt 整理；上游原始
manifest、source、curve25519 path patch 均未修改。

## 精确命令与原生范围

| 最终命令 | exit | 实际秒数 |
|---|---:|---:|
| `cargo test --locked --offline --test source_root --no-run --message-format=json` | 0 | 24.607166 |
| 该编译输出的唯一 `source_root` 测试二进制，`--test-threads=1` | 0 | 10.180412 |
| `cargo clippy --locked --offline --all-targets -- -D warnings` | 0 | 9.030825 |
| `rustfmt --edition 2024 --check src/lib.rs tests/source_root.rs` | 0 | 0.031617 |

命令的完整 argv、超时与退出结果见 [compile](native-evidence-03/cargo-test-compile.receipt.json)、
[test](native-evidence-03/contract-tests.receipt.json)、[Clippy](native-evidence-03/strict-clippy.receipt.json)、
[fmt](native-evidence-03/candidate-format-check.receipt.json)。最终测试二进制长 85,104,888 字节，
SHA-256 `cb87598c34da88d71b7ecfb7b984a8d5cf4ffa3ecb46520b64f2382da1d4cd7e`。
不把相同 22 个测试在 native02 和 native03 的重复执行称为 44 个独立覆盖。

原始 Hepta vendored curve25519 4.1.3 在 Rust 1.96 下报告 27 个 `unused_unsafe` 编译警告。
未修改或抑制它们。严格 Clippy 的成功适用于被选定的 integration target；不能据此宣称所有
上游依赖在同一工具链下完全无警告。其原日志仍在归档中。

22 项测试实际跨越了 Hepta owner、独立 Ed25519 selection、真实 CURRENT reader、原始
`load_selected_candidate`、Chain V3 session、SQLite cache、九成员 TCP 获取、完整 hash readback
以及真实 sealed FD 读取。覆盖具体来源不匹配、既有签名验证、实际字节损坏、正常 head 前进、
预先配置的 signer 到期撤销、回滚 floor、预算、deadline、取消、跨 owner token 等合同。
测试的特定交错等待 receiver 第一块真实提交后才发布后继 CURRENT，保持已发生传输的费用记录。
它不是一个生产可远程调用的控制接口。

测试 fixture 的权重只是一个含两个 F32 的 tensor（1.25、−2.0），加 tokenizer/config/环境共九成员。
这足以验证完整字节来源与封装合同，不能验证大型模型可执行性、数值收益、多 GPU 冷加载、全网数据
可用性或吞吐。预先设置的 signer `revoked_at` 控制也不等于数据集或 artifact 的持久撤回发布。

## Source、lock、执行环境

[原始投影清单](source-projection-original.json.gz)逐项保存两个上游固定 commit、原路径、Git blob、
文件长度与 SHA-256。清单是来源说明，没有夹带 Hepta 源码。投影只包含真实依赖图所需的原始
工作区/源码以及 Chain candidate；不声称是两个仓库完整 Git 树的快照。
[最终冻结清单](source-frozen-candidate03.json.gz)与最终 native archive 中的前后读回逐字节相同。
README 的执行状态说明在测试后更新；已编译的六个 Rust 文件、Cargo.toml、Cargo.lock 与忽略文件
没有随后变化。证据 reader 明确只核对这九项代码/manifest/lock输入及原始执行材料。

Cargo 生成的 combined lock 长 35,808 字节，SHA-256
`abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350`，共 154 包。
147 个 registry package 的 name/version/source/checksum 都在
[固定上游允许集合](registry-allowlist.json)中；其余七个为真实 path package。
[Linux metadata 验证](graph-validation.json)实际读取 106 包，包含三项 Chain crate、
Hepta artifacts/types、原曲线补丁和本 integration。Hepta Ed25519 2.2.0/curve25519 4.1.3
与 Chain Ed25519 3.x/curve25519 5.x 保持原始依赖分离，没有 registry 伪替代。

实际运行使用 HeptaRuntime 的既有 `rog` host、任务私有根
`/home/qian-qi/trnm-6e512-integration-bridge-01`，新建独立 target，CPUQuota 200%、MemoryMax 8 GiB。
每轮有具体编译/测试目标与 1,200 秒监督上限，实际最终一轮约 47 秒；没有无目标长跑。
所有 Rust 命令离线；共享 cache 只读、只向任务 cache 复制允许项。69 项缺失 archive 只按固定
checksum 向官方 `static.crates.io` 请求，不改 registry index、版本、源代码或安装工具链。
此前云 readiness 查询与另一任务的 Colab interpreter 探针是独立结果，不被算作本原生测试。

最终 job `1a26038af3d-10ced-41f9`，stable key `trnm-6e512ffe-integration-native-contract-03`；
HeptaRuntime 返回 exit 0、`output_complete=true`、`output_durable=true`、无自动重试/超时。
三份原始归档 SHA-256 分别为：

| 原始归档 | SHA-256 |
|---|---|
| native01 | `2916e9a20296a496f046289298403b7cbf277c7c6bb4b40a134a87368faf0515` |
| native02 | `27932ddecad010d6b776e96ae40eddc3c324120faa272d86328ce6bac22982ad` |
| native03 | `a1c4a5fb84a749f2ab665e748db1a0a9545997205776363641e6492161390917` |

## 获取、投影和再次执行

仓库内新增物只有 Chain bridge、combined lock、审计材料与检查脚本。Hepta 必须由调用者在其
正常权限下获取固定 commit，置于 Chain checkout 的 sibling `hepta-private-ci`。真实
`codex-rs/Cargo.toml`、artifacts/types 及原 `third_party/curve25519-dalek-4.1.3` 的文件按投影清单
逐项验证 Git blob、长度和 SHA-256，保留上游继承与 source 原字节。不要把这些目录复制到 Chain
的 integration workspace 内，也不要新写 `workspace.package` 来掩盖原继承错误。

新的复现应建立自己的完整输入/工具/环境清单与新运行 receipt；本目录中的
[历史执行脚本](runners/run_native_bridge03.py)保留实际私有绝对路径，不能未经适配便描述成通用安装器。
正常复现可以使用文档上方等价 Cargo 命令，但必须先校验真实依赖图、固定 combined lock 与本地
已安装 Rust 1.96。缺少包时记录缺项并显式获取固定版本；不要将失败称为通过。

从本 Chain 根执行 `python scripts/ci/check_hepta_source_native.py` 是只读证据对应检查，
不会执行上述原生测试或重新获取上游。其八个正常来源完整性控制验证源码改变、路径改变、缺锁、
同字节 symlink、变更成功 archive、删除原失败和变更 test plan 都被拒绝；这八项不能扩充原生
22 项分母。

Revoke 的后续工作边界见 [实际 owner 与格式迁移映射](REVOKE_CURRENT_OWNER_MAP_ZH.md)。
