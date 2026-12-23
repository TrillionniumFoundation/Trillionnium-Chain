# C 提交的有限 Native / CLI 验证与原始证据

**当前状态：V3 被运行时记录为取消，退出 -15；前 10/23 阶段有 PASS 回执，全套 Native / CLI 资格未完成。** 此目录不是完整 PASS 交付，不能据此放行要求 Native23 的发布门禁。固定代码提交是 `384220a665ef27bd830a0e873829c550fefea9b0`，其父提交为 docs-only B `4fc999640173c949c2bacf8e6544b8982c9047bb`。这里只记录限定功能验证，不代表完整链、完整 Node、生产网络或跨仓 Hepta 智能闭环已完成。

## 三次尝试分别保留

| 尝试 | 原 job | 实际状态 | 已执行阶段 / 测试范围 |
| --- | --- | --- | --- |
| Native C V1 | `1a2a331dc88-d253-13747` | FAIL，来源准入提前退出 | 0 个阶段、0 个 Cargo 构建、0 项测试 |
| Native C V2 | `1a2a3397385-d253-137eb` | FAIL，历史 A 实体守卫提前退出 | 0 个阶段、0 个 Cargo 构建、0 项测试 |
| Native C V3 | `1a2a34f2276-d253-139e2` | CANCELLED，退出 -15，非超时 | 前 10/23 阶段有 PASS 回执；余下没有完成结果 |

V1 在外部控制器的二次 Rust include 扫描中，把由 `include_bytes!` 携带的旧源码文本误当作实际编译入口。V2 的两行修正保留原 `source_census()` 完整结果，补充闭包只从三个当前 CLI 实际入口开始，再取完整并集；没有补造不存在的仓库文件，没有略过真实 include。原失败见 [v1-summary.json](early-failures/v1-summary.json)。

V2 通过上述来源准入后，在外部控制器附加的历史 A ELF 实体检查中停止。限定盘点结果是原 6 个 capture 与 6 个 Cargo 路径均为 ENOENT。原失败见 [v2-summary.json](early-failures/v2-summary.json)。两次失败的原输出与来源快照保存在 [early-failures-v1-v2.tar.gz](early-failures/early-failures-v1-v2.tar.gz)，逐项身份及未转移原件见 [manifest.json](early-failures/manifest.json)。

## V3 取消的原始终态

[runtime-final-status.json](runtime/v3/native/runtime-final-status.json) 是原始扁平运行时回执：733 bytes，SHA-256 `cde2d6338b8ce709f63d5e001adb2765839c0c1eee157a5cec1848c7015df3a7`。回执时间为 2026-12-23 14:51:00.306 UTC，明确 `cancelled=true`、`exit_code=-15`、`timed_out=false`、`automatic_retry=false`，两路日志完整、已同步、无截断。本审计代理未调用项目取消或重启接口。原元数据中存在 `cancel-request`，但没有 actor / reason 字段；取消原因尚未确定。

[stdout.raw](runtime/v3/native/stdout.raw) 为完整 3,780 bytes，SHA-256 `111649e5f4962a66a42f01a00bad54bf899973cb457558c76668fef6de969a2e`；stderr 为 0 bytes。原始逐次 read/status 及连续 offset 核对见 [collection.json](runtime/v3/native/collection.json)。这 10 行阶段结果确认：preflight、fmt、metadata、standalone，Node 原初始化完整阶段，以及 default 的 15 项账户读取和 4 项单独回归。Node 原初始化报告确认两 profile 各 5 个原方法、8 次实际 CLI 调用、6 个新 Cargo 产物；不把这些原 CLI 调用混成后来新增的 7 项 Cell CLI 测试。

取消本身不是测试失败，也不是全部测试通过。没有完整 23 阶段的最终结果；新增 7 项 Cell CLI 测试没有本次完成回执。不会把准备包、已完成的前缀、候选版本的测试或原 A 的通过记录改标成 C 的整套 Native PASS。此前无新增 stdout 的观察只说明日志没有增长，不能替代进程终态。

取消后的原件、限定残留观察和完整归档见 [V3 取消证据说明](v3-cancellation/README.zh-CN.md)。实际核对的原 12 路径中，6 个 capture 完整内容双读与原收据一致，6 个 Cargo 路径 ENOENT，其他错误 0。严格归档器 V1 对缺失 Cargo 的实际拒绝保留；经精确可用性约束修订的 V2 只读归档成功，原 Native 状态仍是 CANCELLED。压缩包保留 276 个原件，另登记 19 个未转移原件身份，来源身份共 2,394 项；这不补齐原运行缺失的最终 guard。

