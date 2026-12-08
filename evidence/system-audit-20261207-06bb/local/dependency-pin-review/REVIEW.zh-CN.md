# 当前依赖 pin 传播的独立只读复核

## 结论

对根审计工作树的本次 **14 文件传播 diff 未发现阻断问题**。这次传播仅将已经选择的 serde_json 更新对应到当前 source map 及其精确 guard 常量；没有改变所审 JSON 中的资格、未知值、预算、参数、历史引用、命名域或 reader 判定流程。本结论不等于升级后的 parser 行为、完整 native 构建、四个完整 guard 或 PQ 定理适用性已经验证。

审查基线是 `a1ec973d8be0927f2ad3ee877074f67cc8e27770`。复核时未执行根工作树的更新脚本，也未编辑其任何文件。独立脚本从 Git 原对象和当前文件分别读取字节，验证传播收据、精确差异及所有派生 hash/size；结果在 `result.json`，完整 14 文件 diff 在 `reviewed-14-file.diff`。

## 已核事实

| 检查 | 实际结果 |
| --- | --- |
| 传播集合 | 恰好 14 个文件，无重复路径；与显式允许集合完全一致。 |
| JSON | 9 文件共 13 个叶值变化。只包含当前 native lock hash、派生 manifest hash/size，以及 QROM current map 的一条 `serde_json_security_20261207` review note。 |
| 未变化值 | 对整个 JSON 做递归结构差异检查；允许集合以外值保持一致，包括 null、qualification、预算、历史及 frozen 引用。没有删除字段或扩大数组。JSON 重复键被独立 parser 拒绝，当前字节也必须等于原风格的规范序列化。 |
| Python | 5 文件共 6 处精确 digest/size 常量变化。将这些新常量反向替换后，全文逐字节等于原 Git 对象，AST 也相同。没有改变条件、异常处理、返回值、reader 调用、参数或接受判定逻辑。 |
| 派生引用 | QROM map 的新 hash/size、root register、proof binding、lifetime map 及所有上层引用均对实际新文件重新计算核对。 |
| 明列 frozen 输入 | `pq-cross-branch-corpus-v1.json`、原 research integration reader/test、`pq_source_reader.py` 四个文件逐字节仍等于 a1ec 和原 frozen hash。它们与更新路径集合互斥。 |
| Native Cargo.lock | 188 个 package；仅 serde_json 的 version 和 checksum 改变，版本 1.0.149 → 1.0.157；该包 dependencies、其他 package records 和整个 lock 的其余结构不变。 |
| Fuzz Cargo.lock | 155 个 package；同样只改变 serde_json 的 version 和 checksum，包边不变。 |
| Fuzz Cargo.toml | 仅 `serde_json = "=1.0.149"` → `"=1.0.157"`，其余全文不变。 |

“reader 判定逻辑未变”不能误解成 reader 接受的字节身份没变：精确 guard 现在允许已经审阅的新 manifest/lock 身份，拒绝旧身份，这是此次重绑的明确目的。它没有把 hash 检查改为可选，也没有赋予新资格。

## 固定身份

- 传播收据 SHA-256：`cf2c01d1c366458291d41b0d2523cf1bb8399f9621cdf9321a7299c4552ac736`。
- 原传播脚本 SHA-256：`f35f63b4921ad4b889f3840163212881d3de64bfb0649dab71114b36f5acdeb3`。
- 原 native lock：`a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`。
- 新 native lock：`ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da`。
- 新 fuzz lock：`00d729611b9d2314630863472321e69c5cb7c7cdde643e4c0901c036d4e25694`。

新增 review note 明确保留 unresolved obligations，并把 feature-dependent parser 行为与 native execution 交给各自的后续证据；没有将旧性能或旧证明的资格转移给新依赖。

## 原拒绝证据及剩余边界

根审计保留的四个 before 记录中，`root-dependency` 与 `joint` 实际报出 native lock source digest mismatch；`qrom` 与 `lifetime` 则先因本地尚未物化的原 evidence/fixture 目录缺失而拒绝。后两者不是观察到 lock guard 的证据，不能合并宣称“四个旧 guard 均因新 lock 拒绝”。完整 host 上的补齐与复验仍是必须单列的 gate。

本审查未运行 parser 对照、安装依赖、构建 native ELF、取得 crates.io 发布者二进制可复现性证明，也没有把“声明 features 未变”等同于“所有 feature 下解析行为未变”。它验证的是已存在的两张 lock 及精确传播 diff，不是整个第三方实现的安全证明。

根 corpus 的后续 current-source 重绑需要单独核对显式 whitelist、frozen entries、历史 blob、资格/null 和 reader 逻辑。当前 14 文件的 PASS 不能自动覆盖那一步，不能作为扩大 whitelist 的理由。
