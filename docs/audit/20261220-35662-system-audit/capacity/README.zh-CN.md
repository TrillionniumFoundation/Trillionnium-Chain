# 冻结容量规划 v1：匿名合成复现附件

本目录保存原始 v1 的源码、默认 12 例输入与既有结果，以及文件哈希 manifest。它是理想流体容量规划记录，不是 Chain 原生执行、P2P 网络传输或完整模型加载的吞吐基准。

## 文件与身份

- `cloud_capacity_scale_v1_original.py`：冻结源码，保持原字节及默认参数。
- `capacity_inputs.json`：按冻结 `case()` 纯构造生成的默认输入，与原始完整输入 SHA256 一致。
- `capacity_results.json`：既有 12 例求解结果，原字节保留；环境版本和耗时属于这次历史记录。
- `verify_capacity_artifacts.py`：冻结的离线附件检查器。
- `capacity_artifact_check.json`：既有检查器执行结果，12/12 必要割核对通过。
- `manifest.json`：上述文件和本说明的字节数、SHA256、默认场景及证据范围。

默认大小为 128、1024、4096 个对象，分别运行 balanced、rare_required_cell、shared_uplink、repair_reservation 四个场景，共 12 例。输入使用源码中的固定随机种子规则。

## 仅复建输入：不调用 LP

以下命令只提取冻结源码中的 `case()`，生成默认输入并核对原始 SHA256；不执行 `main()`、`solve()` 或任何云任务。请在本目录运行。

```python
import ast, hashlib, json, random
from pathlib import Path
source = Path('cloud_capacity_scale_v1_original.py').read_bytes()
assert hashlib.sha256(source).hexdigest() == '058fb75fb5f1895cc95c919b5e0cdf6e53b49c987dea8f0cfd0ead225eb974fa'
tree = ast.parse(source)
case_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'case')
scope = {'random': random}
exec(compile(ast.Module(body=[case_fn], type_ignores=[]), 'frozen_case_only', 'exec'), scope)
scenarios = ['balanced', 'rare_required_cell', 'shared_uplink', 'repair_reservation']
cases = [scope['case'](n, s) for n in [128, 1024, 4096] for s in scenarios]
raw = (json.dumps(cases, sort_keys=True, separators=(',', ':')) + '\n').encode()
assert len(raw) == 1061094
assert hashlib.sha256(raw).hexdigest() == '10401fcd8ddbdd8fcb22b6b623f5337cd114ef56b25381f2a303d1233f3fdd81'
assert raw == Path('capacity_inputs.json').read_bytes()
print('PASS: 12 frozen input cases; no LP execution')
```

## 离线检查原字节与必要割

检查器只验证原字节、输入结构、独立必要割以及已报告的残差字段，不运行 LP、网络或 Chain。选择一个尚不存在的 `--output` 文件路径；示例中的路径仅在首次使用、尚不存在时适用：

```bash
python verify_capacity_artifacts.py --directory . --output reproduced-checks/check-v1.json
```

不要把冻结 JSON 指定为输出。检查器以独占创建方式写新结果；已存在的目标会拒绝覆盖。

原结果没有完整分配向量，`independent_primal_allocation_verification=false` 必须保留。必要割与已报告时长相符，并不构成对原始分配可行性的独立验证；数值最优性仍有条件地依赖原求解器的可行性检查。

## 可选：重新求解默认 12 例

原记录环境是 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3，Linux x86_64。准备相同版本后，可以将新结果写到一个全新的独立目录：

```bash
python cloud_capacity_scale_v1_original.py --output reproduced-v1
```

源码会保留原残差阈值、非负约束和必要容量切割下界检查。新运行的耗时、CPU、RSS 和可能非唯一的分配向量不要求与历史 JSON 逐字一致；不得用新输出覆盖冻结结果。输入身份应按上述完整 SHA256 核对。

## 已知边界与解释范围

冻结 v1 的 `--sizes 1` 会产生全部已缓存、缺失量为零的案例，随后在吞吐比值处遇到 `0/0`。本附件保留该旧边界，没有把 v1 改成修复版 v2。默认 12 例记录不覆盖这个边界，不能据此声称任意合法大小都已通过。

模型假设对象可分割、供应者固定、速率恒定、共享上行组互不重叠。repair_reservation 为每条 224 MiB/s 组上行预留 96 MiB/s，剩余 128 MiB/s。模型没有计入 RTT、磁盘、验证、解码、训练、动态修复、版本选择或运行权限开销。

1024 和 4096 两档的缺失量分别为 22,320 MiB 和 89,360 MiB，均超过当前 16 GiB release profile。这些规模用于容量规划，不能视为当前原生 profile 已完成的模型加载验证。

该记录只能说明所列合成参数下的数值规划结果。它不提升 PoN、共识、真实传输、原生执行或生产资格。附件准备阶段只复建和核对输入，没有重新运行 LP，也没有执行新的云实验。
