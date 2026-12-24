# G4 bridge 与取消／关闭容量准入：源码及实际资格

本增量以 `7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f` 为父源码，发布八个已实际测试的 Python／文档文件。原 native checkpoint owner 与 672 字节 checkpoint 格式保持原样。设计、范围和条件见 [CHECKPOINT_COMPLETION.md](../CHECKPOINT_COMPLETION.md)。

## 实际结果

同一次 native gate（desktop job `1a29e20699c-d253-aecf`）完成 **69/69**，无跳过、失败或错误，exit 0。原 unittest 用时 20.783 秒，外层 21.023335687816143 秒。13 个执行输入与原 native binary 在运行前后保持相同。此次是功能状态机资格，测试评价分数与成本来自合成夹具，模型训练、实际付款和新 Rust 构建均为零。

- [RESULT.json](RESULT.json) 是实际 gate 原件。
- [stderr.log](stderr.log) 保留全部 69 项 case 与原 unittest 结尾。
- [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 固定八个文件的原／新身份和模式。
- [INSTALL_VERIFICATION.json](INSTALL_VERIFICATION.json) 记录在父 owner 投影上实际应用补丁及逐文件核对。它不是完整仓库构建。
- [ROOT_PUBLICATION_PREFLIGHT.json](ROOT_PUBLICATION_PREFLIGHT.json) 保存本次发布前原仓库 preflight 的实际运行；`--dev`、26 packages、exit 0。此运行不等于完整 Cargo／Clippy 资格。

## 能保证的路径

对本实现新准入的状态，主操作 CAS 前已持久化其确定的取消 pending trial／关闭 study 路径。只有在对象集合完好、原 CAS 和 fsync 可用的条件下，这条路径不再新增对象文件或字节。请求精确重试、并发 CAS、冷恢复、主 CAS 前后中断、丢失 ACK、真实 orphan 与临时硬链接都在实际 gate 中覆盖。未获增强准入的历史状态缺失完整路径时显式拒绝。

任意未来 finish 的完整评价内容、物理磁盘／journal 可用性、长期全请求历史的二次增长仍需独立处理。预物化增加前置存储成本，不据此主张吞吐提升或配额扩大。Hepta 侧相邻 Rust bridge 的完整集成门槛仍未通过，本次 Chain 功能资格不能代替它。

## 完整重建资料

原完整归档 [CHAIN_G4_BRIDGE_AND_COMPLETION_20261221_V1.tar.gz](CHAIN_G4_BRIDGE_AND_COMPLETION_20261221_V1.tar.gz) 为 **396,662 字节**，SHA256 `63dd86f1f0c89f1536ed423d3fc8c11f62024af0b5d26434181b9d0ebd2ac423`，包含 70 个 regular members。内含八路径完整源码、`INSTALL.patch`、全部 13 个执行输入、原 56／15 项 bridge 历史、候选两版、首次 preflight 与启动拒绝，以及实际 69 项 gate 和 H 权威回执。归档保留失败历史；解包后按其 `README.md` 和成员清单核验。

该提交只增加功能修复及其证据，不合并 main、不修改 workflow、不修改链上支付／签名或恢复保管人的权限。
