# 原件恢复后的发布门状态

25 份 V2–V26 历史审查原件已经在原 Mac 通道逐一验证 SHA256、Git blob ID 和完整 cat-file 读回，原件及守卫未修改。对象缺失已经解决。

原 pre-commit 仍真实返回 2：

    project boundary failed: PQ source preflight: committed metadata child requires a clean index

当次 staged tree 为 472344680d49030ad0501ac5e945df1e2595d8a2，20 新增文件（2 生产源码、1 回归、17 证据）。cached diff --check 通过。外层记录 job 成功只表示完整保留拒绝结果，不能写成 pre-commit 通过。没有 commit/push。

当前 V26 的 require_source_checkpoint 要求原 reviewed checkpoint 与精确 metadata child；已提交 metadata child 只能接受 clean index。guard 同时拒绝未知 >26 marker。因此不能覆盖旧 V26 manifest/review/pin 或关闭 hook 来追加源码。需要 root 独立审查正规新 source-successor 机制；本分支尚未实施任何守卫变更。若新 config 进入 native inventory，亦须遵守原 renderer 和来源闭环。

正常 git add --sparse 只将明确的新文件纳入稀疏索引，没有改稀疏定义或权限门。两份受普通 .log 忽略规则影响的原日志按相同字节另存 .log.txt；原件保留。

生产和回归源码保持 SOURCE_MANIFEST 原 SHA。实际验证仍为 18 passed /3 native skipped；本次对象恢复没有重跑测试。缺真实 Linux head_snapshot_eval 与原 build manifest，已有 codex CLI 不能替代，不能用 stub 或 Mac skip 写成通过。

旧 formal/V1 未改；完整训练历史、来源真实性、统计独立、owner adoption、后续真实使用、完整成本、PoUW/结算授权仍未闭合。旧 IMPLEMENTATION 文档是对象恢复前的阶段记录；本文件补充后续真实 gate，不删除失败。
