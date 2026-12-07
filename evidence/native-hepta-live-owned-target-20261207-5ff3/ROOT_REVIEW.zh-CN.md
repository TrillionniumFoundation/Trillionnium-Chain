# 根审阅：固定原生进程与 Chain 持久化执行记录的实际连接

审阅对象：本地受验源码 1a51f678f476e42da9dfd2628f9bb45bef0d79a5，完整树 85d7c36eb21a69b5a88733b89eaccdd346336eca；远端等树源码 bb7bb98ee78b32122a15c9a4fcaa6906786041c0。执行证据本地 af8f772a094b9bab910e8a4b5a02e520bb00a2ba 对应远端 932491a8f0b513d955195c141c6f55ab16407a38。分层草稿 PR #1075。远端发布映射不构成新的执行次数。

## 独立读取范围

从 source-export-1a51 的 git show 不可变导出完整阅读 owner、bridge、target_owned、process_entry、owner_tests、实际 driver 和说明七件；阅读相对 b008799dfd1ee37239439498274dd18f229856e3 的全部既有源码、inventory 与 pin 修改差异。另全文读取最终 head-pair codec/metadata 与 grading 模块，核实元数据接纳不会执行 Q24 数值计算。

完整读取最终 native-tests.log（13959 字节，SHA256 64f2e66887e52f4dccb31916892b313b84dca0845635ac63af9b3125dcd280fd）、strict-clippy.log（5b314164c34a2496c60a53c96998a9b44145c8e3ae2e8fac5c4325cae67e0690）、24 个实际命令 receipts、SUMMARY、RESULT 和命令索引。通过精确远端提交另全文回读 normal fresh、实际数值拒绝以及 Running / Computed 后冷恢复四份原 stdout，并读取错误镜像拒绝和原 Node/M12 begin 控制输出。

关键新源码 SHA256：owner 587e3693b5ac8e0888eb00c0986042e37f82b6bd22a76b695f1a15e79c716e8a；bridge 843724c96c788b1a58c474bc67e6f1907ff3b456686a09805143a8380f9bfd59；target_owned dcec9c203175944ecdf4f3bfd6178928fbb659857f2c71575c03f1260b1a1d98。原 stdout 的 Git blob 分别为 a6c60a14e01e4a4f886dae9b9af5c299e803d13e、1b712746babf145e9543a5fc4d9dcb4881862d0c、c83dc9819f5088398c9144cc0fe6a40460f2b5e1、f0415b3ff009d7b90ec62263b08f46ec1fabed0c。

## 实施关系

实际 bootstrap 在目标 journal 的 IMMEDIATE 事务内要求空历史，创建全新私有 process-owner。native 身份是当前实际运行的 whole ELF，核对磁盘文件与 /proc/self/exe 的设备、inode、完整哈希；不是调用者提供的 ELF pin。cold open 要求原 owner、相同当前镜像、固定 embedded bridge/adapter 与 Python 镜像，且不会自动补建或替换半完成安装。

新请求先执行 metadata-only admission，再走原 Target Intent、真实 Node/M12 的 reserve/New begin 与 Running。数值点积只由实际原生子进程执行。Python bridge 先发固定 READY；父进程在实际子进程仍未回收时读取其 /proc/PID/exe，再通过匿名 pipe 发出 nonce、请求和路径。固定 adapter 使用原 sealed-memfd native 执行及原 wait4 collector。返回值同时绑定本次 owner、target、operation、nonce、request、native/Python/bridge、argv、原输入和严格数值输出。

完整审阅中没有发现从外部历史输出文件直接构造该内部 LiveOwnedComputation 的路径。Pending、Computed、Persisted 与内部 live 值均没有 Clone / Deserialize；持久化 Complete 后才释放本次结果。任何已进入 Running 的不确定失败都不重新派发，不能因“尚未拿到成功结果”自动补一次执行。

这里的 Fresh 枚举是公开的计算输出，不应被后续模块当作不可伪造的执行能力。一个消费者若需要一次独立评分，必须接入仍然私有的实际 live / Persisted 阶段，而不能仅接收公开结果枚举、PanelPrediction 或其 JSON。当前代码本身明确没有授予这种评分权限，因而这属于后续接口约束。

