# V4 已检查 tokenizer 快照：有限完整模型消费记录

本修订已完成一次新六项控制及一次完整模型研究执行。它在每一个原有守卫内部减少重复序列化，并保留全部实际校验边界。完整公开记录及原始/呈现双哈希见 [证据目录](../../../../evidence/tokenizer-checked-snapshot-v4-20261219-8d0f/README.md)。V3、V2 和旧依赖迁移的 41/42 失败记录均保留；普通 Hepta 消费、FinalUse、质量改进和生产资格仍为 false。

## 1. 实际问题与最小实现

原 V3 的 `state()` 连续调用 tokenizer 的 `contract()`、`contract_hash()`、`check()`；三个调用各做完整状态检查。因此，同一个守卫会反复序列化同一 tokenizer。新独立 API `trnm-tokenizer-single-check-snapshot-v1` 在每次调用时只接收精确 `CapturedTokenizerV3` 类型，真实执行一次原 `check()`，保存不可变 contract bytes、原域下的 contract hash 以及实际 state hash。对 contract 的读取每次返回新解码字典，不暴露可变别名。

新 [snapshot 实现](../../../../scripts/llm_tokenizer_checked_snapshot_v1.py) 被 [V4 consumer](../../../../scripts/llm_loaded_decoder_research_v4.py) 真实调用。每个原守卫点重新获取一次快照；快照不能授权未来使用，也不是跨守卫缓存。保持原求值顺序以及所有参数、alias、config、模块/buffer、RoPE、tokenizer 和运行时检查。Python 冻结记录不构成恶意内存隔离；本合同继续要求受信单所有者、没有并发写者或任意方法替换。

成功路径保留 32 个逐 forward 前后轻量守卫、四个请求完整边界、初始及最终完整状态，共 38 次 `state()`。只针对这 38 个点，源码可数出的重复完整 tokenizer 检查由 114 次变成 38 次；构造器和 tokenizer 编码、解码、聊天模板自身的检查没有删除。这是调用结构推导，未声称动态测得了全部底层指令或序列化成本。

## 2. 实际模型与版本身份

本次仍使用同一完整捕获材料、实际 BF16→FP32 权重内容读回、272 个唯一源参数记录、273 个带 tied alias 的命名参数入口，以及 538,060,032 B 实际 FP32 参数。实际 config、已加载 RoPE buffers、其他影响输出的模块/buffer、tokenizer v3 和有限运行时闭包一起进入完整 state；参数 root 不能单独称为完整运行状态。

CPU/eager attention、无 KV cache、单线程、确定性设置和两个固定请求不变。每个请求固定八步，不因 EOS 提前停止；不能把这个研究事件当成普通聊天的 EOS 停止语义。

新 consumer profile 为 `trnm-smollm-full-captured-load-cpu-eager-fp32-fixed8-no-eos-stop-v4`；完整 contract/state 使用新域和新身份。完整 state 增加 `consumer_profile` 与 `tokenizer_snapshot_api_profile`。原参数域及 tokenizer v3 语义域保留，因为对应材料与计算没变。不得删除新身份来强迫新旧整根相等。

[有限记录比较器](../../../../scripts/compare_loaded_decoder_v3_v4_records.py) 先分别重算每个版本自己的 contract/state 根，再明确分开上述两个新身份，比较其余全部 loaded-state、声明和两请求的全部 16 个 logits 哈希及生成 ID。真实结果为 16/16 相等；参数、alias、config/RoPE/buffer、tokenizer 与 runtime 语义也相等。V4 完整 state 为 `360cd5c7952fd64664e8e53c003c9b9a0aa97e858b779485267e433680c5a669`，contract 为 `d0b420cf70cf9aa9c872efe039a00711d47f35048250a5cb2d7969274c649cf4`。它们与 V3 不同是明确版本身份的结果。比较器和独立读回者没有重跑旧模型。

## 3. 真正执行的边界

