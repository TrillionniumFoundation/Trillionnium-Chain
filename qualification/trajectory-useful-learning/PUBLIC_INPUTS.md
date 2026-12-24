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

## 已接入的独立持久化配置

[CatalogueOwner](public_inputs_owner.py)把事先登记的有序来源映射、上游材料清单版本和原所有者配置一并绑定到检查点。它只接受事先列出的来源。映射中的来源不等于已经使用的来源。只有实际进入学习、校准或挑战的记录才追加暴露量。每个事件推进时、调用原生写入之前，以及每次从持久历史冷读时，都重新执行上述检查。使用相同策略范围，已初始化的旧配置和新配置不能静默切换。该接口没有处理生产账本升级或迁移。

[原生实测](public_inputs_owner_results.json)使用与[原先实验](capacity_v3_owner.md)相同的 Rust 进程。固定顺序和随机顺序各 6 步，每步换连接并重复提交同一操作，结果均只落一条。最终计算身份数为 423，即历史 358 加 32 个组、32 个来源、1 份共享档案。两种模式分别在写清单前测试了已用电信任务和 Bitext 文件，均保持账本只含原来的两个事件。拒绝后没有退回一次已经占用的试验。未登记的来源、换目录、从旧接口打开已有新配置均被拒。两次完整复算逐字节相同。

[测试程序](test_public_inputs_owner.py)复用了同机保管与真实原生组件。为了保留原实验的源文件绑定，旧接口不变，新配置自行复算祖先。其代价是对长历史重复检查，当前没有大规模恢复时间保证。独立目录的真实性依赖保管者，版本绑定无法证明来源没有伪报。

```bash
python3 -B -m unittest test_public_inputs_owner test_public_inputs_v1
python3 -B test_public_inputs_owner.py "$PROBE" | cmp - public_inputs_owner_results.json
```