## 实际观察

最终三个 example 分别 40、28、40 项通过。两个 target suite 各自的一个 ignored 项是由父测试在新进程显式执行的 child-only 入口。共有测试重叠，不能写成 108 个独立测试；新增 owner/decoder 回归为 5 项。strict Clippy 实际 -D warnings 通过，原生 ELF 构建通过。

实际部署 ELF 为 13038592 字节，SHA256 5c72647b6d9f69a84d6c867ca06faa98be552021bcb575cc8693467cde66f916。Cargo 输出原有 hardlink，第一次 external prepare 正确拒绝 HEAD_LIVE_FILE_ALIAS，0 worker；把完全相同字节复制为私有单链部署文件后运行，不修改源或放松 gate。

最终外部实验包含 24 个 CLI 命令、5 次固定原生 worker 调用。normal stdout 是 FRESH_UNQUALIFIED_COMPUTATION，raw wait4 CPU 85840000 ns、wall 134659677 ns。其声明标签 future delta 为 +1、retention 原成功保留；这是合成标签关系，不能解释为独立未来收益。M12 costs/completion/delivery/payment 均保持 unset。

三个实际进程分别在 Running、Computed、Complete 边界 exit 77，实际 worker 次数为 0、1、1。冷恢复分别仅见 running_unresolved、running_unresolved、complete 历史，不生成新 live 值或再次派发。单独恢复 Node/M12 后，保留的目标仍拒绝派发；原 operations.begin 控制确实返回 New，说明控制恢复了原 owner，而不是靠其仍记着 old begin 才拒绝。

把 owner 中 native 镜像改成另一个 ELF 并重算描述哈希仍收到 HEAD_LIVE_OWNER_BINDING。有效 metadata 但实际输出越界的一例执行一次后产生 REFUSED_UNSETTLED、保留观测成本；其冷恢复不重算。元数据成功不是数值成功。

第 15 个命令后的整个目录一致性断言失败被保留。独立只读 SQLite 复制控制重现 WAL/SHM sidecar 创建，主 DB 字节不变；随后只用原实际 checkpoint 与 owner 文件哈希做恢复核对。此处没有把原未持久化的目录快照重建成“原断言通过”，也没有重跑此前四个 native worker 来获得更好记录。

## 仍需保留的限定

原 live 值是一个具体可信本机调用的结果。same UID、管理员、kernel、动态 loader/library、Python 标准库仍是信任假设。KERNEL_PREEXEC.json 可被同 UID 代码改写，不能称为远程、独立不可伪造的证明。固定镜像本身没有创造缺席的外部 Evaluation owner。

RLIMIT_CPU 是同 PID 含 preexec 的整数秒绝对上限。它不是合同的纳秒预算、整个后代树总预算、所有 retry 的总预算、准备开销或 GPU 上限。metadata、镜像/文件哈希、bridge 准备在现有 collector 范围外；观测字段不自动进入 M12 计费。正常控制也没有运行到 CPU 上限；先前 Stage5 的真实忙循环 SIGKILL 证据另行保留。

目标 journal 防的是本机精确 operation/task/claim/worker identity 的重复执行。修改描述后语义相同贡献、Sybil、全网唯一贡献以及整个 host/target 同时回滚不在当前证明内。不同本地目录不构成不同管理员。

完整 Cargo graph 135 节点、26 workspace 包不变；原 frozen 2650-path roster 没有直接覆盖这些新 example body。其 HOLD 不能改写成对新实现的直接源码资格，显式 manifest、完整 Git tree 和实际执行证据独立绑定本候选。

该层关闭了固定本机计算与原目标记录的实际连接。当前源 Evaluation-purpose 权限、预先保管的独立标签、未来暴露完整性、真实效用、完整成本、adoption、FinalUse、PoUW 与单次结算仍未成立。后续应从真实 source/panel owner 和私有 live 阶段接入，不能通过添加 bool 或反序列化历史来补齐。
