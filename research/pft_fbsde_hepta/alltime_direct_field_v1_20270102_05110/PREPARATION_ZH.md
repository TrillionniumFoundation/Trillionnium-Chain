# 全时刻首次运行包准备回执

本回执记录实际发生的准备工作，不记录科学运行结果。

1. 读取旧 392 行 once 模板和 380 行 observer；后者保持原始 SHA256。
2. 读取并核对新增 9 组 alltime 测试、fixture I/O、独立静审来源。
3. 对旧 44 个清单成员核实际字节；旧清单自身作为第 45 个原件保留。
4. 对 alltime 29 个成员核历史 snapshot，只有已授权 UTF8 测试修正产生差异。
5. 合入四份最终同行静审原件和两个历史清单，形成 80 成员组合 capsule。
6. 按 AST 获取 48 个 Python 模块的依赖图、标准库 allowlist 和拓扑顺序。
7. 逐一确认新 class 的九个测试名称和原顺序，不选择旧 24 组。
8. 手推公开记录的调用预期；未执行任何 fixture 来获得这些数字。
9. 第一版元数据组装因 rendered 超过 262144 B 主动拒绝。该步骤是静态 packager。
10. 仅把 outer 内四份文本改成有界 zlib 嵌入，保留其解压后原字节和哈希。
11. 最终组装器成功完成 AST、所有已写科学源回读及 rendered 源码帽检查。
12. 组装器调用不等于导入或执行其输出的科学 runner；后者仍未启动。

## 最终标识

- rendered：402 行，230558 B，SHA256 959d631d9748a23e3611798fb6d8a7210c9ab35ba84a04c13868c20f32cbf9b2。
- template：402 行，23315 B，SHA256 3fb7896aa9d244f446b76e419252c2b2f63a99edec16695d5a3236e1fbdc135d。
- source capsule：140500 B，SHA256 8d84f9f4218fdeffd6b54272d55466fc5eabc9586522edec38f551b2ba92715c。
- outer freeze：SHA256 1edde48b3095bb23816fbc78abbc7a13db8299ed9b8efc9a6df9ca7595b2cd58。
- plan：SHA256 e23fb14654be574924c6b82e33b7afec775303fb3d8e90dd10258453d6335a64。
- AST 回执：SHA256 d514c560a53732de4fb17ac9f0864d645a93c36cce5187594c92df441154d5c8。

## 首次执行前仍未发生

科学模块导入 0；科学 API 调用 0；科学测试运行 0；质量实验 0；Git ref 变更 0。
未产生新 Y、Z、query result、runtime 资源测量或实际通过结果。
未来的边界拒绝、预算消耗、事件、落盘与资源值须来自唯一首次运行的原始证据。
所有 cap 保持冻结；溢出只能是不合格/未知后缀，不能在运行后追改上限或静态预期。
根代理另完成 148 项纯元数据检查；其原始回执随交付保存，不冒称科学通过。

