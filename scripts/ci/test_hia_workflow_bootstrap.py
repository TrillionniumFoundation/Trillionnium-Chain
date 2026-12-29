"""Fail-closed tests for the native compiler bootstrap admissions."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/hia-native-migration.yml"
# GitHub does not start workflows larger than 500 KB. Reserve space for small
# future edits so this mandatory workflow cannot silently produce zero jobs.
WORKFLOW_MAX_BYTES = 490_000
ORIGINAL_RUST_PREP = "scripts/ci/build_original_rust_component_policies.sh"
CORE_RUST_PREP = "scripts/ci/build_original_rust_core_policies.sh"
STATE_RUST_PREP = "scripts/ci/build_original_rust_state_policies.sh"
# The original inline helper bytes are retained from the actual committed
# extraction, rather than required to equal its later serde157 successor.
# These literals are covered by qualify.sources() through this test module.
POLICY_HELPER_HISTORY = {
    "commit": "80aa0e0b54cf24f3862326341fdc16c6ad1c4d33",
    "tree": "afefb435a532fd498a6dd4d4481d80c26f257b79",
}
POLICY_DEPENDENCY = "scripts/ci/current_rust_policy_dependency_v2.py"
POLICY_DEPENDENCY_PIN = (3290, "af097b33180be2432c5cad2fbedd1e42693f69fe8bedab8a2fd1b0ef3223eeed")
HISTORICAL_POLICY_PINS = {
    CORE_RUST_PREP: (4121, "171498087a33dc64a553ae9dc40d23af1e9f14d8bbf1a037bba38088e9c9f631"),
    STATE_RUST_PREP: (3045, "f3e11e01532525a5dfe4fe82fc9474b9cdec46a92fc0374873a0531ab86cf355"),
}
CURRENT_POLICY_PINS = {
    CORE_RUST_PREP: (3504, "50eafb94c9b58aa0d2794f9ad322c5a852fe1f658d73b17b4dfe86bfad3bed26"),
    STATE_RUST_PREP: (2670, "d3b0a0fff89c551f490915085ee62e1bd6a91d4e263e9ce7f6e78516119ea303"),
}
POLICY_ORIGINAL_INLINE = {
    CORE_RUST_PREP: br"""set -euo pipefail
rustc --version
rustc --edition=2021 -O hia/tests/rust_reference.rs -o "$RUNNER_TEMP/trnm-hia-rust-reference"
rustc --edition=2021 --test hia/tests/rust_reference.rs -o "$RUNNER_TEMP/trnm-rust-original-tests"
"$RUNNER_TEMP/trnm-rust-original-tests"
cargo build --locked --manifest-path trillionnium/Cargo.toml -p trnm-protocol -p trnm-checkpoint-types -p trnm-crypto-primitives -p trnm-mvcc-fee -p trnm-types --target-dir "$RUNNER_TEMP/original-rust-values" --message-format=json | tee "$RUNNER_TEMP/original-rust-build.jsonl"
python3 - "$RUNNER_TEMP/original-rust-build.jsonl" "$RUNNER_TEMP" <<'PYCODE'
import json, os, pathlib, subprocess, sys
events = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.startswith('{')]
serde = [row for row in events if row.get('reason') == 'compiler-artifact' and row['target']['name'] == 'serde_json']
if len(serde) != 1:
    raise SystemExit('one actual locked serde_json artifact required')
if not serde[0]['package_id'].endswith('serde_json@1.0.149'):
    raise SystemExit('unexpected serde_json package_id: ' + serde[0]['package_id'])
if set(serde[0]['features']) != {'default', 'std'}:
    raise SystemExit('unexpected serde_json features: ' + repr(serde[0]['features']))
rlibs = [name for name in serde[0]['filenames'] if name.endswith('.rlib')]
if len(rlibs) != 1:
    raise SystemExit('one original serde_json rlib required')
sha2 = [row for row in events if row.get('reason') == 'compiler-artifact'
        and row['target']['name'] == 'sha2' and row['package_id'].endswith('sha2@0.10.9')]
if len(sha2) != 1:
    raise SystemExit('one locked sha2 0.10.9 artifact required for the original control-plane crate')
sha2_rlibs = [name for name in sha2[0]['filenames'] if name.endswith('.rlib')]
if len(sha2_rlibs) != 1:
    raise SystemExit('one original sha2 rlib required')
types = [row for row in events if row.get('reason') == 'compiler-artifact'
         and row['target']['name'] == 'trnm_types']
if len(types) != 1 or types[0]['features'] != []:
    raise SystemExit('one unchanged original trnm-types dependency profile required')
types_rlibs = [name for name in types[0]['filenames'] if name.endswith('.rlib')]
if len(types_rlibs) != 1:
    raise SystemExit('one original trnm-types rlib required')
with open(os.environ['GITHUB_ENV'], 'a') as out:
    out.write('HIA_CONTROL_PLANE_SHA2=' + sha2_rlibs[0] + '\n')
    out.write('TRNM_HIA_RUST_TYPES_RLIB=' + types_rlibs[0] + '\n')
target = pathlib.Path(sys.argv[2]) / 'original-rust-values/debug'
subprocess.run(['rustc', '--edition=2021', '-O', 'hia/tests/rust_state_reference.rs', '--extern', 'trnm_mvcc_fee=' + str(target / 'libtrnm_mvcc_fee.rlib'), '--extern', 'serde_json=' + rlibs[0], '-L', 'dependency=' + str(target / 'deps'), '-o', str(pathlib.Path(sys.argv[2]) / 'trnm-rust-state')], check=True)
PYCODE
rustc --edition=2021 -O hia/tests/rust_protocol_reference.rs --extern trnm_protocol="$RUNNER_TEMP/original-rust-values/debug/libtrnm_protocol.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-protocol"
rustc --edition=2021 -O hia/tests/rust_checkpoint_reference.rs --extern trnm_checkpoint_types="$RUNNER_TEMP/original-rust-values/debug/libtrnm_checkpoint_types.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-checkpoint"
rustc --edition=2021 -O hia/tests/rust_crypto_reference.rs --extern trnm_crypto_primitives="$RUNNER_TEMP/original-rust-values/debug/libtrnm_crypto_primitives.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-crypto"
printf 'TRNM_HIA_RUST_REFERENCE=%s/trnm-hia-rust-reference\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_PROTOCOL_REFERENCE=%s/trnm-rust-protocol\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_CHECKPOINT_REFERENCE=%s/trnm-rust-checkpoint\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_CRYPTO_REFERENCE=%s/trnm-rust-crypto\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_STATE_REFERENCE=%s/trnm-rust-state\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
""",
    STATE_RUST_PREP: br"""set -euo pipefail
rustc --version
rustc --edition=2021 -O hia/tests/rust_reference.rs -o "$RUNNER_TEMP/trnm-hia-rust-reference"
rustc --edition=2021 --test hia/tests/rust_reference.rs -o "$RUNNER_TEMP/trnm-rust-original-tests"
"$RUNNER_TEMP/trnm-rust-original-tests"
cargo build --locked --manifest-path trillionnium/Cargo.toml -p trnm-protocol -p trnm-checkpoint-types -p trnm-crypto-primitives -p trnm-mvcc-fee --target-dir "$RUNNER_TEMP/original-rust-values" --message-format=json | tee "$RUNNER_TEMP/original-rust-build.jsonl"
python3 - "$RUNNER_TEMP/original-rust-build.jsonl" "$RUNNER_TEMP" <<'PYCODE'
import json, pathlib, subprocess, sys
events = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.startswith('{')]
serde = [row for row in events if row.get('reason') == 'compiler-artifact' and row['target']['name'] == 'serde_json']
if len(serde) != 1:
    raise SystemExit('one actual locked serde_json artifact required')
if not serde[0]['package_id'].endswith('serde_json@1.0.149'):
    raise SystemExit('unexpected serde_json package_id: ' + serde[0]['package_id'])
if set(serde[0]['features']) != {'default', 'std'}:
    raise SystemExit('unexpected serde_json features: ' + repr(serde[0]['features']))
rlibs = [name for name in serde[0]['filenames'] if name.endswith('.rlib')]
if len(rlibs) != 1:
    raise SystemExit('one original serde_json rlib required')
target = pathlib.Path(sys.argv[2]) / 'original-rust-values/debug'
subprocess.run(['rustc', '--edition=2021', '-O', 'hia/tests/rust_state_reference.rs', '--extern', 'trnm_mvcc_fee=' + str(target / 'libtrnm_mvcc_fee.rlib'), '--extern', 'serde_json=' + rlibs[0], '-L', 'dependency=' + str(target / 'deps'), '-o', str(pathlib.Path(sys.argv[2]) / 'trnm-rust-state')], check=True)
PYCODE
rustc --edition=2021 -O hia/tests/rust_protocol_reference.rs --extern trnm_protocol="$RUNNER_TEMP/original-rust-values/debug/libtrnm_protocol.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-protocol"
rustc --edition=2021 -O hia/tests/rust_checkpoint_reference.rs --extern trnm_checkpoint_types="$RUNNER_TEMP/original-rust-values/debug/libtrnm_checkpoint_types.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-checkpoint"
rustc --edition=2021 -O hia/tests/rust_crypto_reference.rs --extern trnm_crypto_primitives="$RUNNER_TEMP/original-rust-values/debug/libtrnm_crypto_primitives.rlib" -L dependency="$RUNNER_TEMP/original-rust-values/debug/deps" -o "$RUNNER_TEMP/trnm-rust-crypto"
printf 'TRNM_HIA_RUST_REFERENCE=%s/trnm-hia-rust-reference\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_PROTOCOL_REFERENCE=%s/trnm-rust-protocol\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_CHECKPOINT_REFERENCE=%s/trnm-rust-checkpoint\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_CRYPTO_REFERENCE=%s/trnm-rust-crypto\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'TRNM_HIA_RUST_STATE_REFERENCE=%s/trnm-rust-state\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
""",
}
POLICY_EVENT_LINE = "events = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.startswith('{')]\n".encode()
POLICY_IMPORT_LINE = "from scripts.ci.current_rust_policy_dependency_v2 import admit_serde_artifact, admit_default_types\n".encode()
POLICY_ORIGINAL_SERDE = br"""if len(serde) != 1:
    raise SystemExit('one actual locked serde_json artifact required')
if not serde[0]['package_id'].endswith('serde_json@1.0.149'):
    raise SystemExit('unexpected serde_json package_id: ' + serde[0]['package_id'])
if set(serde[0]['features']) != {'default', 'std'}:
    raise SystemExit('unexpected serde_json features: ' + repr(serde[0]['features']))
rlibs = [name for name in serde[0]['filenames'] if name.endswith('.rlib')]
if len(rlibs) != 1:
    raise SystemExit('one original serde_json rlib required')
"""
POLICY_CURRENT_SERDE = "rlibs = [admit_serde_artifact(pathlib.Path.cwd(), serde)]\n".encode()
POLICY_ORIGINAL_TYPES = br"""if len(types) != 1 or types[0]['features'] != []:
    raise SystemExit('one unchanged original trnm-types dependency profile required')
types_rlibs = [name for name in types[0]['filenames'] if name.endswith('.rlib')]
if len(types_rlibs) != 1:
    raise SystemExit('one original trnm-types rlib required')
