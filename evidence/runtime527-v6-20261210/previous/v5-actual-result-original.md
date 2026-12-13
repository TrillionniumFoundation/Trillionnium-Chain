# Transformers 5.27 V5：实际失败与已闭合组件

## 结论

这次是新的 V3 tokenizer 语义合同、固定 46 个 CPU wheel 和 32 项测试的一次真实离线执行。原任务 `1a25f64ee9a-10ced-2cbe` 的 authoritative terminal 为 **failed / exit 1**；不是超时、取消或未知。32 项测试中 **8 项 API 控制通过，24 项在共有 setUp 出错，0 个 assertion failure，0 skip**。V3 adapter 的这 24 个测试主体没有进入，因此没有实际模型兼容性通过结论。

原幂等键 `chain-a04f-runtime527-v5-offline-ai395-01`、原目录、源码和失败结果保留。本文件没有重跑或修订原试次。新候选 V6 属于另一份待审输入，不能覆盖这里的失败，也不能沿用这里的 8 个通过数作为新试次结果。

## 原始身份与实际环境

| 项目 | 实测 / 冻结值 |
| --- | --- |
| 主机与解释器 | ai395 已有 CPython 3.12.16，固定解释器及 libpython 两个完整 SHA |
| 执行源码 | `run_runtime527_cpu312_offline_v5_once.py`，29,987 B，SHA256 `2801a571db5ded804d4daa090ffeaf6c636f2e82ac4ea448da782ae1a43092bb` |
| 14 源胶囊 | 387,918 B，SHA256 `2dccd84ef5667b66995877b92a060244c9079b2d49b4fc86a6be3cc83bb4758e` |
| 完整离线缓存 | 47 payload；ZIP 254,280,682 B，SHA256 `0f7bcbef04178a197465ccd2d9cfade5d9d7e1e9a6e162187ad30c017d4c1c33` |
| 实际 cgroup | `cpu.max=100000 100000`，`memory.max=2147483648`，CPU affinity `[0]` |
| 运行总耗时 | 25.781750643160194 秒 |
| bundle 写入前私有目录字节 | 1,646,220,386 B；这是结束检查，不是内核磁盘配额 |
| 原始证据 bundle | 1,398,588 B，SHA256 `df3da01b20f90c7873c8a5718770df00c31a6c0113bd09ea87d3b24df8450bc9` |
| 完整外层 stdout | 101,927 B，SHA256 `2b9e943cbcda238cc18d46822d4d9c6d4393778cba49306374cce64390f4f17f` |

两种完整证据均已从原身份收齐。bundle 的 30 个内部原始文件分别解码并核对完整 SHA；stdout 通过 7 个互相连续的 lossless hex byte cursor 读回，覆盖 authoritative terminal 声明的全部 101,927 B，无截断。内部测试 stderr 的完整 31,819 B 和 JSON 中每个完整 traceback 均保留。

## 通过项与未执行项分开

`v5-achieved-components-verified.json` 的独立读回验证给出：46 个精确 CPU wheel 正常安装、pip check 通过；实际 pip report 为固定本地 wheel URI 与完整 SHA；开始和结束的 47 个缓存 payload、14 个输入源以及两个解释器二进制都一致。测试名集合与冻结的 32 项精确匹配。

| 测试组 | 原分母 | 实际通过 | setUp ERROR | 真实主体进入 |
| --- | ---: | ---: | ---: | --- |
| 原 snapshot 义务 | 7 | 0 | 7 | 否 |
| 新运行时对象 / kernel / RoPE / 权重边界 | 13 | 0 | 13 | 否 |
| 独立 API 迁移探针 | 8 | 8 | 0 | 是 |
| 新 tokenizer 语义控制 | 4 | 0 | 4 | 否 |
| 合计 | 32 | 8 | 24 | 仅 8 项 API 探针 |

记录完整性验证通过只表示这些原始结果及组件检查自洽。它不把 failed 原任务变为 PASS，不证明 24 个主体中的隐藏 kernel、同函数异 self、全部权重及 forward、完整 tokenizer 状态等断言已执行。

## 准确根因和最小修复方向

24 个 traceback 都在 `tiny_material()` 的 `models.BPE(...)` 构造中抛出 `TypeError: 'None' is not an instance of 'str'`，位于生产 adapter 加载之前。测试夹具显式传入了 `continuing_subword_prefix=None, end_of_word_suffix=None`。

这不是凭错误字符串猜测：另一次只读官方来源任务 `1a25f6a839f-10ced-2d5e` 读取 PyPI tokenizers 0.23.3 元数据及其 SHA 固定源码包。源码包 385,286 B，SHA256 `cded33237c77caeef62944d32aa9a7ef42bdce2b3497e18d137e072a8c4be438`。`bindings/python/src/models.rs` 的这两个关键词直接提取 Rust String；`tokenizers/src/models/bpe/model.rs` 的 BpeBuilder 缺省值分别是 None。相邻 dropout / unk_token 是 Option 提取，不能因此一并删除或改值。

因此新候选仅省略这两个显式关键词，让原库采用既有 None 默认值。真实源 JSON 的 null 前后缀合同、生产 V3 完整 backend equality、Digits / ByteLevel 行为、32 个测试方法及全部断言保持。该方向仍须以新身份实际运行后判断；静态官方源码只能支持修复理由。

## 保留的未解决边界

V4 的 27 PASS / 1 FAIL 保留；其自动 GPT2 路径改变真实 pinned tokenizer 语义的发现没有撤销。V5 改为明确保留原字节的兼容合同，但当前夹具错误阻止了该合同的实际模型验证。没有修改旧预注册 campaign、模型权重或原冻结 runner，也没有启动 heldout。

两条活动安装入口和实际 `load_model` / `make_contract` 的新 profile 接入仍待独立实现与验收。即使之后 tiny 控制全部通过，也不能替代完整 135M 权重兼容、训练效用、共识安全、PQ 端到端资格或去中心化证明。原 Kaggle filelock02 和 Colab inventory 的 UNKNOWN 没有重放，本次也不能用来宣称旧 Transformers 4.57 闭包的 filelock-only 全模型兼容已完成。
