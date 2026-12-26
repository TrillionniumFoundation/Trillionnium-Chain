# 持续共同波动下，增加人数能否替代独立刷新

问题由[四端反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7875bd1a40dc439f360d994b6fdc189be78108c0/research/cell_utility/circuit_transfer/WINDOW_LIVE.md)及 [512 端执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db03db9d7c343d8e1ed3d58dc028ccbd5d7363d9/research/cell_utility/circuit_transfer/RANKED.md)的整轮偏移失败引出。每时段所有端共用一个隐藏方向正确率，在长期均值 θ 的 ±0.004 内，各时段独立且均值为 θ。给定率后各条独立。不能观测隐藏率之外的额外信息。最多两个互补方向。统一要求真实准确率不超过 q 的方向误开合计概率至多 0.001，若某方向达到 P 则开对概率至少 0.95。

固定检验五个独立时段是否最少。下界即便允许任意多诚实反馈和自适应采样，上界使用预先独立均匀分配的每条反馈。计数只能用于一个固定的二元选择。去掉任意上报、名单退出和早停以隔离时段问题，不能同时主张 [DENSE](DENSE.md) 的功能。

已经用浮点探索乘积上界和溢出概率。冻结 (总条数,向上通过门槛) 为 (2097152,1855634)、(2162688,1913609)、(2621440,2319429)、(4194304,3710765)。用整数概率包络及切线复核。若某个界未通过，保留原值，不当作不可能证明。将比较各窗单独高置信决定与利用五窗之和的判定。新鲜时段的现实独立性和可验证来源仍无证据。
