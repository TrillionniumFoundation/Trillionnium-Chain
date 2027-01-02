# Sparse once 大字节池与观察器独立静审

## 范围和身份

本次逐行完整阅读两份源码，并读取它们相对旧观察器的完整差分。
没有导入任一目标模块，没有调用构造器或 API，没有运行测试，也未移动 Git ref。
两份当前本地原件经 AST 解析；计算的 Git blob 身份与远端逐字取回内容相同。

- sparse_once_bytes.py：137 行，SHA256 95cbc6a9a99c9384f8adab084d0ccc23349cecf4023f644bfd857874d84fff58，
  Chain blob b368b9d563d3df8410d678654056629529a8c9cb。
- sparse_once_observer.py：393 行，SHA256 f5bf0e54c394c63893ed76b2ee179057cb51dcb2e6aeb9a9fa07d78a7385957d，
  Chain blob f08d491334134503a38344d684af1e198188368e。
- 对照原观察器：380 行，SHA256 6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d。

结论：在当前固定 once 使用方式和下述范围内，没有发现额外的实质执行阻塞。
这不是完整 controller、未来 metadata checker 或新的 20 组 suite 的复核通过记录。
尚未观察任何实际运行结果。

## 大字节保存

64 KiB 及以上 bytes 进入池；小 bytes 维持原 base64 编码。
池只接受 exact bytes，设定单对象、不同内容总量、对象数和引用尝试帽。
文件名由内容摘要定位，但摘要相同本身不是接受条件：
新对象必须排他创建并完整回读相等；
重复对象必须重新读取完整文件，并逐字与本次原 bytes 相等。
因此没有把内容去重当成不同科学调用、解析或输入验证的去重。

大小、对象数或引用帽拒绝现在都进入同一 try/except。
reference_attempts、references、reference_failures 区分尝试、成功返回和失败。
attempted_raw_bytes 与成功观察字节分开；拒绝不会被谎报为成功引用。
写入失败保留 write_attempts、partial_write_attempts、pending_admitted_bytes 与路径。
不会因为 partial file 已存在就覆盖该文件或接受新引用。

对象先 flush，随后完整回读；每测试检查点再 fsync 原对象和目录。
这避免每次重复大 bytes 都 fsync，但不是在检查点以前承诺断电持久性。
flush 失败现在也设置 pool.failure，保留 pending 路径并传播异常。
未检查点后缀仍标记 unknown；不能由内存成功引用推断硬中断后完整归档存在。

## 观察器原结果与失败

相对旧源码，数值调用包装、原异常保留、seal opaque identity 和 budget 编码规则未变。
新增 bytes_ref 只改变证据表示；不替换实际传给科学函数的输入或返回值。
OracleBudget 类实例仍按同一类身份及全部 attributes 编码。
内部纯 object seal 仍保留原进程的 opaque identity，不把相等摘要当作同一对象。

原调用返回或抛出后，original_returns/original_raises 在后编码之前累加。
原异常后证据失败仍传播原异常，同时将证据资格置失败。
原返回后证据失败则记录真实原返回，并另记观察器替换返回产生的异常。
前置 capture 失败登记 blocked_before_original，原函数不执行。
已有失败后阻止进一步科学调用；上限外尝试进入有界聚合计数。

capture_bytes 明确不包含池内原始大 bytes；池的 unique/reference 字节另外报告。
observer.flush 先检查静止时的调用恒等式，再同步 capture 目录和 raw pool，
之后写 CALL_LEDGER 与 CHECKPOINT；失败会由 FrozenResult 毒化资格并停止后续测试。

## 需要沿用的范围说明

1. 新观察器将 capture 帽提高至 64 MiB、元数据帽提高至 8 MiB，raw pool 另有 64 MiB。
   这不是旧预算保持不变。controller、执行 profile 和最终 archive 帽必须同时声明，
   且计总归档输入时要包含 raw_objects；不可只计算 JSON capture。
2. repeated_full_compare_bytes 与 new_object_readback_bytes 是成功返回的有界读取长度。
   _read 在超长文件检测或 OS 读取错误时可能先发生 I/O 再抛出，
   这些字段不是所有失败系统调用的精确物理读写字节统计。
   写入的 pending/partial 字段也不能反推 OS 实际写入了多少字节。
   建议规格保留这个区别；需要完整时间成本时使用整体 I/O/wall/CPU 测量，
   不应把未返回读取长度解释为成本零。
3. 最终 metadata checker 应逐个核对归档中实际 raw object 的大小、摘要和引用覆盖。
   创建时和重复引用时已逐字回读，不等于替代之后的归档读回验证。
4. 原始 bytes 内容可无损恢复，不声称 Python bytes 的对象 identity 被保存。
   未完成、partial、失败或 unknown 后缀不属于“全原值均已保存”的成功状态。

## 静态动作回执

完整源码阅读：2 文件；完整旧新版 observer 差分阅读：1 份。
AST：2 文件；本地 SHA256/Git 身份核对：2 文件；远端原文相等：2 文件。
科学模块导入 0；构造器/API 调用 0；测试 0；模型质量实验 0；Git ref 变更 0。

