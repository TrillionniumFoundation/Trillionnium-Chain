# Fresh local Hepta target and retained-panel controls / Hepta 新鲜本地 target 与保留面板验证

These are development-only examples. The target uses the repository's local
development chain, development key and generated synthetic Q24 panel. No real
funds, external execution permission, settlement or historical research
material are used. The test intentionally keeps the local M12 task unsettled.

这些例子只使用本地开发链、开发密钥及新生成的合成 Q24 面板。没有真实
资金、外部执行授权、结算或历史研究原件。测试明确检查 M12 保持未结算。

From the repository root on Linux x86_64 glibc (Rust 1.95.0):

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --example hepta_head_target -- --test-threads=1 --nocapture
cargo rustc --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --example hepta_head_owned_target -- -C strip=debuginfo -C opt-level=1
python3 scripts/test_hepta_retained_panel_fresh.py \
  trillionnium/target/debug/examples/hepta_head_owned_target \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json -v
```

Use the actual Cargo target directory if configured differently. The fixture
can be regenerated to an unused path with
`scripts/generate_hepta_head_grading_fresh_current_fixture.py`.

The Rust target suite keeps the donor's transition and once-only assertions
while replacing only historical fixture inputs with independent fresh Q24
inputs and expected action IDs. One child-only selector is intentionally
ignored in the runner and invoked by its parent at all five controlled
durable boundaries; those real child exits must return 77.

The separate Python test exercises the actual self-pinned owned target CLI
and private retained-panel state. It covers positive unsigned/unique grading,
known-future refusal, concurrent reservation (one winner only), five real
process exits, five second-connection revocations and revocation before
reservation. Recovery must not manufacture fresh results. Every fresh,
read-only SQLite M12 event sequence is empty or Reserve+Begin only:
no Costs, Complete, Delivery or Payment. Successful native observations
also confirm no costs/completion/delivery/payment and unchanged reserve.

Rust tests 保留原有状态转换和 once-only 断言，仅替换历史 fixture 为独立
生成的 Q24 数据及预期动作。一个仅供子进程的 selector 在普通运行中标记
ignored，但父测试会在全部五个 durable boundary 实际调用并检查退出码 77。
Python tests 实际运行同 ELF 的 owned target CLI，覆盖正常计数、已知 future
拒绝、并发仅一个成功、五个真实进程退出、五个第二连接撤销及预约前撤销。
恢复不产生新结果；M12 只读 SQLite 事件必为 [] 或 Reserve+Begin，不能出现
Costs、Complete、Delivery 或 Payment。

Never substitute a real owner's source or funding, waive the local
once-fence, bypass revocation, or weaken CPU/memfd/permission checks. If
a required kernel primitive is unavailable, fail closed and report the
actual error. Original historical qualification remains outside this suite.
