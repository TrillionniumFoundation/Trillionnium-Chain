# Admission Commit 四边界诊断候选

本目录保存工程归因与原始失败/回归证据。它不证明 4 秒受压确认达标，也不提供新安全资格或性能优势。

## 为什么增加这四个记录

旧的原生 19 阶段能指出请求停在 Commit，却不能区分原来的 BEGIN IMMEDIATE、事务体与读回、native_admission_complete 和 SQLite commit。候选只在这四个原有位置记录 entered、returned、accepted、错误来源以及 wall/调用线程 CPU；原 Host 校验、CPU callback、事务与回滚顺序、lease、deadline 和持久化要求保持不变。事务 owner/schema 捕获位于 BEGIN 与事务体区间之间，必须保留为未分类间隙。

记录使用固定四个槽位。观测冲突、未完成、线程变化和时钟未知不产生成功结果，也不产生 CPU 额度。未观察到的槽位不能补成零成本。

## 必须区分的源码与验证范围

| 范围 | 精确身份 | 实际结果 |
| --- | --- | --- |
| 原始反例 | d774428c05efc56d4a7e9e22b432e1a02077e60d，原 curve25519-dalek 5.0 Cargo.lock；只附加缺失四边界的诊断断言 | 实际原生接收成功后，诊断断言失败；未存在四边界记录 |
| 修复后原生回归 | CANDIDATE_SOURCE_v4.json 的九个 Rust 文件；相同 5.0 lock，独立新 target | History 82 通过、0 失败、1 原有 ignored；scalar CPU 72 通过；严格 Clippy 通过 |
| 当前安全层续接 | fac333f1ba9c0c376a0987f65bb2a8181a437130（含 e099 安全修复、5.1 lock 与 profile 修复）加九源码及必要 current bindings | 28 文件已冻结，原 format/inventory/preflight 与 legacy 19、hash-use 33、authority 18、W1 14 共 84 项测试通过；不转移旧 5.0 原生运行 |
| 独立序列化捕获与离线 parser | 另列 capture source、target、真实 ELF/depfile、原始输出摘要和输入 digest | 真实一项 native 测试捕获两个 owner 的全部四槽位；v1 与最终 v2 parser 实际通过，不能代替原受压报告 |

旧 source manifest 的 1782 个文件/29852091 字节是初始物化投影计数，晚于它补齐的真实外部编译输入不在该数字中。原记录保留不改；实际重数为 source-before 1838 文件/31397863 字节、candidate v4 1841 文件/31423101 字节，详见澄清记录。任何投影计数都不等于完整编译器、系统库或 native loader 闭包。

## 原始失败必须保留

首次/第二次 before 构建缺真实 include 输入；直接调用 Cargo 的一次尝试没有正常 rustup loader 入口，已经取消并标为未获资格。第一次共享 target 的 after 命令重用了旧二进制，已经通过 ELF/depfile 核实并明确排除。它的 73 通过、1 失败不能记到候选名下。真正候选改用新的独立 target。首次严格 Clippy 缺失实际外部 path-module；从精确 d774 原件补齐后才通过。

当前 source-binding 测试也保留 authority 独立旧 pin 导致的 18 项中 1 项失败，及只修精确 current pin 后的 18/18 通过。历史来源和负例拒绝保持不变。

fac333 profile 续接还暴露 hash-use 独立 roster 仍持旧 profile 摘要：FAC333_HASH_USE_v1 记录原 33 项中的 1 failure、1 error；仅更新当前行、独立 reader 摘要及当前 corpus 后，v2 与冻结组合均为 33/33 通过。原 scripts/config/.github 共 720 个 leaf 全按精确父树 Git blob 核字节，并对六个根变更及 hash-use 二级引用逐项区分 current、历史 pin 和路径/调用引用。2613 个冻结 pin 未改。

## 记录操作本身的成本观察

原始 16 个样本分为 4 个固定顺序区块，每个 arm 运行 1024 次，两边均分配相同 record。记录 arm 执行四个 guard/result/snapshot，另一边不执行 guard。逐区块调用线程 CPU 差的中位数约 1139.54 ns，wall 差的中位数约 1140.37 ns。

此观察排除了 SQLite、Host、真实 admission、Arc 迁移和完整 page-observer 构造；使用 debug 构建及共享、非独占主机。它不是完整观测器的开销上界，更不是服务加速或 4 秒门达标证据。原始值中存在 CPU 大于 wall：终点是先采 wall 再采 CPU，源码没有界定二者尾部采样间隔，不能发明容差消除这个事实。

