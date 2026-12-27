# 本轮验证的原始观察

这些记录绑定公开 Chain V12 `7036395693dc3d8512d6fe15b41281c0254c8afe`。当前桥接配对的 Hepta 是 `beab161a409ec0c621d016065c632a7af905cae3`。测试未使用尚未发布的其他 V13 工作。各记录只支持其写明的范围；不同套件不能相加成为整体完成率。

| 记录 | 实际结果 |
| --- | --- |
| `audit-workspace-cargo-metadata-observation.json` | 默认 workspace 的原锁离线依赖图通过：26 workspace packages、182 resolved packages，锁摘要不变。不是 workspace 测试结果。 |
| `audit-source-integrity-controls.*` | 来源验证器的43项临时Git仓库负向控制通过。不是本次完整 sparse 工作树的资格确认。 |
| `storage-current-bridge-native-*`、对应 `.log` | 原三个桥接 targets 在编译阶段出现 E0599，exit101；当前 Hepta 缺持久撤销 owner 方法，原完整24项未通过。 |
| `storage-current-bridge-supported-native-*`、对应 `.log` | 原 `source_root_current` 22项与 `current_source` 1项通过，0 ignored/filtered；638选中输入前后不变。这23项不覆盖持久撤销。 |
| `storage-native-bep52-*`、对应 `.log` | 编译测试二进制时 SIGKILL，未执行测试；没有据此认定具体 OOM 原因。 |
| `storage-v12-replay-adoption-reader.log` | 隔离展开固定公开 Git blobs 后，26项通过。 |
| `storage-v12-replay-completion-reader.log` | 保留已登记的历史拒绝：公开脱敏日志不是冻结的原始 stdout 字节及 offsets。没有修改旧断言或摘要。 |
| `storage-model.log` | 18项存储有限模型通过；不是独立运营者或长期可用性观测。 |
| `storage-ci-contract.log` | 27项存储 source/CI contract 测试通过。 |
| `pq-auth-functional-attempt01-*`、对应 `.log` | 有限标准签名功能 selector 在编译阶段触发本任务128 MiB空余磁盘保留阈值，主动终止，exit -15，0 tests。 |
| `pq-auth-functional-attempt02-*`、对应 `.log` | 仅清理本任务已完成的增量构建缓存后，以相同源码、锁和 flags 重试，仍在编译阶段触发同一阈值。没有签名断言结果，不构成通过或原语失败。 |

编译资源拒绝、历史证据拒绝、实际接口编译失败与成功执行分开保留。日志中的临时构建路径仅说明当次环境；重放时应使用自己的明确工作区。

`file-digests.json` 记录复制时原始观察文件的大小与 SHA-256，不包含自身或本说明。sparse 统计见 `source_inventory.json`。原始依赖 metadata 含本地解析路径，公开材料只保留其摘要与统计，没有把路径内容当作远端执行证据。

本轮没有执行全量 CI、密码分析或数学难度研究。完整系统与生产资格仍未闭合。
