# 最终固定源码的本地验收运行清单与前置

这是 root 要求的执行准备清单，不是另一份开发计划，也不是已经运行成功的收据。最终源码尚待 root 冻结；下列测试、安装和构建均未由这份文档执行。当前准备 checkout 以 `a1ec973d8be0927f2ad3ee877074f67cc8e27770` 为基线，最终测试必须换成 root 提供并重新验证的 exact commit。

## 1. 原命令是唯一测试清单来源

使用原 `bash scripts/ci/ci_job.sh rust-baseline` 整 lane，而不是只跑一次 `cargo test --workspace` 就声称完整 lane 通过。固定基线的 `rust-baseline` 包含：

- `cargo fmt --manifest-path trillionnium/Cargo.toml --all -- --check`。
- 原 `scripts/ci/run_supply_chain.py`，实际检查 native 与 fuzz 两张 locked graph 的 advisories、licenses、bans、sources；固定 cargo-deny 0.20.2。
- 原 `cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features`，携带原命令建立的 model-composition、authenticated-state、native state/migration、multiproof、obligation range、zero-prefix、DAA、joint/monotone DAA 与 branch-work exports。
- 原命令紧接的全部 Python oracle/readers，包括 model composition、状态/迁移/证明、两种 header/backend 的 DAA 与 branch-work 读回。不能只保留 native 成功而省掉 reader。
- 原四个 release `--ignored --exact --test-threads=1` 测试：full-capacity refund/reorganization、65,537-account growth reference、growth-v2 跨 65,536 的边界、complete-account verification cost，以及各自 required-test/readback 检查。
- 原 workspace `--doc --all-features` 与 strict Clippy `--workspace --all-targets --all-features -- -D warnings`。

当前托管 CI 从这份原 lane 生成 runtime/quality 两个 shard，并分别限时 180 分钟。ai395 上直接执行原完整 lane，应标为 **local full-lane observation**，不是 GitHub shard/fan-in 成功。保留原测试内部时间、资源和数量门槛；超时、skip、未执行后续阶段、完整 lane 非零退出都不能重写为 PASS。任何独立后续检查使用独立记录，不能冲销原 lane 的失败。

## 2. 源码、目录和环境边界

源码目录是 `/home/qq/chain-system-gates-06bb`。日志、Cargo home/target、Python env、TMP、provider、tools、receipts 均应使用该任务独占的 **源码目录外** 路径，例如 `/home/qq/chain-system-gates-06bb-run/<exact-commit>-attempt-01/`。原 reader 会拒绝在源码目录内创建部分 receipt；不能把输出塞进 `.git` 来绕过它。

等 root 提供冻结 commit/bundle 后，先检查 bundle/commit 身份，再在原干净目录检出该 commit，origin 保持 canonical GitHub URL。不能将临时 patched 工作区、老 source JSON 或分支名代替最终 SHA。每次失败重跑建立新 attempt，保留旧目录；不删除旧报告以满足原 create-only 要求。

原 CI 环境值包括 `CARGO_INCREMENTAL=0`、`CARGO_BUILD_JOBS=2`、`RUST_TEST_THREADS=1`、`CARGO_TERM_COLOR=never`、`PYTHONDONTWRITEBYTECODE=1`。此处的单测试线程来自原 CI，不是为压掉本轮发现的默认并发失败而临时改门槛。此前独立并发失败仍须保留它自己的结论。

显式 pin Rust 1.95.0，包含 rustfmt/clippy；原 lane 内的裸 `cargo` 必须实际落到这个工具链。`CARGO_HOME`、`CARGO_TARGET_DIR`、`TRNM_CI_TOOL_ROOT`、`RUNNER_TEMP`、`TMPDIR`、`TRNM_CI_RECEIPT_DIR` 均是本次子进程环境，不修改系统或其他任务配置。`TRNM_EXPECTED_SOURCE_SHA` 只能设为 root 已冻结的精确 SHA。不要设置伪造的 `GITHUB_ACTIONS`、GitHub run ID/attempt 或 hosted runner 身份。

## 3. 前后源码验证与独立观察命令

最终执行前后都运行原 raw-byte verifier，而不是只看 `git status`。它检查所有 tracked 文件的类型、模式、原始字节及 Git blob 身份，拒绝隐藏 index flags、替换 refs、grafts 和源变化；source-only 收据明确不执行产品测试。

