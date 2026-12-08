# 综合审计初稿独立复核

复核对象：`docs/audit/20261207-06bb-system-audit/REPORT.zh-CN.md`。首份完整读取的 SHA-256 为 `1e8f5c8bfdd09ca3fd40c473016dd118dc1a7d4a5e234f866ebcd9811c7a0389`（40,280 字节、352 行）。作者正继续编辑，因此以下以稳定章节和原句定位，不把该 hash 宣称为最终稿。仅在本子任务目录写复核意见，未修改作者工作树。

## 判断

Hepta 当前 HTTP owner、Chain observation v3、schema-4 缺口、真实 WireAck 解码范围、selection 诊断缺陷、synthetic labels、未来收益、HIA 未整合及跨仓 Ed25519 的主体结论与固定源码一致。文中把动态权重分发与分布式推理分开，也没有把不同版本同名 Cell 直接拼成模型。本轮没有发现需要推翻这些主结论的证据。

## 建议修正

| 优先级 | 位置和原表述 | 问题／建议 | 固定依据 |
| --- | --- | --- | --- |
| 应在交付前修正 | §6.2，“canary 失败或版本被撤销时回到已验证的前代快照” | 旧 bytes 校验成功不代表前代仍可使用。补上原 owner 对兼容前代的当前授权、新 generation／新 selection、当前 withdrawal/head 及适用 FinalUse；没有合格前代则停止或隔离，不复活旧 grant | Hepta `docs/modules/learning.artifacts/TECHNICAL.md:95–97,220–222`；`selection.rs:1–7` |
| 应明确语义 | §4.4，“局部 Neuron 推理／适应快速进行”；§6 动态 Cell | 区分快速预取／cache、有界统计／候选与替换 current-run learning artifact。当前 run 的 objective/artifact 不能原地变化；改变已选参数或拓扑应进入新授权 next-snapshot。按已经固定的版本闭包按需获取 Cell 不等于随意热换新版本 | Hepta `docs/DEVELOPMENT.md:122,186,525–529,549`；`learning.artifacts/TECHNICAL.md:83–111` |
| 表述精度 | §4.4，“至少三个独立快照” | 原文是 independently identified snapshots；建议“三个分别固定身份的快照，跨至少两个日历窗口”。保留独立评价／操作者要求，但不要暗示三个 snapshot 自身就是三个独立信任域 | Hepta `docs/DEVELOPMENT.md:728` |
| 表述精度 | §4.4，“complete/delivery/payment 仍未贯通” | 加上 M12 边界，建议“M12 record_costs／complete／bind_delivery／payment 未贯通”。owned-target 自己的 complete phase 和恢复已经真实存在，不能与 M12 结算混写 | `live-owned-retained-verification.json`；原 `HEPTA_HEAD_LIVE_OWNED_TARGET_V1.md:106–140` |
| 证据更新 | §7.2 及 blocker 索引 | 加入本轮 proof-gate 材料修复：初始 13 PASS / 1 ERROR，按原 Git 身份补齐七文件后 14 PASS；`--require-current` 从 missing source 拒绝转为正确资格拒绝，仍 exit 2。它关闭材料复现障碍，不关闭 proof-profile 迁移 | [proof-gate 说明](proof-gate/README.md)、[原始结果](proof-gate/RESULT.json) |
| 发布链接 | 主文开头和末尾的证据索引 | 初次链接检查时目标 `evidence/system-audit-20261207-06bb/README.md` 尚不存在，影响 2 个链接。`../../../` 层级本身正确；创建索引后可解决，不需移动路径 | [链接复核记录](root-report-links-review.json) |

## 已确认无需更改的边界

- §4.1 的原生实验明确是 exact `WireAck` struct 的 9 个 synthetic 解码用例，不宣称整个 HTTP 服务或实际 Node→Hepta 调用已经成立；独立去掉 `deny_unknown_fields` 的红色变体也没有被冒充原始漏洞。
- §4.2 准确区分当前 Agentd 的 `Indeterminate` 与通用 driver 的 provider-qualified `ProvenAbsent`，把跨 peer 缺失误映射描述为将来接线攻击反例，而非当前已经触发的 daemon 缺陷。
- §4.3 正确将 selection 漏绑记为诊断证据问题，保留总体 `HOLD_NO_GO`，没有声称产生越权支付或激活。
- §6.2 的 Cell 集合并集只在完整、同版本、允许组合的依赖闭包下成立；§6.3 正确区分权重获取与跨机器逐层推理，并把 421M encoder／4096 Cells／zero-copy 保留为待验证目标。
- §8 的图保留当前 selection 与 fresh FinalUse 的独立入口，且标为建议拓扑；链确认没有被提升成任意工具或模型运行权限。
- §7 保留 Hepta provider contract、artifact selection、FinalUse 的 Ed25519 边界，没有用 Chain 局部 PQ 组件推出全程 PQ。

## 链接复核的范围

初次遍历主报告与已复制证据目录共 8 个 Markdown 文件，识别 25 个相对 Markdown 文件链接；除上述两个尚未创建的根 README 引用外均能在复制后的仓库结构解析。脚本没有验证远程 URL 内容、GitHub anchor、代码行号或非链接 inline 路径，也不把“文件存在”视为内容真实性。准确检查时的主报告 hash 与每个解析目标均保存在 `root-report-links-review.json`；后续新文件或作者修改应按最终树再检查。

引用的 Hepta 源码固定为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。本复核不给代码、owner、模型或协议新增权限。
