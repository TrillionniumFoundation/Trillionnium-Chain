# 候选来源映射修复的独立审阅结果

## 结果与边界

`candidate-independent-review-v3.json` 为 **82 项有限静态断言全部通过**，SHA-256：`f2844eace289f9365408d623e93858b82a70005ebdeb41ab43d2a218e7cf9c20`。

它审阅的是 `34890752f3a6ca87af7b3f571e6143dec72ff093` 上的未提交候选工作区字节。它不是新提交 B 的 GitHub Actions、Rust、Clippy、服务压力或密码学安全通过收据。工作区观察到 133 个真实文件，实际没有使用脚本中为稀疏省略预备的 Git-object fallback；结果逐文件记录 raw SHA-256 和 Git blob identity，供最终冻结后核对。

原 v2 审阅的 81 项中 80 项通过，最后一项 whole-diff 断言把父任务已说明单列的审计报告误归入 19 个源码/计划文件。原失败保留在 `candidate-independent-review-v2.json`，SHA `ac8f88e1e9120b653812f79b42a552889f39771cabceef83e38c43d2e61293d1`。v3 仅将确切路径 `docs/audit/20261207-06bb-system-audit/REPORT.zh-CN.md` 单列、记录身份并确认不在 PQ corpus；没有放宽任何来源、JSON、AST、资格或预算规则。其叙述内容的验收归父任务，不由这个静态审阅器替代。

## 实际核查

- 21 个 lifetime、31 个 hash-use、46 个 root-dependency 和 23 个 joint-consensus 声明路径均对上当前真实字节。这些来源文件本身在本次 metadata 修复中均未改变；仅更新已经审清的源身份和必要派生摘要。
- lifetime current JSON 只改 `cell.rs` pin 与 source snapshot；hash-use 只改 `cell.rs`/`lib.rs` 的 byte length/SHA；root-dependency、joint 各只改 `lib.rs` pin。所有其他 JSON 字段按严格类型/结构与 3489 比较不变。
- current composition 只传播 current lifetime 的两项身份及修复后 root register 的 raw JSON SHA。原 frozen lifetime 模型、source lock、composition v2 和支撑 reader 不变。
- 七个 reader 的执行 AST 只允许指定的摘要常量或字典叶改变。来源 roster、验证顺序、拒绝逻辑、操作期限、角色、模型参数、未知项和全部资格标志没有变化。
- profile workflow 只改一个 `--expected-profile-descriptor-sha256` literal。原测试文件只同步一个正向 digest，并把原 digest 加入原有 wrong-candidate 负控 tuple；39 个原测试方法完整保留。
- root-dependency 测试文件严格等于原文件仅替换一个正向 source snapshot literal；历史来源和负向控制保持原字节。
- selected profile descriptor 从实际 22 个 selected source bytes、原 binding identity 和原 upstream snapshot 独立重建。a1ec 的 `ec0905…` 与 3489 的 `c3074d…` 只相差 descriptor 的 `mapping_contract_sha256` 字段；该计算核查不替代完整原 profile/upstream reader。
- current PQ corpus 仍是原 roster：只改 15 条已存在的 current input rows 及聚合摘要，所有 `frozen_git_blob` 和 frozen guard 身份保留；独立复算新 map、reader 常量与实际字节一致。没有因为数量变化加入额外路径。
- 两个 Rust 示例文件另行审阅，明确不在这个 PQ corpus 内。grade 入口只将原 `mod hepta_head_grading` 改为 `pub mod`；support 文件仅在两个原 `pub(crate)` helper 前加入有明确 reason 的函数级 `allow(dead_code)`。按精确字节撤销这三处插入/替换后必须完全回到 3489；函数体、权限限制、预算、验证、I/O、配置与测试未改变。
- 原唯一开发计划只追加新记录；不重写既有计划。源码/计划修改范围 19 个文件，其中 PQ 对应 17 个（15 input rows + 2 derived）和独立 Rust 示例 2 个。

## 当前 map 身份

| 对象 | 实际 SHA-256 |
|---|---|
| current PQ corpus map | `d3c44d86acfcfb022f1aaa366f9343693016af8cc1192b17738ad9923f13c4b9` |
| current PQ corpus reader | `ebfcf46c0f361cc29cba4a9aa34e4f46ce19c77375e34307702889a24b73f01e` |
| lifetime source snapshot | `004837ae7717a6aeb452427aca75fd0b2de52aab4cb6e5cc53691f30db88fd09` |
| 31-path hash-use map | `b65fc730f5a5a97302815a3939f015598ec5b5b269066f75874147167bea33bf` |
| 46-path root source snapshot（含原 review-base） | `59c66e42d409ed49d4cab914835325354ab87ef669ce333ed5f0eb85e71278a2` |
| 23-path joint source map | `c1484cdd446f4823d749d76175d3915c313a601a591118811a5fd01da8c12516` |
| STARK route selected source-set guard | `90508b040b4c2d3650d657a9eb32a46556edb498b6d16c562f48720411a8cff0` |

这些只是来源身份。`actual_lifetime_failure_bound`、共同实验、all-algorithm work-cost 下界、PoN 公网最终性和业务活性界、完整量子 oracle/共享 substrate 预算、全调用图与部署边界仍没有因此闭合。既有 HOLD、false、null、上游被撤销配置状态和证明责任全部保留。

## 历史空日志归档的独立观察

`empty-output-archive-independent-review.json` 独立确认原 a1ec/3489 `.stdout.json` 与新 `.stdout` 都为零字节、同一个 Git empty blob；原 collector、receipt、raw-logs 和 README 身份不变，原失败退出码 1 保留。这个校验不证明原诊断成功，也不修改历史运行记录。

观察时旧路径仍受 sparse-index 的 skip-worktree 标记影响，最终 Git rename 尚未冻结。该单列收据明确 `git_rename_frozen=false`，父任务必须在提交前显式记录删除旧路径和加入 archive 的真实树变化。其修复没有进入 PQ current source-map 范围。

补充收据第一次保存遇到共享磁盘 `ENOSPC`，保留零字节 `.attempt01.partial` 并单列记录。恢复空间后重建的收据 SHA 为 `83cf39018e0450d2e5b506a105f33ee97a6dd8332f83932ed903d33b11fca255`。这是审计资料保存失败，不是仓库运行测试失败。

## 后续验收

父任务需把上述实际字节冻结到新的 candidate commit，再用实际完整 checkout 执行原 repository-truth、rust-baseline、protocol-contract 及相关 gate。原 3489、a1ec 的失败和本次静态审阅都不能重新标记成新提交的运行结果。尤其不得将有限模型、组件测试、cargo 子测试退出 0 或本次来源对齐，替代 from-zero 原 CPU 0.25 / 2 GiB / 4 秒业务窗口的独立验收。
