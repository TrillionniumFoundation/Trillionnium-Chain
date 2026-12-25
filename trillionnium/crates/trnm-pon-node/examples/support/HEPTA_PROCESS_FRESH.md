# Fresh Hepta process worker controls / Hepta 新鲜子进程验证

This development-only worker takes no labels, owner credentials, or funded
request. The original absolute kernel CPU ceiling is installed inside a
disposable worker before any workload path is opened. It does not transfer
adoption, settlement, payment or consensus authority. Do not use historical
research fixtures with these controls.

本验证只使用独立生成的合成 Q24 面板。子进程先设置原始绝对内核 CPU
上限，再打开工作负载文件；不读取标签、不打开所有者、不触发付款、
结算或共识权限。不要将历史研究原件复制到测试目录。

From the repository root, build and exercise the real entry point:

```sh
cargo build --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example hepta_head_process
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example hepta_head_process
python3 scripts/test_hepta_head_process_fresh.py \
  trillionnium/target/debug/examples/hepta_head_process \
  /absolute/path/to/fresh-grade-panels.json -v
```

Generate `fresh-grade-panels.json` using the independent fresh grading generator
and use its explicit output path in the last command. If Cargo is configured
with a different target directory, pass that built executable instead.
The subprocess test checks six positive numerical fixtures and nine refusal
controls without supplying labels; it confirms actual worker PID, original
one-second CPU limit and unchanged parent CPU limits.

请使用新鲜 grading 生成器生成 `fresh-grade-panels.json`，最后一条命令
传入该文件的实际路径；如配置了不同 Cargo target 目录，则传入实际编译
得到的二进制。测试检查六个数值正例与九个拒绝控制，并核验真实子进程
PID、一秒 CPU 上限、父进程上限不变。标签不传入子进程。

Linux x86_64 development environment, Rust 1.95.0; failures must remain
fail-closed. No sandbox bypass or relaxed kernel ceiling is a valid fix.
仅 Linux 开发环境；权限拒绝应保留失败，不得放宽安全边界。
