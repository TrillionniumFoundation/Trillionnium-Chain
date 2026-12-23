# 固定代码提交的实际发布记录

代码提交 [`a5c88c2d22a23b5a613ad8369684fb3bd09b8362`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a5c88c2d22a23b5a613ad8369684fb3bd09b8362) 已通过 desktop 的 HeptaRuntime 本地 GitHub 通道、已核对的 `ProfHepta` 账号，正常推送到 `fix/chain-functional-audit-20261223-0fcd`。原 preflight／pre-push 检查通过，`git ls-remote` 与随后 GitHub ref API 均读回相同提交。没有 force push、PR 创建、workflow dispatch、main 合并或生产激活。

发布前已完成该固定提交上的18阶段原生功能验证和98项来源／配置检查。发布脚本没有重新执行这些测试；它复核既有完整原结果、六份 ELF 的验证期稳定性，并在推送前后核对合并后的2,303个相关输入及相同语义index。后续证据文档提交不能被写成重新执行了这些二进制测试。

独立只读链接检查直接读取该提交的 Git blob／tree：23份变化的 Markdown、985个相对文件链接，未发现缺失目标。该检查不声称逐项访问了全部外部网站或检查每个 fragment anchor。[原链接检查输出](markdown-links-a5.stdout.json)。

77份既有 workflow 的事件过滤已审阅，未发现匹配这一分支的 `push` 入口。随后按该 commit 查询 GitHub Actions，观察到 `total_count=0`；这是本次观察时点的事实，不是完整 hosted CI 成功结论，也不保证未来外部集成不会产生任务。[过滤审阅](raw/push-workflow-review.json)；[实际 Actions 读回](raw/code-publication-readback-v1/actions.stdout)。

## 原件与完整性

- [发布摘要](raw/code-publication-v1/publication.json)
- [原 pre-push 输出](raw/code-publication-v1/original-prepush-gate.stdout)
- [实际 push stderr](raw/code-publication-v1/push.stderr)
- [GitHub ref 读回](raw/code-publication-readback-v1/branch.stdout)
- [完整紧凑归档](publication-a5-v1.tar.gz)
- [完整包含／排除清单](raw/transfer-manifest.json)
- [归档复核](archive-verification.json)
- [固定文件版本的分块取回记录](transfer-readback.json)
- [实际发布脚本](raw/publish_functional_audit.py)

归档为201,742字节，SHA256 `9e02ff75ac47811c36972a09d063dead2376fec040fe8ca0e46bd4b26833c055`，包含63份原始文件及transfer manifest。两个重复的完整原始index输出保留在desktop原路径，大小和摘要完整登记；没有删除远端原件。所有纳入文件均逐项核对原字节身份；只展开必要小文件供审阅，其余原始记录在同一压缩包内。归档过程运行0项项目测试。