执行仓库固定为 `868e9f44e5d9894c0d670393d5a91af304cf01f6`；inputs SHA256 固定为 `915fd4248bb77e4f2bc18bf54cb798ec791593cde9466caaf1af4cf188c8ae06`。18 个源码、47 个安装包身份和 40 个关键运行时文件在执行前冻结；这是有限闭包，不是整个解释器、OS 或任意内存的证明。

六个新控制全部通过，0 skip/error/failure，完整 worker wall 为 114.476604067 秒，小于原 120 秒。控制涵盖原读取方法等价、后续 backend 漂移拒绝、返回字典无可变别名、精确类型及子类拒绝、冻结字段、固定编码及完整状态一致。完整模型事件两个请求、16 次 forward、16 个生成 ID，完整 worker wall 为 70.641816977 秒，小于原 180 秒。

CPU 上限分别为 60/120 秒；两事件均保留 AS 8 GiB、单文件 4 MiB、FD 256、core 0，不提高继承有效上限。外部监管从 Popen 之前计时到 worker finally、原结果写出、退出及 reap；两者实际 exit0、没有 timeout，worker 已回收，自有进程组消失。管理传输的 180/240 秒不延长 native 120/180 秒。内部 alarm 可能被 unittest 捕获或在 finally 前取消，所以不能单靠内部 PASS 主张完整墙钟资格。

六控制的 61 行及完整模型的 69 行来源快照前后相等；69 行包含 8 份完整模型材料。仓库 HEAD/tree/index/refs/clean 前后相等。原 14、8、42、82 控制和旧 full pilot 没有重跑，也没有重分类历史失败。

## 4. 成本观察与分母

两个单次事件的原始观察如下；各行是嵌套边界，不能相加。

| 两请求合计边界 | 原 V3 | 新 V4 |
| --- | ---: | ---: |
| 16 次 forward API | 2.739642994 秒 | 2.824072671 秒 |
| 32 个轻量守卫 | 20.182474987 秒 | 8.582972731 秒 |
| 两个完整生成循环 | 22.943570881 秒 | 11.429431578 秒 |
| 四个请求完整状态检查 | 14.835937235 秒 | 13.554348089 秒 |
| 两个完整请求 | 39.568512871 秒 | 26.703959358 秒 |

V4 轻量守卫占生成循环 75.0954%，占完整请求 32.1412%；原 V3 相应为 87.9657% 和 51.0064%。轻量守卫还核配置、别名、buffers 等，不能把整段都归因于 tokenizer。新旧 forward、完整检查等未修改边界也有时间波动；本轮不是交叉随机重复实验，不能把全部差值归于单一改动，不能声称统计或因果加速保证。

V4 全进程 CPU 为 user 59.092455 + system 2.629931 = 61.722386 秒，峰值 RSS 1,665,732,608 B。它包括导入、捕获、构模、完整加载检查、解码和审计记录，不是纯 ML kernel 吞吐；不能按 phase 分摊 CPU/RSS，更不是网络 TPS。

## 5. 公共证据及剩余义务

公开归档 215,606 B / `fa39f397d5d61572d8d2b15520b0d0da8ce214132931190aee37f78f70e66be3`，87 个成员：86 个来源映射与 1 个呈现清单。77 个映射成员保持原字节，9 个只作明确目录/cache 标签替换。两 worker、两 supervisor 的全部普通文件、空目录清单和完整 21 成员冻结输入均在其中；三份管理程序追加 `.txt`。原 result/manifest/root 仍绑定执行时的原字节，没有重写成“公开路径已运行”。四份新研究 Python 源码逐字节等于本次实际使用的源码。冻结契约中的“待执行”文本是原历史输入，本页及 validation 记录随后发生的真实执行。

私有完整 69 成员原包保留；公开包不包含私有调度封套、collector、权重/wheels、Hepta 私码或 owner 配置。发布呈现不是重新执行；复现需要重新绑定实际环境、路径、输入和事件。

本轮闭合了这个独立研究 profile 中重复检查的有限工程与对照义务。普通 Hepta 产品入口接线、真实 loaded-root 与 FinalUse issuer 的权威关系、并发所有权、完整模型 Cell 准入、独立质量评估和分布式吞吐仍需各自验证。所有对应生产资格保持 false。
