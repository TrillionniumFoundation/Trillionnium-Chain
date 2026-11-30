# 原压力失败、CodeQL 缺证与 SQL 组件负对照

本证据层保留三个相互独立的实际观察。原四秒压力确认、官方 Advanced Security 安全门、当前 5.1 整服务性能仍未获得通过证据。归档完整性复算成功不会改变这些结论。

| 材料 | 原来源 / 环境 | 实际结果 |
| --- | --- | --- |
| [E099 压力诊断](e099/README.zh-CN.md) | e0991042067e775e90ad9604a4bf1890b8cdc754；hosted x64 / arm64；run 46338978154 | baseline 各确认 1 笔；压力各确认 0 笔。两架构都在最后一个 history page 的 Work 到原 deadline，尚未进入 Commit。 |
| [CodeQL 观察](codeql/README.zh-CN.md) | fac333f1ba9c0c376a0987f65bb2a8181a437130；export run 46346496235 attempt 2 | 39 次精确 head / prospective merge API 观察均空，原 exporter 失败。六个 local SARIF 任务成功，但实际 workflow 为 upload: never；配置 HTTP 403 保持 UNKNOWN。 |
| [Context SQL 组件](context/README.zh-CN.md) | 旧 Dalek 5.0.0、debug、计数回调、独立真实 Node fixture | 原五项与新增两项 native 控件 7 / 7；容量 16 的 CPU 小收益 3.94% / 4.97%，容量 0 负对照退步。未运行原压力门，未将结果转给 5.1。 |

## 原件及新复算

E099 的原 1,373,009 字节 archive 含 11 个完整成员；CodeQL 的原 200,145 字节 ZIP 含 210 个成员；Context 的原 365,582 字节 archive 含 35 个成员。三份 whole digest 和逐件声明都随材料保存。本轮在 main 的实际 Python 3.14.3 隔离模式下复算原件，未重跑 native 门、CodeQL 扫描或训练。

E099 原 10 件发布材料逐字保留，包括两个合法空文件。新的迁移复算 normal = 0、-O = 1。CodeQL 与 Context 外层 audit 各保留正常通过、-O 拒绝、同长度首字节损坏拒绝的真实输出。helper 读取固定原件，资格标记继续 false / null。

[migration](migration/) 保留分块来源 version、每块 SHA、原完整拼接和复算回执。第一版迁移器因把 H 的空协调文件当作 archive 分块而拒绝；第二版只在核实这些固定格式空文件后继续，仍严格要求全部 21 / 6 个分块、每块 size/SHA 与 whole digest。该本地包装错误及其失败记录保留，原归档没有修改。

Context 原包装器还存在已单独记录的路径排序误判；其 archive 内容与完整集合正确，原 exit 1 保留。新 Context archive helper 第一版漏带一个原辅助函数而报 NameError，失败源码/输出保留，第二版补回后实际重跑三个控制。它们都是明确的包装错误，不与原 native 7 / 7 或压力失败混写。

## 性能归因边界

E099 的 successful Work 已包含嵌套 Host checkpoint CPU，不能将两者相加。共享 cgroup 的 kernel usage / throttling 包含其他线程与攻击客户端，也不能直接当作某一个请求的等待栈。两架构分别只接受 1 / 5 页后在下一页 Work 失败；不能把另一个旧 d774 epoch 的 Commit 未明归因移到此处，也不能以跨 runner 波动归因于依赖版本。

Context 仅测 SQL prepare 组件；41 / 64 条 CPU 大于 wall，原采样顺序为外层 CPU、内层 wall。因此 CPU/wall 关系保持 UNQUALIFIED_SAMPLE_ENDPOINT_ORDER，没有伪造容差或 wall 加速结论。原构建/实验总成本、资源、ELF 身份及 .d 都在 archive，未从收益中省略。

## 后续可审工作

当前下一步是保留 #1043 → #1045 的并行源与 #1046 的 native 观察，通过真实共同祖先 fac333 合流并重算全部 current bindings，再正常推进既有 main-base integration candidate。原 2613 frozen pins、全部安全门、4 秒 / 16 worker / 共享 0.25 CPU / 200-row guard 和判定不变；不进行 main merge 或 production activation。

新组合 head 的实际 CodeQL / Advanced Security 与原 hosted CI 必须重新观察，不能叠加父分支的旧通过数。后续成本定位逐次核对真实到达时间、Work 总 CPU、嵌套 Host 和共享父域统计；单次样本不构成系统的既定性能下界。

本层父提交为 b6469d34a60caeb6f82f8172fe5dcc2e77e2c0ef，只添加证据；原 source、workflow、预算和权限配置保持其父树身份。
