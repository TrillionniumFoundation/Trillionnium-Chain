# 存储与吞吐量审计结论

main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` 与 R6
`1063f4d8a3a7fb0f45c2d086225c8dbdeafbecdc` 必须分开评价；R6
不能当成当前统一的 V49/HIA 产品。存储说明分支4922与R6也已分叉。

数据可用性 crate 已有内容寻址chunk/manifest、固定版本闭包、使用时
snapshot、精确chunk重用和RS(6,4)恢复组件。开发线还有显式BEP52窗口、
并行接收、有界IPv4 DHT hints、持续source owner和互操作观测。
4MiB/chunk、64GiB/Cell以及版本元数据8MiB上限是不同边界，后者不是
模型大小上限。并行实现把一个完整chunk分配给一个peer；原缓冲界不是RSS。

需要先选择明确版本、取得完整依赖闭包并满足runtime/tensor约束后装载。
任意节点的任意Cell并集不会自动组成可运行模型。DHT定位和BT数据传输不
提供长期保留、付费修复、训练质量或版本决策。三独立管理/故障域、72小时
服务、完整Hepta模型使用闭环仍需单独资格证据。

R6原件的独立2889检查、144观察及8份发布源码对应关系见同目录原receipt。
执行源是887803基线加8文件overlay，不能改称全1063树完整执行。Q64相对
实际Q1少29次成功CAS调用，但两个预登记主条件相邻中位数比较均下降。
这支持“机制有观测、性能收益混合”，不支持稳定吞吐提高25.2%的宣传。

本次修复只填补ready-batch的实际计时缺口。保留内容寻址、固定闭包、持续
预算owner、有界窗口、验证后入库、原错误与已提交内容；未来应分开测量
source preparation、metadata/setup、socket/poll、验证、CAS、readback、
tensor装载和业务推理，并补充真实I/O/RSS、跨主机尾延迟、churn和修复成本。

一手参考：[BEP52](https://www.bittorrent.org/beps/bep_0052.html)、
[BEP9](https://www.bittorrent.org/beps/bep_0009.html)、
[BEP5](https://www.bittorrent.org/beps/bep_0005.html)；数据传播与排序分层可参考
[Narwhal/Tusk](https://sonnino.com/papers/narwhal-and-tusk.pdf)、
[Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、
[Prism](https://doi.org/10.1145/3319535.3363213)、
[Mysticeti](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/)。
论文指标不能移植为本仓库成绩。本记录不进行密码分析或密码数学研究。
