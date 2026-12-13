# Runtime 5.27 V4：完整依赖获取通过，实际模型控制失败

V4 的依赖获取、精确 CPU 安装和证据完整性已经验证；模型兼容性仍为 **FAIL**。原 28 项全部执行，27 项通过、1 项失败、0 项错误、0 项跳过。这里没有把安装成功、27 项局部通过或证据收集成功转换成模型兼容性通过。

## 一次任务及实际结果

| 阶段 | 原 durable job | 实际结果 |
|---|---|---|
| 准备 | `1a25f37fd11-10ced-2763` | succeeded / 0；两个冻结源与准备身份核对一致 |
| 完整获取 | `1a25f3ac5d1-10ced-27ab` | succeeded / 0；47 个完整 payload，254,272,932 B，49 个无重定向 GET |
| 原地离线模型控制 | `1a25f3ed0b9-10ced-2840` | **failed / 1**；原 28 项为 27 PASS / 1 FAIL / 0 ERROR / 0 SKIP |

获取耗时 65.36139286588877 秒；完整 ZIP 为 254,280,682 B、SHA-256 `0f7bcbef04178a197465ccd2d9cfade5d9d7e1e9a6e162187ad30c017d4c1c33`，留在 ai395，未复制到共享 scratch。所有 47 个 payload 在获取阶段完整哈希核验，离线阶段再次解包核验并在结束时逐个重读核验。取得一次完整包的事实不构成带宽承诺、一般吞吐量或网络 SLA。

原地离线任务使用已有 CPython 3.12.16、实际 cgroup CPU 100000/100000、MemoryMax 2,147,483,648 B、单核 affinity。没有安装解释器。46 个模型依赖全部来自本地完整哈希锁，pip 26.3 引导、安装、`pip check` 和精确版本检查均为真实 exit 0；CUDA/HIP 均为 null。模型任务耗时 37.6012970181182 秒，其中实际测试子步骤耗时 3.927546991035342 秒。任务目录结束前 1,646,178,895 B；磁盘预算是结束时检查，不能表述为实时强制磁盘配额。

原 14 个源在开始、结束均一致；解释器和 libpython 两个完整二进制在开始、结束均一致。没有宣称整个 Python 标准库发行版完成哈希证明，也没有宣称宿主机不可篡改。

## 唯一失败与尚未执行的断言

失败 ID：`test_llm_base_material_527_v2_torch.ActualBaseMaterial527Tests.test_real_bytes_loading_matches_original_path_loader_and_forward`。

实际 stderr 指向该文件第 123 行，`actual_state == reference_state` 的完整 tokenizer 状态对照失败。原失败日志只保存了 unittest 的截断差异，没有保存两份完整状态；不能把截断的 `…er: None, model…` 当成已经确定的完整字段差异。先前将该字段猜为 post_processor 的口头判断已撤回。

该测试中位于状态断言之后的 generation config、所有权重逐项一致性及同路径前向结果对照没有执行，不能由其他 27 个通过项补记为已通过。原七个 snapshot 控制的实际结果是 6/7，13 个对象/隐藏 kernel 边界控制及 8 个 API/LoRA 控制分别为 13/13、8/8。完整分母和失败 ID 来自实际 `tests-summary.json`，不来自测试发现、静态枚举或源码检查。

## 真实调用图揭示的兼容性问题

V2 tiny fixture 声明 GPT2Tokenizer，却用 WordLevel + WhitespaceSplit 且无 decoder。已固定的 Transformers 5.27.0 wheel 源码显示：`tokenization_utils_base.py::_from_pretrained` 调用 `convert_to_native_format`；`tokenization_utils_tokenizers.py` 对有自定义初始化的 GPT2 类提取 vocab/merges/post_processor；`models/gpt2/tokenization_gpt2.py::__init__` 重建 BPE、单 ByteLevel 预分词器和 ByteLevel decoder。显式 `tokenizer_object` 分支则保存捕获的 backend。这个静态因果解释不能改写旧 V4 的失败结果。

进一步只读取得真实固定模型的 tokenizer.json，并核验其完整 2,104,556 B 和 SHA-256 `9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c`。真实模型也使用不能由 GPT2 默认重建完整保持的配置：BPE 的 prefix/suffix 为 null，预分词器为 `Sequence[Digits(individual_digits=true), ByteLevel]`。因此，简单把 tiny fixture 换成默认 GPT2 BPE 会掩盖真实模型的 Digits 语义差异。该读取是独立 metadata job `1a25f4f9415-10ced-2a7a` succeeded / 0，未下载预训练权重，未执行模型；原始来源、返回字节、摘要和抽取结果保存在 `../../tokenizer-source-analysis/`。

下一候选必须使用新 namespace 和新执行身份，明确采用“保留固定 tokenizer 原始语义”的兼容合同，将未适配的 AutoTokenizer 自动重建保留为负控，并使用独立的同字节文件路径参考。完整 decoder、pre_tokenizer、post_processor、特殊 token 状态比较以及全部权重/forward 对照不得删减。新输入不能继承本轮 27 个通过项；必须重新取得新身份的全部实际结果。

## 可复核证据

- `v4-acquisition-evidence.raw.json` 和 `acquisition-verified-result.json`：获取原始记录及独立核验。
- `v4-native-evidence-bundle.json`：原始完整 bundle，1,244,853 B，SHA-256 `083a205b01cb941c841d09b90e08291f94dbf50c6668968b5fed28b3d4d1832b`；30 个文件的原字节、大小和 SHA 均已独立核验。
- `v4-native-complete.stdout`：原 durable job 完整 stdout，76,817 B，SHA-256 `66593386624d34588c0706d4f61b83af28646f2c89fa98792f0ae54ca26fdd70`。
- `v4-native-runtime527-actual-tests.stderr`：12,616 B，SHA-256 `a9334bd9fd4e608902ddf4ebb1e8b1d2bae33ac1b4524aeef0336d321da85806`。
- `verified-result.json` 与 `v4-achieved-components-verified.json`：严格区分完整性/已达成子组件与总体兼容失败；核验程序位于 `../verification/`。

V4 没有执行原 campaign、旧 Kaggle02、完整预训练模型训练或分布式实验；没有迁移两个活动安装入口，没有证明训练效用、独立 custody、去中心化共识、公开奖励资格或完整模型资格。V2 下载失败、V3 传输超时、Kaggle02 未知仍分别保留，不能被本轮依赖获取成功抵销。