```sh
python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA" --output "$TRNM_CI_RECEIPT_DIR/source-before.json"
bash scripts/project-preflight.sh --audit
cargo +1.95.0 metadata --locked --manifest-path trillionnium/Cargo.toml --all-features --format-version 1
python3 scripts/ci/test_ci_source_integrity.py
python3 scripts/ci/check_repository.py
python3 scripts/refresh_distributed_source_inventory.py --check
```

metadata 原 JSON 应完整留存，核实 `workspace_members` 是原 26-package roster、成员路径与 inventory 对应、最终 Cargo.lock 前后未改。`--no-deps` 的小图不能代替全依赖解析。Markdown 检查使用原 `check_repository.py`：它也会验证 JSON/TOML、原 CI/契约/不变量，因此任一失败不能标成“Markdown 已 PASS”。专项新报告链接扫描可作为补充，不能替代此原 gate。

独立命令执行记录必须保留 argv、源码 SHA/tree、真实子进程退出码、开始/结束与 stdout/stderr 文件及 hash。原 lane 非零退出之后仍执行 source-after（由外层 finally/独立步骤保证），再逐字比较 before/after JSON；不能让 shell 的 `set -e` 跳过事后身份检查。

```sh
python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA" --output "$TRNM_CI_RECEIPT_DIR/source-after.json"
cmp "$TRNM_CI_RECEIPT_DIR/source-before.json" "$TRNM_CI_RECEIPT_DIR/source-after.json"
```

## 4. repository-truth 的真实前置

主命令保持 `bash scripts/ci/ci_job.sh repository-truth` 原样。原 workflow 额外先执行 `test_pq_provider_ci.py` 与 `test_from_zero_host_ci.py`；若宣称复现该 workflow 前置，也必须分别实际执行并记录。

原 workflow 给 runtime material verifier 建一个单独 venv，并将 `TRNM_RUNTIME_RELEASE_PYTHON` 指向它。requirements 固定 **packaging==26.3**，wheel SHA-256 为 `d7193f7c8e4e93f444fde0262bf90af30e16fa0ad0ad44cb553c87339b23cd1c`。沿用原 `--isolated --only-binary=:all: --require-hashes` 安装和 pip report；不改成宿主机恰好有的 packaging 版本，不安装到被检查的 declared runtime material。

```sh
python3 -m venv "$RUNNER_TEMP/runtime-release-env"
"$RUNNER_TEMP/runtime-release-env/bin/python" -m pip --isolated install --disable-pip-version-check --only-binary=:all: --require-hashes --report "$TRNM_CI_RECEIPT_DIR/runtime-release-dependencies.json" -r scripts/ci/runtime-release-requirements.txt
```

这不是模型训练依赖环境。主 lane 还需要原所有 tracked 历史材料、原项目 Cargo manifests、现代 Git（包括 source-integrity 负控的 `merge-tree --write-tree`）、Linux/POSIX 文件与进程接口，以及可写 `/dev/shm`。W1 cancellation/coordinator/provider 那一组创建独占 tmpfs 目录，并核对原 12 个 suite 的明确测试数及无 skip；不能替换成虚构 receipt 或在缺材料时减少 roster。

`repository-truth` 使用 `set -euo pipefail`，首个真实失败会结束 lane。报告应写清执行至何处、后续哪些未执行。独立 `w1_upstream_security.py --require-current` 的 exit 2 是预期拒绝观察，不能作为要求返回零的整 lane 命令替身；原 lane 使用的是 diagnostic 模式。

## 5. Rust 全 lane 的工具与 native provider

### cargo-deny

原 `tool-versions.env` 固定 cargo-deny **0.20.2**。原 `run_supply_chain.py` 要求 `TRNM_CI_TOOL_ROOT/deny-0.20.2/bin/cargo-deny`，核对实际 `--version` 与 executable SHA-256；它为两个真实 graph 执行 locked fetch，保留当次官方 RustSec DB commit/tree/archive，再以 `--frozen` 执行所有策略类别。cargo-audit 的诊断不能替代此 gate。

常规可见路径此前未发现该 binary；若无已验证、只读复用的原版本，应在任务私有 root 使用原安装器：

```sh
bash scripts/ci/install_ci_tools.sh supply-chain
```

它等价于固定版本的 `cargo install --locked --version =0.20.2`，不是安装任意最新版。不复用别人可变的 CARGO_HOME/advisory database，也不修改 deny policy、ignore 或 license 条件。

### Python oracle

