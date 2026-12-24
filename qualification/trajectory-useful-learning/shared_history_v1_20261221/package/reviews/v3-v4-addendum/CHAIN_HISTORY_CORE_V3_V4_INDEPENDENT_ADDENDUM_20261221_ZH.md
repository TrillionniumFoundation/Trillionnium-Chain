# Chain 共享历史 V3/V4 独立静态补充审阅

## 结论与范围

本次只读审阅了 V3、V4 两份完整差分，并核对实际最终 checkpoint_history_objects.py 与 checkpoint_owner.py 的原字身份及相关方法。所见 V3 的双目录项字节准入、V4 的整批写前闭包检查与新增测试构造相互一致，未发现这些改动的确定静态阻断。这里没有运行 Python gate、native owner、Cargo、付款或科学计算；冻结清单中的 21 个新测试仍仅是定义，不因本审阅获得通过资格。

实际审阅的路径、完整 SHA256 与复制原件见 SOURCE_PINS.json。最终 backend 为 12,167 字节、SHA256 7dd4f4c72089b680ca6eed3b6fd62b9527313d88172246fe6686aa4307ca07e9；owner 为 25,675 字节、SHA256 367639321c1737f96368574128c794b184faf0bc4828758e9682406affb77667。测试全文为 41,848 字节、SHA256 3d37f70179b6262b122286c95132ef80d677d506ea119597fe5489b9c05db2f4；本补充核其差分涉及的用例，没有把其余测试重复审读或执行。

## 1. 原 V1/V2 意见的校准

原 V1 独审保持原字。随后实施者发现：单个已有 delta 的 put 会拒绝缺失依赖，但 V1 materialize 可能先写 event、再校验已有 delta，实际调用顺序能把缺失 event 补回。V2 因此先核本 plan 内全部既存叶，再写任何缺失叶；我的 V2 窄读意见只覆盖这个单 plan 反例。

根代理又发现 V2 未覆盖整批顺序：apply 可能先重建 primary，随后才检查已经存在、依赖该 primary 的 future close view/delta。这可修补原本应该拒绝的缺失依赖。V2 的单 plan 修复不能被表述为已经证明整批 materialization 不补依赖。本次 V4 针对后一个实际反例增加整批检查。以上是源码反例和修订；本审阅没有伪造一次动态失败或通过。

## 2. V3：准入的是目录项计费

checkpoint_history_objects.py::_persist（最终 152–175 行）在原共享 materializing lock 内先检查目标是否已存在。已存在的合法逻辑对象经 get/canonical 验证后直接复用，不会因为字节额度已满而要求重新准入。

只有真正新写分支调用 _check_capacity(2 * len(raw))。原写法使用临时文件、link 到最终名、再 unlink 临时名。进程若在 link 后立即退出，会留下两个目录项；原配额口径按每个目录项的 st_size 求和，因此需要为两项的字节预留空间。这里不是声称硬链接实际占用两份数据块，也不是磁盘空闲空间或 fsync 永久可用的证明。file 数量、原目录 pin、锁、no-replace 与权限约束没有因该修改而放宽。

新增源码用例分别对 raw/delta/view 验证 used+L 拒绝且原字节不变、used+2L 准入；实际子进程退出用例在 link 后 exit 73、unlink 前终止，检查原生 head 未变化、双名字残留被计费。它覆盖真实写入控制流的断点，但本片尚未执行它。

## 3. V4：整批所有既存叶先验证，再允许首写

SharedHistoryMaterializerV1.preflight（最终 213–225 行）要求 1–3 个真实 _TransitionPlan，检查每个 plan 的固定 bytes 元组。它对每个已经存在的目标叶执行完整 get 和 canonical 比较。get 会重建并验证传递依赖；不存在目标叶与存在目标叶但缺依赖不会被同一种 cache-miss 分支吞掉。

TrialOwner.apply（最终 351–363 行）先纯计划 primary 及其 deterministic completions，然后在任何 _materialize_plan 之前调用 preflight((planned, *completions))。这是本次关键顺序：future close 的已存 view/delta 若引用缺失 primary，整批检查在 primary 重建前即拒绝。每个 materialize 内的 preflight((planned,)) 仍保留，不用整批检查替代局部 readback。

整批最多 primary+abort+close 三项，与 _completion_plans 的返回结构相符。原生 compare_and_advance 仍位于所有选择的 termination objects 物化之后，并由实际 readback 判断提交/竞争/不确定。计划对象、存在对象和历史 replay 不会因此变成采用或披露权限。

新增跨 plan 用例先让一个真实 owner 的 finish 计划物化 primary 和 future close，然后在 CAS 前注入错误；确认旧 native head 未变。删除已物化 primary delta、保留引用它的 future close view/delta 后，以相同请求重试；期望 FileNotFoundError、primary 不被补回、完整文件名→字节映射和 native head 均不变。若只有 V2 的逐 plan 检查，primary 可在检查 future 前被补回，因此这个用例确实区分 V4 顺序。

## 4. 保留的限制

- 这是与合作写入协议一致的不可变对象检查。非合作进程在检查后任意删除文件、磁盘硬件故障、fsync 失败等不能被写成已经保证可用；这里不承诺对任意并发破坏的完整事务隔离。
- 预物化只保证已选定的一条 deterministic cancel→close 路径的对象集合，不能推为任意 finish 负载都有剩余容量。原生 owner 自身的可达性、实际存储写入成功和 CPU 上限仍是独立条件。
- 崩溃 temporary、败选 orphan 和旧历史仍计入原配额，不清理历史、不增加额度、不退还 lifetime alpha、曝光、request 或 trial budget。
- 正常新 writer 的存在即复用不制造第二表示；混合旧 writer 生成双表示时继续拒绝。升级/quiesce 是明确运行条件，源码检查不能凭空证明所有旧 writer 已停止。
- 原 canonical 逻辑状态及 672 字节 native checkpoint/CAS 合同未改变。物理共享不自动让全祖先验证与 canonical 编码成为常数时间；原先的 CPU/可用性限制继续成立。
- 本补充只审修订及相应负例构造。正式资格必须来自后续冻结候选的原正常 gate，不能拼接本次 0 执行与旧包的 69 项通过。

原源码、测试、差分和本报告各自保留独立身份；没有覆盖 V1/V2 历史意见或修改实施者候选。
