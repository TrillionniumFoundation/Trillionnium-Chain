# 显式 tokenizer v3 与完整 SmolLM 已加载状态消费研究合同

状态：**新 v3 的 8 项控制与一次完整 SmolLM 加载、两请求各 8 步解码已实际通过，并完成独立原记录核对；普通 Hepta、FinalUse、模型质量和生产资格均仍为 false。** 这是一份新增的公开结果合同。实际执行前冻结的原合同 10,306 B / SHA-256 `ad0b283d047299a96cde3b5a4caaae0a847dad3b9e09532acbbefc6def3ec0c0` 保留在证据包，原件中的“未执行”属于执行前状态。本文件不覆写原合同。现有 `dc704f9f5c0b6e0a27cf0b82e71293456cb406a8` 的 v2 源码、14 项真实通过记录，以及原 Transformers 5.17 的 41 项通过 / 1 项 tokenizer 状态失败均保留原样。

## 1. 新版本的原因和边界

完整固定 SmolLM 材料的 `special_tokens_map.json` 使用 AddedToken 字典，其中缺少 `special` 属性；`tokenizer_config.json` 与完整 tokenizer backend 已包含同一 token 的完整属性和 ID。v2 只允许全属性字典的严格相等，这个真实材料的静态差异需要一个明确的新合同，不能将原 v2 的 tiny 测试成绩推广到完整材料。

v3 的 profile 是 `trnm-captured-backend-gpt2-asserted-special-map-v3`。状态、材料合同和哈希域均使用独立 v3 名称。特殊 token 字典的 `content` 必需；出现的其他属性必须是严格 bool，并与完整已捕获 backend 和声明元数据逐项一致。遗漏的属性仅取自这两个已固定且相互一致的完整表示。未知属性、额外 ID 字段、错误类型、重复 backend 条目、错误 ID、冲突属性或不完整的完整声明均拒绝。不存在从可变路径、HF 版本默认值或 AutoTokenizer 补齐的路径。

GPT2 类名仍只选择已审的 fast wrapper。backend、normalizer、pre-tokenizer、decoder、post-processor、全部 added tokens，以及 wrapper 的 special-token 属性和 ID 均参与实际状态比较。捕获入口重新核对完整 roster；目录入口先调用相同的完整材料捕获再转入相同构造。每次 encode、decode、chat 模板调用前后都序列化并比较完整 tokenizer 状态。这项研究暂不删除这些检查以追求速度。

## 2. 两个独立运行事件

先运行 8 个新针对性控制，要求真实 `testsRun=8`、failures/errors/skips 全为 0，且前后源码、固定环境材料和 Git 状态一致。它们覆盖部分属性与完整属性的一致性、路径与同一捕获材料的状态/编码对照、明确错误元数据的拒绝、v2 严格规则仍成立、v3 域隔离、捕获后的目录变动以及实际 backend 漂移。原 v2 的 14 项文件仅作为保留输入，不重跑、不改变期望；原 42 项、82 项 RoPE 控制和完整 pilot 也不重跑。

只有这 8 项实际通过、结果 SHA 已单独读回后，第二个 runner 才接收该精确结果 SHA，并在同一 `inputs.json` 下执行一次完整材料加载与两个固定解码请求。不存在把原 14 项通过当作新 8 项通过的替代分支。

| 事件 | CPU / wall | AS | 每文件 | FD / core | 范围 |
|---|---:|---:|---:|---:|---|
| 新 8 项 tokenizer 控制 | 60 / 120 秒 | 8 GiB | 4 MiB | 256 / 0 | tiny 完整材料与拒绝控制，不做模型 forward |
| 完整已加载消费者 | 120 / 180 秒 | 8 GiB | 4 MiB | 256 / 0 | 新登记的一次完整加载、两请求各固定 8 步 |

