# 完整源码上的 repository CI 修复与原始失败

## 已完成的范围

基于 `73c7e2b51aecc8358dff733e2a75826e61c5da8b` 的完整源码，修复后的仓库检查核心已实际通过；全部 **70 个具名 Python 测试通过，0 failure、0 error、0 skip**。逐项实际开始的测试 ID 与该源码 AST 中的 70 个方法及计划列表完全一致。测试前后全部 45,568 个文件的字节数和 SHA-256 一致，没有新增、缺失或漂移。

这是仓库证据分类、源码约束与负向控制的验证。这里没有执行 Rust 测试，没有重新取得 hosted CI 的成功，也没有验证 PoN 安全性、模型效用、部署或产品完成度。原有 false/null 资格字段保持。

## 原始 CI 失败与根因

`PoN four-axis throughput evidence controls` 的 run `48474215410` / job `148907177131`，以及 `CPQ1 complete content bindings` 的 run `48474215373` / ARM job `148905691774`、x64 job `148905692087`，都在 repository 检查阶段得到 `Expecting value: line 1 column 1 (char 0)`。三份原始日志和两份 CPQ1 原始 artifact ZIP 均保留在本目录；CPQ1 失败之后的 Rust 步骤没有执行，不能记为通过。

完整扫描定位到唯一无法按 JSON 解析的历史文件：

`evidence/bep52-libtorrent-interop-20261207-7dca/attempt02-metadata-diagnostic.stdout.json`

它实际是一次失败诊断的原始空 stdout，0 字节，SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，Git blob `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`。同次 `attempt02-metadata-diagnostic-receipt.json` 是 1,610 字节，SHA-256 `ed66fdeac00d2a40c5e11f1bf7aa1046c97aa89ceeae487026b5268d32dde8f6`，记录原 exit 1 及空 stdout 的哈希。这两份历史字节没有修改或删除。

修复仅把**这个精确路径及原始失败 receipt 的完整长度和哈希**登记为原始采集输出。缺失、改写、换成有效 JSON、改变原失败 receipt、文件或祖先目录使用 symlink 都被拒绝。直接调用严格 JSON loader 解析该空文件仍然失败；其他 `.stdout.json` 也必须通过严格解析。原先三个文件名前缀的宽泛跳过改为三个精确文件名，避免相似名字的注入 JSON 被漏检。所有其他 JSON 继续拒绝重复键、非有限数、数值溢出或非零下溢，并给出文件路径。

源码变化仅为 `scripts/ci/check_repository.py` 与 `scripts/ci/test_repository.py`。增加 12 个测试方法，其中三个仓库级方法还覆盖相似前缀的多个实例。独立审阅记录保留在 `independent-retained-raw-review-blocker-ledger.json`。

## 完整源码取得与原版复现

首次 Mac 诊断遇到 sparse checkout 缺文件；第二次在 promisor clone 上等待对象取得而超时。两次都没有完成全量扫描，原失败记录保留。随后首次 ai395 下载达到 1 GiB 压缩归档上限即停止，原片段完整哈希和 stat 保留，未开始解包或测试。

第二个独立获取任务 `1a25f0c1d69-10ced-2275` 成功取得官方 codeload 的准确 commit 归档：2,377,915,525 字节，SHA-256 `05deb64d935b98257c99ba9ab9348d8f22b8781eb512b6e098f0f5e669ae0a3c`。服务器没有接受 Range；实际读取了完整响应，复用了 0 个下载字节。首个 1 GiB 片段在此期间保持原哈希和 stat。

解包后的 **45,568 文件、4,057,621,540 字节**全部匹配预先提取的 Git blob 及可执行权限。`expected-full-git-tree.json.gz` 保留全量预期对象清单。严格解析 **16,443 个 JSON、1,051,656,788 字节**，唯一错误就是上述历史空 stdout；未修复检查器实际 exit 2，重现 hosted CI 的错误。

完整文件清单的 SHA-256 为 `a9f62f3a4b9dea522fbb87b3512403fff30ef0e0bb79d8705fe431d453232ad9`。远端保留原归档、完整 SHA-256 清单和原文件。这是一份逐文件核实的完整源码投影；新建 Git 元数据仅用于 preflight，没有伪造原提交的 Git HEAD。因此验证调用实际 `check()` 核心，不冒充 CLI 的 committed-clean/head 输出。

## 修复执行、OOM 与明确后续

修复胶囊为 15,569 字节，SHA-256 `86198d1de08ece0d23d89034a6cbea931a44fc5d5cb8b0b8bfbd789040cf9e5f`；审阅 patch 11,358 字节，SHA-256 `870c664b5b70a717d94e7fe841b0fa78eb1b8f37e97aede591681167005995bb`。补丁经检查后应用于独立副本，逐文件核对仅预期两份源码改变。

第一验证任务 `1a25f226744-10ced-2505` 的完整 `check()` 已通过，用时 14.488729 秒，得到 26 个 workspace packages、1,689 个 Rust files、27 条 normal dependency edges、9,081 个本地链接。随后前 18 个测试实际通过，但 `RepositoryMutants` 在 `/tmp` 复制完整源码时触发 kernel OOM：该 `/tmp` 为 tmpfs，任务内存上限 2 GiB。原进程被 SIGKILL，运行时状态记为 cancelled / -9；systemd 原日志明确为 `oom-kill`，不是用户取消或超时，也不是 70 项通过。原始日志、源码校验和未完成状态都保留。

第二验证任务 `1a25f29a8bb-10ced-25b0` 保持同一两文件修复、原 70 个测试、CPU 200% 和 2 GiB 上限；只将临时目录改为新任务自有的 ext4 磁盘目录。实际 CPython 版本为 **3.14.4**。测试命令用时 **157.307465 秒**，整个包含源码前后重哈希的任务为 **177.354627 秒**，终态 succeeded / 0。完整测试记录、精确 recorder、源码胶囊和前后核验保留在 `repair02-validation-evidence/`。

成功测试对应完整候选文件总量 **4,057,628,341 字节**。完整修复验证归档原 SHA-256 为 `d8a39e5fbef4697aa4e32db3fc8e7bbe4bec6c6ac04735d26823a62b73855280`，15,210 字节；取回后逐项核对真实结果。第一次中断留下的唯一任务临时副本先记录 17,938 文件、1,935,100,972 字节的完整哈希清单，再删除该可重建副本。原源码投影、失败日志和来源字节未删除。

本提交随后加入的说明、原始证据和必要的 current-corpus 对应只属于新证据层；70 项执行绑定上述两文件候选，不把它们换名为后来整个提交的重新执行。最终提交仍需独立核对新增文件、文档链接、完整源码对应与远端 CI 状态。
