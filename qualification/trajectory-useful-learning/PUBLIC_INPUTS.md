# 已暴露公开材料的追加核对

[同一份清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/693bc7d962588b1114e9a4fd9eb8ec4af9ae6ca3/research/cell_utility/recheck/exposure.json)由 [Hepta 端程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/693bc7d962588b1114e9a4fd9eb8ec4af9ae6ca3/research/cell_utility/recheck/exposure.py)生成。核对 11 个电信档案的任务集合完全相同，114 个任务只登记一次。用户模拟器、教师、变体、尝试号和是否成功均不进入任务身份。另绑定 25 个曾用于开发或评价的公开文件版本。包括 6 个原历史档案、11 个电信档案、1 份零售模拟数据库、2 个 CLINC 文件、1 份 PenDigits 所在归档、3 个 CoreTab 组件和 1 份 Bitext 请求资料。

**当前边界**　[追加接口](public_inputs_v1.py)只读复核 [V3F](capacity_v3_finite.md) 历史。保留 219 个原先排除的身份，增加 139 个不重复的身份，共 358 个。按原上限 131,072 每轮至少 4 个身份，空历史下最多再有 32,678 轮。新来源和底层材料也要占容量，实际可用轮数可能更低。调用本程序不会向原生所有者写入历史，也不能追溯改变原来冻结的实验。

- 注册者需要为每个训练、校准和挑战来源，按原出现顺序同时绑定来源标识、标准任务单元和有关文件标识。一个单元不能在同一历史中用多个标识，多个未暴露任务可来自同一个新文件。任务、来源、分组和材料四个入口都核对已知暴露。
- 复核时同时传入前序和当前独立登记摘要。它们覆盖研究策略、历史头、清单版本和对应前缀的来源记录。补登记不能改写此前的来源归属。通过后才保留原 V3F 数值输出。所有权限仍关闭。
- [九项测试](test_public_inputs_v1.py)覆盖逐项替换 114 个任务和 25 个文件、遗漏、乱序、共享材料、跨角色别名、旧前缀改写、历史容量与原有程序界限。原 V3F 接口单独调用仍会接受某些后来暴露的任务。调用者必须走追加入口才能执行这项检查。
- 这不提供真实来源证明。向登记者谎报一个新身份和新文件，且登记者照单接收，在本地无法区分。改写文本、改编码或转存不同字节也可能得到不同标识。测试显式保留了这个反例。真实使用还需要独立核查任务谱系、跨账号关联和发布先后，并将该检查接入不可绕过的持久化所有者。未暴露也不能证明独立、有代表性或适合支付。

```bash
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python3 -B -m unittest test_public_inputs_v1
cmp public_inputs_v1.json "$HEPTA_CI/research/cell_utility/recheck/exposure.json"
```