所有有效 rlimit 取请求值和原环境软/硬限制的最小值并记录，不提高原环境有效上限。HeptaRuntime 管理超时分别为 180 / 240 秒，包围 Python 进程的原严格资源限制。超时、OOM、硬终止、接口拒绝或输出不完整均保留原终态和原日志；不自动加预算、换版本、重跑或回退。

## 3. 固定材料与执行环境

模型为 `HuggingFaceTB/SmolLM2-135M-Instruct`，revision 为 `12fd25f77366fa6b3b4b768ec3050bf629380bac`。使用现有本地七份公共材料与原 manifest，不下载或安装任何包。完整权重为 269,060,552 B、SHA256 `5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c`。七成员的逐文件 byte/hash 及额外 manifest 身份均记录在输入清单中。

依赖保持原已安装环境：Torch 2.13.0+cpu、Transformers 5.17.0、Tokenizers 0.23.1、PEFT 0.19.1、Hugging Face Hub 1.5.0、Safetensors 0.8.0、Accelerate 1.15.0、NumPy 1.26.4。原 46 包 lock、原安装回执与 pyvenv 配置均绑定。运行时清单列出 47 个实际 distribution 身份（包括 pip，不能称 47 个锁定依赖），以及 40 份关键实际 Python / native 文件；文件总字节 491,671,898。此清单不构成完整 Python 解释器、操作系统、所有共享库或任意内存的认证。

运行进程使用现有 venv 的 `-I -B` 隔离模式、离线变量、CPU、单线程、eager attention、float32 参数、无 autocast、无 KV cache、确定性算法标志。版本、已选择依赖源码和 native 扩展文件的 byte/hash 在边界重新核验。没有全局 monkeypatch；新接口不改变 Hepta app-server 默认路径或旧运行时函数。

## 4. 真正的材料到执行调用关系

`base.capture` 从一个已打开的目录描述符读取完整七成员和 manifest；同一份不可变 `BaseMaterial` 同时供给 `tokenizer_v3.from_material` 与原 `base.model_from_material`。模型加载器使用捕获的配置和 safetensors bytes，不在 hash 后按模型路径重新打开权重，也不调用按路径的 AutoTokenizer。

新研究消费者随后读取实际模型参数、实际 config、模块状态、注册 buffers、实际 tokenizer 和选定运行时文件，建立 `LoadedDecoderV3`，由其受检查的 `decode` 方法执行实际 forward。接口由 runner 真正调用；只添加一个未使用的 helper 不满足本合同。

源模型固定 30 层、hidden 576、intermediate 1536、9 个 query heads、3 个 KV heads、head dimension 64、49,152 vocab、8,192 context、SiLU。完整源 inventory 为 272 个张量、134,515,008 个参数元素。每一个实际参数都与同一捕获 BF16 tensor 独立转换到 FP32 后的形状、dtype、字节 SHA 比较；缺失、额外或不相等均拒绝。

参数 root 只代表这 272 个已加载参数的实际字节。完整研究状态还分别绑定：实际 config 和 generation config；模块类名、eval、hooks、影响输出的显式标量；全部已登记 buffers；tokenizer v3 完整状态；dtype/device、实际 alias 关系和选择的运行时 closure。不能把参数 root 单独命名为完整运行状态。

`lm_head.weight` 与 embedding 的 tied 关系通过实际 Parameter 对象身份、storage 身份、offset 和 stride 核验，不依赖名称去重。全部其他参数的对象组和 storage view 记录并拒绝未声明的重叠。私有地址仅作进程内比较，不输出为公共身份。参数 version、对象和存储关系在每次 forward 两侧核验，完整参数 bytes 在请求边界及最终边界重新计算。

实际 RoPE 的 `inv_freq` 和 `original_inv_freq` 均必须存在，float32、长度 32、两者完全一致，default theta 100000、scaling 1、max sequence 8192。与独立 float64 公式转 float32 的参考比较使用预先声明的 rtol=2e-6、atol=1e-12，并记录实际最大误差。它是已固定数学 profile 的浮点比较，不修改原 RoPE 控制或覆盖所有模型架构。

