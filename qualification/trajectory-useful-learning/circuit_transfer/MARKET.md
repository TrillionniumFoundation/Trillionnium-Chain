# 从最初的五份公共材料重算四端路线

[预先规定的范围](MARKET_PLAN.md) · [独立构表](market_data.py) · [重放程序](market_replay.py) · [结果](market_check.json) · [测试](test_market_replay.py) · [生产方冻结记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c3096b7536378c315ed6301f6d672b39b5ff4173/research/cell_utility/circuit_transfer)

这次从公开价格表重建查询结果。复核程序只用标准库和本目录的只读辅助函数。没有导入 Hepta、调用模拟器接口或执行教师记录里的任何工具。用途是排除供方汇总自洽但与原表不一致的情况。两个实现共享公共数据库、实验规则和人员控制，不能当成两个独立所有者的使用证明。

### 请求和反馈如何复原

1. 核对固定来源目录和四份模拟档案的 Git 对象，共计 800 个回合。观察助手发出的两种搜索调用的起终点。忽略方向后有 64 个键，其中 58 个落在数据库中 20 个机场可构成的 190 对内。排除这些键并按事前排序得到 44 个校准对和 88 个评估对。由各自的日期与人数生成任务，核对次序摘要。
2. 按起点与日期索引可售航班，枚举两个航段能接续的组合。每种舱位用两个航段剩余座位数的较小者作容量，以两个报价的和作总价，保留各需求人数的最低报价。遵循锁定版本的原始跨日字符串行为。先计算整张参考表，普通策略只使用其截至当前已支付的观测。独立验证方有权读取表来计算事后动作差。
3. 分别按价格阈值直接枚举校准收益。新日期的 basic_economy 为 111，economy 为 227，business 为 529。每一批开始前冻结四个本地分数向量，逐项重算邻居、收益、查询、交付、选择性反馈和应用层字节。验证路径摘要时连同报价、未查的空值和答复一起核对。对无反馈的剩余项不写入在线历史。

### 结果与边界

两套数据共 96 条完整策略路径、608,256 个重复请求，重建出的模拟查询数 1,180,327、独立评分查表数 1,216,512、通信 12,288 次共 2,555,904 字节。另有两批合计 6,336 个校准请求。逐端逐字段与冻结结果一致。另复原 16 条估计器重放路径、101,376 个重复任务，含 193,260 个计价查询。512 个通信批的四种贡献估计、真实差、平方误差与方向分歧也分别核对。这里的次数是复原账单，不能再次算作执行或新增训练材料。

共 24 份固定输入包含 sources.json、link_result.json、market_result.json、credit_result.json 和三个总收据各自列出的 8、8、4 份记录。从[公开版本](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa)准备资料。SOURCEDATA 含 data/tau2/results/final 中 sources.json 列出的四个航空 JSON 以及 data/tau2/domains/airline/db.json。RAWMARKET 为上述 24 份输入的目录。本页没有重算最终许可、独立用户收益或现实航班适用性。

~~~sh
python3 market_replay.py "$RAWMARKET" "$SOURCEDATA" | cmp - market_check.json
python3 -m unittest test_market_replay
~~~
