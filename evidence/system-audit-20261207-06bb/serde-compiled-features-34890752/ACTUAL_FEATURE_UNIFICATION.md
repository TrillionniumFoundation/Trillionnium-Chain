# 真实 all-targets 构建中的 serde_json 特性：补充证据

本补充不修改已冻结的供应链与 JSON 兼容性报告。输入是 integration 回收的真实候选 A `34890752f3a6ca87af7b3f571e6143dec72ff093` 编译指纹：`actual-fingerprint-3489.json`，37,291 bytes，SHA-256 `ba3846588c1912d07fab00aceba61fc2b2d09553844cc1dd4f55e8e527eb2cad`。

## 现在已经观察到的事实

实际命令是：

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features
```

该次完整 workspace 编译阶段已经完成。后续测试因过长 TMPDIR 下的 Unix socket 路径失败，原完整 lane 没有通过。不能将编译完成或下述指纹观察改写成整个测试/Clippy gate 的 PASS。

此次只观察到一份 serde_json library fingerprint，位于 `serde_json-664282f90db258cc/lib-serde_json.json`。其中**实际启用**的特性是 `["arbitrary_precision", "default", "std"]`，profile 为 `15657897354478470176`；该原 fingerprint JSON 的 SHA-256 是 `deadc1d836d4565a41ac21d63a947f129c93c6b6fa24efb13073b2ec59a057ed`。

`declared_features` 列出 crate 所有可用特性，其中出现 `raw_value`，不等于实际开启它。该次 `features` 列表没有 `raw_value`。因此不能把 `--all-features` 理解成第三方依赖的每一项特性都被开启；需要读取实际编译单位。

原收据中的 11 项 binary/test/example 指纹均引用同一个 serde_json dependency fingerprint `9543054921857039918`：

| 对象 | 观察种类 |
|---|---|
| `trnm-cell-discovery` | bin 与 test-bin |
| `trnm-cell-adoption` | bin 与 test-bin |
| `trnm-cell` | bin 与 test-bin |
| `trnm-pon-node` | bin 与 test-bin |
| `trnm-worker-agent` | bin 与 test-bin |
| `bep52_interop_observer` | test-example |

最后一项是测试 harness 的编译指纹，不能当作向独立 libtorrent 发起真实对等传输的 CLI 或实验收据。这里也没有据 fingerprint metadata 宣称任何 ELF 已被启动或正式发布。

## 对原 JSON 兼容性结论的影响

这个结果把先前 manifest/Cargo-tree 的特性合并推导推进到真实编译观察：在这条 all-targets/all-features 构建命令中，`arbitrary_precision` 的影响不能只归为某个未构建的开发依赖路径；至少所列实际编译单位共同依赖该 serde_json 配置。

原 149/157 × 两类特性的 43 输入兼容性实验仍必须保留全部差异。特别是任意精度模式下，原始 `-0` 的 Value 处理及部分 `Value -> Value` 十进制表示发生变化。该构建观察不消除混合版本节点对任意合法 JSON 的行为差异，也不能支持“所有合法 JSON 都兼容”的结论。

原实验给出的较窄结论仍成立：所测 43 组旧版规范输出都能被新版按原规范接收；所测原 typed Account/状态/认证响应 preimage 字节一致。旧版原始 `-0` 在要求严格 round-trip byte equality 的状态入口原本就不属于旧 canonical wire bytes，而内存 Value 转 typed Account 的旧容错接受行为可以在新版变为拒绝。任意精度通用 Value 的新版 canonical 接受边界因此仍是升级风险，不能用这些有限一致性观察代替全协议混合版本证明。

实际指纹同样不能证明 raw_value 条件下的旧 advisory 已在项目中可利用，也不能独立证明某个 parser 入口不可达。原供应链审计继续区分“版本命中”“实际 feature/path 可达性”“具体 exploit”。新版 1.0.157 的两个真实锁图修复与官方 index/advisory 复查已有独立材料，本补充没有更改依赖或特性图来制造通过。

## 下一候选的边界

这里所有观察都属于 A `34890752…` 和上述具体构建。修复后的候选 B 应记录自己的原完整 gate、实际 binary/example fingerprint、最终 ELF 身份与执行命令。不得把 A 的指纹当成 B 已经编译或运行的证据。