"""
POLICY_CURRENT_TYPES = "types_rlibs = [admit_default_types(pathlib.Path.cwd(), types)]\n".encode()


def exact_policy_successor(helper, historical):
    if helper not in HISTORICAL_POLICY_PINS:
        raise AssertionError("unreviewed policy helper")
    if (len(historical), hashlib.sha256(historical).hexdigest()) != HISTORICAL_POLICY_PINS[helper]:
        raise AssertionError("original inline policy bytes changed")
    replacements = [(POLICY_EVENT_LINE, POLICY_EVENT_LINE + POLICY_IMPORT_LINE),
                    (POLICY_ORIGINAL_SERDE, POLICY_CURRENT_SERDE)]
    if helper == CORE_RUST_PREP:
        replacements.append((POLICY_ORIGINAL_TYPES, POLICY_CURRENT_TYPES))
    current = historical
    for before, after in replacements:
        if current.count(before) != 1:
            raise AssertionError("reviewed policy replacement extent differs")
        current = current.replace(before, after, 1)
    return current


CORE_RUST_PREP_JOBS = {
    "native-components-oracle", "native-components-crypto-types", "native-components-ml-dsa",
    "native-components-pq-tuf", "native-components-pq-release", "native-components-root-v3",
    "native-components-pq-release-rotation",
}
STATE_RUST_PREP_JOBS = {"native-components-state-root", "native-components-research"}
ORIGINAL_RUST_PREP_JOBS = {
    "native-components",
    "native-components-general-b",
    "native-components-general-da",
    "native-components-general-da-bep52",
    "native-components-general-cell-model",
    "native-components-general-da-cell",
    "native-components-general-da-tensor",
    "native-components-general-da-tensor-readback",
    "native-components-general-checkpoint-activation",
    "native-components-general-node-history",
    "native-components-general-checkpoint-values",
    "native-components-general-model-node-values",
    "native-components-general-node-history-owner",
    "native-components-general-cell-values",
    "native-components-general-da-cell-cache",
    "native-components-general-c",
    "native-components-general-release-sqlite",
    "native-components-general-release-finality-raw",
    "native-components-general-release-finality-owners",
    "native-components-general-release-finality-values",
    "native-components-general-sqlite-held-node",
    "native-components-general-sqlite-cold-node",
    "native-components-general-settlement",
    "native-components-general-settlement-held-replay",
    "native-components-general-state-import",
    "native-components-general-state-import-snapshot",
    "native-components-general-worker",
    "native-components-bench",
}
LOCKED_RUST_FETCH = "scripts/ci/fetch_original_rust_component_inputs.sh"
SOURCE_BIND_HELPER = "scripts/ci/bind_native_component_source.sh"
M06_M09_HELPER = "scripts/ci/prepare_original_m06_m09_components.sh"
TYPED_LINEAGE_HELPER = "scripts/ci/bind_typed_store_lineage.sh"
TYPED_ARCHIVE_HELPER = "scripts/ci/archive_typed_store_observations.sh"
TYPED_STAGES = ("native", "produce", "cold", "bounds")
SOURCE_BIND_JOBS = ORIGINAL_RUST_PREP_JOBS | {
    "native-components-oracle", "native-components-crypto-types", "native-components-ml-dsa",
    "native-components-pq-tuf", "native-components-pq-release", "native-components-root-v3",
    "native-components-pq-release-rotation",
    "native-components-state-root", "native-components-research", "native-platform",
    "native-host", "native-executor", "native-transport", "native-node-delta",
    "native-response", "native-node-settings",
    "native-node-authenticated-ingress-original",
    "native-node-authenticated-ingress-default",
    "native-node-authenticated-ingress-native",
    "native-node-authenticated-ingress-compare",
}
M06_M09_JOBS = ORIGINAL_RUST_PREP_JOBS - {
    "native-components-general-c", "native-components-general-release-sqlite",
    "native-components-general-release-finality-values",
    "native-components-general-release-finality-owners",
    "native-components-general-release-finality-raw",
    "native-components-general-sqlite-cold-node",
    "native-components-general-sqlite-held-node", "native-components-general-settlement",
    "native-components-general-settlement-held-replay", "native-components-general-state-import",
    "native-components-general-state-import-snapshot",
    "native-components-general-worker", "native-components-bench",
}
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
BOOTSTRAP_HELPER = "scripts/ci/bootstrap_native_hia_compiler.sh"
POOL_BOOTSTRAP_HELPER = "scripts/ci/bootstrap_native_hia_pool_compiler.sh"
ORIGINAL_RUST_INSTALL_HELPER = "scripts/ci/install_original_linux_rust_1_95.sh"
ORIGINAL_RUST_INSTALL_JOBS = {'native-node-commitment', 'native-peer-lease-store', 'native-node-pool-original-m05', 'native-node-pool-original-node'}
ORIGINAL_RUST_SELECT_JOBS = {"native-components-general-worker",
                             "native-components-general-release-sqlite"}
BOOTSTRAP = re.compile(
    r"(?ms)^ {10}python3(?: -B)? - \"\$RUNNER_TEMP/hia-bootstrap/bootstrap\.json\" \"\$GITHUB_ENV\" <<'PY'\n(?P<body>.*?)^ {10}PY$"
)
SOURCE_BOOTSTRAP = re.compile(
    r"(?m)^      - name: Bootstrap and self-reproduce the native HIA compiler\n"
    rf"        run: source {re.escape(BOOTSTRAP_HELPER)}$"
)

SOURCE_POOL_BOOTSTRAP = re.compile(
    r"(?m)^      - name: Bootstrap and self-reproduce the native HIA compiler\n"
    rf"        run: source {re.escape(POOL_BOOTSTRAP_HELPER)}$"
)


# The workflow is committed hand-written YAML: unquoted job IDs have two
# spaces of indentation. Script lines inside run blocks are more indented.
JOB_HEADER = re.compile(r"(?m)^ {2}(?P<job>[a-z0-9][a-z0-9_-]*):[ \t]*(?:#[^\n]*)?$")
EXPECTED_BOOTSTRAP_JOBS = (
    "native-components",
    "native-components-general-b",
    "native-components-general-da",
    "native-components-general-da-bep52",
    "native-components-general-cell-model",
    "native-components-general-da-cell",
    "native-components-general-da-tensor",
    "native-components-general-da-tensor-readback",
    "native-components-general-checkpoint-activation",
    "native-components-general-node-history",
    "native-components-general-checkpoint-values",
    "native-components-general-model-node-values",
    "native-components-general-node-history-owner",
    "native-components-general-cell-values",
    "native-components-general-da-cell-cache",
    "native-components-general-c",
    "native-components-general-release-sqlite",
    "native-components-general-release-finality-raw",
    "native-components-general-release-finality-owners",
    "native-components-general-release-finality-values",
    "native-components-general-sqlite-held-node",
    "native-components-general-sqlite-cold-node",
    "native-components-general-settlement",
    "native-components-general-settlement-held-replay",
    "native-components-general-state-import",
    "native-components-general-state-import-snapshot",
    "native-components-general-worker",
    "native-components-oracle",
    "native-components-bench",
    "native-components-crypto-types",
    "native-components-ml-dsa",
    "native-components-pq-tuf",
    "native-components-pq-release",
    "native-components-pq-release-rotation",
    "native-components-root-v3",
    "native-components-state-root",
    "native-components-research",
    "native-platform",
    "native-host",
    "native-executor",
    "native-rs46-original",
    "native-transport",
    "native-node-authenticated-ingress-original",
    "native-node-authenticated-ingress-default",
    "native-node-authenticated-ingress-native",
    "native-node-authenticated-ingress-compare",
    "native-node-delta",
    "native-response",
    "native-node-settings",
    "native-typed-store",
    "native-typed-store-produce",
    "native-typed-store-cold",
    "native-typed-store-bounds",
    "native-host-resource",
    "native-continuity",
    "native-continuity-capacity",
    "native-thread-cpu",
    "native-genesis-semantic",
    "native-genesis-crash",
    "native-genesis-prefix",
    "native-genesis-namespace",
    "native-genesis-corruption",
    "native-paid-cpu",
    "native-execution-state",
    "native-prepare-semantic",
    "native-prepare-physical",
    "native-mempool-typed",
    "native-execution-application",
    "native-work-owner",
    "native-batch-semantic",
    "native-prefix-0",
    "native-prefix-1",
    "native-prefix-2",
    "native-prefix-3",
    "native-batch-physical",
    "native-prefix-scoped",
    "native-node-pool-smoke",
    "native-node-pool-boundaries",
    "native-node-pool-capacity",
    "native-node-pool-node",
    "native-node-pool-cross",
    "native-node-commitment",
    "native-peer-lease-store",
    "native-checkpoint-store",
    "native-additional-owners",
)
EXPECTED_BOOTSTRAP_COUNTS = Counter(EXPECTED_BOOTSTRAP_JOBS)
INLINE_BOOTSTRAP_COUNTS = Counter((
    "native-work-owner",
    "native-checkpoint-store",
    "native-additional-owners",
))
POOL_BOOTSTRAP_COUNTS = Counter((
    "native-node-pool-smoke",
    "native-node-pool-boundaries",
    "native-node-pool-capacity",
    "native-node-pool-node",
    "native-node-pool-cross",
    "native-node-commitment",
    "native-peer-lease-store",
))
SOURCE_BOOTSTRAP_COUNTS = EXPECTED_BOOTSTRAP_COUNTS - INLINE_BOOTSTRAP_COUNTS - POOL_BOOTSTRAP_COUNTS


def bootstrap_bodies(text):
    _, separator, jobs = text.partition("\njobs:\n")
    if not separator:
        raise AssertionError("missing native workflow jobs section")
    script = (ROOT / BOOTSTRAP_HELPER).read_text(encoding="utf-8")
    admissions = list(BOOTSTRAP.finditer(textwrap.indent(script, " " * 10)))
    if len(admissions) != 1:
        raise AssertionError("expected exactly one compiler admission in the common helper")
    shared = textwrap.dedent(admissions[0].group("body"))
    pool_script = (ROOT / POOL_BOOTSTRAP_HELPER).read_text(encoding="utf-8")
    pool_admissions = list(BOOTSTRAP.finditer(textwrap.indent(pool_script, " " * 10)))
    if len(pool_admissions) != 1:
        raise AssertionError("expected exactly one compiler admission in the pool helper")
    pool_shared = textwrap.dedent(pool_admissions[0].group("body"))
    headers = list(JOB_HEADER.finditer(jobs))
    bodies = []
    inline_counts, source_counts, pool_counts = Counter(), Counter(), Counter()
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(jobs)
        job = header.group("job")
        for match in BOOTSTRAP.finditer(jobs, header.end(), end):
            inline_counts[job] += 1
            bodies.append((job, textwrap.dedent(match.group("body"))))
        for _ in SOURCE_BOOTSTRAP.finditer(jobs, header.end(), end):
            source_counts[job] += 1
            bodies.append((job, shared))
        for _ in SOURCE_POOL_BOOTSTRAP.finditer(jobs, header.end(), end):
            pool_counts[job] += 1
            bodies.append((job, pool_shared))
    actual = Counter(job for job, _ in bodies)
    if actual != EXPECTED_BOOTSTRAP_COUNTS:
        raise AssertionError(
            "native bootstrap admission job inventory differs: "
            f"missing={dict(EXPECTED_BOOTSTRAP_COUNTS - actual)!r}, "
            f"unexpected={dict(actual - EXPECTED_BOOTSTRAP_COUNTS)!r}"
        )
    # Do not silently drop a recognizable block outside the job scopes.
    if (inline_counts != INLINE_BOOTSTRAP_COUNTS
            or source_counts != SOURCE_BOOTSTRAP_COUNTS
            or pool_counts != POOL_BOOTSTRAP_COUNTS
            or sum(inline_counts.values()) != len(list(BOOTSTRAP.finditer(text)))
            or sum(source_counts.values()) != text.count(BOOTSTRAP_HELPER)
            or sum(pool_counts.values()) != text.count(POOL_BOOTSTRAP_HELPER)):
        raise AssertionError("native bootstrap admission block outside the job inventory")
    return bodies


class BootstrapGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow_text = WORKFLOW.read_text(encoding="utf-8")
        cls.bodies = bootstrap_bodies(cls.workflow_text)

    def test_workflow_fits_hosted_admission_and_uses_exact_shared_prep_jobs(self):
        self.assertLessEqual(WORKFLOW.stat().st_size, WORKFLOW_MAX_BYTES)
        headers = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        for helper, jobs in ((ORIGINAL_RUST_PREP, ORIGINAL_RUST_PREP_JOBS),
                             (CORE_RUST_PREP, CORE_RUST_PREP_JOBS),
                             (STATE_RUST_PREP, STATE_RUST_PREP_JOBS)):
            step = ("      - name: Compile the original Rust reference policies\n"
                    f"        run: source {helper}\n")
            observed = Counter()
            for i, header in enumerate(headers):
                end = headers[i + 1].start() if i + 1 < len(headers) else len(self.workflow_text)
                observed[header.group("job")] += self.workflow_text[header.end():end].count(step)
            self.assertEqual(+observed, Counter(jobs))
            self.assertEqual(self.workflow_text.count(helper), len(jobs))
            subprocess.run(["bash", "-n", str(ROOT / helper)], check=True, timeout=8)

        for title, expected in (
            ("Install the explicitly selected original Rust compiler", ORIGINAL_RUST_INSTALL_JOBS),
            ("Select the exact original Rust compiler binaries", ORIGINAL_RUST_SELECT_JOBS),
        ):
            install_step = (f"      - name: {title}\n"
                            f"        run: source {ORIGINAL_RUST_INSTALL_HELPER}\n")
            installed = Counter()
            for i, header in enumerate(headers):
                end = headers[i + 1].start() if i + 1 < len(headers) else len(self.workflow_text)
                installed[header.group("job")] += self.workflow_text[header.end():end].count(install_step)
            self.assertEqual(+installed, Counter(expected))
        self.assertEqual(self.workflow_text.count(ORIGINAL_RUST_INSTALL_HELPER),
                         len(ORIGINAL_RUST_INSTALL_JOBS | ORIGINAL_RUST_SELECT_JOBS))
        subprocess.run(["bash", "-n", str(ROOT / ORIGINAL_RUST_INSTALL_HELPER)], check=True, timeout=8)

    def test_worker_qualification_preflights_explicitly_use_read_only_audit(self):
        # These artifact builders run on the exact detached CI checkout. Their
        # audit admission must not request a development branch or alter the
        # separate dev/staged/push gates tested by test_project_boundary.py.
        sources = [f"hia/platform/worker_journal_{name}/qualify.py" for name in
                   ("ack_decode", "ack_encode", "ingress_decode", "log_encode", "submission_decode")]
        sources.append("hia/platform/worker_journal_ack_lookup/build.py")
        for name in sources:
            with self.subTest(source=name):
                calls = []
                for node in ast.walk(ast.parse((ROOT / name).read_text(encoding="utf-8"))):
                    if not isinstance(node, ast.Call):
                        continue
                    for argument in node.args:
                        if (isinstance(argument, ast.List) and len(argument.elts) >= 2
                                and all(isinstance(item, ast.Constant) for item in argument.elts[:2])
                                and [item.value for item in argument.elts[:2]] ==
                                ["bash", "scripts/project-preflight.sh"]):
                            calls.append(ast.literal_eval(argument))
                self.assertEqual(calls, [["bash", "scripts/project-preflight.sh", "--audit"]])

    def _assert_original_rust_selection(self, text, job):
        body = self._workflow_jobs(text)[job]
        title = "      - name: Select the exact original Rust compiler binaries\n"
        self.assertEqual(body.count(title), 1)
        start = body.index(title)
        end = body.index("      - name:", start + len(title))
        step = body[start:end]
        self.assertEqual(step, title + f"        run: source {ORIGINAL_RUST_INSTALL_HELPER}\n")
        self.assertLess(body.index("run: source " + BOOTSTRAP_HELPER), start)
        originals = [
            "run: source " + ORIGINAL_RUST_PREP,
            "run: bash " + LOCKED_RUST_FETCH,
            "qualify.py --require-rust-oracle --shard " + job.removeprefix("native-components-"),
        ]
        if job == "native-components-general-worker":
            originals.append("run: bash scripts/ci/qualify_original_worker_display_cli.sh")
        for original in originals:
            self.assertLess(end, body.index(original))
        return body, step

    def test_component_jobs_require_exact_rust_selection_before_original_oracles(self):
        for job in sorted(ORIGINAL_RUST_SELECT_JOBS):
            body, step = self._assert_original_rust_selection(self.workflow_text, job)
            without = body.replace(step, "", 1)
            late_marker = "      - name: Verify candidate sources remained unchanged\n"
            for label, changed in (
                ("missing", without),
                ("late", without.replace(late_marker, step + late_marker, 1)),
                ("optional", body.replace(step, step.replace("        run:", "        if: false\n        run:"), 1)),
                ("shim-selection", body.replace(step, step.replace(ORIGINAL_RUST_INSTALL_HELPER,
                                                                   "scripts/ci/build_original_rust_component_policies.sh"), 1)),
            ):
                with self.subTest(job=job, change=label), self.assertRaises(AssertionError):
                    self._assert_original_rust_selection(self.workflow_text.replace(body, changed, 1), job)

    def test_exact_rust_helper_selects_real_binaries_before_rustup_shims(self):
        # Fixture executables exercise the actual shell helper's PATH and
        # failure control flow. They do not claim Rust compilation evidence.
        with tempfile.TemporaryDirectory(prefix="exact original Rust selection ") as tmp:
            root = Path(tmp)
            shims, actual = root / "rustup shims", root / "toolchain binaries"
            shims.mkdir()
            actual.mkdir()
            capture = root / "calls.jsonl"
            rustup = shims / "rustup"
            rustup.write_text(
                f"#!{sys.executable}\n"
                "import json, os, pathlib, sys\n"
                "name=pathlib.Path(sys.argv[0]).name\n"
                "with open(os.environ['CALL_CAPTURE'],'a') as stream: stream.write(json.dumps(['shim',name,*sys.argv[1:]])+'\\n')\n"
                "if name != 'rustup': raise SystemExit(91)\n"
                "if sys.argv[1:3] == ['toolchain','install']:\n"
                " raise SystemExit(23 if os.environ.get('FAIL_INSTALL') == '1' else 0)\n"
                "if sys.argv[1:3] != ['which','--toolchain']: raise SystemExit(92)\n"
                "print(str(pathlib.Path(os.environ['EXACT_RUST_DIR']) / sys.argv[-1]))\n"
            )
            rustup.chmod(0o700)
            for name in ("rustc", "cargo"):
                (shims / name).symlink_to("rustup")
                binary = actual / name
                binary.write_text(
                    f"#!{sys.executable}\n"
                    "import json, os, pathlib, sys\n"
                    "with open(os.environ['CALL_CAPTURE'],'a') as stream:\n"
                    " stream.write(json.dumps(['actual',pathlib.Path(sys.argv[0]).name,*sys.argv[1:]])+'\\n')\n"
                )
                binary.chmod(0o700)
            toolchain = "1.95.0-x86_64-unknown-linux-gnu"
            for fail in (False, True):
                with self.subTest(install_failure=fail):
                    capture.write_text("")
                    env_file, path_file = root / "github.env", root / "github.path"
                    env_file.write_text("prior=kept\n")
                    path_file.write_text("/prior/path\n")
                    report = ("import json,os,pathlib,shutil; "
                              "print(json.dumps({'rustc':str(pathlib.Path(shutil.which('rustc')).resolve()),"
                              "'cargo':str(pathlib.Path(shutil.which('cargo')).resolve()),"
                              "'toolchain':os.environ['RUSTUP_TOOLCHAIN']}))")
                    result = subprocess.run(
                        ["/bin/bash", "-c", 'source "$1"; "$2" -c "$3"', "helper",
                         str(ROOT / ORIGINAL_RUST_INSTALL_HELPER), sys.executable, report],
                        cwd=ROOT, capture_output=True, text=True, timeout=8,
                        env={**os.environ, "PATH": str(shims) + ":/usr/bin:/bin",
                             "GITHUB_ENV": str(env_file), "GITHUB_PATH": str(path_file),
                             "RUSTUP_TOOLCHAIN": "unselected-fixture-toolchain",
                             "CALL_CAPTURE": str(capture), "EXACT_RUST_DIR": str(actual),
                             "FAIL_INSTALL": "1" if fail else "0"})
                    expected = [["shim", "rustup", "toolchain", "install", toolchain, "--profile", "minimal"]]
                    if not fail:
                        expected += [["shim", "rustup", "which", "--toolchain", toolchain, name]
                                     for name in ("rustc", "cargo")]
                        expected += [["actual", name, "-Vv"] for name in ("rustc", "cargo")]
                    self.assertEqual([json.loads(line) for line in capture.read_text().splitlines()], expected)
                    self.assertEqual(result.returncode, 23 if fail else 0, result.stderr)
                    if fail:
                        self.assertEqual(result.stdout, "")
                    else:
                        self.assertEqual(json.loads(result.stdout), {
                            "rustc": str(actual / "rustc"), "cargo": str(actual / "cargo"), "toolchain": toolchain})
                    self.assertEqual(env_file.read_text(), "prior=kept\n" +
                                     ("" if fail else f"RUSTUP_TOOLCHAIN={toolchain}\n"))
                    self.assertEqual(path_file.read_text(), "/prior/path\n" +
                                     ("" if fail else str(actual) + "\n"))


    def _assert_relay_locked_fetch(self, text):
        body = self._workflow_jobs(text)["native-components-crypto-types"]
        fetch = "      - name: Fetch the exact locked graph for offline Relay metadata\n        run: |\n          set -euo pipefail\n          mkdir \"$RUNNER_TEMP/hia-relay-dependencies\"\n          cargo fetch --locked --manifest-path trillionnium/Cargo.toml \\\n            >\"$RUNNER_TEMP/hia-relay-dependencies/cargo-fetch.stdout.raw\" \\\n            2>\"$RUNNER_TEMP/hia-relay-dependencies/cargo-fetch.stderr.raw\"\n"
        retain = "      - name: Retain Relay locked dependency fetch observations\n        if: always()\n        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n        with:\n          name: hia-relay-dependencies-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n          path: ${{ runner.temp }}/hia-relay-dependencies/\n          if-no-files-found: error\n          retention-days: 30\n"
        self.assertEqual(body.count(fetch), 1)
        self.assertEqual(body.count(retain), 1)
        self.assertLess(body.index("run: source " + CORE_RUST_PREP), body.index(fetch))
        self.assertLess(body.index(fetch), body.index("      - name: Execute every assigned cryptographic and types method"))
        self.assertLess(body.index("qualify.py --require-rust-oracle --shard crypto-types"), body.index(retain))
        self.assertEqual(body.count("    timeout-minutes: 20\n"), 1)
        upload = re.search(r"(?ms)^      - name: Retain success and failure observations\n(.*?)(?=^      - name:|\Z)", body)[1]
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-observations/", "${{ runner.temp }}/hia-bootstrap/bootstrap.json",
            "${{ runner.temp }}/original-rust-build.jsonl"])
        return fetch, retain

    def test_relay_offline_metadata_has_exact_fetch_and_separate_retained_streams(self):
        from hia.tools import qualify
        self._assert_relay_locked_fetch(self.workflow_text)
        self.assertEqual(qualify.sources()[".github/workflows/hia-native-migration.yml"],
                         hashlib.sha256(WORKFLOW.read_bytes()).hexdigest())

    def test_missing_unlocked_late_optional_or_unretained_relay_fetch_is_refused(self):
        fetch, retain = self._assert_relay_locked_fetch(self.workflow_text)
        without = self.workflow_text.replace(fetch, "", 1)
        marker = "      - name: Verify candidate sources remained unchanged\n"
        body = self._workflow_jobs(without)["native-components-crypto-types"]
        late = without.replace(body, body.replace(marker, fetch + marker, 1), 1)
        variants = (
            without,
            self.workflow_text.replace(fetch, fetch.replace("fetch --locked", "fetch"), 1),
            late,
            self.workflow_text.replace(fetch, fetch.replace("        run:", "        if: false\n        run:"), 1),
            self.workflow_text.replace(retain, retain.replace("if: always()", "if: success()"), 1),
            self.workflow_text.replace(retain, "", 1),
        )
        for changed in variants:
            with self.subTest(change_sha256=hashlib.sha256(changed.encode()).hexdigest()), self.assertRaises(AssertionError):
                self._assert_relay_locked_fetch(changed)

    def _assert_policy_successor(self, helper, historical, current, dependency, source_inputs):
        self.assertIn(helper, CURRENT_POLICY_PINS)
        self.assertEqual((len(historical), hashlib.sha256(historical).hexdigest()),
                         HISTORICAL_POLICY_PINS[helper])
        self.assertEqual(current, exact_policy_successor(helper, historical),
                         "Only the reviewed serde/default-types delegation may differ from the original inline")
        self.assertEqual((len(current), hashlib.sha256(current).hexdigest()), CURRENT_POLICY_PINS[helper])
        self.assertEqual((len(dependency), hashlib.sha256(dependency).hexdigest()), POLICY_DEPENDENCY_PIN)
        self.assertEqual(source_inputs.get(helper), CURRENT_POLICY_PINS[helper][1],
                         "Current policy helper must remain in the actual qualification source closure")
        self.assertEqual(source_inputs.get(POLICY_DEPENDENCY), POLICY_DEPENDENCY_PIN[1],
                         "The delegated finite lock admission must be independently source-bound")
        name = "scripts/ci/test_hia_workflow_bootstrap.py"
        self.assertEqual(source_inputs.get(name), hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
                         "Retained inline bytes and the exact transition must remain source-bound")
        for raw in (historical, current):
            self.assertTrue(raw.startswith(b"set -euo pipefail\n"))
            self.assertNotIn(b"trnm-research-protocol", raw)

    def test_new_policy_helpers_preserve_the_exact_original_inline_bytes(self):
        from hia.tools import qualify
        source_inputs = qualify.sources()
        dependency = (ROOT / POLICY_DEPENDENCY).read_bytes()
        for helper in (CORE_RUST_PREP, STATE_RUST_PREP):
            self._assert_policy_successor(helper, POLICY_ORIGINAL_INLINE[helper],
                                          (ROOT / helper).read_bytes(), dependency, source_inputs)
        for helper, length, digest in (
            (POOL_BOOTSTRAP_HELPER, 749, "5944eaa4534a6c9180b9016258bb932d43a3737dcaac48d153d0c71d28a77bfb"),
            (ORIGINAL_RUST_INSTALL_HELPER, 636, "7ee3461abacfe76c1ad412061e51a8f2ab6a93cd1945b599d8f35d5626f559b2"),
        ):
            raw = (ROOT / helper).read_bytes()
            self.assertEqual(len(raw), length)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
            self.assertEqual(source_inputs.get(helper), digest,
                             "Extracted helper must remain in the actual qualification source closure")
            self.assertTrue(raw.startswith(b"set -euo pipefail\n"))
            self.assertNotIn(b"trnm-research-protocol", raw)
        self.assertNotEqual((ROOT / CORE_RUST_PREP).read_bytes(), (ROOT / STATE_RUST_PREP).read_bytes())
        # The original pins remain historical. Current qualification binds both
        # exact successors, their dependency reader and the unchanged auth inputs.
        for helper in ("scripts/ci/test_node_authenticated_ingress_ready_ci.py",
                       "scripts/ci/native_all_features_profiles.sh"):
            self.assertEqual(source_inputs.get(helper),
                             hashlib.sha256((ROOT / helper).read_bytes()).hexdigest(),
                             "Current auth qualification input must be explicitly source-bound")

    def test_policy_successor_refuses_unreviewed_history_current_and_dependency(self):
        from hia.tools import qualify
        source_inputs = qualify.sources()
        dependency = (ROOT / POLICY_DEPENDENCY).read_bytes()
        for helper in (CORE_RUST_PREP, STATE_RUST_PREP):
            historical = POLICY_ORIGINAL_INLINE[helper]
            current = (ROOT / helper).read_bytes()
            self._assert_policy_successor(helper, historical, current, dependency, source_inputs)
            variants = (
                ("history-extra", historical + b"\n", current, dependency, source_inputs),
                ("history-version", historical.replace(b"serde_json@1.0.149", b"serde_json@1.0.148"),
                 current, dependency, source_inputs),
                ("current-rollback", historical, historical, dependency, source_inputs),
                ("current-extra", historical, current + b"\n", dependency, source_inputs),
                ("current-unlocked", historical, current.replace(b" --locked ", b" "), dependency, source_inputs),
                ("current-pipefail", historical, current.replace(b"set -euo pipefail", b"set -eu"),
                 dependency, source_inputs),
                ("current-delegate", historical, current.replace(b"admit_serde_artifact", b"unreviewed_artifact"),
                 dependency, source_inputs),
                ("dependency-version", historical, current,
                 dependency.replace(b"1.0.157", b"1.0.158"), source_inputs),
                ("dependency-extra", historical, current, dependency + b"\n", source_inputs),
            )
            for label, old, now, imported, bound in variants:
                with self.subTest(helper=helper, change=label), self.assertRaises(AssertionError):
                    self._assert_policy_successor(helper, old, now, imported, bound)
            for missing in (helper, POLICY_DEPENDENCY, "scripts/ci/test_hia_workflow_bootstrap.py"):
                bound = dict(source_inputs)
                bound.pop(missing)
                with self.subTest(helper=helper, missing=missing), self.assertRaises(AssertionError):
                    self._assert_policy_successor(helper, historical, current, dependency, bound)
            bound = dict(source_inputs)
            bound[helper] = "0" * 64
            with self.subTest(helper=helper, source_pin="wrong"), self.assertRaises(AssertionError):
                self._assert_policy_successor(helper, historical, current, dependency, bound)
        with self.assertRaises(AssertionError):
            exact_policy_successor("scripts/ci/unreviewed_policy.sh", POLICY_ORIGINAL_INLINE[CORE_RUST_PREP])

    def test_policy_dependency_retains_finite_lock_routes_and_refuses_unbound_locks(self):
        from scripts.ci import current_rust_policy_dependency_v2 as dependency
        raw = (ROOT / POLICY_DEPENDENCY).read_bytes()
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), POLICY_DEPENDENCY_PIN)
        assignments = {}
        for node in ast.parse(raw).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in ("LOCKS", "SOURCE")):
                self.assertNotIn(node.targets[0].id, assignments)
                assignments[node.targets[0].id] = ast.literal_eval(node.value)
        self.assertEqual(assignments, {
            "LOCKS": {
                "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2":
                    ("1.0.149", "83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"),
                "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae":
                    ("1.0.157", "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"),
            },
            "SOURCE": "registry+https://github.com/rust-lang/crates.io-index",
        })
        # Refusals execute the actual pinned reader. No accepted lock identity,
        # registry archive, Cargo output or positive dependency result is mocked.
        with tempfile.TemporaryDirectory(prefix="policy finite lock controls ") as temporary:
            root = Path(temporary)
            folder = root / "trillionnium"
            folder.mkdir()
            lock = folder / "Cargo.lock"
            with self.subTest(lock="missing"), self.assertRaises(ValueError):
                dependency.selected_serde(root)
            lock.mkdir()
            with self.subTest(lock="directory"), self.assertRaises(ValueError):
                dependency.selected_serde(root)
            lock.rmdir()
            lock.write_bytes(b"version = 3\n")
            with self.subTest(lock="unreviewed"), self.assertRaises(ValueError):
                dependency.selected_serde(root)
            lock.unlink()
            lock.symlink_to(ROOT / "trillionnium/Cargo.lock")
            with self.subTest(lock="alias"), self.assertRaises(ValueError):
                dependency.selected_serde(root)

    def test_extracted_policy_helpers_stop_on_compiler_and_piped_cargo_failure(self):
        # These executables test shell control flow only, never native execution.
        with tempfile.TemporaryDirectory(prefix="policy helper controls ") as tmp:
            root = Path(tmp)
            tools = root / "tools"
            tools.mkdir()
            stub = (
                f"#!{sys.executable}\n"
                "import json, os, pathlib, sys\n"
                "name=pathlib.Path(sys.argv[0]).name\n"
                "with open(os.environ['CALL_CAPTURE'],'a') as f: f.write(json.dumps([name,*sys.argv[1:]])+'\\n')\n"
                "if name==os.environ['FAIL_TOOL']: raise SystemExit(23)\n"
                "if name=='rustc' and '-o' in sys.argv:\n"
                " p=pathlib.Path(sys.argv[sys.argv.index('-o')+1]); p.write_text('#!/bin/sh\\nexit 0\\n'); p.chmod(0o700)\n"
            )
            for name in ("rustc", "cargo"):
                path = tools / name
                path.write_text(stub)
                path.chmod(0o700)
            for helper in (CORE_RUST_PREP, STATE_RUST_PREP):
                for failed in ("rustc", "cargo"):
                    case = root / (Path(helper).stem + "-" + failed)
                    case.mkdir()
                    github_env = case / "github.env"
                    github_env.touch()
                    capture = case / "calls.jsonl"
                    result = subprocess.run(
                        ["/bin/bash", "-c", 'source "$1"; printf "finished\\n"', "helper", str(ROOT / helper)],
                        cwd=ROOT, capture_output=True, timeout=10,
                        env={**os.environ, "PATH": str(tools) + ":/usr/bin:/bin", "RUNNER_TEMP": str(case),
                             "GITHUB_ENV": str(github_env), "FAIL_TOOL": failed, "CALL_CAPTURE": str(capture)})
                    self.assertEqual(result.returncode, 23, result.stderr)
                    self.assertNotIn(b"finished", result.stdout)
                    calls = [json.loads(line) for line in capture.read_text().splitlines()]
                    self.assertEqual(calls[-1][0], failed)
                    self.assertEqual(len(calls), 1 if failed == "rustc" else 4)
                    self.assertEqual(github_env.read_bytes(), b"")

    @staticmethod
    def _workflow_jobs(text):
        headers = list(JOB_HEADER.finditer(text, text.index("\njobs:\n")))
        return {header.group("job"): text[header.start():
                    headers[index + 1].start() if index + 1 < len(headers) else len(text)]
                for index, header in enumerate(headers)}

    def _assert_pq_receiver_workflow(self, text):
        from hia.tools import component_partition as part
        jobs = self._workflow_jobs(text)
        markers = [line for line in text.splitlines() if line.startswith(part.PLAN_TRACKED_PREFIX)]
        self.assertEqual(markers, [part.SNAPSHOT_TRACKED_LINE])
        common = ["Checkout exact chain candidate and archive history",
                  "Checkout the pinned HIA compiler source", "Bind exact source and finite migration scope",
                  "Bootstrap and self-reproduce the native HIA compiler", "Compile the original Rust reference policies",
                  "Prepare the exact original PQ provider and locked dependencies"]
        sidecars = {
            "ml-dsa": ["Retain complete original and native ML-DSA execution and provider inputs"],
            "pq-tuf": ["Retain complete original and native TUF message observations",
                       "Retain complete native TUF public owner observations"],
            "pq-release": ["Retain complete native release initial owner observations"],
            "pq-release-rotation": ["Retain complete native release rotation and recovery observations"],
            "root-v3": ["Retain complete RootV3 owner observations", "Retain complete RootState bootstrap observations",
                        "Retain complete RootState Normal observations", "Retain complete RootState Revoke observations",
                        "Retain complete RootState successor-policy observations"],
        }
        for group, uploads in sidecars.items():
            name = "native-components-" + group
            self.assertIn(name, jobs)
            body = jobs[name]
            self.assertEqual(re.findall(r"(?m)^    timeout-minutes: (.+)$", body), ["20"])
            self.assertNotRegex(body, r"(?m)^    (?:if|strategy|env):")
            self.assertNotIn("continue-on-error:", body)
            headers = list(re.finditer(r"(?m)^      - name: (.+)\n", body))
            steps = {header[1]: body[header.start():headers[index + 1].start()
                                    if index + 1 < len(headers) else len(body)]
                     for index, header in enumerate(headers)}
            self.assertEqual(len(steps), len(headers))
            original = (["Execute the complete original and native ML-DSA gate"] if group == "ml-dsa" else
                        ["Execute the complete original crypto prerequisite"] if group != "root-v3" else [])
            execute = ("Execute all ML-DSA methods in the complete disjoint component roster" if group == "ml-dsa"
                       else "Execute every assigned native HIA and independent reference case")
            tail = ["Verify candidate sources remained unchanged", "Retain success and failure observations"]
            if group != "ml-dsa":
                tail.append("Retain complete prerequisite and provider observations")
            self.assertEqual(list(steps), common + original + [execute] + tail + uploads)
            self.assertIn("run: source " + CORE_RUST_PREP + "\n", steps[common[4]])
            self.assertIn("run: source " + SOURCE_BIND_HELPER + "\n", steps[common[2]])
            self.assertIn("run: source " + BOOTSTRAP_HELPER + "\n", steps[common[3]])
            for step in common + original + [execute]:
                self.assertNotRegex(steps[step], r"(?m)^        (?:if|timeout-minutes):")
            provider = textwrap.dedent(steps[common[-1]].split("        run: |\n", 1)[1])
            provider = provider.replace("hia-pq-original", "hia-ml-dsa").replace("hia-root-v3-provider", "hia-ml-dsa")
            self.assertEqual(hashlib.sha256(provider.encode()).hexdigest(),
                             "3f5601c4b6ae278f8714980749f790b3965591a6250f6836b98e69b8cdb6ec0c")
            if original:
                raw = textwrap.dedent(steps[original[0]].split("        run: |\n", 1)[1]).encode()
                digest = ("daf6137e856f5b07040dd9a13279d1780a5273c07c9b92b7642139351c27d261" if group == "ml-dsa"
                          else "d65e1adec63e303ea91917114e0eb2d876ccf02c95ba81e94adfd395e00ee983")
                self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
            self.assertEqual(steps[execute].count("qualify.py --require-rust-oracle --shard " + group + " --output"), 1)
            self.assertIn('for tool in strace as readelf objcopy nm; do command -v "$tool" >/dev/null; done', steps[execute])
            after = steps[tail[0]]
            self.assertIn("        if: always()\n", after)
            self.assertIn('--expected-head "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/hia-observations/source-after.json"', after)
            for step in tail[1:] + uploads:
                self.assertIn("        if: always()\n", steps[step])
                self.assertIn("          if-no-files-found: error\n", steps[step])
                self.assertIn("${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}", steps[step])
            if group in ("pq-tuf", "pq-release", "pq-release-rotation"):
                self.assertIn("            ${{ runner.temp }}/hia-pq-original/\n", steps[tail[-1]])
                self.assertIn("            !${{ runner.temp }}/hia-pq-original/full-original/target/**\n", steps[tail[-1]])
                self.assertNotIn("hia-ml-dsa/qualification/original", body)
            if group == "pq-release":
                self.assertNotIn("!${{ runner.temp }}/hia-pq-release-owner/transition", body)
                for owner in ("OWNER", "TRANSITION"):
                    self.assertIn("HIA_PQ_RELEASE_" + owner + "_FULL_ORIGINAL: ${{ runner.temp }}/hia-pq-original/full-original\n", steps[execute])
                    self.assertIn("HIA_PQ_RELEASE_" + owner + "_ORIGINAL_TARGET: ${{ runner.temp }}/hia-pq-original/full-original/target\n", steps[execute])
            if group == "pq-release-rotation":
                environment = dict(re.findall(r"(?m)^          ([A-Z_]+): (.+)$", steps[execute]))
                self.assertEqual(environment, {
                    "HIA_PQ_RELEASE_ROTATION_EVIDENCE": "${{ runner.temp }}/hia-pq-release-rotation",
                    "HIA_PQ_RELEASE_ROTATION_FULL_ORIGINAL": "${{ runner.temp }}/hia-pq-original/full-original",
                    "HIA_PQ_RELEASE_ROTATION_ORIGINAL_REPOSITORY": "${{ github.workspace }}/chain",
                    "HIA_PQ_RELEASE_ROTATION_ORIGINAL_TARGET": "${{ runner.temp }}/hia-pq-original/full-original/target",
                    "HIA_PQ_RELEASE_PROVIDER_ENV": "${{ runner.temp }}/hia-pq-original/provider.env",
                })
                self.assertIn('export HIA_PQ_RELEASE_RUST_BIN="$(dirname "$(rustup which --toolchain 1.95.0 rustc)")"', steps[execute])
                paths = steps[uploads[0]].split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
                self.assertEqual([line.strip() for line in paths.splitlines()], [
                    "${{ runner.temp }}/hia-pq-release-rotation/",
                    "!${{ runner.temp }}/hia-pq-release-rotation/full-original/target/**",
                ])
        reader = jobs["native-components-readback"]
        self.assertIn("    if: ${{ always() }}\n", reader)
        expected = {group: "native-components" + ("-" + group if group != "general-a" else "")
                    for group in part.SNAPSHOT_GROUPS}
        needs = re.search(r"(?m)^    needs: \[(.*)\]$", reader)[1].split(", ")
        self.assertEqual(len(needs), 37)
        self.assertEqual(set(needs), set(expected.values()))
        self.assertEqual(reader.count("--partition-plan " + part.SNAPSHOT_PLAN + " "), 1)
        for group, name in expected.items():
            variable = "TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT"
            self.assertEqual(reader.count(variable + ": ${{ needs." + name + ".result }}"), 1)
            self.assertEqual(reader.count("--" + group + ' "$RUNNER_TEMP/component-' + group + '-download"'), 1)
            artifact = "name: hia-components-" + group + "-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}"
            self.assertEqual(reader.count(artifact), 1)
            self.assertEqual(jobs[name].count(artifact), 1)


    def _assert_snapshot_receiver_workflow(self, text):
        from hia.tools import component_partition as part
        jobs = self._workflow_jobs(text)
        name = "native-components-" + part.SNAPSHOT_SHARD
        self.assertIn(name, jobs)
        self._assert_pq_receiver_workflow(text)
        body, donor = jobs[name], jobs["native-components-general-state-import"]
        self.assertEqual(re.findall(r"(?m)^    timeout-minutes: (.+)$", body), ["20"])
        self.assertNotRegex(body, r"(?m)^    (?:if|strategy|env):")
        self.assertNotIn("continue-on-error:", body)
        self.assertNotIn("TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT:", donor)
        self.assertNotIn("Retain complete single-process snapshot observations", donor)
        headers = list(re.finditer(r"(?m)^      - name: (.+)\n", body))
        steps = {header[1]: body[header.start():headers[index + 1].start()
                if index + 1 < len(headers) else len(body)] for index, header in enumerate(headers)}
        expected = ["Checkout exact chain candidate and archive history",
            "Checkout the pinned HIA compiler source", "Bind exact source and finite migration scope",
            "Bootstrap and self-reproduce the native HIA compiler", "Compile the original Rust reference policies",
            "Fetch the unchanged locked dependencies for every offline general reference",
            "Execute every assigned native HIA and independent reference case",
            "Verify candidate sources remained unchanged", "Retain success and failure observations",
            "Retain complete single-process snapshot observations"]
        self.assertEqual(list(steps), expected)
        for step in expected[:7]:
            self.assertNotRegex(steps[step], r"(?m)^        (?:if|timeout-minutes):")
        self.assertIn("run: source " + ORIGINAL_RUST_PREP + "\n", steps[expected[4]])
        self.assertIn("run: bash " + LOCKED_RUST_FETCH + "\n", steps[expected[5]])
        execute = steps[expected[6]]
        self.assertEqual(dict(re.findall(r"(?m)^          ([A-Z_]+): (.+)$", execute)),
            {"TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT": "${{ runner.temp }}/hia-state-import-snapshot"})
        self.assertIn("qualify.py --require-rust-oracle --shard " + part.SNAPSHOT_SHARD + " --output", execute)
        self.assertIn('for tool in strace as readelf objcopy nm; do command -v "$tool" >/dev/null; done', execute)
        for step in expected[7:]:
            self.assertIn("        if: always()\n", steps[step])
        upload = steps[expected[-1]]
        paths = upload.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "${{ runner.temp }}/hia-state-import-snapshot/",
            "!${{ runner.temp }}/hia-state-import-snapshot/original/target/**",
            "!${{ runner.temp }}/hia-state-import-snapshot/**/original/target/**"])
        self.assertIn("          if-no-files-found: error\n", upload)
        self.assertIn("          retention-days: 30\n", upload)

    def test_snapshot_job_keeps_complete_gate_and_all_37_required_partitions(self):
        self._assert_snapshot_receiver_workflow(self.workflow_text)

    def test_snapshot_workflow_omissions_and_optional_gates_refuse(self):
        baseline = self.workflow_text
        self._assert_snapshot_receiver_workflow(baseline)
        jobs = self._workflow_jobs(baseline)
        key = "native-components-general-state-import-snapshot"
        body, reader = jobs[key], jobs["native-components-readback"]
        mutants = [("missing-job", baseline.replace(body, "", 1))]
        for label, old, new in (
            ("optional-job", "    runs-on: ubuntu-24.04\n", "    if: false\n    runs-on: ubuntu-24.04\n"),
            ("longer-budget", "    timeout-minutes: 20\n", "    timeout-minutes: 21\n"),
            ("optional-fetch", "      - name: Fetch the unchanged locked dependencies for every offline general reference\n",
                "      - name: Fetch the unchanged locked dependencies for every offline general reference\n        if: false\n"),
            ("wrong-selection", "--shard general-state-import-snapshot --output", "--shard general-state-import --output"),
            ("lost-native-evidence", "!${{ runner.temp }}/hia-state-import-snapshot/**/original/target/**",
                "!${{ runner.temp }}/hia-state-import-snapshot/native/**"),
            ("success-only-artifact", "      - name: Retain complete single-process snapshot observations\n        if: always()",
                "      - name: Retain complete single-process snapshot observations\n        if: success()"),
        ):
            self.assertIn(old, body)
            mutants.append((label, baseline.replace(body, body.replace(old, new, 1), 1)))
        for label, old in (
            ("missing-need", key + ", "),
            ("missing-result", "      TRNM_COMPONENT_GENERAL_STATE_IMPORT_SNAPSHOT_RESULT: ${{ needs." + key + ".result }}\n"),
            ("missing-artifact-argument", '--general-state-import-snapshot "$RUNNER_TEMP/component-general-state-import-snapshot-download"'),
        ):
            self.assertIn(old, reader)
            mutants.append((label, baseline.replace(reader, reader.replace(old, "", 1), 1)))
        for name, changed in mutants:
            self.assertNotEqual(changed, baseline)
            with self.subTest(mutant=name), self.assertRaises(AssertionError):
                self._assert_snapshot_receiver_workflow(changed)

    def test_pq_workflow_requires_complete_originals_and_same_run_receivers(self):
        self._assert_pq_receiver_workflow(self.workflow_text)

    def test_actual_pq_workflow_omission_and_weakening_mutants_refuse(self):
        baseline = self.workflow_text
        self._assert_pq_receiver_workflow(baseline)
        jobs = self._workflow_jobs(baseline)
        mutants = []
        for group in ("pq-tuf", "pq-release", "root-v3", "pq-release-rotation"):
            body = jobs["native-components-" + group]
            mutants.append((group + "-missing-job", baseline.replace(body, "", 1)))
            for label, old, new in (
                ("longer-budget", "    timeout-minutes: 20\n", "    timeout-minutes: 21\n"),
                ("missing-original-oracles", "--require-rust-oracle ", ""),
                ("wrong-policy-graph", CORE_RUST_PREP, STATE_RUST_PREP),
                ("changed-provider-jobs", "CARGO_BUILD_JOBS=8", "CARGO_BUILD_JOBS=9"),
                ("success-only-source-fence", "        if: always()\n", "        if: success()\n"),
                ("optional-artifact", "if-no-files-found: error", "if-no-files-found: warn"),
            ):
                self.assertIn(old, body)
                mutants.append((group + "-" + label, baseline.replace(body, body.replace(old, new, 1), 1)))
            if group != "root-v3":
                omitted = re.sub(r"(?ms)^      - name: Execute the complete original crypto prerequisite\n.*?(?=^      - name:)", "", body, count=1)
                self.assertNotEqual(omitted, body)
                mutants.append((group + "-missing-full-original", baseline.replace(body, omitted, 1)))
            reader = jobs["native-components-readback"]
            variable = "      TRNM_COMPONENT_" + group.upper().replace("-", "_") + "_RESULT: ${{ needs.native-components-" + group + ".result }}\n"
            for label, old, new in (
                ("missing-need", "native-components-" + group + ", ", ""),
                ("missing-job-result", variable, ""),
                ("missing-artifact-argument", "--" + group + ' "$RUNNER_TEMP/component-' + group + '-download"', ""),
                ("foreign-download", "name: hia-components-" + group + "-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}",
                 "name: hia-components-" + group + "-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-43-2"),
            ):
                self.assertIn(old, reader)
                mutants.append((group + "-" + label, baseline.replace(reader, reader.replace(old, new, 1), 1)))
        rotation = jobs["native-components-pq-release-rotation"]
        for label, old, new in (
            ("wrong-original-checkout", "HIA_PQ_RELEASE_ROTATION_ORIGINAL_REPOSITORY: ${{ github.workspace }}/chain",
             "HIA_PQ_RELEASE_ROTATION_ORIGINAL_REPOSITORY: ${{ github.workspace }}/other"),
            ("wrong-original-target", "HIA_PQ_RELEASE_ROTATION_ORIGINAL_TARGET: ${{ runner.temp }}/hia-pq-original/full-original/target",
             "HIA_PQ_RELEASE_ROTATION_ORIGINAL_TARGET: ${{ runner.temp }}/old-target"),
            ("wrong-full-original", "HIA_PQ_RELEASE_ROTATION_FULL_ORIGINAL: ${{ runner.temp }}/hia-pq-original/full-original",
             "HIA_PQ_RELEASE_ROTATION_FULL_ORIGINAL: ${{ runner.temp }}/old-proof"),
            ("omitted-native-evidence", "!${{ runner.temp }}/hia-pq-release-rotation/full-original/target/**",
             "!${{ runner.temp }}/hia-pq-release-rotation/native/**"),
        ):
            self.assertIn(old, rotation)
            mutants.append((label, baseline.replace(rotation, rotation.replace(old, new, 1), 1)))
        mutants.append(("historical-source-plan", baseline.replace("# HIA component coverage plan: split-state-import-snapshot-margin-v1",
                                                                   "# HIA component coverage plan: split-pq-root-margin-v1", 1)))
        mutants.append(("changed-private-ml-gate", baseline.replace("qualify_ml_dsa.py run", "qualify_ml_dsa.py readback", 1)))
        for name, changed in mutants:
            with self.subTest(mutation=name), self.assertRaises(AssertionError):
                self._assert_pq_receiver_workflow(changed)

    def test_shared_source_and_m06_m09_steps_keep_exact_jobs_and_order(self):
        headers = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        for helper, expected in ((SOURCE_BIND_HELPER, SOURCE_BIND_JOBS), (M06_M09_HELPER, M06_M09_JOBS)):
            observed = Counter()
            step = f"        run: source {helper}\n"
            for index, header in enumerate(headers):
                end = headers[index + 1].start() if index + 1 < len(headers) else len(self.workflow_text)
                body = self.workflow_text[header.end():end]
                observed[header.group("job")] += body.count(step)
                if step in body:
                    self.assertNotIn("continue-on-error:", body)
                    if helper == SOURCE_BIND_HELPER:
                        self.assertLess(body.index(step), body.index("Bootstrap and self-reproduce"))
                    else:
                        self.assertLess(body.index(LOCKED_RUST_FETCH), body.index(step))
                        self.assertLess(body.index(step), body.index("qualify.py --require-rust-oracle"))
            self.assertEqual(+observed, Counter(expected))
            self.assertEqual(self.workflow_text.count(helper), len(expected))
            subprocess.run(["bash", "-n", str(ROOT / helper)], check=True, timeout=8)

    def test_model_state_owner_is_mandatory_between_original_and_source_recheck(self):
        headers = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        jobs = {
            header.group("job"): self.workflow_text[header.end():
                headers[index + 1].start() if index + 1 < len(headers) else len(self.workflow_text)]
            for index, header in enumerate(headers)
        }
        body = jobs["native-execution-state"]
        name = "      - name: Compare private model loading and binding with the complete original State owner\n"
        self.assertEqual(body.count(name), 1)
        begin = body.index(name)
        end = body.index("      - name:", begin + len(name))
        step = body[begin:end]
        self.assertLess(body.index("-m hia.platform.execution_state.rust_oracle"), begin)
        self.assertIn("Verify all committed source bytes again after success or failure", body[end:])
        self.assertIn("        if: always()\n", body[end:body.index("      - name:", end + 1)])
        self.assertIn('    timeout-minutes: 20\n', body)
        self.assertIn('          set -euo pipefail\n', step)
        self.assertIn('          CARGO_BUILD_JOBS: "1"\n', step)
        self.assertIn('          CARGO_INCREMENTAL: "0"\n', step)
        self.assertIn('          RUSTUP_TOOLCHAIN: 1.95.0-x86_64-unknown-linux-gnu\n', step)
        commands = (
            "python3 -B -m unittest hia.platform.model_state_owner.test_integrity -v",
            'python3 -B -m hia.platform.model_state_owner.qualify --output "$RUNNER_TEMP/hia-model-state-owner" '
            '--target-dir "$RUNNER_TEMP/hia-model-state-owner-cargo-target"',
        )
        for command in commands:
            self.assertEqual(step.count(command), 1)
        self.assertLess(step.index(commands[0]), step.index(commands[1]))
        for weakening in ("        if:", "continue-on-error:", "|| true", "CARGO_PROFILE_", "--skip", "--no-rust"):
            self.assertNotIn(weakening, step)
        artifact = body[body.index("      - name: Retain complete model State owner observations after success or failure\n"):]
        self.assertIn("        if: always()\n", artifact)
        self.assertIn("          if-no-files-found: error\n", artifact)
        for path in ("hia-model-state-owner/", "hia-model-state-owner-observations/",
                     "hia-execution-state-observations/source-before.json",
                     "hia-execution-state-observations/source-after.json", "hia-bootstrap/bootstrap.json"):
            self.assertIn("${{ runner.temp }}/" + path, artifact)
        self.assertNotIn("!${{ runner.temp }}/hia-model-state-owner/", artifact)

    def test_shared_admission_and_oracle_helpers_preserve_failure_and_arguments(self):
        with tempfile.TemporaryDirectory(prefix="native inputs ") as tmp:
            root = Path(tmp)
            capture, env_file = root / "calls.jsonl", root / "github.env"
            # These executables observe the helper protocol, not any compiler
            # or source admission outcome. Native execution uses the real jobs.
            mock_source = (
                f"#!{sys.executable}\n"
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "with open(os.environ['CALL_CAPTURE'], 'a') as stream:\n"
                "    stream.write(json.dumps([Path(sys.argv[0]).name, *sys.argv[1:]]) + '\\n')\n"
                "raise SystemExit(23 if os.environ.get('FAIL_ARGUMENT') in sys.argv[1:] else 0)\n"
            )
            for executable in ("python3", "bash"):
                mock = root / executable
                mock.write_text(mock_source)
                mock.chmod(0o700)
            env = {**os.environ, "PATH": str(root), "CALL_CAPTURE": str(capture),
                   "TRNM_EXPECTED_SOURCE_SHA": "a" * 40, "RUNNER_TEMP": str(root),
                   "GITHUB_WORKSPACE": str(root / "workspace with spaces"), "GITHUB_ENV": str(env_file)}
            source_calls = [
                ["python3", "scripts/ci/verify_ci_source.py", "--kind", "head", "--expected-head", "a" * 40,
                 "--output", str(root / "hia-observations/source.json")],
                ["bash", "scripts/project-preflight.sh", "--audit"],
                ["python3", "hia/tools/check_migration.py"],
            ]
            oracle_calls = [["python3", "-B", "-m", "scripts.ci.prepare_original_m06_m09_oracles",
                             "--general-cargo-events", str(root / "original-rust-build.jsonl"),
                             "--general-target", str(root / "original-rust-values"),
                             "--output", str(root / "m06-m09-original-oracles"),
                             "--github-env", str(env_file)]]
            for helper, expected in ((SOURCE_BIND_HELPER, source_calls), (M06_M09_HELPER, oracle_calls)):
                failures = [None, *(row[1] if row[0] == "bash" or row[1] != "-B" else row[3]
                                    for row in expected)]
                for failed in failures:
                    with self.subTest(helper=helper, failed=failed):
                        capture.write_text("")
                        env_file.write_text("prior=kept\n")
                        result = subprocess.run(
                            ["/bin/bash", "-c", 'source "$1"; printf "finished\\n"', "helper", str(ROOT / helper)],
                            cwd=ROOT, env={**env, "FAIL_ARGUMENT": failed or "no-command-matches"},
                            capture_output=True, text=True, check=False, timeout=8,
                        )
                        calls = [json.loads(line) for line in capture.read_text().splitlines()]
                        limit = next((i + 1 for i, row in enumerate(expected) if failed in row), len(expected))
                        self.assertEqual(calls, expected[:limit])
                        self.assertEqual(result.returncode, 23 if failed else 0, result.stderr)
                        self.assertEqual(result.stdout, "" if failed else "finished\n")
                        appended = (f"HIA_TOOLCHAIN_ROOT={env['GITHUB_WORKSPACE']}/hia-toolchain\n"
                                    if helper == SOURCE_BIND_HELPER and failed is None else "")
                        self.assertEqual(env_file.read_text(), "prior=kept\n" + appended)

    def test_typed_store_helpers_keep_exact_jobs_order_and_handoffs(self):
        jobs = {"native-typed-store" + ("-" + stage if stage != "native" else ""): stage
                for stage in TYPED_STAGES}
        headers = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        bind = ("      - name: Bind actual outcomes to the exact native original and capacity lineage\n"
                f"        run: bash {TYPED_LINEAGE_HELPER}\n")
        archive = ("      - name: Package all actual reports snapshots logs and build evidence without traversing FIFOs\n"
                   "        if: always()\n"
                   "        working-directory: ${{ github.workspace }}\n"
                   f"        run: bash chain/{TYPED_ARCHIVE_HELPER}\n")
        source_after = (
            "      - name: Verify all committed source bytes again after success or failure\n"
            "        if: always()\n"
            "        run: |\n"
            "          set -euo pipefail\n"
            '          mkdir -p "$RUNNER_TEMP/hia-typed-store-observations"\n'
            '          python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA" '
            '--output "$RUNNER_TEMP/hia-typed-store-observations/source-after.json" 2>&1 '
            '| tee "$RUNNER_TEMP/hia-typed-store-observations/source-after.log"\n'
        )
        observed = {helper: Counter() for helper in (TYPED_LINEAGE_HELPER, TYPED_ARCHIVE_HELPER)}
        for index, header in enumerate(headers):
            end = headers[index + 1].start() if index + 1 < len(headers) else len(self.workflow_text)
            body, job = self.workflow_text[header.end():end], header.group("job")
            for helper in observed:
                observed[helper][job] += body.count(helper)
            if job not in jobs:
                continue
            stage = jobs[job]
            previous = TYPED_STAGES[TYPED_STAGES.index(stage) - 1]
            needs = ("    needs: native-typed-store" + ("-" + previous if previous != "native" else "")
                     + "\n") if stage != "native" else ""
            self.assertEqual(body.split("    steps:\n", 1)[0],
                             "\n" + needs + f"    env:\n      TRNM_TYPED_STAGE: {stage}\n"
                             "    runs-on: ubuntu-24.04\n    timeout-minutes: 20\n"
                             "    defaults:\n      run:\n        shell: bash\n        working-directory: chain\n")
            self.assertEqual(body.count(bind), 1)
            self.assertEqual(body.count(archive), 1)
            self.assertEqual(body.count(source_after), 1)
            self.assertEqual(body.count("scripts/ci/verify_ci_source.py"), 2)
            self.assertNotIn("continue-on-error:", body)
            operation = ("hia.platform.typed_store.rust_oracle --" if stage == "native"
                         else f"hia.platform.typed_store.capacity --stage {stage} ")
            upload = (
                f"      - name: Retain exact {stage} success and failure evidence\n"
                "        if: always()\n"
                "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
                "        with:\n"
                f"          name: hia-typed-store-{stage}-"
                "${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
                "          path: ${{ runner.temp }}/hia-typed-store-artifact/\n"
                "          if-no-files-found: error\n          compression-level: 0\n          retention-days: 30\n"
            )
            self.assertTrue(body.endswith(upload))
            self.assertLess(body.index("hia-typed-store-observations/source-before.json"), body.index(operation))
            for earlier, later in ((operation, bind), (bind, source_after), (source_after, archive), (archive, upload)):
                self.assertLess(body.index(earlier), body.index(later))
            if stage != "native":
                handoff = (f"          name: hia-typed-store-{previous}-"
                           "${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
                           "          path: ${{ runner.temp }}/hia-typed-store-prior-" + previous + "\n")
                self.assertEqual(body.count(handoff), 1)
                self.assertLess(body.index(handoff), body.index(operation))
        for helper, counts in observed.items():
            self.assertEqual(+counts, Counter(jobs.keys()))
            self.assertEqual(self.workflow_text.count(helper), len(jobs))
            subprocess.run(["bash", "-n", str(ROOT / helper)], check=True, timeout=8)

    @staticmethod
    def _typed_store_json(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def _typed_store_helper(self, root, stage, helper):
        return subprocess.run(
            ["bash", str(ROOT / helper)], cwd=ROOT,
            env={**os.environ, "RUNNER_TEMP": str(root), "TRNM_TYPED_STAGE": stage,
                 "TRNM_EXPECTED_SOURCE_SHA": "a" * 40, "GITHUB_RUN_ID": "42",
                 "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": "synthetic-typed-store-" + stage},
            capture_output=True, text=True, check=False, timeout=8,
        )

    def test_synthetic_typed_store_lineage_and_exact_stage_handoffs(self):
        from hia.platform.typed_store.rust_oracle import ORIGINAL_TESTS

        # Every PASS field below is synthetic protocol input. These controls
        # run the real helpers but no native owner, Rust oracle or qualifier.
        with tempfile.TemporaryDirectory(prefix="synthetic typed lineage ") as tmp:
            seed = Path(tmp) / "synthetic"
            observations = seed / "hia-typed-store-observations"
            observations.mkdir(parents=True)
            build = {"status": "PASS", "synthetic_fixture_not_native_evidence": True,
                     "source_set_sha256": "b" * 64, "executable": {"sha256": "e" * 64},
                     "source_inputs": {"synthetic/owner.hepta": {"bytes": 1, "sha256": "c" * 64}},
                     "original_sources": {"synthetic/original.rs": {"bytes": 1, "sha256": "d" * 64}}}
            comparison = {"status": "PASS", "synthetic_fixture_not_native_evidence": True,
                          "build": build, "corpus": {"synthetic_cases": 392},
                          "cases": [{"synthetic_case": i} for i in range(392)]}
            comparison_sha = self._typed_store_json(seed / "hia-typed-store-native/native-comparison.json", comparison)
            native = {"status": "NATIVE_PASS_ORIGINAL_NOT_RUN", "native": "PASS", "original_rust": "NOT_RUN",
                      "synthetic_fixture_not_native_evidence": True, "build": build,
                      "native_controls": 603, "semantic_cases": 392,
                      "controls": [{"status": "PASS", "synthetic_control": i} for i in range(603)]}
            self._typed_store_json(seed / "hia-typed-store-native/report.json", native)
            original = {"status": "PASS", "synthetic_fixture_not_native_evidence": True, "controls": 392, "failed": 0,
                        "retained_original_tests": list(ORIGINAL_TESTS),
                        "actual_private_original_apply_slot_state_and_root_called": True,
                        "original_production_function_bytes_preserved": True,
                        "native_comparison_sha256": comparison_sha, "native_source_set_sha256": build["source_set_sha256"],
                        "original_sources": build["original_sources"], "exact_corpus": comparison["corpus"]}
            self._typed_store_json(seed / "hia-typed-store-original/report.json", original)
            binding = None
            for stage in TYPED_STAGES:
                with self.subTest(synthetic_stage=stage):
                    previous = TYPED_STAGES[TYPED_STAGES.index(stage) - 1]
                    prior = seed / ("hia-typed-store-prior-" + previous)
                    if stage != "native":
                        report = {"schema": "trnm.hia.typed-staging-capacity-stage.v1", "status": "PASS", "stage": stage,
                                  "synthetic_fixture_not_native_evidence": True, "lineage": binding["lineage"],
                                  "build": build, "independent_root_hex": "f" * 64}
                        if previous != "native":
                            report["prior_receipt_sha256"] = hashlib.sha256((prior / "report.json").read_bytes()).hexdigest()
                        self._typed_store_json(seed / ("hia-typed-store-" + stage) / "report.json", report)
                        (observations / "lineage-check.json").unlink(missing_ok=True)
                    result = self._typed_store_helper(seed, stage, TYPED_LINEAGE_HELPER)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    if stage == "native":
                        binding = json.loads((observations / "native-binding.json").read_bytes())
                        self.assertEqual(binding["source_inputs"], build["source_inputs"])
                        self.assertEqual(binding["lineage"]["git_head"], "a" * 40)
                        self.assertFalse(binding["whole_node_or_commit_authority"])
                        self.assertFalse(binding["physical_power_loss_qualified"])
                    else:
                        checked = json.loads((observations / "lineage-check.json").read_bytes())
                        self.assertEqual(checked["lineage"], binding["lineage"])
                        self.assertEqual(checked["native_binding_sha256"],
                                         hashlib.sha256((prior / "native-binding.json").read_bytes()).hexdigest())
                    result = self._typed_store_helper(seed, stage, TYPED_ARCHIVE_HELPER)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    output = seed / "hia-typed-store-artifact"
                    self.assertEqual((output / "report.json").read_bytes(),
                                     (seed / ("hia-typed-store-" + stage) / "report.json").read_bytes())
                    self.assertEqual(json.loads((output / "native-binding.json").read_bytes()), binding)
                    if stage == "bounds":
                        for ancestor in ("produce", "cold"):
                            self.assertEqual((output / f"ancestry/{ancestor}-report.json").read_bytes(),
                                             (seed / ("hia-typed-store-" + ancestor) / "report.json").read_bytes())
                    output.rename(seed / ("hia-typed-store-prior-" + stage))
            refusals = (
                ("native", "hia-typed-store-original/report.json", ("native_source_set_sha256",), "0" * 64,
                 "Native and actual original source/corpus binding differs"),
                ("produce", "hia-typed-store-prior-native/native-binding.json", ("lineage", "git_head"), "b" * 40,
                 "Native binding belongs to another source/run/attempt"),
                ("cold", "hia-typed-store-prior-produce/native-binding.json", ("lineage", "run_id"), "43",
                 "Native binding belongs to another source/run/attempt"),
                ("bounds", "hia-typed-store-prior-cold/native-binding.json", ("lineage", "attempt"), 2,
                 "Native binding belongs to another source/run/attempt"),
                ("produce", "hia-typed-store-produce/report.json", ("build", "source_inputs", "synthetic/owner.hepta", "sha256"), "0" * 64,
                 "Complete source maps differ"),
                ("cold", "hia-typed-store-cold/report.json", ("lineage", "executable_sha256"), "0" * 64,
                 "Capacity differs from exact committed native/original source or executable"),
                ("cold", "hia-typed-store-cold/report.json", ("prior_receipt_sha256",), "0" * 64,
                 "Direct prior receipt link differs"),
                ("bounds", "hia-typed-store-prior-cold/ancestry/produce-report.json", ("synthetic_variant",), "altered",
                 "Produce-to-cold ancestral receipt link differs"),
                ("bounds", "hia-typed-store-bounds/report.json", ("independent_root_hex",), "0" * 64,
                 "Complete State root ancestry differs"),
            )
            for index, (stage, relative, keys, replacement, message) in enumerate(refusals):
                with self.subTest(synthetic_refusal=message, stage=stage):
                    root = Path(tmp) / f"rejected-{index}"
                    shutil.copytree(seed, root)
                    path = root / relative
                    value = json.loads(path.read_bytes())
                    owner = value
                    for key in keys[:-1]:
                        owner = owner[key]
                    owner[keys[-1]] = replacement
                    self._typed_store_json(path, value)
                    receipt = root / "hia-typed-store-observations" / ("native-binding.json" if stage == "native" else "lineage-check.json")
                    receipt.unlink(missing_ok=True)
                    result = self._typed_store_helper(root, stage, TYPED_LINEAGE_HELPER)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(message, result.stderr)
                    self.assertFalse(receipt.exists())

    def test_typed_store_archive_keeps_failed_regular_observations_and_rejects_nonregular_handoffs(self):
        raw = b'{"status":"FAIL","synthetic_fixture_not_native_evidence":true}\n'
        for mode in ("regular", "symlink", "directory"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix="synthetic typed archive ") as tmp:
                root = Path(tmp)
                stage = root / "hia-typed-store-native"
                stage.mkdir()
                report = stage / "report.json"
                if mode == "regular":
                    report.write_bytes(raw)
                elif mode == "symlink":
                    target = root / "synthetic-failed-report.json"
                    target.write_bytes(raw)
                    report.symlink_to(target)
                else:
                    report.mkdir()
                for relative in ("hia-typed-store-observations/native.log",
                                 "hia-typed-store-original/isolated-source/fixture.rs",
                                 "hia-typed-store-cargo-target/reconstructible"):
                    path = root / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
                result = self._typed_store_helper(root, "native", TYPED_ARCHIVE_HELPER)
                self.assertEqual(result.returncode, 0 if mode == "regular" else 1, result.stderr)
                output = root / "hia-typed-store-artifact"
                provenance = json.loads((output / "ci-provenance.json").read_bytes())
                self.assertTrue(provenance["qualification_status_not_changed_by_packaging"])
                with tarfile.open(output / "complete-evidence.tar.xz", "r:xz") as archived:
                    names = archived.getnames()
                    self.assertEqual(archived.extractfile("observations/native.log").read(), raw)
                    self.assertFalse(any(name.startswith("original/isolated-source") for name in names))
                    self.assertFalse(any("cargo-target" in name for name in names))
                if mode == "regular":
                    self.assertEqual((output / "report.json").read_bytes(), raw)
                    self.assertEqual(provenance["files"]["report.json"],
                                     {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
                    self.assertIsNone(provenance["error"])
                else:
                    self.assertIn("Expected regular direct handoff", provenance["error"])
                    self.assertIn("Expected regular direct handoff", result.stderr)
                    self.assertNotIn("report.json", provenance["files"])
                    self.assertFalse((output / "report.json").exists())


    def test_frozen_fetch_archives_every_exact_original_subtree_blob(self):
        import io
        frozen_tree = "563bb7e471b3db278d50feceb3cbac7de4ab281a"
        helper = (ROOT / LOCKED_RUST_FETCH).read_text()
        self.assertIn('git --no-replace-objects -c tar.umask=0022 archive --prefix=trillionnium/ "$frozen_tree"', helper)
        self.assertNotIn('archive "$frozen_revision" trillionnium', helper)
        env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
        tree = subprocess.check_output(
            ["git", "--no-replace-objects", "ls-tree", "-r", "-z", frozen_tree],
            cwd=ROOT, env=env, timeout=15)
        expected = {}
        for record in tree.split(b"\0"):
            if not record:
                continue
            header, path = record.split(b"\t", 1)
            mode, kind, oid = header.split()
            self.assertEqual(kind, b"blob")
            self.assertIn(mode, (b"100644", b"100755"))
            expected["trillionnium/" + path.decode()] = (oid.decode(), int(mode, 8) & 0o777)
        raw = subprocess.check_output(
            ["git", "--no-replace-objects", "-c", "tar.umask=0022",
             "archive", "--prefix=trillionnium/", frozen_tree],
            cwd=ROOT, env=env, timeout=30)
        actual = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            for member in archive:
                if member.isdir():
                    continue
                self.assertTrue(member.isfile())
                self.assertNotIn(member.name, actual)
                data = archive.extractfile(member).read()
                self.assertEqual(len(data), member.size)
                identity = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                actual[member.name] = (identity, member.mode & 0o777)
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 1700)

    def test_same_exact_locked_rust_fetch_after_reference_preparation(self):
        jobs = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        observed = Counter()
        step = f"        run: bash {LOCKED_RUST_FETCH}\n"
        for index, job in enumerate(jobs):
            end = jobs[index + 1].start() if index + 1 < len(jobs) else len(self.workflow_text)
            body = self.workflow_text[job.end():end]
            observed[job.group("job")] += body.count(step)
            if step in body:
                self.assertLess(body.index(ORIGINAL_RUST_PREP), body.index(step))
                self.assertNotIn("continue-on-error:", body)
        self.assertEqual(+observed, Counter(ORIGINAL_RUST_PREP_JOBS))
        self.assertEqual(self.workflow_text.count(LOCKED_RUST_FETCH), len(ORIGINAL_RUST_PREP_JOBS))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_cargo = root / "cargo"
            fake_cargo.write_text(
                "#!/bin/bash\n"
                "[[ \"$#\" == 4 && \"$1\" == fetch && \"$2\" == --locked "
                "&& \"$3\" == --manifest-path && \"$4\" == trillionnium/Cargo.toml ]] || exit 92\n"
                "scope=locked; result=\"$FETCH_RESULT\"\n"
                "if [[ \"$PWD\" == \"$RUNNER_TEMP\"/hia-component-v0.* ]]; then\n"
                "  printf '%s  trillionnium/Cargo.lock\\n' "
                "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e "
                "| sha256sum --check --status || exit 93\n"
                "  scope=frozen; result=\"$FROZEN_FETCH_RESULT\"\n"
                "fi\n"
                "printf '%s stdout\\n' \"$scope\"\n"
                "printf '%s stderr\\n' \"$scope\" >&2\n"
                "exit \"$result\"\n"
            )
            fake_cargo.chmod(0o700)
            for native_status, frozen_status in ((0, 0), (17, 0), (0, 19)):
                with self.subTest(native_status=native_status, frozen_status=frozen_status):
                    logdir = root / "hia-bench-observations"
                    frozen_logs = [logdir / f"frozen-v0-cargo-fetch.{stream}.raw"
                                   for stream in ("stdout", "stderr")]
                    for path in frozen_logs:
                        path.unlink(missing_ok=True)
                    result = subprocess.run(
                        ["bash", str(ROOT / LOCKED_RUST_FETCH)], cwd=ROOT,
                        env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"],
                             "RUNNER_TEMP": str(root), "FETCH_RESULT": str(native_status),
                             "FROZEN_FETCH_RESULT": str(frozen_status)},
                        capture_output=True, text=True, check=False, timeout=30,
                    )
                    self.assertEqual(result.returncode, int(bool(native_status or frozen_status)))
                    failed = "locked" if native_status else "frozen" if frozen_status else None
                    for stream in ("stdout", "stderr"):
                        self.assertEqual(getattr(result, stream), f"{failed} {stream}\n" if failed else "")
                        path = logdir / f"general-cargo-fetch.{stream}.raw"
                        self.assertEqual(path.read_text(), f"locked {stream}\n")
                        frozen = logdir / f"frozen-v0-cargo-fetch.{stream}.raw"
                        if native_status:
                            self.assertFalse(frozen.exists())
                        else:
                            self.assertEqual(frozen.read_text(), f"frozen {stream}\n")
                    self.assertFalse(list(root.glob("hia-component-v0.*")))

    def test_m05_downloads_exact_role_set_before_unchanged_unpack(self):
        headers = list(JOB_HEADER.finditer(self.workflow_text))
        index = next(i for i, header in enumerate(headers)
                     if header.group("job") == "native-node-pool-original-m05")
        body = self.workflow_text[headers[index].end():headers[index + 1].start()]
        self.assertIn("    timeout-minutes: 20\n", body)
        exact = ("pattern: hia-node-pool-{smoke,boundaries,capacity,cross}-"
                 "${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_id }}-${{ github.run_attempt }}")
        self.assertEqual(body.count(exact), 1)
        stage = body[body.index(exact):body.index("Install the explicitly selected original Rust compiler")]
        self.assertIn("merge-multiple: false", stage)
        self.assertEqual(self.workflow_text.count("scripts/ci/check_m05_predecessor_downloads.py"), 1)
        guard = "python3 -B scripts/ci/check_m05_predecessor_downloads.py"
        self.assertLess(stage.index(guard), stage.index("qualify_node_pool_ci unpack"))
        kinds = ("smoke", "boundaries", "capacity", "cross")
        self.assertEqual(stage.count("qualify_node_pool_ci unpack"), len(kinds))
        for kind in kinds:
            self.assertIn(
                f'--kind {kind} --artifact "$RUNNER_TEMP/hia-node-pool-original-m05-download/'
                f'hia-node-pool-{kind}-${{TRNM_EXPECTED_SOURCE_SHA}}-${{GITHUB_RUN_ID}}-'
                '${GITHUB_RUN_ATTEMPT}/artifact"', stage)
            self.assertIn(f'/transfer-{kind}.json"', stage)
        env = {**os.environ, "TRNM_EXPECTED_SOURCE_SHA": "a" * 40,
               "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1"}
        names = [f"hia-node-pool-{kind}-{'a' * 40}-42-1" for kind in kinds]
        checker = ROOT / "scripts/ci/check_m05_predecessor_downloads.py"
        for mode in ("exact", "missing", "extra", "wrong-case", "other-attempt",
                     "file-subdir", "file-artifact", "symlink-subdir", "symlink-artifact", "symlink-root"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                parent = Path(tmp)
                root = parent / "downloads"
                root.mkdir()
                for name in names:
                    (root / name / "artifact").mkdir(parents=True)
                chosen = root / names[0]
                artifact = chosen / "artifact"
                if mode == "missing":
                    artifact.rmdir()
                    chosen.rmdir()
                elif mode == "extra":
                    (root / "unexpected").mkdir()
                elif mode == "wrong-case":
                    chosen.rename(root / chosen.name.upper())
                elif mode == "other-attempt":
                    chosen.rename(root / (chosen.name[:-1] + "2"))
                elif mode in ("file-subdir", "file-artifact", "symlink-subdir", "symlink-artifact"):
                    target = chosen if mode.endswith("subdir") else artifact
                    if target == chosen:
                        artifact.rmdir()
                    target.rmdir()
                    if mode.startswith("file"):
                        target.touch()
                    else:
                        target.symlink_to(parent, target_is_directory=True)
                elif mode == "symlink-root":
                    alternate = parent / "another"
                    root.rename(alternate)
                    root.symlink_to(alternate, target_is_directory=True)
                result = subprocess.run([sys.executable, "-B", str(checker), str(root)],
                                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=8)
                self.assertEqual(result.returncode, int(mode != "exact"), result.stderr)

    def test_m05_pack_keeps_exact_downloads_and_unpacked_evidence(self):
        headers = list(JOB_HEADER.finditer(self.workflow_text))
        index = next(i for i, header in enumerate(headers)
                     if header.group("job") == "native-node-pool-original-m05")
        job = self.workflow_text[headers[index].end():headers[index + 1].start()]
        anchor = "- name: Preserve full regular evidence and special-file metadata"
        begin = job.index("        run: |\n", job.index(anchor)) + len("        run: |\n")
        end = job.index("      - name: Keep packaging diagnostics", begin)
        actual = "\n".join(line[10:] for line in job[begin:end].splitlines())
        function = ('python3() { printf "%s\\n" "$@" >"$CAPTURE"; }\n')
        roles = ("smoke", "boundaries", "capacity", "cross")
        for mode in ("complete", "partial-failure", "missing-download", "missing-prior",
                     "linked-download"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                base = root / "hia-node-pool-original-m05-download"
                arguments = []
                for role in roles:
                    download = base / f"hia-node-pool-{role}-{'a' * 40}-42-1"
                    prior = root / f"hia-node-pool-original-m05-prior-{role}"
                    if role != "cross" or mode not in ("partial-failure", "missing-download"):
                        if role == "cross" and mode == "linked-download":
                            download.symlink_to(root, target_is_directory=True)
                        else:
                            (download / "artifact").mkdir(parents=True)
                            (download / "package.log").write_text(role)
                            arguments += [f"download-{role}={download}"]
                    if role != "cross" or mode != "missing-prior":
                        prior.mkdir()
                        arguments += [f"prior-{role}={prior}"]
                capture = root / "pack-args"
                env = {**os.environ, "RUNNER_TEMP": tmp, "TRNM_EXPECTED_SOURCE_SHA": "a" * 40,
                       "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "CAPTURE": str(capture),
                       "STAGE_STATUS": "failure" if mode == "partial-failure" else "success"}
                proc = subprocess.run(["bash", "-c", function + actual], env=env, timeout=8,
                                      capture_output=True, text=True)
                if mode not in ("complete", "partial-failure"):
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertFalse(capture.exists())
                    self.assertIn("Missing exact", proc.stderr)
                    continue
                self.assertEqual(proc.returncode, 0, proc.stderr)
                args = capture.read_text().splitlines()
                packed = [args[i+1] for i, token in enumerate(args) if token == "--root"]
                self.assertEqual(packed[1:], arguments)
                self.assertTrue(packed[0].startswith("observations="))

    def test_m05_streamed_pack_binds_exact_tar_bytes(self):
        import hashlib
        import io
        import tarfile
        from hia.tools import qualify_node_pool_ci as pack

        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "nested").mkdir()
            (root / "empty").touch()
            files = {"empty": b"", "nested/large": bytes(range(256)) * 8193 + b"tail"}
            (root / "nested/large").write_bytes(files["nested/large"])
            (root / "alias").symlink_to(root / "empty")
            rows = {"root/" + name: row for name, row in pack.object_inventory(root).items()}
            reference = io.BytesIO()
            with tarfile.open(fileobj=reference, mode="w|", format=tarfile.GNU_FORMAT) as archive:
                for name, raw in sorted(files.items()):
                    member = tarfile.TarInfo("root/" + name)
                    member.size, member.mode = len(raw), 0o600
                    archive.addfile(member, io.BytesIO(raw))
            stream = io.BytesIO()
            expect = reference.getvalue()
            observed = pack.write_canonical_tar(pack.HashSink(stream), {"root": root}, rows)
            self.assertEqual(stream.getvalue(), expect)
            self.assertEqual(observed, {"bytes": len(expect),
                                       "sha256": hashlib.sha256(expect).hexdigest()})
            altered = files["nested/large"][:-1] + b"z"
            (root / "nested/large").write_bytes(altered)
            with self.assertRaisesRegex(ValueError, "Archived artifact changed"):
                pack.write_canonical_tar(pack.HashSink(), {"root": root}, rows)

    def test_m05_success_only_uses_fast_xz_with_strict_readback(self):
        from hia.tools import qualify_node_pool_ci as pack

        with tempfile.TemporaryDirectory() as t:
            parent = Path(t)
            root, observation = parent / "original", parent / "observations"
            root.mkdir()
            observation.mkdir()
            data = bytes(range(256)) * 8193 + b"tail"
            (root / "one").write_bytes(data)
            env = {"TRNM_EXPECTED_SOURCE_SHA": "a" * 40, "GITHUB_RUN_ID": "42",
                   "GITHUB_RUN_ATTEMPT": "1"}
            with mock.patch.dict(os.environ, env):
                identity = pack.lineage()
                pack.write(observation / "binding.json", {
                    "schema": pack.SCHEMA, "kind": "original-m05", "status": "PASS",
                    "lineage": identity, **pack.SCOPE})
                for kind in pack.KINDS:
                    for status in ("success", "failure", "cancelled", "skipped", "unknown"):
                        expected = 1 if (kind, status) == ("original-m05", "success") else 3
                        self.assertEqual(pack.compression_preset(kind, status), expected)
                out = parent / "artifact"
                manifest = pack.pack({"original": root}, out, "original-m05", observation, "success")
                self.assertTrue(manifest["special_objects_are_metadata_only"])
                extracted = parent / "extracted"
                pack.verify_archive(out, extracted)
                self.assertEqual((extracted / "original/one").read_bytes(), data)

    def test_inventory_refuses_removed_or_reattributed_bench_guard(self):
        jobs = list(JOB_HEADER.finditer(self.workflow_text, self.workflow_text.index("\njobs:\n")))
        for job_name, pattern in (("native-components-bench", SOURCE_BOOTSTRAP),
                                  ("native-node-pool-smoke", SOURCE_POOL_BOOTSTRAP)):
            index = next(i for i, header in enumerate(jobs) if header.group("job") == job_name)
            header, following = jobs[index:index + 2]
            match = pattern.search(self.workflow_text, header.end(), following.start())
            self.assertIsNotNone(match)
            for kind, changed in (
                ("removed", self.workflow_text[:match.start()] + self.workflow_text[match.end():]),
                ("reattributed", self.workflow_text[:header.start("job")] + "native-unexpected-admission"
                 + self.workflow_text[header.end("job"):]),
                ("duplicate", self.workflow_text[:match.end()] + "\n" + match.group(0)
                 + self.workflow_text[match.end():]),
            ):
                with self.subTest(job=job_name, change=kind):
                    with self.assertRaisesRegex(AssertionError, "native bootstrap admission"):
                        bootstrap_bodies(changed)

    def test_shared_shell_preserves_compiler_environment_and_failure(self):
        # Tiny test double for the earlier cold emitter, not evidence of any
        # compiler build. Execute the actual Bash helper and its real gate.
        runner = (
            "import os, pathlib, sys\n"
            "destination = pathlib.Path(sys.argv[2])\n"
            "destination.mkdir()\n"
            "(destination / 'bootstrap.json').write_text(os.environ['FIXTURE_RECEIPT'])\n"
            "raise SystemExit(int(os.environ['FIXTURE_EXIT']))\n"
        )
        valid = {"status": "PASS", "compiler": "/test/actual-compiler",
                 "compiler_sha256": COMPILER_SHA256}
        for helper in (BOOTSTRAP_HELPER, POOL_BOOTSTRAP_HELPER):
            for receipt, status, accepted in (
                (json.dumps(valid), 0, True),
                (json.dumps({**valid, "status": "FAIL"}), 0, False),
                (json.dumps({**valid, "compiler_sha256": "0" * 64}), 0, False),
                (json.dumps({**valid, "compiler": ""}), 0, False),
                ("malformed JSON", 0, False),
                (json.dumps(valid), 6, False),
            ):
                with self.subTest(helper=helper, receipt=receipt, status=status), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    witness = root / "hia/tools/bootstrap.py"
                    witness.parent.mkdir(parents=True)
                    witness.write_text(runner, encoding="utf-8")
                    output = root / "github.env"
                    output.write_bytes(b"PRIOR=test\n")
                    child = subprocess.run(
                        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail",
                         "-c", 'source "$1"', "test-helper", str(ROOT / helper)],
                        cwd=root, env={**os.environ, "PYTHONOPTIMIZE": "2",
                                       "RUNNER_TEMP": str(root), "GITHUB_ENV": str(output),
                                       "FIXTURE_RECEIPT": receipt, "FIXTURE_EXIT": str(status)},
                        capture_output=True, check=False, timeout=8,
                    )
                    self.assertEqual(child.returncode == 0, accepted, child.stderr)
                    expected = b"PRIOR=test\n"
                    if accepted:
                        expected += ("HIA_NATIVE_COMPILER=/test/actual-compiler\n"
                                     + f"HIA_NATIVE_COMPILER_SHA256={COMPILER_SHA256}\n").encode()
                    self.assertEqual(output.read_bytes(), expected)

    def check_case(self, body, payload, *, python_args, succeed):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bootstrap.json"
            output = Path(tmp) / "env"
            source.write_text(json.dumps(payload), encoding="utf-8")
            child = subprocess.run(
                [sys.executable, *python_args, "-", str(source), str(output)],
                input=body,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**os.environ, "PYTHONOPTIMIZE": "2"},
                check=False,
                timeout=8,
            )
            self.assertEqual(child.returncode == 0, succeed, child.stderr)
            if succeed:
                self.assertEqual(
                    output.read_text(encoding="utf-8"),
                    "HIA_NATIVE_COMPILER=/tmp/test-native-compiler\n"
                    + f"HIA_NATIVE_COMPILER_SHA256={COMPILER_SHA256}\n",
                )
            else:
                self.assertFalse(
                    output.exists() and output.read_bytes(),
                    "rejected gate wrote compiler ENV",
                )

    def test_reject_failed_bootstrap_even_with_optimized_python(self):
        for job, body in self.bodies:
            with self.subTest(gate=job):
                self.check_case(
                    body,
                    {"status": "FAIL", "compiler": "/tmp/test-native-compiler",
                     "compiler_sha256": COMPILER_SHA256},
                    python_args=["-O"], succeed=False,
                )

    def test_reject_wrong_compiler_identity_even_with_optimized_python(self):
        for job, body in self.bodies:
            with self.subTest(gate=job):
                self.check_case(
                    body,
                    {"status": "PASS", "compiler": "/tmp/test-native-compiler",
                     "compiler_sha256": "0" * 64},
                    python_args=["-OO"], succeed=False,
                )

    def test_reject_missing_compiler_path(self):
        for job, body in self.bodies:
            with self.subTest(gate=job):
                self.check_case(
                    body,
                    {"status": "PASS", "compiler": "", "compiler_sha256": COMPILER_SHA256},
                    python_args=["-OO"], succeed=False,
                )

    def test_accept_exact_compiler_result_in_optimized_mode(self):
        for job, body in self.bodies:
            with self.subTest(gate=job):
                self.check_case(
                    body,
                    {"status": "PASS", "compiler": "/tmp/test-native-compiler",
                     "compiler_sha256": COMPILER_SHA256},
                    python_args=["-OO"], succeed=True,
                )


    def _assert_extracted_policy_helper(self, helper, raw, source_inputs):
        """Admit the exact serde157 successor without erasing its original pin."""
        original = raw
        if helper in (CORE_RUST_PREP, STATE_RUST_PREP):
            # fd0842de3cbf6b04e358a8203ba4d3976275126a replaced only these
            # dependency checks. Invert that finite change, then verify the
            # original a52e61554eb19a0b28df0bf1db9d40d2c12e6c2c bytes below.
            dependency_import = (
                b"from scripts.ci.current_rust_policy_dependency_v2 import "
                b"admit_serde_artifact, admit_default_types\n"
            )
            current_serde = b"rlibs = [admit_serde_artifact(pathlib.Path.cwd(), serde)]\n"
            original_serde = (
                b"if len(serde) != 1:\n"
                b"    raise SystemExit('one actual locked serde_json artifact required')\n"
                b"if not serde[0]['package_id'].endswith('serde_json@1.0.149'):\n"
                b"    raise SystemExit('unexpected serde_json package_id: ' + serde[0]['package_id'])\n"
                b"if set(serde[0]['features']) != {'default', 'std'}:\n"
                b"    raise SystemExit('unexpected serde_json features: ' + repr(serde[0]['features']))\n"
                b"rlibs = [name for name in serde[0]['filenames'] if name.endswith('.rlib')]\n"
                b"if len(rlibs) != 1:\n"
                b"    raise SystemExit('one original serde_json rlib required')\n"
            )
            self.assertEqual(original.count(dependency_import), 1)
            self.assertEqual(original.count(current_serde), 1)
            original = original.replace(dependency_import, b"", 1)
            original = original.replace(current_serde, original_serde, 1)
            current_types = b"types_rlibs = [admit_default_types(pathlib.Path.cwd(), types)]\n"
            if helper == CORE_RUST_PREP:
                original_types = (
                    b"if len(types) != 1 or types[0]['features'] != []:\n"
                    b"    raise SystemExit('one unchanged original trnm-types dependency profile required')\n"
                    b"types_rlibs = [name for name in types[0]['filenames'] if name.endswith('.rlib')]\n"
                    b"if len(types_rlibs) != 1:\n"
                    b"    raise SystemExit('one original trnm-types rlib required')\n"
                )
                self.assertEqual(original.count(current_types), 1)
                original = original.replace(current_types, original_types, 1)
            else:
                self.assertNotIn(current_types, original)
        historical = {
            CORE_RUST_PREP: (4121, "171498087a33dc64a553ae9dc40d23af1e9f14d8bbf1a037bba38088e9c9f631"),
            STATE_RUST_PREP: (3045, "f3e11e01532525a5dfe4fe82fc9474b9cdec46a92fc0374873a0531ab86cf355"),
            POOL_BOOTSTRAP_HELPER: (749, "5944eaa4534a6c9180b9016258bb932d43a3737dcaac48d153d0c71d28a77bfb"),
            ORIGINAL_RUST_INSTALL_HELPER: (636, "7ee3461abacfe76c1ad412061e51a8f2ab6a93cd1945b599d8f35d5626f559b2"),
        }
        length, digest = historical[helper]
        self.assertEqual(len(original), length)
        self.assertEqual(hashlib.sha256(original).hexdigest(), digest)
        self.assertEqual(source_inputs.get(helper), hashlib.sha256(raw).hexdigest(),
                         "Physical current helper must remain in the qualification source closure")
        self.assertTrue(raw.startswith(b"set -euo pipefail\n"))
        self.assertNotIn(b"trnm-research-protocol", raw)

    def _assert_current_policy_dependency_source(self, raw, source_inputs):
        helper = "scripts/ci/current_rust_policy_dependency_v2.py"
        # Exact fd0842de successor: reviewed lock/checksum, actual registry
        # archive, artifact features/dep-info and original default-only types.
        digest = "af097b33180be2432c5cad2fbedd1e42693f69fe8bedab8a2fd1b0ef3223eeed"
        self.assertEqual(len(raw), 3290)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        self.assertEqual(source_inputs.get(helper), digest,
                         "The called dependency admission must be a physical source input")

    def test_remote_policy_helpers_and_dependency_preserve_exact_sources(self):
        from hia.tools import qualify
        source_inputs = qualify.sources()
        for helper in (CORE_RUST_PREP, STATE_RUST_PREP,
                       POOL_BOOTSTRAP_HELPER, ORIGINAL_RUST_INSTALL_HELPER):
            raw = (ROOT / helper).read_bytes()
            self._assert_extracted_policy_helper(helper, raw, source_inputs)
            for changed in (raw.replace(b"--locked", b"", 1), raw + b"\n"):
                if changed == raw:
                    continue
                with self.subTest(helper=helper, changed=hashlib.sha256(changed).hexdigest()):
                    with self.assertRaises(AssertionError):
                        self._assert_extracted_policy_helper(
                            helper, changed, {**source_inputs, helper: hashlib.sha256(changed).hexdigest()})
            if helper in (CORE_RUST_PREP, STATE_RUST_PREP):
                for token in (
                    b"from scripts.ci.current_rust_policy_dependency_v2 import admit_serde_artifact, admit_default_types\n",
                    b"rlibs = [admit_serde_artifact(pathlib.Path.cwd(), serde)]\n",
                    *([b"types_rlibs = [admit_default_types(pathlib.Path.cwd(), types)]\n"]
                      if helper == CORE_RUST_PREP else []),
                ):
                    for changed in (raw.replace(token, b"", 1), raw.replace(token, token + token, 1)):
                        with self.subTest(helper=helper, changed=hashlib.sha256(changed).hexdigest()):
                            with self.assertRaises(AssertionError):
                                self._assert_extracted_policy_helper(
                                    helper, changed, {**source_inputs, helper: hashlib.sha256(changed).hexdigest()})
            with self.subTest(helper=helper, missing_source=True), self.assertRaises(AssertionError):
                self._assert_extracted_policy_helper(helper, raw, {})

        dependency_helper = "scripts/ci/current_rust_policy_dependency_v2.py"
        dependency_raw = (ROOT / dependency_helper).read_bytes()
        self._assert_current_policy_dependency_source(dependency_raw, source_inputs)
        with self.assertRaises(AssertionError):
            self._assert_current_policy_dependency_source(dependency_raw, {})
        changed = dependency_raw.replace(b"selected_serde(root)\n", b"None\n", 1)
        self.assertNotEqual(changed, dependency_raw)
        with self.assertRaises(AssertionError):
            self._assert_current_policy_dependency_source(
                changed, {dependency_helper: hashlib.sha256(changed).hexdigest()})

        self.assertNotEqual((ROOT / CORE_RUST_PREP).read_bytes(), (ROOT / STATE_RUST_PREP).read_bytes())
        # Bind the new current staged admission tests and exact profile shell
        # helper as real source bytes; keep all historical policy pins above.
        for helper in ("scripts/ci/test_node_authenticated_ingress_ready_ci.py",
                       "scripts/ci/native_all_features_profiles.sh"):
            self.assertEqual(source_inputs.get(helper),
                             hashlib.sha256((ROOT / helper).read_bytes()).hexdigest(),
                             "Current auth qualification input must be explicitly source-bound")


if __name__ == "__main__":
    unittest.main()
