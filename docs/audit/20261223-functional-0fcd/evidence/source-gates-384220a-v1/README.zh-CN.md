# C 提交的 102 项功能与来源检查原件

固定源码：`384220a665ef27bd830a0e873829c550fefea9b0`，tree `cf50472a87afd580bc0b1462ff5bfc563411f265`。实际执行 job 为 `1a2a32db465-d253-136c4`；运行时最终 `succeeded`、exit 0、输出完整持久，没有取消或超时。

## 实际结果

| 阶段 | 实际方法数 | 结果 |
|---|---:|---|
| CI ingress | 17 | PASS |
| 项目边界 | 28 | PASS |
| 选定来源拒绝与声明边界 | 14 | PASS |
| applicability | 42 | PASS |
| 当前视图推导 | 1 | PASS |
| 合计 | 102 个不同方法 | PASS |

原 `a5c88c2` 的 98 个方法全部保留。新增执行的是一个已有的全局接受标志检查，以及三个新 CLI 普通源码覆盖／缺失／变更检查。具体集合差异见 [roster-delta.json](roster-delta.json)。该记录只计方法，不把方法内部的多个子案例算成额外测试。

该执行脚本保留原五个阶段的顺序及原参数；source-negative 阶段在新提交上通过标准 `unittest` 执行精确的 14 个选择器。先前隔离候选使用自定义 loader 的原命令与日志保持原样，本目录没有把两次命令互相替换。脚本中末尾一条失败诊断仍含旧字样 `differs from 98`；实际判断使用 `EXPECTED_TOTAL=102`，本轮实际结果、计划与原输出均为 102。

## 来源与范围

运行前固定 66 项已审输入；前后检查完整已提交路径清单的身份和物化状态：54,716 路径中 15,025 个实际物化、39,691 个缺省未物化。每阶段前后身份一致。这是所声明清单的来源完整性证据，并非读取了所有未物化文件或完成全部仓库的逐行审查。

本目录中的检查涉及来源、输入边界和声明约束；它不是完整研究测试集、链共识资格、生产激活、完整远端 CI 或吞吐基准。Native 与新增 CLI 的编译和执行结果由独立记录给出。

## 原件和校验

- [original/summary.json](original/summary.json)：63,170 bytes，SHA-256 `0ec9ee6dd7087606511dd1a51a936cd8e6e48be05bfe806265faf875a0d1e716`。
- [source-gates-C-originals.tar.gz](source-gates-C-originals.tar.gz)：2,988,654 bytes，SHA-256 `215d116db7dce7b7ba68803435226e546039a705a8209a75435f6ec8b582a463`，包含 92 个成员，全部成员已独立回读核对。
- [remote-transfer-manifest.json](remote-transfer-manifest.json)：23 份原运行文件、66 项实际输入及每份原字节身份。
- [archive-verification.json](archive-verification.json)：完整归档校验，以及本目录精简展开的范围。
- [runtime-status-observation.json](runtime-status-observation.json)：运行时终态观察；[runtime-output-observation.json](runtime-output-observation.json) 保留外层输出。

14,749,083-byte 的完整 `source-inputs.json` 在压缩归档中保留，没有在此重复展开。8,013,427-byte 的原 `committed-tree.raw` 仍在 desktop 原位置，路径和 SHA-256 列在转储清单中；归档中的完整路径身份快照包含相同的已提交路径／对象信息。归档过程没有运行项目测试或改变仓库，全部原件仍保留在原执行目录。
