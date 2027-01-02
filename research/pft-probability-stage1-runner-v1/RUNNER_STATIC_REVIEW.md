# Stage 1 首次 runner 静态复核

未执行 runner、cold 程序、原测试或数值函数；仅对源码与既有六组规格进行静态核对。

- 原 13 文件不变；runner 使用独立追加 freeze，原 SOURCE_FREEZE 的历史状态不改。
- main supervisor/worker/cold 均检查原 SHA、13 文件与两个源码 pin。
- 原 cold 程序通过精确 SHA 固定；用 fresh bootstrap 安装观察器，原脚本字节与 timeout 不变。
- 真实 producer 仍由原 adapter 加载；观察器安装在返回后、不改变 module/class 身份。
- API 原始完成事件先落盘；结果编码失败保留 original_returns/original_raises，不伪报未执行。
- 所有已安装目标函数都有计数目录；细粒度 helpers 聚合检查点与完整 API 账本边界分开说明。
- cold 输入及返回记录保留到证据目录，不依赖随后删除的 unittest 临时目录。
- 主/cold 的 API 计数只从各自最终 audit snapshot 合并一次；含缺失子回执的情况不当零次。
- 数值成本、嵌套观察器与序列化/I/O 成本分开列示，没有求和制造计费量。
- runtime limits、输出空间、source line cap、零改 fixture、无自动 retry 均写入冻结规格。
- 本运行只验证已有 Stage1 数值入口和拒绝行为；严格 NLL 接受层尚未在此套件中运行。

待首轮运行才可判断：实际八次 producer 任务、十二次 readback、六组通过与所有故障路径的真实观测。
本文件不是首次运行结果。
