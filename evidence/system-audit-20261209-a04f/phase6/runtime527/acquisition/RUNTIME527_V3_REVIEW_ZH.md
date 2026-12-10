# Runtime 5.27 V3：获取、校验、转送与原 28 项离线控制

**PREPARED_NOT_EXECUTED。** 新 workflow 为 `trnm-a04fb8df-runtime527-offline-cpu312-03`。完整机器计划 `runtime527-acquisition-offline-v3-proposal.json` 为 18,474 B，SHA256 `fe9b097753a4f8d160ff3e12e69573336a433b41623f0f0b6638caac0022e69f`。其中包括各阶段真实工具参数、固定幂等键、输入工件、资源与失败规则。完整下载、片段复制、缓存转送、安装和原 28 项模型测试均尚未执行。

## 固定源码和完整 payload

| 对象 | 长度 | SHA256 |
| --- | ---: | --- |
| 原 14 源 / 28 测试 capsule | 364,953 B | `4f76db7c1216bb6cfa7a0d200c3d0c69cb1d6806015368a02675392a164c0271` |
| 新获取输入 | 22,421 B | `4186c3b3a81631b3c30baa2fb78b6ea4315554a0fa2dae25b36bff5d44478d47` |
| 准备 capsule | 57,760 B | `0514a5ebf67dd86d8cbefea94607c783f8ce15285106473bd988f07888613121` |
| 准备脚本 | 2,225 B | `ab1ab3f52ddf92e4dfd632046336611869173264ec4dfa62e5923ac37aa0eb1a` |
| ai395 获取脚本 | 20,340 B | `505f0e9ce8c97e6225b74d5720e6188e89f8040de54ca97ad1976135647755da` |
| ROG 离线 runner | 26,679 B | `31dea59d83f054e5749a0fc7214bfe8dac4829cd312da6196c55a611ada8f409` |

`runtime527-v3-complete-47-payloads.csv` 逐项列出 **46 个模型 wheel + 固定 pip 26.3** 的名称、版本、文件名、精确长度、完整 SHA256、官方 URL。CSV SHA 为 `98b8a366a22f5ea76a6d0819701984d7c0de57d7312633d9f73eaeeb0fdde0b0`。总 payload **254,272,932 B**，其中模型依赖 **252,321,981 B**、pip **1,950,951 B**；确定性的 ZIP_STORED 缓存应为 **254,280,682 B**。

原双平台 lock 的 SHA `b268444fae314544ac776aca7b0c84aaa8bb3be559aa69fe6c9fb04d586b9e3a` 不变。新 4,589 B 的 x86_64 离线执行 lock，SHA `f90b011d0eba55e11c42a7f42400caed32715c865ad57235214e92e5c87e251a`，显式保留原 46 个版本和该平台完整 wheel hash，配合本地 `--find-links` 使用。它是新的派生执行输入，不覆写原 lock。原 14 源文件、adapter 和 28 项名单不动；旧/新 runner 的 TEST_CODE 常量及 14 源终态哈希函数已逐常量/AST 对比一致。

## 单一 workflow 的阶段

| 阶段 | 主机 / 独立路径 | 资源和期限 | 必要门禁 |
| --- | --- | --- | --- |
| 新私有准备 | ai395 `/home/qq/chain-a04f-runtime527-wheelcache-03` | 30 s / 0.5 CPU / 128 MiB | 目录不存在，capsule SHA、2 份来源文件均正确 |
| 复制旧片段 | HeptaRuntime Mac，`rog-ts` → `ai395-lan` | 120 s，流式 scp -3 | 原文件前后版本/SHA 不变；接收片段 SHA、长度相等 |
| 完整获取 | ai395；3 个 I/O worker 共享 cgroup | 540 s 软期限 / 600 s 监督；1 CPU / 2 GiB | 47 完整 SHA、49 个请求、来源终态哈希、ZIP；结果目录 ≤1 GiB |
| 新接收目录 | ROG `/home/qian-qi/chain-a04f-runtime527-received-cache-03` | 20 s / 0.25 CPU / 128 MiB | 获取已通过，目录不存在 |
| 缓存转送 | HeptaRuntime Mac，`ai395-lan` → `rog-ts` | 300 s，流式 scp -3 | 单一固定 ZIP，来源/接收端 full SHA 同意 |
| 离线控制 | ROG `/home/qian-qi/chain-a04f-runtime527-offline-cpu312-03` | 600 s / 1 CPU / 2 GiB / nice 10 | 独立 47 payload 校验、真实安装报告、原 28/0skip、终态 14 源 + 47 payload + ZIP 哈希 |

每阶段固定独立 durable key，共同绑定上述一个 workflow、输入和 capsule。失败或未知只沿原身份回读，后续依赖阶段不启动，不变更账号、改 ledger、覆盖旧证据、悄悄回退下载或扩旧 v2 预算。实际完整 ZIP SHA 是唯一运行后才能确定的输入值，必须同时匹配获取结果、来源回读与接收端回读，才交给离线 runner。

