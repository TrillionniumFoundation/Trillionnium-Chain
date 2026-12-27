# 第四批，技术上可以复核，经济上能否承诺

[输入与署名](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9871dc539abec49509836977ea7808b193ced9ac/research/cell_routing_20261226/MASSIVE_DATA.md) · [三源到达规则](ARRIVAL_PLAN.md) · [四端定价规则](LOCAL_PRICE_PLAN.md) · [本次独立复核](arrival_fourth.py) · [完整数值](arrival_fourth.json) · [测试](test_arrival_fourth.py)

**同一个学生，在四种旧语言上能保留 11 个单位的单次退出准备，在六种新语言上一个也无法保证。** 就算退回固定分配的真实四端控制方案，两组中也各有一位成员净亏。该面板给出了数值反例，没有产生支付或准入依据。

## 三源依次到达

第四批是 199 个源请求的 1,990 个翻译实例。六种新语言合计 1,194 条。三位教师 S、Q、M 的位权是 1、2、4，和物理接收端编号分开。对每个来源子集，重新选择仍有支持的示范。空集合为菜单名字先验。每列都是两步完整成功数相对空集合的增量，一条计一个单位，未扣验证费用。

| 可用教师 | 直接解原四语 | 直接解新六语 | 双侧保护原四语 | 双侧保护新六语 |
|---|---:|---:|---:|---:|
| 空 | 0 | 0 | 0 | 0 |
| S | 4 | −5 | 1 | −2 |
| Q | −5 | −5 | 5 | 5 |
| SQ | 1 | 3 | 11 | 13 |
| M | 5 | 1 | 4 | 0 |
| SM | 17 | 3 | 15 | 0 |
| QM | 1 | −10 | 14 | 3 |
| SQM | 14 | 0 | 28 | 14 |

在新六语的未保护版本，按 M、Q、S 到达，依次得到 +1、−10、0。只确认正增量会累计 11，实际新增为零。保护后全体多 14。允许任意一位退出时，若 Q 退出，SM 仅与菜单先验打平。由[不可追回金额上界](ARRIVAL.md)，不应在这个分组提前保证任何正额。对原四语的三种单退出结果为 11、15、14，保底是 11。两组合并时最小总收益为 15，因为同一个退出事件必须同时作用于两组。把 15 全部分到新语言端将隐藏从旧语端的跨组补贴。

## 固定四端方案

四台设备在同一操作者控制下按开发集[真实询价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f12acd0ae834dcedbe423a8d7f2580e9f7623bd/research/cell_routing_20261226/MASSIVE_BIDS.md)选取 (1,10,5,14)，由供给价格 (1,1,1,3) 支持。下表沿用[开发计价](LOCAL_PRICE.md)。一次完整成功计两单位，接收一份供给另扣一个单位。两组各自独立承担全部通信成本，不能与上表的单价混算。

| 单独部署 | 各成员净值 | 总额 | 可阻止当前分配的联盟数 | 允许联盟内部重选时的最低总预算 | 当前差额 |
|---|---|---:|---:|---:|---:|
| 原四语 | 1、7、−7、3 | 4 | 12 | 28 | 24 |
| 新六语 | 1、−3、1、9 | 8 | 10 | 29 | 21 |

以新六语为例，各端相对无边的命中差依次为 0、0、1、5。第 1 端从第 3 端购买，没多完成任何请求。在花费一单位通信成本、付出三单位价格、得到一单位卖出收入后，净值为 −3。全部四端重选可达 29，使用的是已知答案的事后上限。原开发任务中六个最优图没有一个同时通过每位成员不亏、没有联盟能另组获利和买方没有严格改进需求。当前不具备把开发价格自动用于其他任务的条件。

## 独立重放

调用同一[整数误差复核](arrival_exact.py)，在独立重建的三源模型中，三批联合 6,320 行乘八种集合，共 50,560 次有界选择，最小正余量为 110,009,704 个缩放单位。保护后和原始两种决定的所有第四批摘要及逐语分数均与 Hepta 一致。四端另加开发行，总计 6,792 行乘 16 种集合，108,672 次，最小余量为 153,596,764。重合的请求和模型不能相加当作独立样本。数值复核基于输入的公开投影和菜单，不能识别真实消费者或证明未来效用。

H 指向[已发布的完整 Hepta 输入](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9871dc539abec49509836977ea7808b193ced9ac/research/cell_routing_20261226)。MASSIVE 1.0 数据版权属于 Amazon.com, Inc. 或其关联方，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 改编成两步菜单和分组统计。Python 3.14.4、NumPy 2.3.5，单线程。

~~~sh
set -eu
bash scripts/project-preflight.sh
cd qualification/cell-routing-20261226
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export MASSIVE_DATA="$H"
python3 -B arrival_fourth.py "$H" | cmp - arrival_fourth.json
python3 -B -m unittest test_arrival test_local_price test_arrival_fourth
~~~
