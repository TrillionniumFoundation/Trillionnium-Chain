# V4 必需补充来源域

原 V3 在实际提交 `5ef164e951072c18cad4d3b1b9756b461e4244cc` 完整读取后以 exit 1 结束，报错 `new source path needs an explicit coverage-version review`。原输出和收据保存在相邻 [V3 输入与失败记录](../provider-v3-source395-v1/README_ZH.md)。旧 2,676 路径域本来没有 protocol manifest，而原 reader 要求它必须既变更、又属于该域；不能修改历史 map 或删必需检查来掩盖矛盾。

V4 使用独立 reader/config/result 名称，并引入 `trnm-pq-provider-supplemental-inputs-v1`。补充集合必须精确等于 `trillionnium/crates/trnm-protocol/Cargo.toml`，与旧域不重叠；基线和当前实际 Git 对象的 mode、blob、SHA-256、完整字节数分别严格相等，并绑定两份完整补充 map。旧 2,676 路径、7 个历史 V1/V2 输入、当前 PQ 覆盖、六项必需 provider 变更、26 个工作区成员、四个直接消费者和原 metadata 对应检查继续有效。

旧 V1/V2/V3 reader、配置和失败原件不替换。AST 对照确认原 Git 读取、lock 图、签名 API、官方归档、metadata argv/cwd/target/原任务字段读取、工作区和消费者检查的函数体不变。新语义只涉及补充域和三个入口/对应函数；其最小差异与原 V3 对照保留。

这次 21 项普通 Python/Git 控制按冻结 reader/test 字节实际通过：13 个保留测试方法体、8 个新增补充域方法。覆盖漏项、额外项、路径别名、重复 JSON key、旧域重叠、基线/当前身份各字段、Git 对象实际缺失、域/commit/tree/map 不匹配和不完整声明。临时 Git fixture 明确不是密码学测试；没有运行漏洞或侧信道复现。控制执行时文件尚未提交，前后 SHA 相等，随后提交必须逐对象对应同一字节。

当前记录是 reader 的已执行普通控制。完整 V4 配置和全集结果将在实际后继源码固定后另行记录，不能由这些控制推断全门 PASS。来源检查通过也只表示所声明的源码、锁图和原目标解析元数据一致；不代表全部依赖代码审计、compiler-unit 特征、真实内存擦除、密码学安全、全链抗量子、真实模型进化或生产发布资格。所有资格继续 HOLD/false/null。
