# 有界 signed Q24 residual 的 HIA 数值接线

## 已完成的工作与边界

在 Chain PR #949 的固定 head `24f8a6bdfbdc21272dc1ca3cfeaa6e4d574bd01f` 上新增独立纯核 `hia/src/verification/q24_ridge_residual.hepta`。使用该树 `hia/toolchain.lock.json` 指定的 Hepta `f33d8da316de8fdf27b504371f1a5310997ff548` direct emitter，真实生成并调用 Linux x86-64 机器码。

最终运行有 **1,189 个数值／编码案例＋8 个 ABI 控制，共 1,197 次原生调用**。971 个合法 residual 与 Python 任意精度整数逐字节相等；218 个错误输入按约定拒绝；8 个 alias／null／地址回绕控制在 ABI 层拒绝。成功和拒绝路径的完整输入、scratch、输出尾部及前后 canary 均核对。971 个合法结果的绝对值也与独立编译运行的既有 Hepta Rust 残差计算块逐字节相等。

本项核验一个四系数向量的一个 residual 坐标。它没有训练模型，没有求解最优参数，没有实现 Gram／RHS 来源认证、坐标全集认证、完整 gap certificate、Cell owner 接线、采用、共识或奖励。外部可控数值也可能不是任何真实训练集的 Gram；不能仅凭本核的成功输出推断凸目标或学习收益。

## 选择了什么，没有误用什么

现有 `integer_linear_context.hepta` 验证 `scale=1024` 的固定 3×257 整数插入 context；`integer_linear_normal.hepta` 格式化已经给出的有界 signed delta。它们不是 Q24 训练求解器。本项沿用明确字节帧、范围预检、拒绝不修改输出的组件方式，使用新的 `QRR1` 数值协议，不改旧协议的含义。

HIA 代码用 `u64` 基础算子承载双字、二进制补码的 signed i128 计算。这里的模 `2^128` 表示在下面的幅度证明内保留完整整数结果；没有使用 W1 的 `2^32−5` 域，没有把非负 binary64 profile 当作 signed solver。

## 数学语义与幅度

令 `Q=2^24`，候选原始权重为 `w_j`，固定先验的所选坐标为 `p_i`，Q48 Gram 的一列为 `S_ji`，Q48 RHS 为 `T_i`，显式 ridge 原始整数为 `L`。检查的有符号整数是既有 Rust certificate 中的约定：

\[
r_i=\sum_{j=0}^{3}w_jS_{ji}+Q\{L(w_i-p_i)-T_i\}.
\]

这与累计更新文档中的 `R=QB−AW` 相差一个负号；本 profile 明确采用上述 Rust residual 的符号，不把两种约定混用。

输入范围为 `|w_j|,|p_i|≤8Q=2^27`，`|S_ji|,|T_i|≤2^62`，`1≤L≤1,000,000 Q`，`i∈{0,1,2,3}`。固定维度可通过零填充表示更小的向量；它没有覆盖原 Cell 最大的 65 个系数。每个输入都先通过相应边界检查，再进入数值使用路径。

\[
|r_i|\le 2^{91}+10^6 2^{76}+2^{86}
=1,033,792\,2^{76}<2^{96}<2^{127}.
\]

点积、正则项及其部分和也在该安全量级以内。因此双字的加法、减法和左移不丢失 signed i128 的真实值；没有把越界结果静默当作合法 residual。

`qr_mul_hi_b28` 的使用域是 `|a|≤2^62`、`|b|≤2^28`，它不是一般 u64 乘法的高字实现。点积中 `b=w_j` 至多为 `2^27`；正则项中 `b=w_i−p_i` 至多为 `2^28`。取绝对值后拆分 `a=a0+2^32 a1`：`a0*b<2^60`、`a1*b≤2^58`，两次普通 u64 乘法均不溢出。组合低字、单一 carry、高字，再按乘积符号做双字补码取负。外层低字使用模 `2^64` 乘法；它与高字一起给出完整有符号乘积。`L(w_i−p_i)−T_i` 先做含 borrow 的双字减法，再整体左移 24 位，最后加到点积。

