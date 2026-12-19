# 隔离 CPU successor 研究候选：Transformers 5.17 / Torch 2.13

## 状态与使用边界

这是 2026-12-19 的隔离兼容性研究材料。默认运行 profile、生产部署、主仓库 loader 和原 42 项测试均未修改。本候选的唯一应用源码改动是 `architecture()` 对明确完整的默认 RoPE 表示作规范化；它以提交 `81ebfd0edda1668a5bf80860e650b15ac3c1f05f` 的源码为基础。后续已发布的 docs/evidence 提交没有替换本材料记录的原执行来源。

**迁移尚未通过。** 原完整 42 项控制在两个真实尝试中分别为 35 PASS + 7 setUp ERROR，以及 41 PASS + 1 FAIL。后一差异已经定位为 Transformers 5.17 对原微型 tokenizer fixture 的路径构造语义变化。82 个新增默认 RoPE 等价/拒绝控制和同一完整固定 SmolLM 的组件验收通过，均不能替代原 42 项全通过或完整 pilot。

所有 production、普通 consumer、完整 pilot、独立/前瞻评价、公开奖励、全链和量子工作安全资格保持 false。此包没有模型文件、wheels、凭据、账号/调度收据、第三方完整源码或完整公告正文。

## 原生执行结果

| 尝试 | 不变的原 42 项控制 | 实际模型与边界检查 | 终态 |
|---|---|---|---|
| 原源码 + 新依赖 | 35 PASS；7 个 base 测试在 setUp 的旧 RoPE 配置检查失败，测试体未执行 | 真正的 2 层随机初始化 Llama：1792 个 PEFT 可训练参数、梯度/优化一步、冻结 backbone、safe 重载与精确 logits；同固定完整 SmolLM：230400 个 PEFT 参数、真实一步训练与精确重载 | 总 runner rc1；不能记为 42 PASS |
| 仅默认 RoPE 规范化候选 | 41 PASS；1 个完整 tokenizer backend 相等断言失败 | 新增 82 个有限配置控制全部 PASS；同固定完整 SmolLM 再次通过，增加实际 LlamaConfig 转换后的 canonical architecture 相等检查 | 总 runner rc1；不能记为迁移完成 |

两次 SmolLM 组件命令分别约 30.8002 s 与 29.7455 s。这些是两个不同源码输入下的完整组件调用时间，不是网络吞吐、模型质量提升、跨机器性能比较或最快算法证据。完整模型固定为 HuggingFaceTB/SmolLM2-135M-Instruct，revision `12fd25f77366fa6b3b4b768ec3050bf629380bac`，269060552 字节 safetensors 的 SHA-256 为 `5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c`。其余六个模型材料的完整 size/hash 在两次模型结果中保留。

原 42 项测试的四份源码分别包含 7、12、10、13 个方法，原字节和期待值全部保持。先前失败、后续失败、模型组件通过和有限配置通过分别存档，没有以运行次数叠加方法总数。

## 唯一源码候选的含义

`candidate/runtime-source.patch.gz` 完整封装原 3611 字节 patch，解压后的 SHA-256 仍为 `b82c8a66f8c62c1e2ad229884d21ec0d714728cc56d85fd96c34de769abced4a`；压缩文件为 1184 字节，SHA-256 `3d631c23a3de3c36a50383b707359771d785d623eaa05b687ade38f54b70b8e7`。包装不删除空上下文行或改变 patch 语义。该 patch 只替换原 runtime 的 `architecture()`。旧格式要求 `rope_theta` 与 `rope_scaling=None` 完整存在；现代格式要求 `rope_parameters` 恰为 `rope_type=default` 与 `rope_theta` 两键。混合形式必须完全一致；缺项、冲突、缩放、逐层及额外字段拒绝。theta 拒绝 bool、字符串、非有限或非正值；显式 head_dim 必须等于原 hidden/head 商；顶层 partial_rotary_factor 扩展被保守拒绝。原 canonical 返回结构和其他检查保持。

原 runtime SHA-256：`13e4c11d51931d902483372a9a05c7180333893202ecb1d663d57a83111eccc7`。
候选 runtime：127781 字节，SHA-256 `1d8fdec7b917885f56bae8178789a7feeab24525f040951f47b13167b3b34794`。
完整 18 文件来源与不变测试 roster 在 `candidate/source-manifest.json`；该文件的“未执行”标记是创建源码投影当时的记录，后续实际执行由独立 attempt 结果证明。

## tokenizer 差异与不可混淆的条件结论

两边使用同一原测试生成的 WordLevel + WhitespaceSplit fixture，并声明 GPT2Tokenizer。官方 5.17 wheel 的 GPT2Tokenizer 具有自己的 BPE 构造器；路径加载先提取词表，再由该构造器重建 BPE/ByteLevel。显式 tokenizer_object 构造保留捕获 backend。

真实结构化比较有 14 个字段差异，集中于 model、pre_tokenizer 和 decoder。added_tokens 的完整属性、normalizer、post_processor、padding、truncation、template 与其他已记录 tokenizer 状态相同。原路径对 `alpha beta gamma alpha` 的编码为 `[]`，捕获字节构造为 `[3,4,5,3]`。两个完整 backend 和状态序列化都被保留；构造捕获 tokenizer 时，源文件重新打开守卫没有观察到访问。

因此，在这份固定官方依赖、同一 fixture、普通无副作用加载路径及两个不变测试的前提下，**仅修改捕获侧使其等于路径侧，会破坏另一个原测试要求的 `[3,4]` 编码语义**。不能靠删除 backend 比较、修改 fixture、按测试调用区别处理、全局 monkeypatch 或把错误 BPE 重建带入封闭 loader 来制造 42 PASS。

