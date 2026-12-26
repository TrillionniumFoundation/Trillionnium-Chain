# 用 Chain 主线来源独立重建 V3 读回

## 直接配对失败的位置

[前次观测](public_bridge_candidate.md)验证了桥接分支与 Hepta 撤回候选。此处进一步固定 Chain 主线 `660e56ddb933c9a30740599d86ea932d07dc6f5e`、桥接分支 `24311c47479f21488713796477732089500c0db7`，保持同一个 Hepta 候选。主线本身没有该独立桥接包。这里把原库、清单和测试放在工作区以外进行对照，未修改两个上游分支，也没有把单独测试的包写进默认工作区。

首次直接使用桥接分支的锁时 Cargo 拒绝更新。主线的原始 crate 清单要求 ml-dsa 0.1.1 和 thiserror 1，桥接分支使用 ml-dsa 0.1.3 和 thiserror 2。因此用主线清单单独解析[实验锁](public_bridge_chain.lock)，仅给这两个对照组的独立包使用。保留原主线所有 Cargo 清单、工作区锁和协议及加密实现。独立包的旧 metadata 仍描述桥接分支，实际构建身份以[来源清单](public_bridge_chain_results.json)为准。此处的历史版本仅为受控复验，不推荐据此变更部署依赖。

调整独立锁后，主线未改组出现三处 E0432，缺八个导入。涉及 V3 的计划、限制、会话、成员用量、读回、封存内容以及并行对端和抓取报告。不能简单把类型重命名成 V2。补全组从桥接分支仅引入数据可用性 crate 的 Cell 导出、BEP52 peer、storage、version_content 三个子树及测试。共 33 个变化文件，其中 20 个新增、13 个修改，16 个涉及测试。不引入无关的量化解码器、存储打包或示例变更。[生成器](public_bridge_chain.py)核对两个源码提交与 Hepta 候选摘要，仅向指定的新目录生成独立副本。

| 对象 | 观测 |
| --- | --- |
| 两个独立包的 Linux 依赖 | 各 97 包，7 个本地路径，90 个逐个核验的归档，全平台锁 144 条 |
| 未修改主线代码加桥接 | 缺八个导入，无法编译 |
| 补齐 V3 的独立副本加桥接，Rust 1.96 | 原测试 24/24，含九个 TCP 成员、封存读回和持久撤回 |
| 补齐 V3 的数据可用性库，主线指定 Rust 1.95，双线程 | 1,024/1,024 |
| 同一库，Rust 1.96，双线程 | 1,022/1,024 |
| 同一库，Rust 1.96，单线程 | 1,023/1,024 |

桥接包明确需要 Rust 1.96。两个版本均验证了相同的 1,024 个库测试名。单独桥接和补齐后的数据可用性 crate 都通过 Rust 1.96 的格式及严格全目标 Clippy。首次稀疏检出缺少编译期引用的向量、示例索引和嵌入脚本，后续逐个恢复主线原文件。没有删除测试或改超时。[库测试记录](public_bridge_chain_tests.json)保留每次失败，不能据桥接成功宣称所有运行组合稳定。

## 未改测试的负面观测

Rust 1.96 双线程首次运行中，半帧对端在原测试 357 行的工作线程回收处出现 UnexpectedEof。另一个发现服务测试等待第三个来源时，没有在 200 毫秒客户端预算内拿到回执头。原日志显示前两条各收 345 字节，第三条 0 字节，只验证了两条记录。客户端以同一试验起点计在 465.58 毫秒固定截止时间 665.58 毫秒，在 684.78 毫秒读头返回 WouldBlock。第三服务目录处理从 466.44 到 714.61 毫秒，345 字节回执到 716.21 毫秒才就绪。写入阶段结束于 721.78 毫秒。事件标记间最长空白为时钟更新结束至提交开始的 168.46 毫秒，包含 schema 校验、元数据、目录身份检查和等待，不能全部归因于某一个调用。日志支持第三条未被观察，不能据此声称完整收到三条后发生误判。

