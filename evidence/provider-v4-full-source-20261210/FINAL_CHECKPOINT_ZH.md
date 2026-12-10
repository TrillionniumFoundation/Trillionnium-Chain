# ML-DSA 0.1.3 V4 完整来源对应门：实际 PASS / HOLD

## 结论及范围

在实际提交 `ff296105c8b2adb9173823254e0ef7901f89debc` / tree `f9c1dc9728ac23952e1f176a831484d2ab86bdbb`，完整 V4 reader 实际运行 4.405 秒，exit 0，返回 PASS / HOLD。原 stdout 10,053 字节，SHA-256 `4a3b2ba1c3a818f03158ec468880717edb0523eb4047964fa5fbc4b4e2554488`；stderr 为空，argv/cwd/时间/原 source 见独立收据。没有运行 Cargo、Rust、漏洞或侧信道复现，没有联网填补源码。

| 实际读取 | 结果 |
| --- | --- |
| 原声明域 | 2,676 路径、216,664,608 字节；2,447 不同 blob、213,473,463 字节 |
| 必需新补充域 | 仅 protocol manifest：1 路径、684 字节，分别核基线和当前的 blob/mode/完整长度/SHA-256 |
| 旧输入与 PQ 覆盖 | 7 个 V1/V2 输入逐字节不变，267 个当前 PQ 来源覆盖项 |
| 审阅变更 | 9 项，六 required provider 变更门保留 |
| Native lock | 全部 188 package 与全部边；SHA-256 `b255badd8a690bde171450f1a25449085411ffad53c8b72b21b507585431cea8` |
| 真实 metadata | 132 package/resolve node、26 members、28 manifest/lock 输入、四个直接消费者 |
| 官方发行包 | ml-dsa 0.1.3，56,523 字节，SHA-256 `38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f` |
| Resolver features | provider、hybrid-array、module-lattice、shake 的 zeroize 实际出现在 resolve.nodes；没有推断 compiler-unit 或真实擦除性质 |

所有 qualification 仍为 false，actual_lifetime_failure_bound 为 null。来源和 metadata 对应不等于全部依赖源码审计、密码学安全、全链抗量子、模型进化、FinalUse 或生产资格。

## 原失败与严格后继

原 V3 的两项要求矛盾：六个 provider 变更必须全部包含于 reviewed_changes，而 reviewed_changes 又不能超出旧 2,676 路径。实际旧集合没有 protocol manifest。原 V3 真实配置提交 `5ef164e951072c18cad4d3b1b9756b461e4244cc` 的首次完整执行保留 exit 1，错误为 `new source path needs an explicit coverage-version review`，stdout SHA-256 `61aca612e0b3200a2683c2a3c5215fdc53ea6f0b573150ddb9736715de9ecb7c`。原件没有改成成功。

新 V4 使用独立 reader/config/result 命名空间和必需的 `trnm-pq-provider-supplemental-inputs-v1`。集合精确等于唯一缺失 manifest，禁止缺项、额外项、别名、重复 JSON key 和旧域重叠；两侧完整实际 Git 身份和各自完整 map 摘要均核对。旧 map、7 inputs、coverage、六 required、26 members、四 consumers 以及原 metadata/归档/API 检查保持。详细集合推导和验收在 SUPPLEMENTAL_DOMAIN_CONTRACT_ZH.md。

21 个普通 Python/Git 控制真实通过：13 个原方法体不变、8 个新增方法。执行前后 reader/test SHA 一致，随后提交 `6cbee28694add89d747566321a052a4b370b2429` 逐 Git 对象验证与测试字节相同。完整门实际使用 reader SHA `57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776` 和 config SHA `5c0034033f069427dafc9f4dc33cc728d97d273d9430b3384b077032fe2e92df`。

## 真正的执行来源

新 metadata 来自实际 `33e8a7256f54328c8bb764d3fa09f75bf52fa3a9` / `7fda444731acb216d71e1e765083dc3a3655cb67`，原任务 `1a261092c92-10ced-51b8`。实际 Cargo 为 Mac `1.95.0-aarch64-apple-darwin/bin/cargo`，全部 locked/offline/manifest-path/format-version/filter-platform 参数与真实 cwd 均保留。702,210 字节原 metadata SHA-256 为 `8e5a0522559cf620bb8eb13384a08a02959e7cfd9bb9e3d8e2f0e5f7bf6d2d11`。不是把旧 395 或 b967 metadata 改标签。

新 adapter 只通过原文件 SHA 和精确 JSON pointer 引用原 command/source/job-terminal 字段，原始 JSON 未重写。原任务 exit 0，输出完整且持久；这次任务没有 fuzz 或新 native 测试。独立 fuzz lock 修复归属于 33e8，V4 仅核该 lock 的来源字节；root 的两图解析另有原执行证据。

正常 Git ancestry 保留 948 → b967 → 395、原 V3 5ef、V4 reader 6cbee 和真实 fuzz 33e8；d8c592 正常 merge 两支，ff296 固定新版配置与输入。新增 V4 config 先完整核 1,838 既有 Git 对象及物化集合，再加一条新路径并运行原 generator，保存 check-1/refresh-0/check-0；最终提交前再次 inventory check PASS。没有稀疏删除原路径，没有声称新 inventory 的 Rust 已执行。

## 可移交材料

完整材料目录 `/dev/shm/trnm-provider-v4-deliverables-6e512/source33e8_final03`。`candidate-relative-395.pack` 是真实最小后继包：92 objects、756,297 字节、SHA-256 `de179bcc1b6b6dce19fe58153a3751c9c61ea2cd2c84f3c4f97c4eb79671a068`。普通 Git index-pack 实际 exit 0；需要已有合法的 948/395 基线和其它声明对象，不是全仓归档。导出时工作树干净，指定全部 ancestry 实查成立。

额外全图 strict 检查的首个包装器只保留了非零和 stderr，未持久记录准确数字；旧派生记录中的 128 已明确标为未核实。新相同 strict02 观察实际 exit 128，缺少声明域外 `scripts/ci/run_pon_budget_controls.py` 的 blob `a644a95db1ae359d0d62e36df0fdb6249cdda946`。两份原错误和修正说明均保留。没有伪造缺失对象，没有把普通 pack 解码称为全仓对象闭包验证；V4 声明的 2,676 + 1 域已实际全读。

`complete-inputs-and-original-executions.tar.gz` 保存原准备失败、V3 原失败、V4 普通控制、完整输入 map、原 metadata/H 收据和 V4 全门原输出。紧凑持久检查点另在 `/workspace/scratch/6e512ffe68cd/provider_v4_source395_20261210/source33e8_checkpoint04`：39-object `candidate-relative-6cbee.pack`（382,905 字节，SHA-256 `1538ec701531ae24b41245c2bc35d593904498e2a73d2026efa5f34bbf64b5cc`）与此前 review01/reader-commit02 的两个真实包共同保存完整后继身份，大包已移出接近满额的共享磁盘。

## 当前接线边界

这个 PASS 的执行源是 ff296，不能直接转授最新发布 b69 或后续 merge。旧 PQ-current-V2 workflow 的原失败应保留；需要明确的新 V4 current lane，并维持旧历史域检查。此次没有修改 workflow、旧 frozen pins、QROM 数学、默认入口或授权。CI 接线只读审阅正在以真实 b69 为基准单独进行；实际缺失对象会报告，而不会用旧字节冒充已读取最新 workflow。
