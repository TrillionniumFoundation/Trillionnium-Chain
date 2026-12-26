# V10b named authority and transport controls

The [original full workspace](../v10b_workspace_cpu/) executed 176 different named
tests individually on one x86-64 development host. An additional build with default
features off passed one other required test. Each of these 177 invocations has its
own zero exit and a pass from the [original reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/check_required_native_test.py).
A separate six-case group passed in one original Node process. These are development
observations. No hosted job, operator, network deployment, protocol migration,
whole-chain qualification or production action was accepted.

| Source of test names | Selection | Passed |
|---|---|---:|
| Release authority v2 | Complete release list in the 67-test library | 55 |
| System v1 | Required Node library list | 52 |
| System supplemental v1 | Additional Node library list | 11 |
| Native TLS v1 | Node library, CLI, feature off | 16 + 4 + 1 |
| TLS endpoints v1 | Node library, CLI | 8 + 3 |
| TLS witness v1 | CLI | 5 |
| Data availability library | All 1,132 registered names filtered on the literal substring cell::pq | 22 |

The six manifests select 155 tests. The 22 discovery matches add no declared
requirements. Twelve CLI names already passed in the [earlier integration runs](../v10b_provider_interop/).
Every one matched the same executable digest, crate, features, and case from those
runs. Count them once for test coverage. The 1,804-test Node library was the same
full-feature ELF as in the workspace CPU observations. In a separate invocation,
all six store::pq_existing_owner_tests cases passed with 1,798 cases filtered.
None of these six names occurred in the 177-case set. This group has a full terminal
summary and one process exit. It did not run through six individual reading steps.

## Build history

The first feature-off Cargo build returned 101 and a disk quota diagnostic while
writing a build product. The second used another target but still wrote its transcript
on the original temporary volume. It returned 101. Its transcript ends mid-line
without the Cargo terminal result. The exact second cause is unknown. The next run
kept that second target, moved temporary files and the log directory to the working
volume and completed the original build, listing, exact test and reading steps.
The first two attempts remain in inputs.json. This final build reuses cached objects.
No test was credited for the two unsuccessful builds.

## Reproduction

Keep the sibling workspace, original CPU and provider integration directories.
Run Python 3.11 or newer. The option with a trusted V10b checkout also verifies six
source files byte for byte, checks the reader digest and calls its validate function
on each of the 177 transcripts. The feature-off record excludes the two Cargo header
lines that name the machine's output directory. Raw digests are retained separately.
Every other named observation preserves the entire test log and its digest.
Durations are local elapsed times measured around each subprocess. The time to run
a set of tests does not measure deployment throughput.

```sh
python3 -B test_compare.py
python3 -B compare.py | cmp - summary.json
python3 -B test_compare.py --source "$V10B"
```

For a fresh measurement use the untouched candidate 7f00287d, the workspace provider
and test profile from the adjacent experiment. Obtain the six executable paths from
the corresponding cargo test JSON. Use the original package directory and provider
environment. Read each registry using `--list --format terse`. For each selected
name run the unaltered test executable with the name followed by
`--exact --show-output --test-threads=1`. Merge stderr and stdout and check
scripts/ci/check_required_native_test.py on each. The owner invocation uses the
prefix instead of a complete name and omits `--exact`. The separate build uses
the following target from the [workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-pq-system-continuation.yml#L583-L643).

```sh
cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --test pq_tls_feature_gate --no-default-features -- --list
cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --test pq_tls_feature_gate --no-default-features \
  ordinary_binary_without_tls_feature_refuses_without_classical_fallback \
  -- --exact --show-output --test-threads=1
```

The collector targets the retained measurement layout, including the earlier build
logs and two externally recorded driver durations. Rebuilds require fresh measurements
and fresh expected scope. The [source register](../v10b_pq_contracts/) and the
[interoperability identity observations](../v10b_mldsa_identity/) remain separate.
