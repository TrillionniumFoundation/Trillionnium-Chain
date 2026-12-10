# V4 完整来源对应检查：真实 33e8 元数据输入

本目录固定 V4 完整检查的原始输入。来源先保留 macOS 原 V3 全集失败提交 5ef、随后独立 V4 reader 提交 6cbee，再正常 merge 实际 fuzz 锁后继 `33e8a7256f54328c8bb764d3fa09f75bf52fa3a9`，不重写这些执行或提交身份。检查结果必须引用其实际完整运行的 stdout/退出码，不从普通控制或本说明推断。

原 metadata 来自配置的 Mac、原任务 `1a261092c92-10ced-51b8`，实际 Git tree `7fda444731acb216d71e1e765083dc3a3655cb67`。绝对 Cargo 可执行文件为 `1.95.0-aarch64-apple-darwin/bin/cargo`，记录完整 locked/offline/manifest-path/format-version/filter-platform 参数及真实 cwd。原 stdout 为 702,210 字节，SHA-256 `8e5a0522559cf620bb8eb13384a08a02959e7cfd9bb9e3d8e2f0e5f7bf6d2d11`；gzip 保留原字节，不重新生成 JSON。132 个 package/resolve node、26 个成员和 28 个 manifest/lock 输入逐项对应。原任务终态 exit 0、完整且持久，metadata 命令 exit 0；该任务没有执行 fuzz 或新 native 测试。

JSON-pointer adapter 是新增索引，仅逐字段引用原 command/source/terminal JSON 的实际文件 SHA 和精确位置。它不是重写后的执行收据；原始文件、h 读取包及二进制获取回执都保留。

V4 的 native lock 检查遍历完整 188 项与全部边，目标过滤元数据只需其真实的 132 节点，不把过滤掉的依赖从完整 lock 中删除。独立 fuzz lock 的完整内容也属于原 2,676 路径域；root 的真实 resolver/两图执行结果单独保存。V4 自身只核对该 fuzz lock 的来源字节，不假装它又运行了 fuzz 图解析或程序。

[补充域协议](../provider-v4-supplemental-v1/SUPPLEMENTAL_DOMAIN_CONTRACT_ZH.md) 保留旧 2,676 路径和 7 个 V1/V2 输入，另严格增加唯一 protocol manifest。六项 required provider 变更、完整 PQ 来源覆盖、四直接消费者和全部 26 成员检查保留。原 V3 reader/config 和 [真实失败](../provider-v3-source395-v1/README_ZH.md) 没有改写；21 项 V4 普通控制属于其冻结 reader/test 字节。

新增 V4 config 的 inventory 先核完整原 1,838 个 Git 对象及实际物化集合，再加入一个新 config 路径，调用原 generator，保存 check-1/refresh-0/check-0 的完整序列。没有在稀疏子集上删除既有路径，也没有执行新增 inventory 内容的 Rust。

所有资格仍为 HOLD/false/null。来源对应不能给出全部依赖源码审计、完整 compiler-unit 特征、内存清零或侧信道结论；不能恢复旧证明 profile、全链抗量子或生产资格。原 395 的 macOS/Linux ordinary native 成功只归属于其原任务；b967 和旧 ROG native01 失败保留。后续发布树若更改声明域内容，必须独立审阅并运行对应检查，不能继承本次结果。
