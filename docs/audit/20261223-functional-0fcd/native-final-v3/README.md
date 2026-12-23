# 固定提交 A 的 Native V3 最终原件归档

V3 job `1a2a2df55b6-d253-12f1b` 在提交 `a5c88c2d22a23b5a613ad8369684fb3bd09b8362` 上完成 **18/18 阶段 PASS**，runtime 为 **exit 0、未取消、未超时**。本目录归档和独立复核该次已完成运行，没有重新启动测试或编译器。

## 已核对的结果与范围

| 项目 | 本次已完成记录 |
|---|---|
| Standalone | 8 项 Rust、14 项当前来源控制、2 项精确历史来源测试通过 |
| Node initialization | default/selected 两种模式的 ordinary、unit、integration 六个 Cargo ELF；8 次真实 CLI 调用；每种模式 5 项原初始化测试通过 |
| 附加原生回归 | 每种模式 15 项 account-query、4 项旧库测试、2 项旧 integration，共 21 项；两种模式合计 42 次执行 |
| 静态检查 | workspace fmt、29-package metadata、两种模式原 strict Clippy 及最终 default `--lib --tests -- -D warnings` 通过 |
| 来源稳定性 | 2,254 项来源身份、23 项冻结修改输入、Git、工具和外部输入的前后记录一致；两份原始 Git index 逐字相同 |
| ELF 身份 | 六份 qualifier ELF 与六个原 Cargo artifact 的完整字节数、SHA-256 均一致；归档阶段只读取二进制，没有执行它们 |

这里的 **42 是执行次数，21 是每种模式的附加方法数**，不能累加成 42 个不同方法。Standalone、原初始化测试和附加回归分别报告，来源测试不能计作 Rust 测试。Cargo 可使用相同专用 target 中的缓存，六个真实 ELF 和实际执行已核验，不声称每份二进制都从零重新编译。

资格仍限于这些配置和方法。原结果保持 `whole_node_qualified=false`、`whole_chain_qualified=false`、`production_activation=false`、`research_targets_executed=0`，不构成公开网络、Hepta 全流程、吞吐或密码学验收。

主要原件：

- [原 controller summary](raw/qualification/summary.json)：67,470 字节，SHA-256 `f17d6fa90fe2cf5c62b002aaa53801a82c4637c2fcbd9a41803b732064f56277`。
- [原 runtime exit](raw/runtime-job/exit.json)、[exit witness](raw/runtime-job/exit.witness.json)、[stdout](raw/runtime-job/stdout.log)：stdout 7,376 字节、stderr 0 字节，complete/durable、无截断；witness 绑定原 job、nonce 与 exit 原始摘要。
- [原 standalone report](raw/qualification/standalone/report.json)、[原 ELF 身份表](raw/qualification/original-elf-identities.json)、[冻结 23 项输入](raw/qualification/input-source-manifest.json)。
- [只读独立复核](observed-outcome.json)、[六份 ELF 与 Cargo 原件的身份配对](elf-identities.json)、[云端传输与解包核验](extraction-verification.json)。

## 完整归档与紧凑展开

[完整 native-v3-final.tar.gz](native-v3-final.tar.gz) 为 **4,425,903 字节**，SHA-256：

```text
172e335bac18a189a7c66a31c2db954738e622acac20589a7ca724a2143f2b0a
```

归档含 282 个文件和一份完整 transfer manifest，共 283 个 tar 成员；282 个文件中包含本次生成的只读复核记录，其余为原运行输出和 runtime 原件。全部文件字节合计 25,423,870。每个包含文件的原路径、大小、摘要及 mode 都在 [完整 transfer manifest](raw/transfer-manifest.json)；68 个固定版本分块的记录在 [transport receipt](transport-receipt.json)。

**20 项未传输的大型原件**合计 459,405,863 字节，全部逐项登记原路径、字节数、SHA-256、mode 和排除原因，并保留在 desktop：

- 6 个 Node ELF 和 1 个 standalone ELF；
- 2 份原始 Git index；
- 11 个精确历史来源物化文件。

专用 Cargo target cache 不属于本输出树；六个被实际引用的 Cargo 原件已额外读取并与对应复制 ELF 完整比对。这个归档不是全缓存快照。

完整 Node initialization `result.json`（1,126,866 字节）、`sources.before.json`（574,487 字节）、`sources.after.json`（572,080 字节）和其余原 stdout/stderr/commands 都在 tar 的 `qualification/` 路径。紧凑目录只额外展开关键小原件，不重复提交 25 MB 完整展开树。`input-source-manifest.json` 的原阶段文字仍为封包时的 pending；这是原输入记录，不覆盖随后 V3 的实际终态。

[delivery receipt](delivery-receipt.json) 记录 156 份精确复制文件、合计 4,934,422 字节；新增说明、验证脚本和最终 QA 不计入这个复制数。[打包记录](pack-receipt.json)及 [pack runtime exit](pack-runtime/exit.json)保留归档操作本身的结果，不能把归档操作算成一次原生资格运行。

如需离线核对归档字节和既有结果，可执行 [verify_archive.py](archive-tools/verify_archive.py)。它只读归档和当前目录，不执行仓库测试、不写源码，也不要求 desktop 路径存在。

V1 原始 [FAIL](../native-final-v1/README.md) 与 V2 原始 [CANCELLED](../native-final-v2/README.md) 均保留；V3 成功没有改写两次先前结果。

