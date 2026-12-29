# #1120 候选组合的只读复核

2026-12-29 UTC。**组合后的源码发布仍被阻断。** 局部功能检查和历史证据验证通过。此记录提交到独立研究分支，不更改受约束的候选分支或元数据。

## 检查的实际文件

- 共同基线 660e56ddb933c9a30740599d86ea932d07dc6f5e。候选 #1120 的 b5a8c4b0008c5edbda7e9388089b24716eccae2d 包括 1511 项文件差异。独立修复 e0c6c872cb6df02d8bac149368ddd343f0c365f5 在该候选上改变了 15 项。
- 研究提交 0750f1db755c52c047071fa2d7f10fd63c759df0 相对基线有 251 项文件差异。两侧的 15 项交集有 14 项完全一致。保留修复线的 scripts/ci/report_module_evidence.py，避免丢失候选已有匹配逻辑。其余 236 项包括 234 份研究文件和两个 Rust 文件的测试同步改动。
- 本地 git write-tree 得到 bd469156e7a028235eed0161c3648facf6c6da04，42809 个文件条目。[重建程序](candidate_overlay.py)只读上述四个 Git 对象，独立重建路径、模式及目录树标识。若缺对象则报错，不替换为相近版本。[结果](candidate_tree.json)和[检查](candidate_overlay_checks.py)验证一致、模式改变、漏项、新增、匹配器退回五种情形。这个组合树没有发布成源码提交。

## 冻结组合树上的运行

[核对摘要](candidate_logs.json)包括原日志的字节长度和摘要。本地工作区如有缺失的跟踪文件即隔离，使用新工作区重新从固定提交取出全部材料。未把删除带入任何提交。

|范围|实际观测|
|---|---|
|external-evidence-contract|原脚本返回 0，11 组共 312 项测试通过，含来源检查和历史证据重放|
|checkpoint-store、state-import|局部 fmt、Clippy 全目标 no-deps 严格检查、锁定离线测试通过，98 项测试，0 忽略|
|Cell 路由与价值|41 份测试，先缺输入，后有一个目录指定错误。补齐固定输入并核对后 249 项通过，0 跳过|
|组合树的 --staged|退出 2，当前元数据不是指定来源的直接子提交|

本次在独立 Linux 工作区运行 bash scripts/ci/ci_job.sh external-evidence-contract。Rust 测试使用锁定的 trillionnium/Cargo.toml，包为 trnm-checkpoint-store 和 trnm-state-import。只选择上述两包，串行测试。没有重复发布历史实验。观测中保留 current_measured_inputs_match=false、independent_accepted=false、production_activation=false。不能将历史记录重放算作新的独立用户、当前来源接受或工作量结算。

## 未通过的来源条件

V19 的普通来源检查点 a60e694d5 的直接元数据子提交为 9ba0a3103。#1120 在它后面另有一笔四文件记录 b5a8c4b00，随后还有一笔历史证据修复 e0c6c872c。因此在后者上暂存组合差异时，原来源检查拒绝。不能把组合树写成已通过限定来源的候选。保留原检查、失败状态及上游历史。修复需要与目标变更相符、经审查的新来源记录或独立范围下的合法发布路径。这里没有新批准，也未更改原资格要求。

仓库中具有上述四个对象时，在本目录执行以下命令。脚本核对精确版本和组合文件，不执行上表的各组运行。

~~~bash
python3 -B candidate_overlay.py | cmp - candidate_tree.json
python3 -B -m unittest -v candidate_overlay_checks
~~~