原 native state oracle requirements 是 **numpy==1.26.4、cryptography==50.0.2**，原 workflow `--only-binary=:all:`。ai395 实测默认 `/usr/bin/python3` 为 **3.14.4**；已有工具链包括 Rust 1.95.0，cc/make/perl/curl/tar/cmake/pkg-config 可用，但常规位置没有 Python 3.12/3.11 或 uv。原 NumPy pin 不适用于默认 3.14 的 wheel 环境；需要私有匹配的 Python 3.12 解释器/venv，保持原 requirements。不能提高 NumPy 版本、改成 source build、改测试或忽略导出 reader。

```sh
python3 -m venv "$RUNNER_TEMP/pon-state-env"
"$RUNNER_TEMP/pon-state-env/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r formal/pon-nakamoto-v1/requirements.txt
```

这里的 `python3` 必须已经绑定到合适的私有解释器，native lane 的 PATH 再明确使用该 venv；不能照抄命令却实际落到 3.14。

### OpenSSL 3.5.9 provider

原 all-features native gate 需要原 `prepare_pq_provider.sh` 准备的 OpenSSL **3.5.9**，tar SHA-256 `603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a`。脚本隔离构建静态 headers/libs/CLI，真实 ML-DSA-65 sign/verify/wrong-message smoke 后才导出 `OPENSSL_DIR`、`OPENSSL_STATIC`、`TRNM_PQ_OPENSSL`、CLI hash/version、配置/模块路径。未知旧 provider 路径不能直接继承资格。

该脚本要求 `RUNNER_TEMP` 和一个已有 regular 环境结果文件 `GITHUB_ENV`，但不要求 `GITHUB_ACTIONS=true`；它明确记录 `github_actions_reported`。本地若执行，可把 `GITHUB_ENV` 指向任务私有的结果文件，保持 GitHub Actions 标志 unset，并明确报告 local preparation。随后按固定允许 key 解析结果到后续子进程环境，不能假造 hosted runner，也不能只填 env 值跳过真实 provider。脚本可用显式 `TRNM_PQ_SOURCE_ARCHIVE` 复用已核 hash 的源 tar；这不会省略原构建和 smoke。

完成原前置后，使用独占的 lane receipt root 执行：

```sh
bash scripts/ci/ci_job.sh rust-baseline
```

不要先在同一个 receipt root 手动执行 supply-chain 再执行整 lane：其 create-only `supply-chain` 目录会真实拒绝重用。独立尝试用独立输出；最终 lane 里的原 supply-chain 调用不能被删去。

## 6. current-corpus 与 GitHub 独占 wrapper 的区别

原 current-source workflow 的 tmpfs wrapper `run_pq_fixture_tmpfs_v1.py` 明确要求 **Linux 且 `GITHUB_ACTIONS=true`**，并验证开始于 checkout 之前的原 job clock、540 秒 operation/600 秒总窗口与保留余量。不能在 ai395 上通过伪造此变量获得所谓原 CI 成功。

可合法执行已有本地 serial named runner 的全部原 roster（18 current + 113 frozen = 131），以及单独 current correspondence，保留其自身 scope：

```sh
python3 scripts/ci/run_pq_corpus_current_controls_v2.py --output "$TRNM_CI_RECEIPT_DIR/named-controls-local.json"
python3 scripts/ci/pq_corpus_current_v2.py --root "$PWD"
```

输出必须在 source 外、目标文件原先不存在；缺 suite、缺 test、skip/expected-failure/unexpected-success、异常或计数不同都会拒绝。成功只能记为 **local PASS_METADATA_ONLY / HOLD**，不能推出原 GitHub 600 秒工作流、原 frozen V1 资格、native 证明或 whole-chain PQ 成立。

## 7. 最终 serde_json feature 证据与未覆盖范围

security 的最小依赖更新改变 serde_json 版本，但 native `--workspace --all-targets --all-features` 可能把 DA dev-dependency 的 `arbitrary_precision` 统一到例程/测试的真实图。完整 lane 结束后，保留本次独占 target 下实际 `.fingerprint/serde_json-*/lib-serde_json.json` 的 features/deps、匹配 executable/library 和构建 argv；不能从普通 manifest 单独推断实际 feature 集。此读取不增加或重复测试，也不能将独立 codec harness 等同整 workspace 兼容。

这份本地清单完成后，仍不自动等于所有 GitHub required checks：protocol-contract 的真实 from-zero gate、fuzz、external-evidence、两个架构成本与 prospective-merge 各有独立来源、命令及失效条件。没有执行的 gate 必须明确未执行；原 lane 失败只能由其真实原因与原门槛下的新结果解释。
