# Fresh fixed-process owner controls / Hepta 新鲜固定进程所有者验证

This is a local development test of the real same-ELF worker and its exact
reviewed Python adapter, bridge, sealed memfd pre-exec, owned collector, and
integer wait4. It never opens a funded task or native settlement, and all
execution/authorization authority flags remain false.

这是本地开发用真实同 ELF 子进程验证：使用经钉扎的 Python adapter、
bridge、密封 memfd、owned collector 和整数 wait4。不会打开 funded task
或原生结算，所有用途、采用、结算和生产权限保持 false。

Run on Linux x86_64 glibc from the repository root (Rust 1.95.0), after
building the source-only grading and process-entry stages:

```sh
cargo rustc --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --example hepta_head_fresh_owner_harness -- -C strip=debuginfo -C opt-level=1
BIN="$(realpath trillionnium/target/debug/examples/hepta_head_fresh_owner_harness)"
FIXTURE="$(realpath trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json)"
PRIVATE="$(mktemp -d)"
for CASE in unsigned-gain signed-gain unique-gain signed-tie unique-tie uncertainty-abstain; do
  "$BIN" fresh-owner "$PRIVATE/$CASE" "$FIXTURE" "$CASE" || exit 1
done
```

The fixture can be independently regenerated to an unused path by
`scripts/generate_hepta_head_grading_fresh_current_fixture.py`.
Use the actual Cargo target directory if configured differently.
Every case must compare the received prediction with the independently
computed expected rows, read back the five-second absolute process limit,
zero core limits and capability sets, no-new-privileges, exact memfd seals,
and terminal integer CPU/wall observation. The same owner operation must
refuse redispatch; a wrong target and modified input must fail before a new
attempt directory is made. Each checked authority flag must remain false.

每个用例必须匹配独立数值预期；检查 5 秒 CPU 上限、零 core 限制、
零 capabilities、no-new-privileges、memfd seals 及真实 CPU/wall
观测。重复 operation 必须拒绝，错误 target 和修改输入必须在创建新
attempt 之前拒绝，且所有权限标志 false。不要下载旧证据或替换任何
内核/安全门；如环境不支持，保持失败并报告真实错误。

The test harness pins its own running executable; do not prebuild a worker
under a different path and pretend it is the original ELF. Test outputs
under PRIVATE are fresh local evidence only. Original historically pinned
label/owner fixtures and external qualification belong to their preserved
branches, not this test.
