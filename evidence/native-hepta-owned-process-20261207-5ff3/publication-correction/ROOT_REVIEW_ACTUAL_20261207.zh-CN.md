# 独立源码与实际执行复核：Stage5b owned native worker

复核对象：source d08a0621a43e21827c1318187256b970b4975525，tree 3e4ef57df476b38d4979a42d80dd81171eb67efa。该文档由 root 在阅读完整 admission/runner、原生 example、Python tests 和合同文档后，另行读取实际 RESULT、7项 Python 日志、20项 native 日志、strict Clippy 日志、SUMMARY 与 normal observation 编写。没有重跑测试，未把源码推演写成新的运行证据。

## 在当前声明范围内通过的部分

请求只接受固定字段、精确 canonical JSON 和整数预算；拒绝 labels、权限布尔、替代命令字段、bool/float 身份别名、重复键与重新 hash 后的非法输入。执行前逐文件检查实际内容与 pins，existing output 不作为新尝试。生产 owner 的 admission/collector/raw wait4 文件保持不变。

固定 shim 在读取 native workload 之前设置 no_new_privs、拒绝 CAP_SYS_RESOURCE、把 soft/hard RLIMIT_CPU 同时设为 requested 与 inherited hard 的较小值并 readback。实际限额是同一进程的绝对累计 CPU 秒，exec 不重置计数；不覆盖此前 supervisor 准备、整个后代树或纳秒合同。ELF 由 nofollow regular-file 检查、大小/权限/稳定内容检查、实际 hash、sealed memfd 和 fd exec 绑定；原生程序又在 workload input 前使用同一 primitive，不延长较严的继承限制。

本次原生 example 的输出仍然是无权限的历史/形状观测，不能经 JSON 反序列化重建 FreshPanelPrediction。cold inspect 保持 fresh command_success=false；源码中没有接入 Node/M12 的 cost/complete/payment 路径。所有 usefulness、Evaluation、independent label owner、source currentness、adoption、FinalUse、settlement 与 production activation 都为 false。

## 独立读到的实测

7项 Python admission 全过，20项原生 example 全过，strict Clippy 返回0。日志 SHA256 分别为 ab88369119f1497b186883b87305704544f16ad35cb51e25125f7e04a2f1f502、d4a289ad41d3267683d25c3ffdd735bccad339fd2176f4c17859c5653ff2c424、e6ca19e18e6b8188623f40c8bdb233e175d010e7ed6d5f91ae2d42f606ada54a。

真实实验13个外部命令、5次 owned worker invocation；包括独立 control ELF 编译，不能只报两个成功。正常 native 输出与原历史同模型族 dense 输出一致；原 owner wait4 CPU 为74,929,000ns。shim 与 native 观测到同一 PID 2136614，累计 process clock 从19,869,642ns到21,364,394ns，安装1秒上限。原始 wait4 timeval bytes 与 user/system 字段保留。

两次不合作忙循环实际返回-9；requested1/2秒对应 owner 观测 CPU1,053,212,000/2,078,247,000ns，collector_cause=null，无 outer timeout。结合受控源、实际安装与相应时点，它们支持本轮非合作进程上限实验；SIGKILL 本身不能唯一归因。继承hard2秒、请求30秒仍实际2秒。坏 head 参数摘要拒绝、label 注入在 owner launch 前拒绝、同一job无再执行、冷历史及三类篡改控制均保留。

## 下一层组合必须保留的限制

KERNEL_PREEXEC.json 是同UID可写工作目录中的普通文件。被执行 ELF 或同UID进程能够改写它；文件内的 PID、clock、limit 和 hash 不是独立于工作负载的不可伪造内核证明。当前固定 shim 确实安装硬上限，因此这个限制不等于已找到限额绕过。它意味着“输出 JSON 形状＋自述 readback”不能获得当前训练/评价权限，也不能认证任意 caller-pinned ELF 忠实运行了目标模型。

下一层 typed live join 必须由真实 owner 批准固定实现/输入，绑定实际这一次调用，再建立新鲜内部结果。不得让历史 JSON、caller supplied terminal、换名 ELF 或整个目录复制获得 FreshPrediction；也不得把 job-path 去重等同于 target-once/全主机回滚防御。动态依赖、stdlib、内核、同UID/admin仍是当前信任假设。

wait4 计量范围是 collector 及实际回收的后代，排除 admission/caller/GPU；RLIMIT 范围又更窄，为 shim/native 单进程累计秒。二者不相等，均不是全成本、任意后代树约束或总重试预算。实际测试的有限 fixtures 不能关闭独立效用、Sybil、source correspondence HOLD 或既有共识义务。

结论：本层作为明确不结算的实际进程执行/计量候选可继续组合；不得提升上述仍为 false 的资格。归档被 ignore 的原日志补入属于发布完整性修正，应保留修正收据和原 SHA，不改原始输出来消除空行检查。
