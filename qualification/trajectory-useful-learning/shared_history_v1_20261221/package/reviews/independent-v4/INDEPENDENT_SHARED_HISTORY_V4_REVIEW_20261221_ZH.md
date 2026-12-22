# Chain shared-history V4 独立静态复核

日期上下文：2026-12-21，America/New_York。

**结论：PASS，限于固定 V4 核心、协议与21项测试定义的静态范围。** 三项确定的顺序/配额问题已在冻结差分中修补，新的负例能够区分原有缺口。此结论支持进入独立真实门槛，不表示功能测试已经通过。

本审阅没有导入或执行被审应用模块，没有 native/Cargo、求解、模型、训练或压力运行。文件读取、纯文本补丁还原、身份计算与文档封存属于字节工作。

## 1. 固定源码与实际范围

最终候选在 main：
`/private/tmp/hepta-chain-shared-history-d01ae8c518bc-v1/candidate-v1/`。

FREEZE.json：2,718 bytes，
`e9913b5b3e1c849574901cc1b971802b5922f205e2235ed80e1a14353b35a5e3`。
CORE_V4_MANIFEST.json：3,660 bytes，
`49d72f29d4a6f17fe41a8222dc2c9f97e55e4f059ef1e55aa62a76da2a0f6ece`。

| 最终源文件 | bytes | SHA-256 |
|---|---:|---|
| checkpoint_history_codec.py | 22,125 | 658027632ac0df987072fc3d39b1c906fdbd1c8327be117b62ad2e56b0d46c67 |
| checkpoint_history_objects.py | 12,167 | 7dd4f4c72089b680ca6eed3b6fd62b9527313d88172246fe6686aa4307ca07e9 |
| checkpoint_owner.py | 25,675 | 367639321c1737f96368574128c794b184faf0bc4828758e9682406affb77667 |
| test_checkpoint_shared_history.py | 41,848 | 3d37f70179b6262b122286c95132ef80d677d506ea119597fe5489b9c05db2f4 |

协议为14,510 bytes，
`89323ff9a328ededd7f49bb490d44813fce9aff889a2c4900cb4f7955ef6b2d1`。

已读三份V1核心、V2对象模块、全部21项最终测试定义、V3/V4完整差分与最终协议；同时读了原 transport/gate/owner，及实际复用的 NativeFixture 和 helper 完整定义。最终候选的 transport、gate、原测试 fixture 又按完整字节身份核对为原件。准确来源列在 SOURCE_MAP.json。

逻辑比较点是 Chain 961a67c380841b82f90af3824a0f7a157fae578f；候选是实际 HEAD 7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f 上的有界执行闭包，不能称为完整/干净的961a checkout或全仓审计。

## 2. 三项确定问题及最终修补

### 2.1 V1：先补事件再验证既存 state 闭包

V1 materialize 先 put(event)，后 put_state_delta。已有 future state-delta 缺少其 raw event 时，调用者保存原确切 reserved 请求并直接 apply，事件会先被补回，再通过既存state读取。单独 _persist(state) 的缺依赖拒绝不能关闭组合路径。

这一缺口由作者在测试设计时发现，本审阅独立按实际调用顺序核通。它违反“已有坏闭包不得自动修复”的合同，不是声称逻辑字节被伪造或获得生产权限。

V2 对每个计划的所有既存叶先做完整 get 和 canonical 比较，才允许写入。最终保留该单计划检查。对应真实owner负例保存requests、删除future event，再分别调用 reserved_completion、complete_reserved 和直接apply，要求原native head与全部objects文件名称/字节不变。前两条原本已有读前置；直接apply是必要区分例。

### 2.2 V2继承：link后两名称的目录项字节账

若原目录账为S、新record长度R，只核S+R≤M，则link后进程退出可留下temporary与最终名称两项，扫描账达到S+2R。两名称仍指向同一inode，不表示分配了双倍磁盘块；但如果maximum_bytes约束Σst_size，原预留不足。

V3仅把新opt-in _persist的新写分支改为 _check_capacity(2*len(raw))；原两file预留不变。它覆盖raw event/genesis、delta、view及该backend显式raw写入的各阶段。既存同字节对象仍在admission前返回；原默认ImmutableObjects writer与硬限额不变，默认raw writer不自动获得此更强保证。

