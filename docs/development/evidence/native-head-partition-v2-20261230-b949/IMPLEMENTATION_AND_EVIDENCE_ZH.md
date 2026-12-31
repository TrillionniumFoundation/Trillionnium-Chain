# Native Head 完整分区 V2：实现与实际验证

## 固定源与当前结果

基底 Trillionnium-Chain：8ec1f0edb1258f0a66386e58aba0ddc1a3df585c，tree 3ffd163a4a083887192e5bd7cc45b739eb4bce95。

- 分支：feature/chain-native-partition-v2-20261230-b949。
- Mac 工作树：/Users/qianqi/hepta-chain-native-partition-v2-20261230-b949。
- 原 HeptaRuntime 本地 Git 通道实际创建，原管理员查询返回 ProfHepta，origin 为规范 HTTPS 仓库地址。
- 原 scripts/project-preflight.sh --dev 在编辑前和测试前通过，26 个 packages。
- 原两份 V2 源字节完全恢复；另新写独立回归，未改旧 formal、V1、hook、项目守卫。
- Mac 实际注册 21 方法：18 passed /3 native skipped，unittest 0.100 秒，测试子进程墙钟 280865959 ns。没有假 native producer。
- 当前尚未 commit/push；原 staged gate 因历史对象缺失拒绝，原通道读取该对象超时。
- 本次 18 项是新回归的实际结果，不是缺失的旧 17 项原测试/日志的重建。

## 新增源码

| 路径 | 字节 | SHA256 |
|---|---:|---|
| scripts/dev_native_head_partitions_v2.py | 6571 | dd0fc68cd6c62e6a78f79c95d6cd1c7437d4a611de2f50a9e16264d8eb66b6e1 |
| scripts/dev_native_head_evaluation_v2.py | 12011 | 9a374d78a8f150d91bd68a76231b5c58ef1de20043cd3db41c2dc48ce852f63b |
| scripts/test_dev_native_head_evaluation_v2.py | 19570 | c10520eec447e89d5179a4ed3438ad0fd401abd93c50084cbf2d92cfa048dbf9 |

## 完整分区与实际调用

training、calibration、future、retention、next_use 五类必须全部声明。空 calibration 仍须提供正确的空正文 SHA256、0 字节和 0 行。training 至多 16384 行，其余各 4096 行；future+retention 合计至多 4096 行。每正文 16 MiB、全组 32 MiB、单行 64 KiB。

每个角色的每行都检查完整字段、Q24 特征、特征摘要、target action 和来源标识。task_id 全组唯一。cluster、source event、outcome receipt、feature digest 跨角色不得复用；同角色的这些身份可复用，task_id 仍须不同。parent/candidate 对同一已验证评价输入的成对回放合法，它们不是两个要求独立的数据分区。

固定子文件通过一个目录 fd 打开；O_NOFOLLOW、普通单链接文件、大小/行数/摘要、fd 稳定身份和最后整组路径/fd 身份均验证。返回私有不可变 bytes。这里是受控目录读取，不是跨文件原子事务，也不证明全部祖先路径不可变。

execute 从完整正文读一次私有快照，只用它投影到原 V1 native 数值协议。完整 training/calibration 数值正文已验证并保留；原 evaluator 仍只消费 training 的原元数据投影，calibration 不被冒充训练或评价。后续沿原 measure_arm 执行 parent、candidate、selected next_use 三个独立冷进程，原选择/算术/成本/readback 语义保持。

review 从保留的五类正文重新做完整检查，再复验原 native 请求/结果/成本/冷进程身份/顺序/选择。V2 使用独立 admission/run/completion 命名空间，绑定六个 reader/collector 源和完整分区声明。外层 inventory 前后再次核对；重算 COMPLETION 的 inventory 不能掩盖独立 admission pin 绑定的正文篡改。原物理 output_directory 绑定保留，不能声称 archive 可任意迁移路径后通过。

所有摘要只表示内容身份，不是授权、真实用户来源、真实训练历史或统计独立证明。

## 实际回归

18 个已执行方法覆盖五角色私有正文保留、空/非空 calibration、全部训练/校准数值行、10 角色对×4 种来源身份的 40 类重叠、task 重用及合法同角色复用、独立 admission pin、精确 roster、摘要/字节/行数/总量界、final newline/空行/超长行/重复 JSON/NaN、symlink/hardlink/目录 symlink/相对路径拒绝。

另外实际安排 os.replace 与原位写入/fsync/mtime 竞争，验证读取期间拒绝；mock 只安排真实 fd 读时序。返回 manifest 不共享可变存储。parent/candidate 使用同一查询。实际 V2 execute 在任何 child 前拒绝重叠，实际 review 在后续 archive 声明前拒绝 training 正文改动。

3 个未执行的真实 native 方法分别是：三冷进程 Selection/readback；NoUpdate/parent next_use；合法执行后 training/calibration 篡改与重算外层 inventory 仍拒绝。要求 Linux、真实 head_snapshot_eval ELF、与实际二进制/源相符的 hepta.cell-head.snapshot-evaluation.build.v1 manifest。

环境变量为 TRNM_NATIVE_HEAD_EVAL 和 TRNM_NATIVE_HEAD_BUILD_MANIFEST；可选 TRNM_NATIVE_V2_TEST_ARTIFACTS 保留原运行目录。不得用脚本 stub、修改 platform 条件或将 Mac skip 当通过。provider 当前归档没有可复用的该 ELF/manifest；既有 Linux codex CLI 身份不能替代。

## 原发布 gate

job 1a2c9ab3900-13a23-5e 的原 pre-commit 返回 2：

    fatal: git cat-file ce6accddbe111d43accd85ace3027b35bfdfe284: bad file

这是 V26 引用的冻结 V2 历史 review_blob。守卫用 git --no-replace-objects -c protocol.allow=never 及 GIT_NO_LAZY_FETCH=1；须恢复真实原对象，不能跳过检查或替换历史 pin。该 job 后续读取稀疏旧 fixture 超时，不能算通过。

job 1a2c9b1c3d0-13a23-9e 重新验证 ProfHepta 和规范 origin 后，原 gh API 精确 blob 读取在 20 秒超时；尚未写入替代对象，未 commit。完整 traceback 已保留。

静态读取 project_boundary.py 988–1055、1167–1170：当前 V26 只接受 reviewed source checkpoint 与精确 metadata child；已提交 metadata child 的 staged 模式要求 clean index，未来 marker >26 拒绝。这是后续可能触发的规则，实际 gate 当前先停在历史对象缺失。正规 source-successor 如有需要须交精确源与 gate 证据独立审查，不得修改守卫仅为放行，不得换仓库/连接器绕 Chain 通道。

## 仍未闭合

真实 trainer 全输入历史、数据来源真实性、原 source/withdrawal owner、统计独立；native learning checkpoint 回放、owner adoption、真实后续用户使用；奖励/结算/共识/生产激活；实际 Linux 三项验证；原发布 gate 和 GitHub 最终推送。

成本仍只覆盖三个 owned 子进程，不包含 Python 分区解析/归档、原训练和全平台成本。所有原 authority/status false 字段保留。通过的测试只关闭本文件明确列出的分区功能约束。
