# 把 SLURP 的后续暴露加入持久检查

[第二版清单](public_inputs_v2.json)与 [Hepta 新增清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e65787073474576435c4a99f43221fb9a0c3dcd9/research/cell_utility/recheck/extension.json)字节一致。[生成器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e65787073474576435c4a99f43221fb9a0c3dcd9/research/cell_utility/recheck/extension.py)只读取此次隐藏层迁移实验实际使用的两个公开文本文件。保留[原有规则](PUBLIC_INPUTS.md)与 358 个原排除项，包括以前的 25 个资料版本和 114 个电信任务。新配置另排除 SLURP 的 train 和 test 两份完整资料版本，并将两份中读取过的全部 60 种 scenario/action 组合各排除一次，合计 **420**。训练读取 11,514 行，评价读取 2,974 行。即使部分记录没有进入计分集合，也不把这些意图再次当作未见挑战。未收录未读取的其他文件。

只保存文件和公开意图目录项的摘要，无原文、用户标识、逐行标签或训练模型。意图排除按整个意图家族保守处理。改写域名、另存新文件或伪造来源仍可能避开本机检查，无法由摘要推断真实来源。原研究在取得测试文件之前已冻结训练模型，参见 [SLURP 的预案、许可与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3bd0b31a52e9a8478cee7f01c0fcc1bfddc773de/research/cell_utility/gradient_free/hidden_transfer/README.md)。

## 新配置的执行边界

[追加所有者与见证](public_inputs_v2.py)把两份清单、既有来源册和派生配置同时固定到注册、请求和状态。每次推进与冷读均先用原有逻辑验证完整历史，然后核对新增身份在来源、任务、材料及挑战组四种位置的使用。新增排除量进入同一上限而非独立预算。空历史按每次至少四个身份可再容纳至多 32,663 次。这个上界不保证独立样本，也不追加历史试验的预算。旧端点保持可复现，只有使用第二版独立配置才执行这份清单。不能借创建新配置清空一个正在使用的历史。测试只针对新建的临时研究账本，未执行真实迁移。

[测试](test_public_inputs_v2.py)逐一替入 62 个新增项的四种位置，检查新上限和旧来源册拒绝。真实 Rust 进程在固定顺序、无放回随机顺序各推进 6 次。训练与挑战使用新建的合成来源。请求重发不增计数，在写意图后强退的请求按原操作重试，在原生日志导出后强退的请求只核对预期结果。旧版请求、已暴露测试文件及已暴露意图均被拒，逐字节核对拒绝前后的文件树。旧版所有者也不能冷读新配置。最终两组均为 485 个身份，包括 420 个原始排除项、32 个组、32 个来源和 1 个共享资料。没有授信。两次原生执行的[汇总](public_inputs_v2_results.json)完全一致。

使用[既有 Rust 探针构建说明](capacity_v3_owner.md)，在本仓根目录执行。

```bash
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
cmp public_inputs_v2.json "$HEPTA_CI/research/cell_utility/recheck/extension.json"
python3 -B -m unittest test_public_inputs_v2
python3 -B test_public_inputs_v2.py "$PROBE" | cmp - public_inputs_v2_results.json
```
