# Explicit fresh owned Circuit v3 / 显式新鲜 owned Circuit v3

The original v1 Circuit development APIs remain compatible for their own v1
admission/output schema. The legacy execute route must reject v3 before any
launch. The new opt-in commands are `prepare-owned-v3`, `execute-owned-v3`,
and `verify-owned-v3`: the original retained input bytes, exact source roster,
owned policy and original resource caps are frozen before reserve/begin; a
single owned invocation uses the original unshare command and integer wait4,
then writes v5 COST and v3 DELIVERY only on successful unchanged inputs/source.
No legacy CPU fallback is used for v3.

原 v1 开发 API 仅对其 v1 admission/output schema 保持兼容；必须在
启动之前拒绝把 v3 请求放入旧 execute。显式新 epoch 的三个命令冻结
原始输入字节、精确源代码、owned policy 和原资源限制；只允许一次
原 unshare + 整数 wait4 owned 调用，成功且输入/源码保持不变才写
v5 COST 和 v3 DELIVERY。v3 不回退到旧的聚合 CPU 计量。

The new readback is development structural consistency only, never a current
payment observation. The optional integration test uses only the repository's
local development signing key and newly generated private Node/SQLite state.
It stops at original native Reserve/Begin, intentionally never records native
Costs, Complete, Delivery or Payment, and checks the M12 snapshot remains
unsettled on cold reopen. It also tests the cross-epoch refusal and duplicate
dispatch refusal. Original v1 paid development fixtures are unchanged.

新读取器只验证开发结构一致性，不是当前付款观察。可选整合测试仅使用
仓库开发密钥和全新私有 Node/SQLite，止于真实本地 Reserve/Begin，
不记录原生 Costs、Complete、Delivery 或 Payment，冷重开 M12 保持
未结算，同时验证跨 epoch 拒绝和不能重复派发。原 v1 开发 fixture 不变。

Run from the repository root in the actual offline Linux environment, with
independently authored fresh Circuit materials/source and the real Hepta
Python venv. Choose an absolute private job path that does not exist, outside
the repository; never reuse an earlier native DB or historical capture.

```sh
export TRNM_DEV_EVAL_JOB=/absolute/new-private-fresh-job
export TRNM_DEV_HEPTA_MATERIALS=/absolute/fresh-authored-materials
export TRNM_DEV_HEPTA_SOURCE=/absolute/fresh-reviewed-source
export TRNM_DEV_HEPTA_PYTHON=/absolute/fresh-offline-venv/bin/python
export TRNM_DEV_FREEZE_SHA256=<independent-fresh-freeze-pin>
export TRNM_DEV_PAIRED_REQUEST_SHA256=<independent-fresh-request-pin>
export TRNM_DEV_CIRCUIT_SHA256=<independent-fresh-candidate-pin>
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --test native_task_operation_v2 \
  fresh_circuit_evaluation::fresh_owned_circuit_v3_reopens_unsettled_native_operation \
  -- --ignored --exact --nocapture
python3 -m unittest discover -s scripts -p test_dev_funded_owned_reader_fresh.py -v
```

The readback reports only bounded structural facts and false authority flags.
If namespace, venv, source identity, owner or original cap fails, retain the
actual error and refuse; do not use fake runtime dependencies, old materials,
production credentials or external funding.

必须使用真正安装的离线依赖和独立生成的素材/固定 pin；如 namespace、
venv、源代码、owner 或原始限制失败，保留真实错误并拒绝，不放宽安全门，
不构造虚假依赖、不复用旧数据库/历史原件、不使用生产凭据或外部资金。
