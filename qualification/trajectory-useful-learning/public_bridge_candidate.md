# 原始 Cell 读回与持久撤回的版本复验

## 三组配对

Chain 取 `24311c47479f21488713796477732089500c0db7` 的独立包 `integrations/hepta-selected-cell-current-source-v1`。该分支建立在 `fbd312511e40a0c3e647ef62260a0c2ba3a2b67b` 的依赖源码上。该包直接复用此前 V1 的库和三个测试目标。三组均保留这套库、测试、清单和依赖锁。Chain 主线 `660e56ddb933c9a30740599d86ea932d07dc6f5e` 没有这个包，和此处三个 Chain 依赖 crate 的源码树有 56 个路径差异。下表只覆盖指定桥接分支。

| Hepta 取值 | 原始桥接测试 | 持久撤回 |
| --- | --- | --- |
| 包指定的 `1bce98a6658fda4be816f29649c84c1b386a988e` | 24 通过 | 可提交并重试 |
| 复核时主线 `5bb826a44b29a15edfb3edafcae25be5f0c24461` | 单独两目标 23 通过 | 完整命令编译失败 |
| 同一主线加下述独立候选 | 24 通过 | 可提交并重试 |

原主线完整测试在 `durable_revocation.rs` 的 69、83、128 行报三处 E0599。服务缺少 `prepare_dataset_revocation` 和 `publish_dataset_revocation`。记录级旧接口仅比较已知支撑摘要，不能由 V2 清单摘要反推出实际数据集。主线两目标通过不能抵销该失败。

[候选生成器](public_bridge_candidate.py)只从有权访问的两个 Hepta 固定提交读取所需 Git 对象。写入全新的同级目录。保留主线学习迭代、Cell 兼容包、持久停机和私有文件读取。引入上游真实 V2 清单原像及其校验、许可撤回、持久事务、服务入口、登记和独立读者的回执解析，并在普通与分片共有的内部阶段检查待恢复撤回。写入时持久化清单原像，准备时从已验证原像求目标，签名后的后继经过原发布者、注册表、见证和 CURRENT。补充检查撤回侧记录、已落盘的快照和见证文件。生成器不拷贝 Hepta 源码到 Chain 仓库，不修改原仓的分支。

## 失败与复核边界

早期合成版本只移植了公开方法，实际共有的内部登记步骤没有写清单，原始撤回测试返回 `ManifestProvenanceMissing`。修正写入路径后该测试通过。进一步将所有小记录统一收紧曾让旧的无效停机记录测试返回不同错误。最终将额外的小记录保护限制到撤回路径，并完整保留原测试断言。没有对缺失原像的旧存储补造关系。未具备可验证原像的存储仍必须拒绝。

[新增交叉测试](public_bridge_cross.rs)使用原始发布者夹具。持久停机后和重启后均拒绝准备及提交撤回，原头不变。快照或见证权限超出私有范围时，原回执重试失败，恢复原权限后才允许逐字相同的回执重放。原始桥接还包含九个 TCP 成员、真实文件读回、撤回导致原消费者关闭、旧预算不退款和停机重启。独立 [owner 测试包](public_bridge_owner.toml)直接编译候选库的全部单元测试，使用[单独的锁](public_bridge_owner.lock)。200 项通过，其中两项为新增交叉测试。另有两个仅供父测试拉起的子进程入口保持上游的 ignored 标记。

[复核器](public_bridge_verify.py)重建源清单，校验 14 个变化文件、三个目录中的 Linux 依赖路径与归档、测试集合和原主线缺失方法。[观测结果](public_bridge_results.json)记录三次对齐的 142 条全平台锁记录、7 个本地路径包和逐个验算的 90 个 Linux 注册表归档。原桥接 profile 上的格式检查和严格 Clippy 通过。这里没有给整个 Hepta 工作区或 Chain 主线发版。外部通知认证和跨端持续分发由夹具预置，撤回影响未来授权读回，尚无训练样本删除、模型反学习、真实用户、共识或奖励证据。

## 重放

使用 Linux x86-64 GNU、Rust 1.96.0、Python 3.11 及以上和足够的本地 Cargo 缓存。在外部工作目录准备三份干净的 Chain `24311c47` 开发分支检出，分别位于 `original/Trillionnium-Chain`、`main/Trillionnium-Chain`、`candidate/Trillionnium-Chain`，目录名 main 仅区分实验组。每份至少检出 config、docs/development、scripts、trillionnium 和上述两个 integrations 包。按表中版本分别检出 `original/hepta-private-ci` 和 `main/hepta-private-ci`，需有 codex-rs 根清单、hepta-learning-artifacts、hepta-types 和 third_party/getrandom-0.2.17 的完整 Git 对象。保持 `candidate/hepta-private-ci` 和 `candidate/owner-tests` 不存在。以下从研究目录运行，work 是外部工作目录绝对路径，cache 是保存 .crate 文件的 Cargo 索引缓存目录。测试日志只写本地。提前为固定锁取齐依赖后离线复验。

```bash
set -eu
(cd ../.. && bash scripts/project-preflight.sh)
python3 -B -m unittest test_public_bridge_candidate
python3 -B public_bridge_candidate.py "$work/candidate/Trillionnium-Chain" "$work/main/hepta-private-ci" "$work/original/hepta-private-ci" > "$work/candidate/src.json"
for group in original main candidate; do
  (
    cd "$work/$group/Trillionnium-Chain"
    bash scripts/project-preflight.sh
    export CARGO_TARGET_DIR="$work/$group/target"
    m=integrations/hepta-selected-cell-current-source-v1/Cargo.toml
    cargo metadata --locked --offline --filter-platform x86_64-unknown-linux-gnu --format-version 1 --manifest-path "$m" > ../meta.json
    tests=(cargo test --locked --offline --no-fail-fast --manifest-path "$m" --test source_root_current --test current_source)
    if [[ "$group" == main ]]; then
      if "${tests[@]}" --test durable_revocation -- --test-threads=1 > ../test.log 2>&1; then exit 1; fi
      "${tests[@]}" -- --test-threads=1 > ../subset.log 2>&1
    else
      "${tests[@]}" --test durable_revocation -- --test-threads=1 > ../test.log 2>&1
    fi
    if [[ "$group" == candidate ]]; then
      cargo fmt --manifest-path "$m" -- --check
      cargo clippy --locked --offline --all-targets --all-features --manifest-path "$m" -- -D warnings
      cargo test --locked --offline --manifest-path ../owner-tests/Cargo.toml --lib -- --test-threads=2 > ../owner-tests.log 2>&1
    fi
  )
done
python3 -B public_bridge_verify.py "$work/original" "$work/main" "$work/candidate" "$cache" > "$work/observed.json"
cmp public_bridge_results.json "$work/observed.json"
```