新本地测试分别对raw/delta/view设定只够R但不够2R的上限，要求写前拒绝且目录不变；2R足够时允许。真实子进程link退出测试预先固定cap=S+max(2E,E+2D)，其中E/D为该事件和delta长度，退出后直接要求实际Σst_size≤这个原cap。它不再只在事后把cap改成used以证明未来拒绝。

### 2.3 V2：单计划预检仍会跨计划修复缺 base

根代理发现、作者及本审阅分别核通：一次失败finish已经留下future close view/delta，后来其primary future state缺失，而native旧head依旧完整。重试exact request时，若先物化primary，就会补回该base；后来的close单计划预检已看不到坏闭包。

V4在原纯计划和全部completion计算完成后、首次物化前调用：
`materializer.preflight((primary, *completion_plans))`。
该方法限制tuple为1至3项，每项为原_TransitionPlan，验证完整object_bytes形状，并对整个批次中所有既存叶先做完整get和canonical比较。materialize仍保留单计划preflight。

新真实负例先通过注入的pre-CAS失败留下finish/close全部对象，断言future view和close delta确实引用该primary base，再删除primary delta。之后exact apply必须抛FileNotFoundError，原native字节、owner状态和剩余objects名称/内容均不变，base不得重新出现。此例确实区别于只删除event。

统一预检是不可变、协作writer假设下的观察先于写入顺序合同，不是对外部同时篡改文件者的多存储原子快照。其他未提交写入失败仍可能留下孤儿；不能把三个特定“不修复”负例推广为所有失败零文件变化。

## 3. 增量与逻辑字节完整性

| 增长的逻辑字段 | 物理增量 |
|---|---|
| requests | 本request_id/event_root一项 |
| closed_studies | closed_append，至多一项 |
| exposure_roots | 排序差集，按本次reserve/challenge来源核对 |
| candidate_roots | reserve至多一项 |
| update_keys | 原family/parent/update组合至多一项 |
| terminal_digests | finish/abort原receipt至多一项 |

open保存新plan和去掉累计exposure的initial_gate；reserve替换当前pending，challenge只补groups，终止清空pending。terminal view只含一个close-ready state引用、generation和固定projection。各delta只有一个前驱和一个当前event引用，没有累计历史引用数组。

build_delta把记录应用于独立before副本，再比较完整canonical after；reader每代也核逻辑根。它没有仅凭几个计数断言等价。新增载荷按每次实际输入计费，反复提交的大training roots列表不能只按全局唯一来源算一次。

原closed字段、精确int/bool区分、重复JSON字段拒绝、canonical重编码及32MiB逻辑对象上限保留。正常旧owner生成的来源/groups顺序与新codec相容，不承诺接受任意手工畸形旧状态。

计划从不可变bytes解码，owner原入口冻结request。reader在私有状态上重建，最后decode(canonical(value))返回独立容器，避免把可变工作缓存交给调用者。receipt只用于恢复已选择的逻辑字节，不重跑统计、不赋予执行/独立性/披露/奖励/生产采用权。

## 4. raw兼容、双表示与前驱闭包

旧raw叶保持原读取与字节身份；raw作为增量底座时再核结构和generation。新表示不要求自动迁移或重写旧文件。默认raw策略仍可用；只有实际启用新objects与materializer的转换writer才取得新空间/退出保证。

_locate对raw/delta/view任意双表示直接拒绝，不优先挑选“看起来有效”的一份。所有活跃writer必须理解协议；仅安装reader不证明writer已经静默，也不保证混用legacy writer的可用性。

get迭代下降唯一前驱，检查环、深度与generation；view不能成为state前驱。上升时重新核物理记录身份、所需raw event及每代逻辑根。所谓完整闭包是物理重建所需前驱/事件，不是重新认证所有外部执行或任意历史引用。

_persist只有请求叶真正不存在时才允许新写；叶存在但依赖缺失时不作raw fallback。V4批次预检关闭了更早写别的计划输入造成的修复路径。

## 5. 存储、CPU和内存的实际边界