固定 f33 的 `int.shl.checked` 检查的是 shift count 小于位宽，结果按该位宽截断；这里有意用它实现 limb 移位，并由另一个 limb 接回移出的位。该语义已逐项检查 `hepta/hia_program_native.py` 的实际 `shift_cl` 发射以及 `hepta/hia_program_runtime.py` 的 `_wrap` 定义。所有实际 shift count 都在 0…56，整体 signed 结果的安全性依赖上面的范围证明，不能由 opcode 名称单独推出。

所有循环都有固定、小的上界：4 个系数；读 helper 仅以 4 或 8 调用；两个输出字各写 8 字节。数值核无分配、无 I/O、无图搜索，也不调用 BP。手工代数论证与有限机器执行证据是两层不同的证据；本项没有证明整个 HIA backend 的 refinement。

## QRR1 字节协议

全部字段为 little-endian。signed 字段为二进制补码，不接收 JSON 数值或浮点数。

| 偏移 | 字节数 | 字段与限制 |
|---:|---:|---|
| 0 | 4 | ASCII `QRR1` |
| 4 | 4 | u32 坐标，必须为 0…3；因此高三字节为零 |
| 8 | 16 | 4 个 i32 候选权重，各在 ±2^27 内 |
| 24 | 32 | 4 个 i64 Gram 列项，各在 ±2^62 内 |
| 56 | 8 | u64 `L`，在 1…16,777,216,000,000 内 |
| 64 | 4 | i32 所选先验，位于 ±2^27 内 |
| 68 | 4 | 全零 reserved |
| 72 | 8 | i64 RHS，位于 ±2^62 内 |
| 80 | 16 | 声称的 signed i128 residual |

固定帧恰好 96 字节。只有完整重算值与声称值一致且输出容量至少 16 时，才把真实 residual 的 16 字节写到输出头部；剩余输出字节、输入、scratch 不变。错误按帧／数值范围／residual 匹配／输出容量的顺序返回 `100`／`101`／`103`／`102`。成功返回 `0`。

外层使用固定 compiler 的 `direct-linux-x86_64-borrowed-bytes.v1`，每个 foreign buffer 最长 96 字节，ABI status 位于返回 u64 的高 32 位。wrapper 先拒绝 extent、null、地址回绕和含可变借用的重叠。调用者仍必须提供有效、存活且无并发修改的内存；数值检查不认证任意 native 指针。

direct backend 同时导出 scalar helpers `qr_bounded`、`qr_mul_hi_b28`。本数值校验契约只覆盖 `f0`；helpers 不是独立校验入口，尤其 `qr_mul_hi_b28` 的乘数幅度是由 `f0` 的检查保证的。

## 来源与独立对照

`compiler_sources.json` 固定了 Hepta f33 的 115 个 Python／ABI／项目标识文件的 Git blob、SHA-256 和长度。实际使用的是这个逐文件校验的 source subset，没有声称它是完整 Git checkout。源码恢复及工具探测耗时不包含在编译计时内。没有修改 compiler、放宽 opcode 集合、引入 C/Rust codegen、外部 assembler 或 LLVM fallback；GNU ld 只链接 compiler 已生成的 object。

Chain 工作副本来自已有的部分 object database；提交前的 43,288 个 index 路径中，33,956 个未修改的基线 blob 不在本地。普通 `git commit` 因缺少其中一个 workflow blob 而无法写树。新增的 47 个文件均有完整本地 blob；交付提交以 `git write-tree --missing-ok`／`git commit-tree` 保留其余基线树引用，随后检查所有变化都限于这 47 个新增文件。没有把基线空文件替代缺失对象，也没有声称完成整棵 Chain 树的本地构建或逐文件审查。

