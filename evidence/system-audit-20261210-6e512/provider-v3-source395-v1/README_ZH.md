# 原 V3 首次完整来源检查输入

这组输入绑定实际 macOS `3950844bab5c0347de0d456c03476f895a7c266f` / `0d31204f26c7810f06dfc91f52516f773040f7bb`，原任务 `1a260ebdd96-10ced-4fe4`。Cargo metadata 原字节为 699,574 字节、SHA-256 `8337f19f08255d80be44e9aee943ba62edc44dab11d1be5b8106a6a874590a3f`。保留真实绝对 Cargo argv、cwd、目标、原始退出码和任务回执；JSON-pointer adapter 为新增对应记录，原收据未重写。

这里保留已发布 `fc98aad550b2d562f5472cbbfe798156a8fabbe4` 的 V3 reader 原字节，执行结果须另看原命令输出。准备阶段实际读全旧 2,676 个声明路径、7 个历史输入和 267 个 PQ 来源覆盖项。发现旧域没有收录 `trnm-protocol/Cargo.toml`，但原 reader 同时要求六个 provider 变更必须都收录于 reviewed_changes，且全部变更必须属于旧域。因此不允许伪造旧 map、隐去该 manifest 或删掉必需变更门来得到 PASS。

独立 V4 修正必须保留这个原 V3 输入和实际失败，通过新的必需 supplemental-provider-inputs 域显式覆盖真实 protocol manifest；旧 V1/V2 和 2,676 路径不变。新增 config 路径已由原 generator 在核对完整原 1,837 路径和新增 config 后刷新到 source inventory，未执行新增库存内容的 Rust。

这只是来源与解析元数据的对应检查，所有资格保持 HOLD / false / null。macOS 原 native03 的结果归属于原 395 提交；旧 b967 四消费者失败、ROG 原缺失 fixture 失败、早期准备失败均保留，不由本检查转授任何密码学、全链、模型效用或发布资格。
