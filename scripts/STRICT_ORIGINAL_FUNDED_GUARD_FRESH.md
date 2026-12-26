# Original strict funded COST guard / 原始严格 funded COST guard

This restores the exact independent Rust donor validator, including its
original eight tests. It does not relax the required collector scope,
does not convert the supported Python collector fallback into an accepted
original Rust guard, and never records native costs or pays a task.
The existing independent JSON/wait4 fresh controls remain intact.

恢复精确 donor 独立 Rust 校验器及原八项测试，不放宽 collector scope，
不把 Python 支持的 fallback 假装成原 Rust guard 可接受的结果，也不
记录原生成本或付款。现有新鲜 JSON/wait4 控制保持不变。

Run the original eight isolated parser/scope/wait4 tests:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --test native_task_operation_v2 funded_owned_cost:: -- --test-threads=1
```

The three distinct opt-in fresh native test selectors share the original
developer-only Reserve/Begin and actual fresh owned Circuit process, using
a different new private job path each time. See OWNED_CIRCUIT_V3_FRESH.md for
the fresh fixture environment variables. Never reuse an earlier native DB.

- `fresh_circuit_evaluation::fresh_owned_circuit_v3_reopens_unsettled_native_operation`:
  verifies Python/owned structural observation and unchanged local native
  Reserve/Begin; it does not claim the strict independent Rust guard passed.
- `fresh_circuit_evaluation::fresh_owned_circuit_v3_strict_original_funded_guard`:
  invokes the exact original guard with the actual evaluator PID observed
  from its process handle. The original guard requires `task-children`
  discovery in both collector intent and result. It must fail closed on
  a host which only has `bounded-proc-stat-index`. A positive result needs
  the real kernel `/proc/self/task/<pid>/children` interface, not an
  edited fixture or a bypass.
- `fresh_circuit_evaluation::fresh_owned_circuit_v3_fallback_discovery_refused_before_native_charge`:
  on a real host without the task-children interface, requires actual
  fallback discovery, exact `OWNED_COST_COLLECTOR_SCOPE` refusal,
  unchanged native checkpoint, no cost/completion/delivery/payment,
  and cold-reopen once-fence.

上述三个 selector 使用不同全新私有 job：
本地观察不声称严格 Rust guard 成功；原严格 guard 从实际 child
handle 获取 PID，要求真实 task-children；当前仅有 bounded proc-stat
时必须失败；独立负例在真实 fallback host 上验证准确拒绝原因，以及
M12 checkpoint 不变、无成本/完成/交付/付款、重开仍保持一次性 fence。
不得用修改记录或权限绕过冒充 original guard 成功。

For each explicit case on the appropriate host:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --test native_task_operation_v2 \
  fresh_circuit_evaluation::<selected_test_name> -- --ignored --exact --nocapture
```

No exact original positive guard qualification is implied by a successful
local observation or a successful expected-refusal test.
