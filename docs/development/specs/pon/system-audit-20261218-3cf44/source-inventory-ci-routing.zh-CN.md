## 来源检查与执行资格补充：冻结 donor、当前 carrier 与 CI 修复候选

本节固定的失败与既有执行证据来自 Chain `a5ddf8550c82248b027ba2ab20128adf86131e28`；另只读比较远端 V47 提交 `5be21c02d969765a145caaab166ee73652d455fa`。新增两份 workflow 的修复候选尚未取得最终整合源码的 GitHub 执行结果。本节中的纯源码检查、历史 native carrier 成功、当前 Node/Worker 资格分别记账，不能相互替代。

### 1. 一个确实已经成功的来源交付步骤

[PoN four-axis throughput evidence controls 的 run 50334032579](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032579) 整体结果为 failure，但其中 [evidence-controls job 155299297532](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032579/job/155299297532) 为 success。该 job 在原 decoded 日志的 `2026-12-18T18:25:44.5414414Z`，即纽约时间 12 月 18 日 13:25:44，真实输出 `NATIVE_SOURCE_CARRIER_V3_ROUNDTRIP_PASS`。receipt 绑定 current commit `a5ddf855…`、current tree `da64a3246487135ece186441b9874b7c6e283339`，以及 genuine donor `d7624f818394c5d365f5d610dbd125396aa3cf7d`、donor tree `b21a7b4984c743c12e86e3e56e97cae988480f73`。两个来源域合计独立读回 **10,910 个文件、205,800,741 字节**，并报告全部字节及 mode 已检查、原 donor 检查保留、来源前后不变。原 receipt 同时保留 `current_worker_or_node_qualified=false` 和 `production_activation=false`。

这是已发生的 native **源码交付与读回** 证据。它没有证明当前 Worker/Node 完整运行、链上吞吐、ARM 兼容或生产可启用。同一 workflow 的另一个 job `155299297846` 在 locked graph、format、strict component Clippy 步骤失败；报告应同时保存这项失败与 carrier 成功，不能按整个 workflow 的结论抹掉其中一个事实。既有成功也不能自动授予 V47 或之后整合提交。证据包保留完整 decoded job log、API job 摘要以及提取出的原 receipt。

### 2. 两条 CI 的来源根混用

PQ [run 50334032681 / job 155268938018](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032681/job/155268938018) 的日志明确记录：`refresh_distributed_source_inventory.py --check` 在 `task_lock_inputs()` 拒绝当前 `config/portability-inventory-v1.json`。CPQ1 [run 50334032974 / job 155268938202](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50334032974/job/155268938202) 的已取得日志记录同一 inventory 命令退出 1，但没有内层 traceback；其共同根因来自源码调用关系分析，不应写成第二份日志直接展示了同样的 traceback。

两份 workflow 均在 current checkout 执行冻结 generator。该脚本先调用 `render()`，然后无条件读取六份历史 owner manifest；`task_lock_inputs()` 将冻结来源记录与脚本自身所在根目录的实际文件比较，在产生 FILES 输出比较之前已经拒绝。它没有 donor 参数，也不会自动将历史 source identity 放到历史 checkout 检查。六份冻结 manifest 与 current 文件的内容差异数依次为 **6 / 4 / 4 / 1 / 6 / 6**，不是文件缺失。联合差异涉及 portability inventory、HIA component 表、workspace Cargo.toml/Cargo.lock、Node Cargo.toml 和 M12 Cargo.toml。这个拒绝保全了历史输入身份；直接重算旧 hash 会改变历史 native 声明，不能作为修复。[冻结 generator 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/refresh_distributed_source_inventory.py)

仓库已有 [source-carrier-v3 驱动](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/distributed_source_carrier_v3.py) 与 [原 CI 入口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5ddf8550c82248b027ba2ab20128adf86131e28/scripts/ci/check_distributed_source_carrier_v3.sh)：它建立固定真实 donor worktree，在 donor 根执行原 CLI、原 render 与六个 getter；另从准确 current Git tree 捕获当前范围；随后构建包含 `current/` 与 `frozen_hia_donor/` 两域的 carrier，实际执行 manifest/unpack 并独立读回，最后复查两域与 compiler 的身份。两个来源中的 generator 均必须保持原 SHA-256 `2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d`。因此存在保留原拒绝语义的正确路由，不必更改任何冻结 manifest。

### 3. V47 没有改变根因，但增加了 current 来源

只读比较 `5be21c02…` 后，两份目标 workflow、generator、carrier driver/shell/tests/runtime、旧 FILES，以及上述六个漂移输入均与 `a5ddf855` 字节相同。六份 frozen manifest 也未变；按 V47 的实际 Git blobs 重新比较，差异数仍是 **6 / 4 / 4 / 1 / 6 / 6**。因此候选补丁在这两份 workflow 上没有与 V47 产生文件级冲突。

