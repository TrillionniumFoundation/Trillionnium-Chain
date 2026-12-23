# V3 取消、原产物可用性与归档准入

本目录记录固定提交 `384220a665ef27bd830a0e873829c550fefea9b0` 的 Native C V3 原运行 `1a2a34f2276-d253-139e2`。原运行是 **CANCELLED，退出 -15，10/23 阶段有完成 PASS 回执**。没有全套 Native / 新增 CLI 资格结果，本目录不补造缺失的原最终 guard。

## 原运行元数据

[request.json](cancellation-inspection/original-job-metadata/request.json) 的 `timeout_seconds` 是 `null`。[cancel-request.json](cancellation-inspection/original-job-metadata/cancel-request.json) 确实存在，记录 job、launch nonce、请求时间 `1798037460177`；没有 actor 或 reason 字段。[exit.json](cancellation-inspection/original-job-metadata/exit.json) 记录实际取消终态 `1798037460306`，即 2026-12-23 09:51:00.306 America/New_York（14:51:00.306 UTC），`timed_out=false`。[exit.witness.json](cancellation-inspection/original-job-metadata/exit.witness.json) 保留对该 exit 原件的身份绑定。

因此，已知事实是存在取消请求且运行被取消；现有材料没有确定取消者或取消原因。请求未设置超时，也不构成对其他运行时机制的完整排除。约 21 分钟的经过时间不能单独证明默认超时；停止只读 observer 与取消之间的因果关系也未建立。

[observation.json](cancellation-inspection/observation.json) 保存一次限定只读调查：原 8 份元数据回读一致；当前该 systemd unit 已 `not-found`、无 ControlGroup 路径，因此当前显示的 `infinity` 参数不能当作原运行限制。精确原 unit 的 [journal](cancellation-inspection/systemd-journal.stdout) 保留启动与 supervisor 退出记录；supervisor 的 exit 1 不能替代项目子进程的取消 -15，也不是某项测试失败。

调查只在同 uid 的 348 个进程中核对精确原 job / target / output / controller 标记，0 个匹配、2 个竞态或不可读；没有作全局“绝无残留进程”承诺，没有猜测 cgroup 或扫描其他任务。原 V3 target 当时存在但限定遍历得到 0 个常规文件；没有删除或恢复它。该观察与捕获副本仍存在并不矛盾，因为它们位于不同目录。

## 原 12 路径的实际可用性

[原六角色收据](artifact-stat/original-elf-identities.json) 保持 2,708 bytes / SHA-256 `1b75b512b2b7e10733cc339d9f0bbd7376edcd47287eb423070d0e8def8a295e`，包含原来实际产生的每个 capture / Cargo 绝对路径与 bytes/SHA。原 receipts 的存在不代表其所有物理文件仍然存在。

[初次 stat stdout](artifact-stat/stdout.raw) 与 [stderr](artifact-stat/stderr.raw) 分别保存 6 个现存 capture 和 6 个 Cargo ENOENT。随后只读 job `1a2a380f570-d253-13e09` 对同 12 路径做完整确认，未搜索其他文件：

- 6 个 capture 完整内容均双次读取，bytes/SHA 与原 receipt 完全一致；dev、ino、mode、nlink、size、mtime、ctime 前后保持一致。
- 6 个原 Cargo 路径仅返回 `ENOENT`，没有其他 error。没有声称取得缺失实体的当前 bytes、SHA、inode 或 mode。
- 当前可读取的是 6 个 capture，当前可读取的 Cargo 数为 0，Cargo 缺失路径为 6。原因未确定，没有从其他运行复制替代。

固定 [inventory.json](artifact-observation/inventory.json) 为 8,473 bytes / SHA-256 `f671b681c1256f5be64fddfd752417696b23be4acf17593647608939b2d7355e`，列明全部 12 条绝对路径、原期望身份与实际观察。两次观察一致，完成时间为 2026-12-23 10:24:31.760 America/New_York（15:24:31.760 UTC）。这是该时点及该读取区间的观察，不承诺这些外部实体永久存在。原始 [status](artifact-observation/runtime-status.json)、[stdout](artifact-observation/stdout.raw)、只读 [脚本](archive-tools/inspect_v3_artifacts_readonly.py) 一并保存。

## 保留归档器的实际拒绝

严格取消归档 V1 `1a2a37b22de-d253-13d8e` 实际退出 1。它仍要求 6 capture + 6 Cargo 全部物理存在，因此在 default/integration 的 Cargo 路径 `ENOENT` 处拒绝。这是外部证据归档准入失败，不是再次运行项目、测试失败或新的 Native 结果。原 [stderr](archive-admission-v1/stderr.raw)、[status](archive-admission-v1/runtime-status.json)、[V1 脚本](archive-tools/archive_v3_cancelled.py) 原样保留。

取消归档 V2 只在固定 inventory 与原 receipt 的精确绑定下记录上述 6 存在 / 6 缺失事实；没有通用 allow-missing，没有补造或改变项目的 qualifier、result、stage、source 或 receipt。具体实现和差异见 [V2 脚本](archive-tools/archive_v3_cancelled_v2.py)、[review diff](archive-tools/archive_v3_cancelled_v2.review.diff)。

## 已完成的证据归档

只读归档 job `1a2a383f1ef-d253-13e68` 实际退出 0，[运行时原状态](cancelled-transfer-v2/runtime-status.json) 与 [完整输出](cancelled-transfer-v2/stdout.raw) 均保留。**归档成功不是原 Native 运行成功。** [transfer-result.json](cancelled-transfer-v2/transfer-result.json) 仍明确 `full_native_pass=false`、原状态 CANCELLED、10/23 阶段、当前 capture 6 / Cargo 0 / Cargo 缺失 6。

[native-cli-v3-cancelled.tar.gz](cancelled-transfer-v2/native-cli-v3-cancelled.tar.gz) 为 4,534,552 bytes / SHA-256 `dc2455b9be55d4847a9964dd05074d1fa399056596232edd90a5b83a874d388c`。[transfer-manifest.json](cancelled-transfer-v2/transfer-manifest.json) 为 129,628 bytes / SHA-256 `5686b30a13b6cc28e7647f1a092e406eaa010b7be7a6d0efb3024933319d0d6d`。通过固定文件版本分块取回后，[本地核验](cancelled-transfer-v2/archive-verification.json) 检查了 276 个 included 原件的完整 bytes、SHA、tar mode，277 个 tar 成员没有额外项或重名。19 个 excluded 原件保存完整身份与排除理由；大快照仅存压缩包内，没有重复展开。

归档包含 2,394 个当前输入的来源身份，归档前后 source/Git 与原 C 准入一致。这是取消后的独立观察，不能当作被取消运行缺失的原最终 guard，也不是全仓源码字节归档。原 summary 在观察时缺失；余下 13 个阶段没有完成结果。只读核验器见 [verify_archive.py](cancelled-transfer-v2/verify_archive.py)，它不执行归档中的项目代码或测试。

这里的 C V3 缺口与历史 A 的 12 路径全缺失是两项不同观察。既不拿 C 的副本代替 A，也不把剩余的 C capture 改称仍存在的 Cargo 原产物。