Rust oracle 复用的是 [Hepta 490a8823 等价发布文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/490a882379046996601a99d3c3b807f75becd921/codex-rs/hepta-neuron/src/cell_head_ridge_certificate.rs) 中从 `let coefficient = …` 到 `let maximum = …` 之前的完整 residual 构造块，逐字保留 `checked_mul`、`checked_add`、`checked_sub` 和 `MAX_RESIDUAL` 检查。完整文件 Git blob 为 `fae23a5317b94977a315d3be374514c365a5c662`，摘取块 SHA-256 为 `300c4054e4c7070c1e192b39c43135e9d0df398498b0345af5753b812a559544`。

实际提取时固定的是本地原始 commit `e82bf2fd860385d5ec6f52e61a7fc568a2372c8f`；该身份与原收据保留不变。上面的可访问链接改用已发布 commit `490a882379046996601a99d3c3b807f75becd921`，其同一路径 Git blob 和完整文件 SHA-256 均与原固定源一致；这里只修正来源链接，没有重新执行或改贴任何机器测试。

独立适配器只构造数值测试结构，未执行原来的 private-statistics owner、candidate generation／family binding、后续平方与 gap 归一化。用于孤立坐标的人工矩阵不保证对称／PSD。这些限制写入 `RUST_ORACLE_SOURCE.json`，不能把该适配器说成完整原生 Cell 认证。

Rust 1.95.0 通过 `--edition=2024 -Dwarnings -C opt-level=0` 仅编译这个 std-only 文件，未启动 Cargo／Node 构建，也未修改已存在的 Runtime 源或 target。独立进程在 desktop 运行 971 个输入，原始输出为 `RUST_OUTPUT.bin`；原 job 的成功、未超时、完整输出状态记录于 `RUST_JOB_STATUS.json`。

Python 使用任意精度的一行数学公式，不执行 HIA 解释器。HIA 输出比较保留全部 signed 128 位；Rust 原块生成绝对 residual，因此三方对照对 HIA 输出再取绝对值。该步骤不会掩盖符号错误，因为完整 signed HIA 字节已经与 Python 比较。

## 实际结果、预算与身份

| 项目 | 实际结果 |
|---|---|
| 合法输入 | 971 个，全 signed 字节相等 |
| 格式错误 | 28 个，core status 100 |
| 数值范围／完整整数位宽错误 | 43 个，core status 101 |
| 短输出 | 16 个，core status 102 |
| residual 的每一位篡改 | 128 个，core status 103 |
| foreign extent 过大 | 3 个，ABI status 1 |
| 另行 alias／null／地址回绕 | 8 个，ABI status 4／2／3 |
| 最终 HIA 解析、生成、链接 | 82.846 ms wall；主 Python process CPU 62.349 ms，不含 linker 子进程 CPU |
| 1,189 次 ctypes 调用边界累计 | 2.482 ms wall，含 FFI 和读时钟开销，不含 fixture 构造、compile，未含另行 8 个 ABI 控制 |
| 原生调用与核对循环 | 8.693 ms wall／8.691 ms process CPU；不含子进程启动、导入及库加载 |
| Rust std-only oracle 编译 | 1.411 s wall，desktop 50% CPU quota |
| Rust 971 行进程运行 | 5.597 ms wall，包含进程启动与 stdin/stdout |

不同计时包含不同边界，不能据此宣称 HIA 比 Rust 快，或者验证开销等于训练收益。本项没有做速度比较、selfhost 资格测试、完整 Chain CI 或经济计费。

关键 SHA-256：

- HIA source：`119ad27b202b264a6ff0cc2c236219e77bed7246e11b3db910f7c3d080837fba`
- Core：`d4555d279bf8d19701d0565616d7fa384fa2e85e0712dce77cfedecc9973a77a`
- ELF（22,184 字节）：`b016020195dd0d1f9279c1f7b32d8dd50e1790e3fb7ce49c669d5c4fe97e7205`
- Object：`39fbe39e0c8f11cde48fc4bff8b8b31b55ead814cf87fe55d6883cec8a360d7c`
- Rust oracle source：`4c2e919eabc4945e7d3af11771b3f051411f52a2e803947d14c0794bac4284d1`
- 三方相等的 absolute residual bytes：`e514e5cd5adf52f39cf8e0e3ff5c382604ecf0985cfcbec95397297e5c7b8241`