## 历史 A 的实体可用性缺口

[inventory.json](historical-a-gap/inventory.json) 是限定 12 路径观察的原件：6,925 bytes，SHA-256 `16095d060ac506c80197d3fab0224537bfec0949408b7a0b5439a5c31333d09a`。[original-six-role-receipt.json](historical-a-gap/original-six-role-receipt.json) 保留原 A 六角色的既有 bytes/SHA 和 capture/Cargo 路径：2,666 bytes，SHA-256 `6963cea144cf3bd3d9fd1e0e5d66eb911881a7096313f4032743188096117d73`。

实际含义为 `historical_a_continuous_physical_preservation=false`：历史 ELF 可用角色数为 0，原记录路径缺失数为 12，原身份收据仍保留。没有取得缺失实体的当前 bytes、inode 或 mode，没有进行全盘搜索，也没有确认删除、移动或失效原因。原 A 的既有 PASS 记录和这次物理可用性缺口是两项不同事实；不能用 C 的新 ELF 填补 A 的历史身份或声称重验 A。

V3 只将该附加历史守卫改为严格绑定此原 inventory 和原六角色收据的实际缺口观察。每个原路径在每次 checkpoint 都必须实际返回 ENOENT；权限错误、其他错误、任意新出现文件或链接均拒绝。不存在通用 `allow-missing`。原 qualifier、23 阶段、命令预算、当前来源/工具/emission/Git/Cargo 配置守卫和当前新 ELF 实体检查保持不变。

## 固定输入与计划范围

C 的完整审阅差异是 8 个源码或开发文档路径加 30 个明确新增审计证据，共 38 个路径。28 项累计 source manifest 原字节的 SHA-256 为 `52ddb48554f0152f49e778c41d12fa4b79dbc2fa88e5821927526fe352674a00`；30 项 audit-additions manifest 为 `99b07ccb55ddf79131f128a1829781ad63a25deca8a5b4286362c158d9e0b0c9`。原 B 的 669 个审计文件另须逐项保持 bytes、Git blob 与 mode 不变。当前编译来源并集数量由实际源码计算，不沿用 A 的旧分母。

V3 固定入口 SHA-256 为 `2bdb5edd4663e7ffa8b471288385f9b33ae3d3f3cf7c0568e99f5534f89d8348`；helper 为 `5c55f0620ed3e84c9254d8ac175387c30b59771f66a0af79c5cb030c7a200aa7`。执行入口、精确差异、准备收据和合同形状放在 [controller-revisions/v3](controller-revisions/v3/)。准备文件本身不是执行 PASS。

计划中的 23 阶段由原 A 的 18 个有限阶段和 5 个 CLI 阶段组成：standalone 的 8 项 Rust、14 项当前源码、2 项历史源码检查；Node 原初始化 qualifier 的两 profile、每 profile 5 个原方法、共 8 次 CLI 调用及 6 个新 Cargo ELF；两 profile 各 21 项附加回归；限定严格 Clippy；新 CLI harness 的精确 7 方法与限定 Clippy。Rust list 输出用于确认方法清单，不算一次实际测试执行。

新的 6 个 Node ELF 和 2 个 CLI ELF 都必须从独立 V3 target 实际编译，不执行原 A 二进制。原 Node15/16 emission 仅在全部原 bytes 与来源绑定相同的条件下复用。所有 Cargo 命令保持 locked/offline；Cargo 配置候选路径必须与已审阅的缺省状态一致。

## 证据与推论边界

归档保留每次实际存在的 stage、command/stdout/stderr、qualifier 子收据、完整来源身份快照、工具与环境身份、控制器原件、运行时启动及终态。V3 的原 summary 在观察时缺失，这一事实明确登记。大的来源快照只放在压缩归档内；仍存在但未转移的大型 ELF 和原 index 逐项列出完整 bytes/SHA 与排除理由，已经缺失的 Cargo 路径单独登记。身份清单不等于完整仓库源码字节归档，也不承诺外部实体会永久可用。

本目录不执行共识研究、密码攻击、数学困难性评估、公共 WAN 吞吐实验、模型训练或生产激活。新 CLI 的 7 项测试是有限 loopback CLI/TCP 功能验证；它们不证明模型学习价值、持续去中心化进化、跨进程 owner 管理或整个 Hepta 产品闭环。
