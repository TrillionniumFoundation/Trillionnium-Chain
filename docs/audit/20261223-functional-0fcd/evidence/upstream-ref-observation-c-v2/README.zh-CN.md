# 15:23 上游引用读取及真实 API 限额失败

本目录保留 2026-12-23 15:23:13–15:23:42 UTC 原始运行。原作业为 failed / exit 1：三个 HEAD 读取已成功且与上一轮相同，随后 PR #949 读取返回 HTTP 403 API rate limit。原 report.json 仍为 FAIL；derived-ref-summary.json 仅分别解释成功的三个引用与失败的 PR 读取，不把整次作业改成 PASS。

11 份远端原始文件均按原 bytes 和 SHA256 逐字取回核对；无 GitHub 或仓库写操作，无项目测试。PR 最后成功观察仍按上一轮时间登记，后续恢复读取必须另行保留。

## 额度重置后的独立读取

GitHub 返回的重置时间为 2026-12-23 15:34:10 UTC。本轮在 2026-12-23T15:35:14.588000+00:00 至 2026-12-23T15:35:27.454000+00:00 使用原账户通道重新读取 PR #949，实际 succeeded / exit 0；仍为 open、draft、unmerged、mergeable=true、mergeable_state=blocked，head/base 与原观察相同。仅补读先前失败的 PR，没有重写 15:23 的 FAIL 或重复读取三个已成功 refs。原响应与运行时见 [恢复读取摘要](pr949-after-reset/readback-summary.json) 和 [原 stdout](pr949-after-reset/stdout.raw)。