两项聚焦重跑五轮共 9/10 通过，另一次半帧用例在同一位置报告 BrokenPipe。单线程全量另有中途取消用例在 527 行回收脚本工作线程时报告 BrokenPipe。上表保留原样。现场结果不证明工具链版本导致差异。没有验证全网传输、未经许可的主线配置、训练目标或生产效果。

## 重放

在仓根执行 `bash scripts/project-preflight.sh` 后进入本目录。main 指向主线固定提交的合法开发分支检出，bridge 指向桥接分支，hepta 指向[先前生成的候选](public_bridge_candidate.md)。检出需要完整的 trillionnium、config、两个 integrations 包以及主线生成器列出的十二个辅助文件的 Git 对象。out 是尚不存在的外部目录，cache 是已取齐的 Cargo .crate 缓存目录。下列桥接命令用 Rust 1.96。

```bash
set -eu
python3 -B -m unittest discover -p 'test_public_bridge*.py'
python3 -B public_bridge_chain.py "$main" "$bridge" "$hepta" "$out"
m=integrations/hepta-selected-cell-current-source-v1/Cargo.toml
for profile in independent qualified; do
  (
    cd "$out/$profile"
    export CARGO_TARGET_DIR="$out/target-$profile"
    dest="$out"
    if [[ "$profile" == qualified ]]; then dest="$out/qualified"; fi
    cargo metadata --locked --offline --format-version 1 --filter-platform x86_64-unknown-linux-gnu --manifest-path "$m" > "$dest/meta.json"
    checks=(cargo test --locked --offline --no-fail-fast --manifest-path "$m" --test source_root_current --test current_source --test durable_revocation -- --test-threads=1)
    if [[ "$profile" == independent ]]; then
      if "${checks[@]}" > "$dest/test.log" 2>&1; then exit 1; fi
    else
      "${checks[@]}" > "$dest/test.log" 2>&1
      cargo fmt --manifest-path "$m" -- --check > fmt.log 2>&1
      cargo clippy --locked --offline --all-features --all-targets --manifest-path "$m" -- -D warnings > clippy.log 2>&1
    fi
  )
done
python3 -B public_bridge_chain.py "$main" "$bridge" "$hepta" "$out" --verify "$cache" > "$out/observed.json"
cmp public_bridge_chain_results.json "$out/observed.json"
```

在 `$out/qualified` 内跑库测试，保持构建目录在源码树外。分别选用 Rust 1.95 与 1.96 的 cargo 和 rustc。以下以 rust195 和 rust196 指向各自 bin。即使有失败也保存完整日志，再由[汇总器](public_bridge_chain_report.py)核对相同测试集合。复跑允许出现不同结果。

```bash
research="$PWD"
(
  cd "$out/qualified"
  common=(--locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability)
  export CARGO_TARGET_DIR="$out/da195"
  PATH="$rust195:$PATH" cargo test "${common[@]}" --lib -- --test-threads=2 > da-195.log 2>&1 || echo 'Rust 1.95 failures recorded'
  export PATH="$rust196:$PATH" CARGO_TARGET_DIR="$out/da196"
  cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check > da-fmt.log 2>&1
  cargo clippy "${common[@]}" --all-targets --all-features -- -D warnings > da-verified-clippy.log 2>&1
  cargo test "${common[@]}" --lib -- --test-threads=2 > da-196.log 2>&1 || echo 'Rust 1.96 failures recorded'
  cargo test "${common[@]}" --lib -- --test-threads=1 > da-196-serial.log 2>&1 || echo 'Serial failures recorded'
  for i in 1 2 3 4 5; do
    cargo test "${common[@]}" --lib -- --test-threads=1 parallel_partial_body_peer_times_out_without_losing_other_verified_chunks tcp_higher_sequence_cannot_hide_observed_earlier_sequence_equivocation > "da-probe-$i.log" 2>&1 || echo 'Focused failure recorded'
  done
  python3 -B "$research/public_bridge_chain_report.py" "$PWD"
)
```