原目录device/inode绑定、0700目录、0600普通文件、thread lock/flock、独占temporary、file fsync、no-replace link、directory fsync都保留。没有另建mutable HEAD、index或自动清理器。所有raw、孤儿、预退出、losing branch和pending临时项进入真实目录扫描。目录项字节账不是精确物理块占用。

协议的L0+c1A+c2B必须把A定义为所有实际物化尝试，包括重复、失败、link前退出和预退出分支；B按对应局部payload的实际字节并保留相同尝试重数。固定schema只有常数根引用与有界标量；较大的可变列表来自本次事件，故协议以8192+3*event_bytes及view≤512给出保守表示界。小规模测试只补充这个结构论证，不是多千代性能实测。任意调用者继续反复写全history raw对象，仍会使B_raw二次增长。

空间优化不等于CPU优化。若第i代逻辑状态大小与i成正比，每次cold get逐代全量canonical验证可达O(N²)；N次连续追加反复做这样的读取可达O(N³)。该代价存在于普通apply，不仅冷恢复。V4协议已明确，没有声称O(1)追加或吞吐加速。

恢复内存包括一个逻辑工作状态、O(depth)元数据及若干O(max_state_size)编解码/复制缓冲；不是literal单份分配，也不是已证明512MiB RSS。输入字节预算与峰值内存/墙钟保证不同。

## 6. 预存退出保证及真实门槛范围

主计划及确定abort/close依赖在native CAS前全部物化和验证。之后按原reserved exact请求退出，既存对象在capacity admission前复用，不能新增objects文件或字节。lock已由对象owner初始化。任意新的finish、不同close payload、缺依赖或混合writer都不在这项可用性保证内。

“零新增”只针对该objects目录。native journal/CAS、fsync、通信仍会工作或失败。原owner仍是唯一可变当前head，预物化不表示事件已发生，也不退还trial、exposure或alpha预算。

最终21项定义分为10个本地文件/计划控制和11个真实native-owner控制。STATIC_TEXT_CHECK.json记录全部名字与行位；其roster与冻结manifest逐项相等。主要覆盖：

- 逻辑字节还原、独立返回容器、字段/generation/self-reference和缺前驱拒绝。
- terminal投影、真实legacy writer造成双表示后的拒绝、文件权限/symlink及实际对象实例绑定。
- raw/孤儿/临时项配额、表示大小和满容量精确复用、三种新表示的2R准入。
- raw/shared两个真实owner的event/state及672-byte native值对照；原值历史重放和改变同request的拒绝。
- 满quota的reserved abort/close，非空raw接续，native重开与旧外部pin拒绝，保留来源暴露。
- future物化失败、真实CAS后ACK丢失与读回失败、两实际CAS写者的一胜一败和孤儿保留。
- 子进程在CAS前/后及link后退出，并保留确切重放与原配额断言。
- 缺future event和跨plan缺primary base的写前拒绝/no-repair负例。

NativeFixture实际启动原checkpoint executable，经原Unix client访问；缺binary会失败而非skip。本地planned tests明确不拥有native head。native冷重开测试重启服务并重建Python对象；另有独立子进程退出例，不能把它们推广成所有应用冷恢复场景。

这些是选定call边界的进程退出，不是断电、所有fsync失败或磁盘耗尽全覆盖。21+原69=90仅为计划roster；实际发现、执行、每项结果和资源成本必须由后续唯一门槛记录。本审阅没有运行该门槛。

## 7. 独立文本核对与保留观察

主机字节/文本核对job 1a29f3cd4cd-d253-c5a7 实际exit0，无取消、超时或自动重试。它严格应用两份unified diff到固定V2文本，验证与最终3文件逐字相同；codec未变；最终owner移除可选策略与batch预检后精确还原原owner；候选依赖保持固定原字。该job没有import应用模块。

一次早先仅用于定位目录的rg --files因该main进程PATH无rg实际exit127，job 1a29f272b6b-d253-c39c；之后用作者给定的准确路径读取。此失败不是功能测试结果，原观察保留在READ_OBSERVATIONS.json。

未发现固定V4需要追加修改的确定静态阻断。所有前提和上述尚未运行范围保留；审阅没有修改候选、原版本、publisher或Git refs。
