# 真实 SmolLM2 / CTS1 功能候选（2026-12-19）

固定基线 7d056719c2e906337c65ff17c8c95619ab7cf297；四份 Rust example 保持实际编译字节。公开模型 HuggingFaceTB/SmolLM2-135M-Instruct 固定 revision 12fd25f77366fa6b3b4b768ec3050bf629380bac，Apache-2.0，134,515,008 参数 / 272 张量。没有训练或修改权重。

本轮完成：AI 两个独立 partial source 到新 CAS/CTS1/真实推理；原 publisher 退出后从 TCA3 restored.sqlite 完整副本到另一新 CAS/真实推理；同一完整副本经任务 loopback SSH 的 AI→Mac→desktop 中继，到实际第二模型宿主完成获取与推理。每次完整获取 11 members / 75 chunk references / 271,196,787 payload bytes。另有独立 CPU reference。四次运行均为相同 4 个 prompt、每例 8 次 full-prefix forward，共 128 forward，不能当作 128 个独立评估任务。

跨宿主比较通过：7/7 文件、4/4 prompt/input、32/32 生成 token ID 一致；196,608 首步 FP32 logit，maxabs=5.626678466796875e-05，预设 atol=.002 / rtol=.0002，零非有限值与零越界。比较函数独立读原字节和数值；推理实现相同。无需再运行推理即可核对本包与完整原档。

desktop 原生总时长 88.810389511 s，获取 40.643590136 s；后续阶段与嵌套 child 的完整计量保留在原回执，不能相加重算。应用 CAS 初始为空，未清空系统 page cache。source/consumer 各为 100% CPU、3 GiB cgroup、nice 10；desktop peak 1,884,545,024 B。HeptaRuntime source/consumer/relay 三个 job 均 succeeded/exit 0；两条 -O exit 请求返回 0、两个任务 socket 已移除。原 -N master 客户端退出码为 255，日志 Exit status -1，原样保留。

with_local Rust 借用覆盖私有导出与整个同步有界推理子进程。实际 persistent runtime-use lease、GC、Hepta FinalUse、独立运营者、公网、CUDA、质量收益资格均为 false。Python 安装是外部前提，三个环境声明文件不是完整 Python 环境。TCA3 生命周期二源及其原证据由根候选独立合入。既有 requester 使用 window 16 / max peers 2；本包封存原运行，后继 readiness 候选另行绑定来源。

context tokenizer a1883207efeacecee399f4dc699d2b547eb2d6ddb7500522933ed76c1521fb93 是 tokenizer.json、tokenizer_config.json、special_tokens_map.json 的文件名/sha256/byte_length canonical 索引经既有格式得到的身份；9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c 是 tokenizer.json 单文件 SHA。行为声明另有约束。原冻结输入未改。

raw-observations.tar.gz 与 compact-manifest.json 保留原始正常和失败输出及逐文件身份，并列出精简包省略项。完整原档含四次原始 FP32、原生 executable、源/锁、准备/构建/安装/传输/比较/关闭及失败尝试；大权重和 SQLite/arena 仍留在原宿主。完整档 SHA256：10a2d4f5d803edbbd66241fd126c66d4fd4bbd328a37ac4008e7da99a9a911a8，11,092,245 bytes。完整档固定路径与原 host 子档身份都在清单。

本包没有执行完整 CI 或发布，不更新历史来源。原 archive v2 的 historical execution 仍 unknown；future fence、当前 unit quiescence 与旧输出不存在的观察均保留，没有重放。

## Frozen worker packaging (v2)

The original worker and comparison scripts are preserved byte for byte as worker/smollm_pinned_inference_v2.py.gz and worker/compare_realmodel_outputs.py.gz. Decode them into a new private task directory and verify decoded size and SHA256 against ../realmodel-integration-20261219-cf8c/packaging-v2.json before use. Trailing newlines, historical compact manifests, raw archives and actual runtime inputs are unchanged. The original whitespace failure is retained; the complete staged whitespace check excludes no path.
