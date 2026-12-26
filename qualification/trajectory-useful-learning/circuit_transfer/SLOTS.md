# 对 427 个可见分支重新计算 60 个文件面板的容量

**截至 2026-12-26 06:48 UTC 的分页观测，最多 31 个位置，至少缺 29 个。** 与[403 分支观察](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1590733031bd07cf77306f4341cb342989dda100/qualification/trajectory-useful-learning/public_fit_next.md)相比，所有分类候选路径与版本对都相同。若排除在 403 个分支中出现过的候选，新增上限为零。即便不考虑内容质量、标签正确性和来源独立性，现有分支仍不够。

[观测根与分支摘要](observed_roots.json) · [复算](verify_slots.py) · [结果](slots.json) · [枚举测试](test_verify_slots.py) · [上游 421 分支对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8276a9f3b65985deefecc99afa8a15384cdcb847/qualification/trajectory-useful-learning/public_fit_next.md)

| 观察范围 | 提交 | 根树 | crates 树 | 清单版本 | 新路径 | 路径与版本对 | 可用对上限 | 最大匹配 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 403 分支 | 401 | 399 | 219 | 4 | 35 | 50 | 46 | 31 |
| 427 分支 | 425 | 423 | 223 | 4 | 35 | 50 | 46 | 31 |

读取 GitHub 的分支与提交根、顶层及必要子目录的 Git 树和四个模块清单。基准为 8089632b9307882fdade69e20d951bcdcf6d3d15 的完整 54,012 个非目录路径。按[已有分类](../public_fit_capacity_sources.py)读取 M00、M04、M10 的包内 src 普通 Rust 文件路径，排除 tests.rs 和 tests 子目录。不打开候选正文。跨分支只展开相关包，不声称重建其余无关文件的全部别名。对这次新增量，先前分类候选已经覆盖全部新候选，仅由此就足以判定新增上界为零。

对每个可能的路径 p 与内容对象 b 建二部图。先找互不共用端点的 31 条边，说明仅就两种唯一性而言可以选到 31。再从未匹配路径起沿交替边到达左右两侧。取未到达的左点与到达的右点，逐边检查至少一端被覆盖。得到恰好 31 个点。任何匹配的各边必须消耗不同覆盖点，所以不可能超过 31。测试遍历所有 512 个 3×3 二部图，与暴力选边核对。没有把任何候选登记为已通过的独立材料。

分页清点不保证同一瞬间的原子性。记录的摘要为按名称排序的分支名、提交和根树三列以空格分隔、每行以换行结束。复算仅需要固定的树对象，不依赖当前分支名。两期共 425 棵不同根。每个所读 Git 对象按其模式、名字字节序和内容标识重算，包括原始快照及所需模块子树。使用元数据缓存和由相同已验证对象构成的本地 Git 对象库分别复算，结果逐字节相同。这是两种读取方式，观测来源相同。若仓库不再包含旧对象，复验应明确失败。

在当前目录中运行。SNAPSHOT_REPO 需含两次观测对象及基准树，不自动拉取缺失内容。

~~~bash
set -eu
python3 -B -m unittest test_verify_slots
python3 -B verify_slots.py --git "$SNAPSHOT_REPO" | cmp - slots.json
~~~