现有 carrier 的 current 路径推导自动由 **8,713 条增加至 8,732 条**，新增 19 条 V47 workflow/HIA/scripts/Rust 来源，无旧路径删除。旧 FILES 仍有 2,220 行；相对于当前发现范围，其遗漏从 a5ddf855 的 **67 条增至 V47 的 70 条**，新增遗漏是三个 V47 Rust 文件。这说明 carrier 能收取新的当前来源，但旧 FILES 的消费者不会因此自动获得完整 current fingerprint。V47 的 M12/Boundary 局部执行观察、31-context 后续路线仍须按照自己的范围记账。精确路径、hash 与比较结果保存在 `v47-source-route-review.json`。

### 4. 候选修复的精确保留范围与事件语义

候选仅修改 `pon-pq-system-continuation.yml` 和 `cpq1-full-content.yml`。每份新增 `source-inventory` job，以原 exact-source recorder 执行未修改的 carrier；移走的只有一条在 current 根错误执行冻结 inventory 的命令。PQ 的 `jobs.native` 与 CPQ1 的 `jobs.native-components` 新增 `needs: source-inventory`。原 native 命令、feature flags、环境、x64/ARM 平台、source matrix、原 90/40 分钟 job 上限及测试内部 deadline 保留；新来源 job 在 carrier 已支持的 x64 host 使用独立 20 分钟上限。全部其他原 job 保持解析结构不变。旧 generator、旧 FILES、六份 manifest、carrier、本轮共享冻结 Python 脚本均未因这项候选而修改。

实际 YAML 解析确认 `needs` 位于 job mapping，与 `steps` 同级，不在最后一个 step 内。它虽然位于 steps 文本之后，语法归属正确。两份文件没有重复 mapping key；依赖目标存在，依赖图无环；相关 jobs 没有忽略失败的条件或 `continue-on-error`。`always()` 仅用于失败产物上传。依赖 job 必须成功的含义依据 [GitHub 官方 needs 语义](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idneeds)。

| Workflow / 事件 | 实际选择来源 | 来源 gate 与 native 的关系 |
|---|---|---|
| PQ / pull_request / head | PR `head.sha` | recorder candidate/tested 均为 head |
| PQ / pull_request / prospective-merge | PR 事件的 `github.sha`，即 merge commit | candidate 为 PR head，tested 为 merge，另传准确 base |
| CPQ1 / pull_request | PR `head.sha` | source gate 与两个 native 平台均按 head 记录 |
| CPQ1 / 原指定分支 push | `github.sha` | 缺少 PR head 时沿用原 fallback，按 head kind 记录 push commit |

PQ 的 `needs` 指向整个双来源矩阵，因此四个 `jobs.native` 实例都要等 **head 与 prospective-merge 两个来源 gate 全部成功**；不是按 source 一对一放行。其他三个 PQ jobs 没有新增此依赖，保持原有行为。CPQ1 的两个平台等待同一个准确 head gate。PR merge SHA 与 head SHA 的区别，以及缺少属性时的表达式行为，已对照 [GitHub 事件文档](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) 和 [context 文档](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)；本地核对不冒充 Actions 服务执行。

原事件范围没有扩大：PQ 仍只有带 paths filter 的 pull_request；CPQ1 的 push 仍仅允许 `feature/chain-cpq1-content-commitments-20261108`，另有带 paths filter 的 pull_request。**向 `feature/chain-hia-native` 单独 push 不会因这份候选自动新增 push 触发**；应由满足条件的 PR 活动启动这些原工作流。新增 paths 只保证 carrier 与有关来源文件变化会进入原 PR 检查范围。

### 5. 验证结果及剩余门槛

候选已有 **9 项 wiring 检查、12 项原 SourceBindingTests** 通过，`git apply --check` 退出 0；原 52 retained + 11 supplemental 系统控制、55 项 release source contract 保留。本次另对实际 YAML mapping、依赖图、四种正常 source/event 情景执行 **7 项纯源码检查，全部通过**，保留了完整命令、stdout/stderr、退出码与输入 hash。本环境 PATH 中没有 actionlint，未安装工具或更改项目依赖，故没有 actionlint PASS 声明。这些结果只支持候选接线、来源选择及原控制保留，不构成最终整合提交的 native 资格。

仍须闭合的范围明确如下：最终 C1 与 V47 整合源码需重跑原完整 119 项及 current corpus；准确 clean commit 的 head/prospective-merge 必须真实执行 carrier 和原 native lanes；ARM HIA host/ELF 限制、直接嵌入旧 FILES 的消费者、其完整 current fingerprint/profile 迁移均独立开放。其他直接调用旧 inventory 的 `hia-native-migration.yml`、`pon-legacy-reorg-cost-20261104.yml`、`run_cell_storage_four_gates_v1.py` 不在这份两文件候选的修复范围内。既有 carrier receipt 与本地纯源码结果必须按原身份保存，不能贴到新提交上冒充执行结果。