这属于旧微型 fixture 跨主版本的兼容失败；真实固定 SmolLM 组件通过仍只覆盖它已执行的冻结材料、加载、LoRA、一步训练、backbone 不变与重载断言，未证明其整个路径加载行为与其他版本完全等价，也没有证明完整 pilot。

## 依赖与安全范围

新隔离 lock 固定 46 个运行包，实际安装为这 46 项加既有 bootstrap pip 24.0。Torch 为官方 CPU `2.13.0+cpu`，Transformers 5.17.0、PEFT 0.19.1。完整 wheel hash lock、安装收据和 72 条激活依赖约束的验证结果保留。Torch 2.13 是按已核公告范围选择的精确后继，不声称“最新版”。

先前 Torch 2.9.1 successor 在安装前遇到官方 advisory 检查，保留 ADVISORY_REVIEW_REQUIRED，未安装也未绕过。新闭包在查询时未发现该提供方针对精确版本列出的未撤回记录；这不等于全局无风险。global advisory API 覆盖不完整仍为 false。CVE-2026-4538 的数据库仅给出 last_affected，没有 fixed 事件，相关 PR 未合并；超出数据库范围不等于已证明上游修复，`CVE_2026_4538_upstream_fix_verified=false` 保留。

本次四项 Transformers 高等级修复来源：

- [GHSA-x9r9-c232-4q39](https://github.com/advisories/GHSA-x9r9-c232-4q39)：custom generation；first_patched 为 null，不宣称 Dependabot 自动消除。实际修复 [PR 48620](https://github.com/huggingface/transformers/pull/48620) 的合并 commit 为 `cbc1651a032b923da7f4b44b3d0e6f68e6ba6b55`，已核为目标 v5.17.0 的祖先。
- [GHSA-xrqw-3rrv-vx5w](https://github.com/advisories/GHSA-xrqw-3rrv-vx5w)：chat template 保存；公告修复下限 5.10.0。
- [GHSA-fgcw-684q-jj6r](https://github.com/advisories/GHSA-fgcw-684q-jj6r)：LightGlue 配置；公告修复下限 5.5.0。
- [GHSA-29pf-2h5f-8g72](https://github.com/advisories/GHSA-29pf-2h5f-8g72)：配置/attention kernel；公告修复下限 5.3.0。

范围命中、加载路径可达性和实际可利用性分别判断；本研究没有运行漏洞复现或攻击。

## 完整 pilot 的剩余 gate

原完整入口是 `scripts/llm_runtime_pilot.py run`。GitHub hosted wrapper 还绑定原旧 lock、精确 clean Git source/intent 与一次性登记；本隔离候选不能冒称通过该 hosted 入口。

普通本地 pilot 可以保持原业务规则，但准备期间仍须完成其完整源码闭包、隔离后继 profile 绑定、新本地一次性 trial ledger、计划冻结和环境能力核查。CLI 解析本身导入 parent-step v2 分支；现有 18 文件组件投影不是完整 CLI 闭包。保守静态图为 27 个本地生产 Python 模块，598676 个原始字节；其中部分仅用于未选择的条件分支。必须按真实固定 Git blob 物化所需来源，不能只补两个最明显的模块。

原计划是 12 个受监督阶段：两个 loader、五个角色的 train 和五个角色的 evaluate。三种实际训练角色各 10 步，其余两个角色零训练；完整真实 artifact roster 在评价前冻结。训练每阶段上限 1800 s / 16 GiB，其他阶段 600 s / 8 GiB；总阶段上界为 13200 s。保持 strict-v1 的 wait4/pidfd 所有权、实际 CPU/RSS 观测、失败留存和原 receipt/assessment 断言。必须用单独 ledger 固定一次尝试并在不确定终态时 reconcile，不能通过新目录或新 ledger 恢复已消费的尝试。

完整 pilot 尚未执行。即使完成，其原终态也是 complete-unqualified：不能据同一操作者的公开固定任务授予独立性、前瞻性、FinalUse、原子进化或公开奖励资格。任何进一步兼容性源码或依赖变更都需要新显式来源与重新验收。

## 文件完整性与公开呈现

`PUBLIC_MANIFEST.json` 逐文件给出公开版本的长度与 SHA-256，并同时记录对应原件的长度/SHA-256及变换方式。源码 patch 以完整 gzip 封装保留原字节，无私人路径的来源 manifest 与微型 backend 按原字节公开；执行日志、结果和 harness 中的操作者绝对目录统一替换成 `/audit/trnm-system-audit`，不删除失败、不改变数值、方法或接受断言。

后继 lock 也属于目录替换呈现：Torch 的 原操作者目录的本地 file 定位 URI 改为 `file:///audit/...`，原 lock SHA-256 为 `3075a2399629b935016c167d840cd2d68ebd6616375e58814a030723c8c93334`，公开呈现 SHA-256 为 `c32704f10ceb74d9f1d19fc848aa9e4d7c1d1c0cbcd9b5f0bec5fa7904365ba6`。所有包版本与 wheel hash 未变；公开 lock 未用于安装。新的复现实验须先落实对应材料布局、固定新 lock 与 harness 的 hash 绑定，作为新的有记录尝试执行。

带目录替换的文件是明确标识的公开呈现，不能声称与原件字节相同。原始 native 收据和运行脚本继续在私有证据中按原 hash 保留。完整 harness 正文以 `.py.txt` 保存以供审计，包含原来的 SHA 门槛；公开呈现未执行，不能直接继承原脚本的执行 hash。要进行新的可复现实验，须先固定新路径布局、来源 manifest 和 harness 间的 hash 绑定，再作为新的有记录尝试执行；不能直接删 guard。

此候选仅进入独立研究目录，不修改默认 lock 或生产 loader。
