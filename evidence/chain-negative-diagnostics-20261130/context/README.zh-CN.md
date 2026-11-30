# Context 原归档的独立复算

本目录保留原 365,582 字节归档，未重打包；SHA256 为 `781f1efec7797411a192fcb7daa59958323e8af9d1733f2a4c486094e20799dd`。归档内共有 35 个普通文件，包含 34 项原材料及原 `FILES.json`。内含完整源码投影身份、两处 SQL 候选补丁、实际编译和测试日志、64 条样本、ELF 身份及 .d；不包含 619 MB ELF 本身。

[原实验报告](ORIGINAL_README.zh-CN.md) 的全部结论与限制保留。两处 `prepare_cached` 在默认容量 16 时仅给出该组件约 3.94% / 4.97% 调用线程 CPU 改善，容量 0 负对照退步；这是旧 Dalek 5.0.0、debug、计数回调的工程观测。没有运行原 hosted 4 秒 / 16 worker / 共享 0.25 CPU 门，也没有为当前 5.1 源或整服务授予性能资格。CPU 与 wall 的采样端点不一致；41 / 64 条 CPU 大于 wall，保留原值并保持 CPU/wall 关系不合格。

原包装检查器因两项路径排序顺序不同而退出 1；[原排序诊断](ARCHIVE_ORDER_FINDING_v1.json) 确认全部内容及集合完全吻合。错误仅在原打包程序比较 pathlib 分量排序与路径字符串排序；没有重写归档来掩盖它。本次按完整固定成员集合和逐件摘要校验，保留排序差异。

新的 `audit_context_archive.py` 只读取固定 archive，不抽取或执行其中代码。它先核 whole SHA、原 35 项集合及每件 size/SHA，再使用原 helper 的完整计算主体独立复算相同 64 条样本、4096 次 header 调用、每条 384 次回调与精确有理数。原 helper 仍逐字保存在归档内；外层 helper 的变化仅为固定归档读取、完整成员校验和输出 archive 身份。

```sh
python3 -I -S -B audit_context_archive.py
```

正常复算与 `-O` 拒绝、同长度 archive 首字节损坏拒绝的真实输出和时间见 `REPLAY_RECEIPTS_v2.json`。这些是本轮证据复算，不是新原生训练、压力或安全扫描。原所有资格 false/null 不变；生产性能提议仍未接入。

本轮外层 helper 的第一版漏带原 `positive_integer` 辅助函数，正常复算实际退出 1 / NameError；失败源码与原输出保存在 `failure-v1/`，原第一版 receipt 保留。第二版恢复这一原函数后重新运行全部三个控制，未改原数据或阈值。这个包装错误不转写为原 native 测试失败或成功。