只读 preflight 已证实新目标不存在，ai395 / ROG 分别有约 234 GB / 287 GB 可用。开始时仍执行 create-only。Mac 两个既有 SSH 别名的 BatchMode / StrictHostKeyChecking 连接已实际成功；大文件转送尚未验证。Mac 传输不宣称有 Linux cgroup MemoryMax。磁盘预算是终态检查，不是硬配额；ROG 的 2 GiB 统计包含收到的外部 ZIP。大 payload 不进入共享 scratch。

## 片段、范围与合并

只读来源为原 v2 私有 tmp 中 **66,846,720 B** 片段，完整片段 SHA `b3bce149b8552aef6b9481e0ebd6c85e7c7e625ce31631baa7980eba56dc5409`，单 hardlink / 稳定版本由 h_file_info 留证。这个 hash 不能被描述为完整 Torch wheel 验证。它只复制到新 inputs；原目录和文件不改。

| 分段 | 起始字节 | 含尾字节 | 长度 |
| --- | ---: | ---: | ---: |
| 0 | 66,846,720 | 106,023,875 | 39,177,156 B |
| 1 | 106,023,876 | 145,201,031 | 39,177,156 B |
| 2 | 145,201,032 | 184,378,186 | 39,177,155 B |

每段必须 HTTP 206，精确 Content-Range / 总长度、Content-Length（若提供）及 If-Range ETag `"c4239c4b206224932d065bb1b2971ab6"`；200 或范围变化立即失败，不回退整包。按旧片段、0、1、2 合并后，必须对 **184,378,187 B 全文件**验证 SHA `7417d8c565f219d3455654cb431c6d892a3eb40246055e14d645422de13b9ea1`。新外网 payload body 上限 **187,426,212 B**，不含 TLS/HTTP 头和内部 SSH 开销。无自动重试；并发请求失败后其他 worker 停止，已在途读有 ≤15 s socket timeout，另有整体监督器。

另外 45 个模型 wheel 与 pip 从固定官方 URL 完整获取并核验 SHA。封装 ZIP 时再哈希实际写入的 47 份 bytes；接收后先查全 ZIP，再逐项拒绝额外/重复成员、目录、链接、错误压缩形式或长度，独立校验每个完整 payload。范围探针成功不能外推全包成功或持续吞吐。

## 离线执行和证据边界

入口为 `/usr/bin/python3.12 -I <SHA 已核验的新 runner> <已共同核验的 ZIP SHA> 254280682`，stdin 仍为原 source capsule。必须实测 CPython **3.12.3** / x86_64 / glibc ≥2.34 和真实 1 CPU / 2 GiB cgroup，并固定单 CPU affinity。ai395 的 CPython 3.14.4 只处理 opaque 文件字节，不安装或运行模型；不会替换固定 cp312 wheel。

私有 venv 使用 --without-pip，固定 pip 轮子本地 bootstrap。模型安装核心参数为 `--no-index --find-links <private wheelhouse> --only-binary=:all: --require-hashes --no-cache-dir`；每项安装 URI 必须为对应私有本地文件。46 项版本/hash、pip check、所有 distributions、Torch CUDA/HIP 均为空分别检查。offline 指本地依赖、tiny fixture 和既有 HF 离线开关；没有宣称 OS 网络隔离或测得零网络包。

实际测试必须为既定 **7 + 13 + 8 = 28** 个唯一 ID，0 skip / 0 failure / 0 error。最终还要重新读取 14 源文件、47 缓存 payload 和收到的 ZIP。进程/收集器 exit 0、获取 PASS、本地辅助控制通过均不能独自算模型 PASS。

本地新增 **10 项小型传输/格式控制 PASS，0 skip**，结果在 runtime527-local-transport-controls.json。它们覆盖被忽略或改变的 Range 在 body 读取前拒绝、短文件/hash 错误不发布、链接/尺寸拒绝、ZIP 格式和冻结源不变；没有下载、安装模型或运行那 28 项控制。原 v2、旧 Kaggle02、新 Colab inventory 的失败/未知各自保留。任何此处通过都不等于完整模型 qualification、原 campaign、共识证明或主网就绪。

## 执行前收紧：拒绝全部 HTTP 重定向

旧未执行审阅包的 16 份文件按原 hash 保存于 review-before-redirect-rejection/。新 FrozenRedirects 对所有目标（包括相同官方 allowlist 内目标）直接拒绝；新增实际 http_error_301/302/303/307/308 handler 控制确认 parent.open 未被调用。因而本程序每次 fetch 至多一次直接 GET，49 为 payload GET 尝试上限，不是 TLS/HTTP/SSH 全部网络包计数。原 9 项小控制保留，总计 10 项；模型测试分母仍为 28。所有六阶段 key、下载字节上限、原 540/600 秒预算、原 capsule 和离线 runner 不变。
