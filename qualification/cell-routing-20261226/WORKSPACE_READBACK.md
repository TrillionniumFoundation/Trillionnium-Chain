# 锁定工作区实测与两组运行环境失败

2026-12-28 UTC。完整工作区命令在 1e3911ddf6fdc4faf29090a0a612f6964c7c4406 执行。后续定向复核使用 9dac85fe5d86bcde705e59558b86768a6f608623。两者 trillionnium 子树同为 5bd7472fc2cc0455cdbcac239b9565b8dbea3035。**原始全量结果仍为 6128 项通过，18 项失败，92 项忽略。** 定向复核没有改写这一结果，尚不能判定候选已通过全部检查。

- 第一台机器执行 cargo test --locked --workspace --all-features --no-fail-fast，单测试线程。记录从 15:21:47 到 16:41:40，原始日志 SHA-256 为 0d6ab13de67e21079cfeefe123a5b9bef8b46ee18ff580ead9300ef34ae0260e。保留失败项。运行时使用指定提供库和可写的私有临时目录。
- 9 项失败包含文件系统错误 122。相同用户对默认临时目录做一次 4096 字节写入仍报配额错误，对另建的私有临时目录写入成功。观察器[入口](../../trillionnium/crates/trnm-pon-node/src/packet_observer_cli.rs)及[进程所有者](../../trillionnium/crates/trnm-pon-node/src/packet_observer_cli/owned.rs)特意选择固定的临时根目录。改变测试父进程的 TMPDIR 不足以改变子进程的根目录。原机重测两个目标依然有 1 和 7 项失败，日志 b46af85b24d2683541bc8b28313aa0b31bec4c6319718b00eadfda110252ae88。
- 另 9 项涉及 PUBLIC_HOST_KERNEL_PARENT。8 项在失败块中直接报告。actual_pinned_peer_cli_follows_native_blocks_and_closes_shared_owner 先由子进程输出同样的错误，后续读端的断开导致两处 panic。以 --exact --nocapture 单独重现，日志 004c22c48404c5f7e1f401bb8d66703b7bf480fcec80eee4c43e8b4839837084。两台机器都缺少固定公共服务组目录。没有伪造 CI 环境、创建主机资源组或放松断言。
- 第二台机器使用系统默认临时目录、Rust 1.95.0 和同一子树。9dac85fe 的 Cargo.lock 文件摘要为 86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e。17:18:03 至 17:23:46，三个目标的 20 项全部通过，包含原来失败的 9 个观察器测试。这些复测不能代替原机全量成功，且没有测试独立运营者。

|已锁定的复测目标|通过|日志 SHA-256|
|---|---:|---|
|accepted_task_observation|4|3e2f3ce088b30f94b68c19dd6c965e7c7192d999e92b817d7a5c4ad18a7792b7|
|native_packet_observer|15|2488072a34c6605e9b3aa698a6ff4f8e371fd2bc152dead130159a20dcbead46|
|native_node 的单项 packet_status 读回|1|208e56ecd04035c0aff3144e3943fe0c5fe90dbd430b709d5721a22bdbfeb493|

本页仅提交计数、命令和日志摘要。运行机器上的原始日志未附入公开仓库。摘要用于识别对应运行，独立复算须在满足该项目运行要求的环境重新执行。

~~~sh
bash scripts/project-preflight.sh
git rev-parse HEAD:trillionnium
cd trillionnium
cargo test --locked --all-features -p trnm-pon-node --test accepted_task_observation -- --test-threads=1
cargo test --locked --all-features -p trnm-pon-node --test native_packet_observer -- --test-threads=1
cargo test --locked --all-features -p trnm-pon-node --test native_node -- test_packet_status_observes_exact_durable_packet_without_replaying_or_creating_store --exact --test-threads=1
~~~