## 读取与复核

audit_retained_records.py 独立复核归档及每个原始成员的 SHA256，检查关键退出码/原生回归计数，并用有理数重新计算固定记录操作对照。它不重新运行原生代码、不鉴定远端执行来源，也不发放资格。入口显式拒绝优化模式，不能通过 python -O 删除检查。

audit_admission_spans.py 要求调用者给定原始输入 SHA256，按该 digest 与 RFC6901 JSON Pointer 区分各 snapshot，不拼接不同 run、owner、重试或 page 下相同 packet ID。它校验固定槽位、结果与错误语义、同 page/packet 的 Commit 包含关系，以及所有已知端点的顺序和非重叠。单独的时钟缺失保留为 unknown。

CPU 大于 wall 时，输出 CPU_WALL_RELATION_UNQUALIFIED，cost_summary 为 null，原始数据保留。没有测得的时钟尾部上界，不能将这种记录判为伪造。其余已知区间的差值仅称未分类 wall 间隙，不能解释为未测 CPU、调度、fsync、耐久性或预算原因。最终 12 项合成 parser 控制与真实 native 序列化兼容运行分别记录。v1 的点号位置显示会把键 `a.b` 与嵌套 `a→b` 显示为同一路径；旧版本没有合并这些对象，但显示歧义反例确实失败。v2 使用 JSON Pointer 对 `~`、`/` 编码，额外控制实际通过；原 v1 源码、11 项控制、原 native 捕获及 v1 parser 输出全部保留，没有重跑 native。

## 实际序列化捕获的完整成本与身份

捕获使用独立 candidate-evidence-capture 源码和全新 target-evidence-capture。1841 个源文件中仅既有 test module 增加 JSON 打印，其余 1840 文件字节相同；八个其余候选 Rust 文件及原 5.0 lock 不变。正常 rustup 1.95 入口、2 个 CPU affinity、Cargo jobs=2、每进程 8 GiB 地址空间与 600 秒命令上限。命令真实 exit 0，未超时，wall 483.817585037 秒，child user 856.038246 秒、system 23.053868 秒，累计 child maxRSS 4022364 KiB。这包含编译和测试，不能当成记录开销或性能优势。

实际 ELF 及 .d 已复核来自新 target/source，原 stdout 的两份 owner snapshot 被原样提取并绑定 SHA256 45e5045f1eb0ff2b30562be5dbdff1d1adb4c3d241eb95872b562d07c4a14b48。最终 parser 再读取同一 raw 文件；未改变时钟原值，未重新执行原生代码。原生命令回执 SHA256 为 44d50cd02f8f22b1cc7e51f6e541756c0346c58c1dcd4a19e6645a9f37172508，捕获源回执 SHA256 为 7bb56a1577c257eaa7e1ed855b27927f154728b9319cd80205d987746f4903ff。

## 新 CI 的独立读回

CPQ run 46346496454 的 x64/arm64 原 artifact 分别为 15344850752/15344765864。两份 hash-purpose-controls receipt 均 before==after、精确 fac333/tree d52b633e616e02dd61d7ef61588fb47e6810ef32、tracked_worktree_verified=true，命令都是原 test_hash_use_contract.py，33 项中 1 failure+1 error，根因正是上述 profile 旧 pin。后续 native-library/history records 尚未产生，不能称那些门已执行失败或通过。完整小读回见 CPQ_SOURCE_FAILURE_v1.json；本修复已覆盖该根因，新的正式 CI 仍须在新 commit 实际运行。

另一个 run 46338978154 的 e099 原受压产物，两架构均在 Work deadline，失败页尚未进入 Commit：x64 成功 1 页、arm64 成功 5 页后停止。新 Commit 子区间针对的是此前 Commit 未分类问题，不是本次 Work 瓶颈的性能修复。e099 与 d774、fac333 不混为配对实验。

## 未关闭的原门

原资格入口保持：

    python3 scripts/ci/run_from_zero_host.py -- \
      python3 scripts/ci/run_from_zero_native.py --out ABSOLUTE_OUTPUT_OUTSIDE_CHECKOUT

仍要求原 hosted CI、4 秒窗口、16 个压力 worker 和共享 0.25 CPU。ROG 不满足该入口的 HOSTED_CI_ONLY 条件，本工作没有伪造 CI 环境、修改共享父域或放宽确认判定。只有精确组合源码的原入口实际通过，才能关闭原成本门；当前归因、局部测试和旧历史资格都不能代替它。