## 5. 明确的解码规则与计数

固定两个请求：原始前缀 `The capital of France is`；以及 user 内容 `Say one short greeting.`，后者使用已捕获的 chat template 加 generation prompt。每个最终 prompt 必须在 1–128 tokens 范围内。

本事件采用与原 pilot 相同的**固定 8 步、不因 EOS 提前结束**规则。每次取最后位置 logits 的 greedy argmax，重新传入完整 token 前缀，显式 position IDs、全 1 attention mask、`use_cache=False`、`past_key_values=None`、`logits_to_keep=1`。即使出现 token 2，也记录后继续到第 8 步。每个请求实际必须为 8 个输出 token / 8 次 forward，总共 16 / 16；记录每步 logits byte/hash、生成 ID、EOS 位置和 `fixed_eight_steps_no_eos_stop` 终止原因。

这不是普通 chat 的 EOS 停止语义，也不是生产生成接口的吞吐协议。decode 时保留 special tokens，避免用文本清理掩盖模型输出。输入预先固定，不根据输出更换提示、选 seed、追加样本或调整成功条件。本事件检查加载与执行身份闭环，不评价内容是否正确，不把格式变为 yes 当作学习质量改善。

## 6. 时间与成本口径

分别记录完整材料捕获和 hash 校验、tokenizer 构造（包括重复完整 roster hash）、构模和权重加载、eval/freeze、实际已加载状态清点、每次请求的模板/编码/解码、每次 forward API、logits 取值/有限值校验/argmax/hash、每次状态检查及最终完整清点的 wall 时间。forward API 段仍含 mask 创建和框架派发；不能称纯数学 kernel。

每个循环的总时间包含轻状态检查、tensor 准备和 logits hash；不含边界完整参数/文件 hash、prompt 编码和最终文本 decode。请求整体时间包含全部这些成本。tokenizer 每操作的完整 backend 序列化成本不隐藏。后续若研究安全缓存，需要另立所有权和失效合同，不能用本次未实现的缓存假设扣掉开销。

runner 仅用 Linux `RUSAGE_SELF` 记录该隔离进程从启动以来的累计 user/system CPU 和 peak RSS，包含导入、审计、捕获、加载与推理；Git/preflight 子进程 CPU/RSS 另列。峰值不相加，也不摊分到各 phase。原始 stdout/stderr 通过文件描述符保存，phase journal 分阶段 fsync；意图文件、部分观察或仅存在的 JSON 不能当作通过。

## 7. 成功出口和仍未解决的边界

成功必须同时满足：新 8 控制真实无跳过通过；完整两请求各固定 8 次实际 forward；源码/环境/材料与 Git HEAD、tree、index、refs、clean 前后相同；参数、config、buffer、tokenizer 及声明运行时状态前后相同；所有原严格预算满足；完整成功结果和权威进程 exit 0 可读回。

这仍是受控、单所有者、可信本地 Python 进程的有限研究。它不是并发恶意进程的内存沙盒、任意方法替换的证明、密码学认证、链上 Cell selection/admission、FinalUse issuer、Hepta 普通产品集成、分布式共识证明、模型质量提升或生产资格。所有这些资格保持 false。源树、锁、旧失败与旧 v2 命名空间不改，任何后续迁移都必须另行列明并验证。

公开源码的格式说明：tokenizer 与完整 consumer 仍为真实执行的原字节；测试文件仅删除末尾一个多余换行，以满足原 Git whitespace gate。完整 AST（含原行列位置）一致，原 12,267 B 测试仍原样保留在 frozen-input 归档；格式后版本未另行执行，不能称为原 native 字节。两版本身份及首次 gate 拒绝记于公开 VALIDATION.json，未改变任何测试期望或门槛。