完整编译／调用／逐案例记录、fixture、实际 signed 输出和最终 ELF 在 `native-v3/`。首两次成功编译产生同一个旧 ELF；首版结果保留在 `native-v1/`，首版 qualifier 为 `qualifier_v1.py`，第二版的完整记录保留在 `native-v2/`。第三次仅把 helper 名称改为明确带幅度条件的 `qr_mul_hi_b28`，因此 Core／object／ELF 的标识变化；实际 machine text 的 9,668 字节与旧版完全相同。旧有效 HIA 源保存为 `q24_residual_native_v2.hepta`，`NATIVE_V3_HISTORY.json` 记录三版关系。Rust oracle 只执行过一次；三版合法输入完全相同，最终版观察输出再次与那份原始 Rust 输出比较，没有伪称重跑 Rust。

## 失败与修正历史

1. 首次 Core admission 因 `bool.xor` 不属于该固定版本 opcode 集合而拒绝。源文件 `q24_residual_admission_v0.hepta` 与 `ADMISSION_FAILURE_V0.json` 原样保留。后来用 AND/OR/NOT 表达同一逻辑，未改变语言或 compiler。
2. 首次 native emission 在 compiler 自身 identity check 中缺少 `hia_agent_exec.py`，拒绝，记录 `BUILD_INCOMPLETE_V1.json`。
3. 补齐后因 source-subset 缺少原 `pyproject.toml`，资源解析选择了 package-owned `_data` 路径而拒绝，记录 `BUILD_INCOMPLETE_V2.json`。补回原始、hash 核验的项目文件后才生成 ELF，没有伪造 sentinel 或修改解析器。
4. 首版成功 qualifier 有 1,168＋4 次调用；后继增加完整 i32／i64／u64 极值与额外 ABI 控制，并直接保存已观察到的输出 buffer 字节。971 个合法 input stream 与 signed 结果在两版完全相同。首版已经检查实际完整 buffer 等于期望；首版结果没有改贴为新版执行。
5. 为使导出的辅助函数名不误承诺一般乘法，明确改名为 `qr_mul_hi_b28`，保留旧源码／ELF／逐案例记录，再完成最终 1,197 次原生调用。改名不改变执行指令或数值语义。

更早的 HIA MCP `hia_read` 返回 observation unavailable；没有把那次未知观察算作编译／执行成功。最终资格来自这里固定源码、可重放的 direct compiler 与实际独立进程。

## 独立重放

在 Linux x86-64、Python 3.12 与 GNU ld 可用的环境，将 `--compiler-root` 指向完整的 Hepta f33 源或按 manifest 恢复的精确 source subset。输出目录必须不存在，避免覆盖证据。

```bash
python hia/tests/qualify_q24_ridge_residual.py \
  --compiler-root /path/to/Hepta-f33d8da316de8fdf27b504371f1a5310997ff548 \
  --output-dir /tmp/q24-residual-replay

rustc +1.95.0 --edition=2024 -Dwarnings -C opt-level=0 \
  hia/tests/q24_ridge_residual_reference.rs -o /tmp/q24-residual-oracle

/tmp/q24-residual-oracle \
  < /tmp/q24-residual-replay/RUST_INPUT.bin \
  > /tmp/q24-residual-rust-output.bin

python hia/tests/compare_q24_ridge_oracle.py \
  --native-dir /tmp/q24-residual-replay \
  --rust-output /tmp/q24-residual-rust-output.bin
```

这里能闭合的是有明确宽度、范围和 ABI 的 Q24 residual **数值核**。下一层接线仍须由真实 owner 提供可信累计统计与候选，绑定完整 context／全坐标集合，并调用既有 gap／native-output-tail 检查；这不能由 artifact digest、逐坐标成功或工具调用次数替代。
