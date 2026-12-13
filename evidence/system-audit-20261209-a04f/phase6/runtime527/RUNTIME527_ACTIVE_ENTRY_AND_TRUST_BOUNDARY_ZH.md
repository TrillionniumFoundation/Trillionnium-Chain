# Runtime 5.27：活动安装入口与实际信任边界复核

当前 5.27 候选是隔离组件适配器。两个活动安装入口仍调用旧运行时；V2 安装超时和 V3 传输超时均发生在模型控制之前，原 28 项模型测试实际执行数仍为 **0**。依赖版本已形成静态完整闭包、代码边界经过审阅，不能据此写成迁移已经完成。

## 两个真实入口

| 入口 | 当前真实调用链 | 最小迁移义务 |
| --- | --- | --- |
| `scripts/ci/llm_hosted_once.py` | 第 47 行固定旧 `model-runtime-cpu-requirements.txt`；第 209–213 行校验来源闭包包含旧 `llm_base_material.py`；第 538–542 行安装；第 554 行调用 `llm_runtime_pilot.py run` | 新建明确绑定 5.27 profile / lock / source closure 的 lane；新材料适配器、计划及证据身份均显式选择，不覆写原 campaign 或隐式替换 import |
| `.github/workflows/chain-funded-namespace-observation.yml` | 第 155–157 行新 venv 后安装 Torch 2.9.1+cpu、Transformers 4.57.3、PEFT 0.18.0；第 162 行执行冻结 `evidence/funded-owned-evaluation-20261130-d965/run_original_native.py` | 新增并行版本观察入口与新 runner，使用完整新 hash lock；保留冻结原 runner 的依赖断言与历史输入。不能仅把 workflow 的版本号改为 5.27 再称原观察仍有效 |

`llm_runtime_pilot.py` 的第 584 行 `load_model` 仍从旧模块导入 capture / tokenizer / model loader / bind；第 613 行 `make_contract` 仍读取旧 `loaded_config`。新 `llm_base_material_527_v2.py` 使用独立 `_trnm_base_material_527_v2` 绑定，第 335 行提供自己的 `make_contract`。因此仅安装新锁不会自动获得新行为；须让新 lane 的实际加载与 contract 路径都明确进入新模块，并把该路径加入新的完整来源闭包和入口验收。

以上路径来自只读源码检查，活动入口读取自 `chain-integration`，隔离候选读取自 `chain-dependency-fix`；没有修改活动入口或冻结 evidence。`runtime527-active-entry-source-map.json` 记录实际字节哈希与各自 HEAD，防止把不同源码身份混为同一次运行。

## 新 binding 实际保护什么

适配器把本次捕获的材料、模型配置、tokenizer 语义和实际在内存中的对象关联起来。它显式拒绝 kernels/fusion 配置，要求 eager；除了公开 named_modules，还检查 LlamaAttention 隐藏 `_kernel_funcs` 的 `rotary_pos_emb` wrapper。forward 函数及绑定的 `self`、模块对象身份、参数/缓冲区字节、hooks、子模块及实例 call-route 覆盖都在边界内。tokenizer 不只绑定词表长度或可见字符串，还绑定 AddedToken 属性与完整额外特殊 token 信息。旧 7 项快照义务和新增 13 项边界、8 项 API 探针仍要用真实固定依赖执行。

这些检查针对“可信解释器及预期上游代码中的已加载对象发生变更、材料路径被替换、配置或隐藏调用路由漂移”等组件风险。它们不是对恶意训练节点的远程执行证明：运行 Python 的同一用户可以更改全局函数、解释器、收集器或返回结果；普通对象绑定和 SHA256 摘要不能建立独立观察者、不可伪造执行证明或全局唯一试次消耗。需要额外可信执行边界、可验证计算或独立挑战/审计协议，才能把这一层用于去中心化 PoN 判定。

绑定还会读取全部相关参数/缓冲区字节。对完整模型，该成本随材料大小增长；tiny 控制通过并不测量完整大模型加载、反复重哈希或分布式训练吞吐。不能把候选适配器的边界强化等同于验证成本下降。

## 进入新活动 lane 前仍欠的验证

1. 完成完整 47 payload 字节的 SHA 校验，在真实 CPython 3.12 私有环境安装新 46 wheel 闭包；实测 pip check、精确版本与无 CUDA/HIP。
2. 原 28 个唯一 ID 必须真实执行、0 skip / 0 failure / 0 error，同时完成 14 源和完整缓存终态回读。进程 exit 0 或收集器完成不能替代该条件。
3. 新 lane 同时走新 loader 与新 contract builder，旧命名空间仍拒绝新 binding；实际入口控制应验证不误落回旧模块。
4. 新 source closure、锁、profile、入口和计划全量纳入独立新身份；撤销、预算、一次性消费和失败记录不能因版本迁移失去绑定。
5. 完整模型与新任务的资格、LoRA 工作规模及训练/验证成本实验另行声明。tiny LoRA 的有限梯度、骨干冻结和安全文件回读只验证兼容性，不是原始 230,400 参数训练或旧 campaign 的 qualification。

本复核不把四项 Transformers 高危依赖告警写成已经证明 Chain 共识远程 RCE；可达性仍取决于实际入口、配置、文件来源和调用路径。冻结历史中的旧依赖与当前活动安装路径必须分别描述。
