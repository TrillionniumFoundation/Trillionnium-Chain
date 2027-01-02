# Sparse v2 唯一首次执行包

状态：源码与静态准备完成，科学模块、observer、fixture 和测试尚未执行。此目录 `package_v3` 是生成包第三版；产品仍是冻结的 sparse v2，没有修改 dense v1 或已冻结的 sparse producer/query/reader。

## 主要文件

- FIRST_EXECUTION_SPEC_ZH.md：固定 20 组、预算、真实读回、失败与范围。
- FIRST_EXECUTION_PLAN.json：37 个科学函数观测边界、1 个预算构造器、38 项计数预测和精确加载顺序。
- STATIC_CALL_FORECAST_ZH.md / STATIC_CALL_FORECAST.json：逐组静态预测。
- ROOT_ONCE_SOURCE_FREEZE.json：六项外层原件绑定。
- source/SOURCE_FREEZE.json：48 项科学 capsule 成员绑定。
- pft_direct_probability_sparse_v2_source_05110.zip：原科学源码与 provenance 完整原件。
- run_sparse_probability_once.template.py：466 行原模板。
- run_sparse_probability_once.py：183894 B 自包含一次运行器，仅已 AST 检查，未启动。
- sparse_once_observer.py / sparse_once_bytes.py：完整边界观测与无损大 bytes 池。
- verify_sparse_bytes_pool.py：取回结果后的独立元数据 join，绝不导入科学源。

模板以有界单 zlib 流嵌入原始 bytes；rendered 小于实际 hepta-compute 的 262144 B 源码上限。STATIC_EMBEDDED_IDENTITY_REVIEW.json 记录七项源数据的完整恢复和摘要一致；这不是科学运行。

## 准备与执行边界

prepare_sparse_once.py 只复制和核对已冻结来源，生成 capsule/plan；render_sparse_frozen_runner.py 只核验原件、替换嵌入、检查 AST、执行 create-only 保存。两者的源码随发布包保存，不导入目标源码。

root 完成全量静审后才通过正式运行路由启动已固定的 run_sparse_probability_once.py。固定 run_id、工作目录、STARTED claim 和 artifact 都禁止复用重试。原数据、数值精度、600 秒 provider 墙时和各文件帽不能因运行结果改变。

源码没有安装本地 CPU/RSS 强制限额；报告记录真实 OS 用量。provider 墙时应在正式请求上固定。发生未知终态应查询原请求，不能再次执行。

## 取回后元数据验证

对已取回并按原归档完整解出的工作目录，root 可以运行：

```bash
python verify_sparse_bytes_pool.py --root /absolute/path/to/pft_direct_probability_sparse_v2_05110_once
```

该命令读取原 ledger、所有 capture 与 raw bytes，检查逐个引用和完整字节。它没有模型科学重执行；它本身的 wall/CPU 是后续审查成本，不能写进原科学耗时。

独立 join 通过还需要结合原 provider 回执、完整 ZIP SHA/CRC、来源 pre/post、原测试断言、调用关系和失败账目，才可描述本轮实际完成范围。`qualified_functional_result` 只用于这套固定合成功能用例，不是实际服务消费、HIA/native 或 PoN 计分资格。

## 词表与成本

V=50304 fixture 提供完整合成 ID 映射 bytes；科学入口确实线性读取和验证整个 manifest。字节对象池减少证据中重复保存的内容，重复科学解析和完整 bytes 比较仍各自发生并记账。没有真实 tokenizer 或生成质量结论。

当前没有提交科学请求、没有修改 Git refs，也没有授予经济积分。最终源码及完整包应以不可变 Git 对象和成功的 Library 回执为准；若 Library 配额拒绝，须如实记录，不得写为已保存。
