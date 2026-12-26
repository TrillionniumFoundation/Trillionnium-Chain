#!/usr/bin/env python3
"""Check the deliberately fixed hosted-CI structure; this does not execute its lanes."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path
import tomllib

from check_cross_arch_cost import (COST_JOB_TIMEOUT_MINUTES, COST_JOB_OVERHEAD_SECONDS,
                                   cost_job_budget_seconds)

ROOT = Path(__file__).resolve().parents[2]
NATIVE_CONSENSUS_ORACLE_BLOCK = '''    python3 scripts/ci/test_repository.py
    python3 formal/pon-nakamoto-v1/test_reference.py
    python3 formal/pon-nakamoto-v1/test_native_consensus_reference_v1.py
    python3 formal/pon-nakamoto-v1/test_honest_rate_model.py -v
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives fixed_hash_text -- --nocapture
    python3 scripts/ci/run_fuzz_smoke.py
'''
WORKFLOW = '.github/workflows/trnm-required-baseline.yml'
# Allow the complete serial protocol lane to finish; per-command limits stay fixed.
PROTOCOL_JOB_TIMEOUT_MINUTES = 240
CHECKOUT = 'actions/checkout@11d5960a326750d5838078e36cf38b85af677262'
UPLOAD = 'actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9'
DOWNLOAD = 'actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333'
RUNTIME_RELEASE_REQUIREMENT = r'''packaging==26.3 \
    --hash=sha256:d7193f7c8e4e93f444fde0262bf90af30e16fa0ad0ad44cb553c87339b23cd1c'''
RUNTIME_RELEASE_COMMAND = '    "${TRNM_RUNTIME_RELEASE_PYTHON:-python3}" scripts/test_llm_runtime_release.py\n'
RUNTIME_RELEASE_PYTHON = r'''      - name: Install isolated runtime material verifier dependency
        shell: bash
        run: |
          set -euo pipefail
          python3 -m venv "$RUNNER_TEMP/runtime-release-env"
          "$RUNNER_TEMP/runtime-release-env/bin/python" -m pip --isolated install --disable-pip-version-check --only-binary=:all: --require-hashes --report "$RUNNER_TEMP/ci-observations/runtime-release-dependencies.json" -r scripts/ci/runtime-release-requirements.txt
          printf 'TRNM_RUNTIME_RELEASE_PYTHON=%s/runtime-release-env/bin/python\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
'''
MERGE_RUNTIME_RELEASE_PYTHON = RUNTIME_RELEASE_PYTHON.replace(
    '        shell: bash\n', "        if: matrix.lane == 'repository-truth'\n        shell: bash\n")
SIGNED_STATE_PYTHON = '''      - name: Install isolated signed-state oracle Python environment
        run: |
          python3 -m venv "$RUNNER_TEMP/pon-state-env"
          "$RUNNER_TEMP/pon-state-env/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r formal/pon-nakamoto-v1/requirements.txt
          echo "$RUNNER_TEMP/pon-state-env/bin" >> "$GITHUB_PATH"
'''
ZERO_RUN_STEP = '''      - name: Execute native zero-matrix locality costs
        if: always()
        run: env -u CARGO_INCREMENTAL python3 scripts/ci/run_cross_arch_cost.py --arch "${{ matrix.arch }}" --suite zero-locality --zero-version 2
'''
ZERO_COMPARE_STEP = '''      - name: Check zero-matrix streams and exact source identity
        if: always()
        run: python3 scripts/ci/check_cross_arch_cost.py --artifacts "$RUNNER_TEMP/cost-inputs" --expected-source "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/ci-observations/cross-arch-zero-locality-comparison.json" --suite zero-locality --zero-version 2
'''
ONE_ZERO_RUN_STEP = '''      - name: Execute native one-zero rank-one locality costs
        if: always()
        run: env -u CARGO_INCREMENTAL python3 scripts/ci/run_cross_arch_cost.py --arch "${{ matrix.arch }}" --suite one-zero-locality
'''
ONE_ZERO_COMPARE_STEP = '''      - name: Check one-zero rank-one streams and exact source identity
        if: always()
        run: python3 scripts/ci/check_cross_arch_cost.py --artifacts "$RUNNER_TEMP/cost-inputs" --expected-source "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/ci-observations/cross-arch-one-zero-locality-comparison.json" --suite one-zero-locality
'''
MAINTENANCE_RUN_STEP = '''      - name: Execute native fixed maintenance producer and preparation costs
        if: always()
        run: env -u CARGO_INCREMENTAL python3 scripts/ci/run_cross_arch_cost.py --arch "${{ matrix.arch }}" --suite maintenance-paired
'''
MAINTENANCE_COMPARE_STEP = '''      - name: Check fixed maintenance streams and exact source identity
        if: always()
        run: python3 scripts/ci/check_cross_arch_cost.py --artifacts "$RUNNER_TEMP/cost-inputs" --expected-source "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/ci-observations/cross-arch-maintenance-comparison.json" --suite maintenance-paired
'''
REJECTION_RUN_STEP = '''      - name: Execute native legal and late-rejection verifier costs
        if: always()
        run: python3 scripts/pon_work_rejection_report.py --run --out "$TRNM_CI_RECEIPT_DIR/work-rejection"
'''
REJECTION_COMPARE_STEP = '''      - name: Check actual rejection stages and paired native architectures
        if: always()
        run: python3 scripts/pon_work_rejection_report.py --compare "$RUNNER_TEMP/cost-inputs/cost-x64-$TRNM_EXPECTED_SOURCE_SHA-$GITHUB_RUN_ATTEMPT/work-rejection" "$RUNNER_TEMP/cost-inputs/cost-arm64-$TRNM_EXPECTED_SOURCE_SHA-$GITHUB_RUN_ATTEMPT/work-rejection" --expected-source "$TRNM_EXPECTED_SOURCE_SHA" --expected-run "$GITHUB_RUN_ID" --expected-attempt "$GITHUB_RUN_ATTEMPT" --out "$RUNNER_TEMP/ci-observations/work-rejection-comparison"
'''
W1_REUSE_V3_JOB = r'''  cross-arch-w1-reuse-v3:
    name: W1 actual reuse V3 (${{ matrix.arch }}, ${{ matrix.source }})
    if: github.event_name == 'pull_request'
    runs-on: ${{ matrix.runner }}
    timeout-minutes: 155
    strategy:
      fail-fast: false
      matrix:
        arch: [x64, arm64]
        source: [head, prospective-merge]
        include:
          - arch: x64
            runner: ubuntu-24.04
          - arch: arm64
            runner: ubuntu-24.04-arm
    env:
      TRNM_COST_RUNNER_LABEL: ${{ matrix.runner }}
      TRNM_COST_SOURCE_KIND: ${{ matrix.source }}
      TRNM_EXPECTED_SOURCE_SHA: ${{ matrix.source == 'head' && github.event.pull_request.head.sha || github.sha }}
      TRNM_EXPECTED_CANDIDATE_SHA: ${{ github.event.pull_request.head.sha }}
      TRNM_EXPECTED_BASE_SHA: ${{ github.event.pull_request.base.sha }}
    steps:
      - name: Checkout exact candidate
        uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          ref: ${{ env.TRNM_EXPECTED_SOURCE_SHA }}
          fetch-depth: 0
          persist-credentials: false
      - name: Verify V3 exact source and ordered merge before execution
        shell: bash
        run: |
          set -euo pipefail
          args=(--kind "$TRNM_COST_SOURCE_KIND" --expected-head "$TRNM_EXPECTED_CANDIDATE_SHA")
          if test "$TRNM_COST_SOURCE_KIND" = prospective-merge; then
            args+=(--expected-base "$TRNM_EXPECTED_BASE_SHA" --expected-merge "$TRNM_EXPECTED_SOURCE_SHA")
          fi
          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$RUNNER_TEMP/ci-observations/source-before.json"
      - name: Check original repository boundary before native V3 build
        run: bash scripts/project-preflight.sh --audit
      - name: Set isolated Cargo paths after runner allocation
        shell: bash
        run: |
          set -euo pipefail
          printf 'CARGO_HOME=%s/cargo-%s\n' "$RUNNER_TEMP" "$GITHUB_JOB" >> "$GITHUB_ENV"
          printf 'CARGO_TARGET_DIR=%s/target-%s\n' "$RUNNER_TEMP" "$GITHUB_JOB" >> "$GITHUB_ENV"
          printf 'TRNM_CI_RECEIPT_DIR=%s/ci-observations\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
      - name: Install pinned native release compiler
        run: rustup toolchain install 1.95.0 --profile minimal
      - name: Install matching native formatter
        run: rustup component add --toolchain 1.95.0 rustfmt
      - name: Execute the complete native W1 actual reuse V3 grid
        run: env -u CARGO_INCREMENTAL python3 scripts/ci/run_w1_reused_cost_v3.py --arch "${{ matrix.arch }}"
      - name: Verify V3 exact source and ordered merge after execution
        if: always()
        shell: bash
        run: |
          set -euo pipefail
          args=(--kind "$TRNM_COST_SOURCE_KIND" --expected-head "$TRNM_EXPECTED_CANDIDATE_SHA")
          if test "$TRNM_COST_SOURCE_KIND" = prospective-merge; then
            args+=(--expected-base "$TRNM_EXPECTED_BASE_SHA" --expected-merge "$TRNM_EXPECTED_SOURCE_SHA")
          fi
          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$RUNNER_TEMP/ci-observations/source-after.json"
      - name: Retain V3 costs including all failed observations
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: w1-reuse-v3-${{ matrix.source }}-${{ matrix.arch }}-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_attempt }}
          path: ${{ runner.temp }}/ci-observations/
          if-no-files-found: error
          retention-days: 30
'''
CONTINUITY_BUILD = '    cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-protocol -p trnm-crypto-primitives -p trnm-mvcc-fee --examples\n'
CONTINUITY_ORIGINAL = '    TRNM_CONTINUITY_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_vectors")" python3 formal/pon-nakamoto-v1/test_continuity.py -v\n'
CONTINUITY_TRANSITIONS = '    TRNM_CONTINUITY_TRANSITIONS_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_transition_vectors")" python3 formal/pon-nakamoto-v1/test_continuity_transitions.py -v\n'
PAIRED_WORK_ORACLE = '    TRNM_PAIRED_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_paired_io")" TRNM_PAIRED_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/paired-work" python3 formal/pon-nakamoto-v1/test_paired_work.py -v\n'
ZERO_WORK_ORACLE = '    TRNM_ZERO_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" TRNM_ZERO_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/zero-work" python3 formal/pon-nakamoto-v1/test_zero_work.py -v\n'
MANDATORY_UNITS_NATIVE = '    MU1_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" MU1_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/mandatory_units_tests.py -v\n'
WORK_LIFECYCLE_NATIVE = ('    WLC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" WLC_NATIVE_PQ="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" python3 formal/pon-nakamoto-v1/work_lifecycle_tests.py -v\n'
                         '    python3 formal/pon-nakamoto-v1/work_lifecycle_observe.py --native-work "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" --native-pq "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/work-lifecycle"\n')
NATIVE_OWNER_SCORE_BRIDGE = ('    TRNM_NATIVE_OWNER_OBSERVATION="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_observation_v1")" TRNM_NATIVE_OWNER_RECORD_DIR="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge" python3 formal/pon-nakamoto-v1/test_native_owner_score_bridge.py -v\n'
                             '    python3 formal/pon-nakamoto-v1/certificate_observability_evidence.py --native-owner-json "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/native.json" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/observability.json"\n')
LIFECYCLE_QUERY_NATIVE = '    LQC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" LQC_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/lifecycle_query_evidence.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/lifecycle-query"\n'
CERTIFICATE_COMPOSITION_TESTS = "    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'certificate_composition_tests.py' -v\n"
NATIVE_OWNER_JOURNAL = ('    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_owner_journal\n    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_journal_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal"\n    NATIVE_OWNER_JOURNAL_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p \'test_native_owner_journal.py\' -v\n    python3 formal/pon-nakamoto-v1/native_owner_journal.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/checked.json"\n'
                        + CERTIFICATE_COMPOSITION_TESTS
                        + '    python3 formal/pon-nakamoto-v1/certificate_composition_evidence.py --native-run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output-dir "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/certificate-composition"\n')
NATIVE_RISK_LEDGER = '    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_risk_ledger\n    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_risk_ledger_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger"\n    NATIVE_RISK_LEDGER_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p \'test_native_risk_ledger.py\' -v\n    python3 formal/pon-nakamoto-v1/native_risk_ledger.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/checked.json"\n'
WORK_NATIVE_MODEL_COMMANDS = (
    "python3 scripts/ci/check_current_probability_joint.py fixed-tests",
    "python3 scripts/ci/test_current_probability_joint.py",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_feasibility.py' -v",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential.py' -v",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential_independent.py' -v",
    'python3 scripts/ci/check_current_probability_joint.py fixed-check',
    'python3 formal/pon-nakamoto-v1/fixed_probability_reuse_probe.py --check',
    'python3 formal/pon-nakamoto-v1/stateful_tail.py',
    'python3 formal/pon-nakamoto-v1/test_stateful_tail_snapshot.py -v',
    'python3 formal/pon-nakamoto-v1/residual_grover.py',
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_fork_witness.py' -v",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_execution_certificate.py' -v",
    'python3 formal/pon-nakamoto-v1/mandatory_units_tests.py ContextContractTests QueryCertificateTests -v',
    'python3 formal/pon-nakamoto-v1/certificate_observability_tests.py -v',
    'python3 formal/pon-nakamoto-v1/lifecycle_query_tests.py -v',
    'python3 formal/pon-nakamoto-v1/finite_joint_state_tests.py -v',
    'python3 formal/pon-nakamoto-v1/test_joint_consensus_boundaries.py -v',
    'python3 formal/pon-nakamoto-v1/certificate_event_coverage_tests.py -v',
)

# Qualification checks retain unknown native security premises. Their successful
# execution must not be confused with CP, CG, CQ or a confirmation-risk proof.
JOINT_CONSENSUS_QUALIFICATION_COMMANDS = (
    'python3 scripts/ci/check_current_probability_joint.py joint-check',
    'python3 scripts/ci/check_current_probability_joint.py joint-tests',
    'python3 formal/pon-nakamoto-v1/test_dynamic_participation_v1.py',
    'python3 formal/pon-nakamoto-v1/test_joint_production_tail_v1.py',
    'python3 formal/pon-nakamoto-v1/test_joint_lifetime_service_v1.py',
)

JOINT_RESOURCE_COMPETITION_COMMANDS = (
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_probability_sampling.py' -v",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_joint_resource_competition_campaign.py' -v",
)

# Anchor these controls at the start of the lane. Presence/count alone accepts
# a false branch or an if-condition that suppresses Bash's errexit behavior.
# The outer lane dispatch is checked independently below.
CREDIT_MODEL_COMMANDS = (
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_envelope_contract.py' -v",
    "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_normalized_search_cost.py' -v",
)
CREDIT_MODEL_PREFIX = (
    "    bash scripts/project-preflight.sh --audit\n"
    "    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_envelope_contract.py' -v\n"
    "    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_normalized_search_cost.py' -v\n"
)
MODEL_WINDOW_ORACLE = '    python3 formal/pon-nakamoto-v1/test_model_window_history.py -v\n'
EVALUATION_QUORUM_ORACLE = ('    python3 formal/pon-nakamoto-v1/test_native_evaluation_quorum_oracle.py -v\n'
                          '    python3 formal/pon-nakamoto-v1/native_evaluation_quorum_oracle.py\n')
MODEL_EVOLUTION_ORACLES = ('    python3 formal/pon-nakamoto-v1/test_model_evolution_oracle.py -v\n'
                          '    python3 formal/pon-nakamoto-v1/test_model_task_windows_oracle.py -v\n')
DEMAND_UPGRADE_CONTROLS = ('    python3 formal/pon-nakamoto-v1/test_demand_evidence.py -v\n'
                         '    python3 formal/pon-nakamoto-v1/test_upgrade_policy.py -v\n')
NATIVE_DEMAND_CONTRACTS = '    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test no_gain_fees --test funded_service_contract --test native_demand_evidence --test native_task_operation_v2 --test native_active_anchor --all-features -- --test-threads=1\n'
COST_BOUNDARY_READERS = ('    python3 scripts/ci/test_pon_w1_budget_readers.py --raw-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-p0-native-54\n'
                         '    python3 scripts/ci/test_pon_public_v3_phase_read.py\n'
                         '    python3 scripts/ci/test_pon_public_v3_policy_read.py\n'
                         '    python3 scripts/ci/test_pon_v3_cookie_cpu_study.py\n'
                         '    python3 scripts/ci/test_run_pon_w1_native_campaign.py\n')
CURRENT_READER_COMMANDS = (
    'python3 scripts/ci/test_read_validated_business_goodput.py',
    'python3 scripts/ci/test_read_failed_native_campaign_zip.py',
    'python3 scripts/ci/test_pon_w1_cost_matrix_reader.py',
    'python3 scripts/ci/test_throughput_cost_coverage.py',
    'python3 scripts/ci/test_rust_source_tokens.py',
    'python3 scripts/ci/test_collected_unit_empty_v1.py',
    'python3 scripts/ci/test_collect_pinned_codeql_metadata_v1.py',
    'python3 scripts/ci/test_codeql_semantic_observations_v1.py',
    'python3 scripts/ci/test_pon_w1_reused_cost_reader_v3.py',
    'python3 scripts/ci/test_run_w1_reused_cost_v3.py',
    'python3 scripts/ci/test_w1_lifecycle_cost_v4.py',
    'python3 scripts/ci/test_pon_public_v3_policy_read.py',
    'python3 scripts/ci/test_llm_cell_handoff_deadline.py',
    'python3 scripts/test_llm_cell_release.py',
    'python3 scripts/ci/test_legacy_activation_tail_diagnostic.py',
    'python3 scripts/ci/test_run_legacy_reorg_root_abba.py',
    'python3 -B scripts/ci/test_w1_factorial_native_gate.py',
    'python3 -B scripts/ci/test_prepare_artifact_upload.py',
    'python3 -B scripts/ci/test_cell_storage_convergence_ci.py',
    'python3 -B scripts/ci/test_fresh_rejection_report.py',
)
W1_LIFECYCLE_NATIVE_CONTROLS = 'cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pon_w1_lifecycle_cost_v4'
PROOF_LATENCY_READER_COMMANDS = (
    'python3 scripts/ci/test_pon_proof_latency.py',
    'python3 scripts/ci/test_w1_proof_latency_readback.py',
)
LLM_RUNTIME_TESTS = (
    '    python3 scripts/test_llm_runtime_rss_owner.py\n'
    '    python3 scripts/test_llm_runtime_exit_observation.py\n'
    '    python3 scripts/test_llm_runtime_stop.py\n'
    '    python3 scripts/test_llm_inherited_runtime.py\n'
    '    python3 scripts/test_llm_neural_read_worker.py\n'
    '    python3 scripts/test_llm_runtime_parent_step_v2.py\n'
    '    python3 scripts/test_llm_runtime_parent_step_task_v2.py\n'
    '    python3 scripts/test_llm_python_runtime_contract.py\n'
)
ORIGINAL_CAMPAIGN_READER = r'''    python3 scripts/ci/test_read_original_native_campaign.py \
      --artifact-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-pr327-original-campaign-39694587963 \
      --expected-manifest-sha256 12406cc156e57c130fa14af2b50b386031ec3640ce7f0234ed5bc9f0a700aac3 \
      --expected-head 9e705ccf75b7318dcc4bda4815956f58beb10e72 \
      --expected-tree 521ae87a28060d545979069b189eebbc74a71fd8 --retained-subset
'''
NODE_EXAMPLE_BUILD = '    cargo build --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --bins --examples\n'
ACCOUNT_ARCHIVE_ORACLE = ('    python3 formal/pon-nakamoto-v1/test_account_archive_oracle.py -v\n'
                          '    python3 scripts/ci/run_account_archive_conformance.py\n')
ACCOUNT_EXECUTION_ORACLE = ('    python3 formal/pon-nakamoto-v1/test_account_execution_oracle.py -v\n'
                            '    python3 formal/pon-nakamoto-v1/test_state_witness_oracle.py -v\n'
                            '    python3 scripts/ci/run_account_execution_conformance.py\n')
GSC2_SYNTHETIC_ORACLE = '    python3 -B formal/pon-nakamoto-v1/test_gsc2_native_readback_synthetic.py --source-root "$(pwd -P)"\n'
NATIVE_GROWTH_RELEASE_BLOCK = '''      test ! -e "$trnm_native_receipt_root/native-growth-reference-release.log"
      test ! -L "$trnm_native_receipt_root/native-growth-reference-release.log"
      test ! -e "$trnm_native_receipt_root/native-growth-reference"
      test ! -L "$trnm_native_receipt_root/native-growth-reference"
      TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY="$trnm_native_receipt_root/native-growth-reference" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-growth-reference-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-growth-reference-release.log" --test store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen
      test ! -e "$trnm_native_receipt_root/native-growth-reference/readback.json"
      test ! -L "$trnm_native_receipt_root/native-growth-reference/readback.json"
      python3 -B formal/pon-nakamoto-v1/check_gsc2_native_readback.py --artifact-dir "$trnm_native_receipt_root/native-growth-reference" --source-root "$(pwd -P)" --minimum-accounts 65537 > "$trnm_native_receipt_root/native-growth-reference/readback.json"
'''
NATIVE_GROWTH_V2_RELEASE_BLOCK = '''      test ! -e "$trnm_native_receipt_root/native-growth-v2-release.log"
      test ! -L "$trnm_native_receipt_root/native-growth-v2-release.log"
      test ! -e "$trnm_native_receipt_root/native-growth-v2"
      test ! -L "$trnm_native_receipt_root/native-growth-v2"
      TRNM_NATIVE_GROWTH_V2_EXPORT_DIR="$trnm_native_receipt_root/native-growth-v2" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib store::growth::tests::native_growth_v2_signed_cross_65536_bounded_io_zero_nonce_and_reopen -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-growth-v2-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-growth-v2-release.log" --test store::growth::tests::native_growth_v2_signed_cross_65536_bounded_io_zero_nonce_and_reopen
      test -s "$trnm_native_receipt_root/native-growth-v2/native.json"
      test ! -L "$trnm_native_receipt_root/native-growth-v2/native.json"
'''
RUST_ALL_TARGETS = 'cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features'
RUST_DOCS = '    cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --doc --all-features\n'
RUST_CLIPPY = '    cargo clippy --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features -- -D warnings\n'
MODEL_OBSERVATION_BLOCK = '''    (
      trnm_model_receipt_root="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}"
      mkdir -p "$trnm_model_receipt_root"
      export TRNM_CI_RECEIPT_DIR="$trnm_model_receipt_root"
      export TRNM_MODEL_COMPOSITION_VECTORS="$trnm_model_receipt_root/model-composition"
      test ! -e "$TRNM_MODEL_COMPOSITION_VECTORS"
      test ! -L "$TRNM_MODEL_COMPOSITION_VECTORS"
      mkdir "$TRNM_MODEL_COMPOSITION_VECTORS"
      export TRNM_MODEL_COMPOSITION_RUN_ID="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
      test -n "$TRNM_MODEL_COMPOSITION_RUN_ID"
      printf 'model-composition directory=%s run_id=%s\\n' "$TRNM_MODEL_COMPOSITION_VECTORS" "$TRNM_MODEL_COMPOSITION_RUN_ID"
      export TRNM_AUTHENTICATED_STATE_VECTORS="$trnm_model_receipt_root/authenticated-state/native.json"
      test ! -e "$trnm_model_receipt_root/authenticated-state"
      test ! -L "$trnm_model_receipt_root/authenticated-state"
      mkdir "$trnm_model_receipt_root/authenticated-state"
      export TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR="$trnm_model_receipt_root/native-authenticated-state"
      test ! -e "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR"
      test ! -L "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR"
      export TRNM_AUTHENTICATED_MIGRATION_EXPORT="$trnm_model_receipt_root/authenticated-migration"
      test ! -e "$TRNM_AUTHENTICATED_MIGRATION_EXPORT"
      test ! -L "$TRNM_AUTHENTICATED_MIGRATION_EXPORT"
      export TRNM_ACCOUNT_MULTIPROOF_VECTORS="$trnm_model_receipt_root/account-multiproof/native.json"
      test ! -e "$trnm_model_receipt_root/account-multiproof"
      test ! -L "$trnm_model_receipt_root/account-multiproof"
      mkdir "$trnm_model_receipt_root/account-multiproof"
      export TRNM_OBLIGATION_RANGE_VECTORS="$trnm_model_receipt_root/obligation-range/native.json"
      test ! -e "$trnm_model_receipt_root/obligation-range"
      test ! -L "$trnm_model_receipt_root/obligation-range"
      mkdir "$trnm_model_receipt_root/obligation-range"
      export TRNM_ZERO_PAIRED_PREFIX_OUTPUT="$trnm_model_receipt_root/zero-paired-prefix"
      test ! -e "$TRNM_ZERO_PAIRED_PREFIX_OUTPUT"
      test ! -L "$TRNM_ZERO_PAIRED_PREFIX_OUTPUT"
      export TRNM_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/daa-bounds"
      test ! -e "$TRNM_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_DAA_EVIDENCE_DIR"
      export TRNM_JOINT_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/joint-daa"
      test ! -e "$TRNM_JOINT_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_JOINT_DAA_EVIDENCE_DIR"
      export TRNM_MONOTONE_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/monotone-daa"
      test ! -e "$TRNM_MONOTONE_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_MONOTONE_DAA_EVIDENCE_DIR"
      export TRNM_WORK_SCHEDULE_RESEARCH_DIR="$trnm_model_receipt_root/branch-work-schedule"
      test ! -e "$TRNM_WORK_SCHEDULE_RESEARCH_DIR"
      test ! -L "$TRNM_WORK_SCHEDULE_RESEARCH_DIR"
      test ! -e "$trnm_model_receipt_root/workspace-tests.log"
      test ! -L "$trnm_model_receipt_root/workspace-tests.log"
      cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features 2>&1 | tee "$trnm_model_receipt_root/workspace-tests.log"
      unset TRNM_ZERO_PAIRED_PREFIX_OUTPUT
      python3 scripts/pon_daa_schedule_reader.py --raw-dir "$TRNM_DAA_EVIDENCE_DIR" --expected-report-sha256 "$(sha256sum "$TRNM_DAA_EVIDENCE_DIR/daa-bounds.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/daa-bounds-python.json"
      python3 scripts/ci/test_pon_daa_schedule_reader.py --raw-dir "$TRNM_DAA_EVIDENCE_DIR"
      unset TRNM_DAA_EVIDENCE_DIR
      for trnm_schedule_backend in pnh1-authenticated pgh2-growth; do
        trnm_schedule_dir="$TRNM_WORK_SCHEDULE_RESEARCH_DIR/$trnm_schedule_backend"
        trnm_schedule_digest="$(sha256sum "$trnm_schedule_dir/report.json" | cut -d ' ' -f 1)"
        python3 scripts/pon_branch_work_schedule_reader.py --raw-dir "$trnm_schedule_dir" --report-sha256 "$trnm_schedule_digest" > "$trnm_model_receipt_root/branch-work-schedule-$trnm_schedule_backend.json"
        python3 scripts/ci/test_pon_branch_work_schedule_reader.py --raw-dir "$trnm_schedule_dir" --report-sha256 "$trnm_schedule_digest" -v
      done
      unset TRNM_WORK_SCHEDULE_RESEARCH_DIR
      python3 scripts/pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated" --expected-report-sha256 "$(sha256sum "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated/joint-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/joint-daa-pnh1-python.json"
      python3 scripts/ci/test_pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated"
      python3 scripts/pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth" --expected-report-sha256 "$(sha256sum "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth/joint-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/joint-daa-pgh2-python.json"
      python3 scripts/ci/test_pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth"
      unset TRNM_JOINT_DAA_EVIDENCE_DIR
      python3 scripts/pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated" --expected-report-sha256 "$(sha256sum "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated/monotone-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/monotone-daa-pnh1-python.json"
      python3 scripts/ci/test_pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated"
      python3 scripts/pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth" --expected-report-sha256 "$(sha256sum "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth/monotone-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/monotone-daa-pgh2-python.json"
      python3 scripts/ci/test_pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth"
      unset TRNM_MONOTONE_DAA_EVIDENCE_DIR
      python3 formal/pon-nakamoto-v1/test_zero_work.py --verify-prefix-export "$trnm_model_receipt_root/zero-paired-prefix" --output "$trnm_model_receipt_root/zero-paired-prefix-python"
      python3 formal/pon-nakamoto-v1/test_model_composition_oracle.py -v
      python3 formal/pon-nakamoto-v1/test_model_composition.py -v
      python3 formal/pon-nakamoto-v1/test_authenticated_state_archive_oracle.py -v
      python3 formal/pon-nakamoto-v1/authenticated_state_archive_oracle.py "$TRNM_AUTHENTICATED_STATE_VECTORS" "$trnm_model_receipt_root/authenticated-state/native.sqlite" --output "$trnm_model_receipt_root/authenticated-state/oracle.json"
      python3 formal/pon-nakamoto-v1/test_native_authenticated_storage_oracle.py -v
      python3 formal/pon-nakamoto-v1/native_authenticated_storage_oracle.py "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/native.json" "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/native.sqlite" --output "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/oracle.json"
      python3 formal/pon-nakamoto-v1/native_authenticated_storage_oracle.py "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/native.json" "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/native.sqlite" --migration-source "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/source.sqlite" --output "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/oracle.json"
      python3 formal/pon-nakamoto-v1/test_account_multiproof_oracle.py -v
      python3 formal/pon-nakamoto-v1/account_multiproof_oracle.py "$TRNM_ACCOUNT_MULTIPROOF_VECTORS" --output "$trnm_model_receipt_root/account-multiproof/oracle.json"
      python3 formal/pon-nakamoto-v1/test_obligation_range_oracle.py -v
      python3 formal/pon-nakamoto-v1/obligation_range_oracle.py "$TRNM_OBLIGATION_RANGE_VECTORS" --output "$trnm_model_receipt_root/obligation-range/oracle.json"
    )
'''
NATIVE_RELEASE_BLOCK = '''    (
      trnm_native_receipt_root="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}"
      mkdir -p "$trnm_native_receipt_root"
      test ! -e "$trnm_native_receipt_root/native-capacity-release.log"
      test ! -L "$trnm_native_receipt_root/native-capacity-release.log"
      cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib account_archive_prototype::native_store::batch_tests::native_authenticated_full_capacity_refund_entry_and_pending_reorganization_recover -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-capacity-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-capacity-release.log" --test account_archive_prototype::native_store::batch_tests::native_authenticated_full_capacity_refund_entry_and_pending_reorganization_recover
''' + NATIVE_GROWTH_RELEASE_BLOCK + NATIVE_GROWTH_V2_RELEASE_BLOCK + '''\
      test ! -e "$trnm_native_receipt_root/native-account-verification-cost"
      test ! -L "$trnm_native_receipt_root/native-account-verification-cost"
      test ! -e "$trnm_native_receipt_root/native-account-verification-cost.log"
      test ! -L "$trnm_native_receipt_root/native-account-verification-cost.log"
      TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY="$trnm_native_receipt_root/native-account-verification-cost" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib account_archive_prototype::native_primitive_tests::native_complete_account_verification_cost -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-account-verification-cost.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-account-verification-cost.log" --test account_archive_prototype::native_primitive_tests::native_complete_account_verification_cost
    )
'''

# Root structure controls run before the remaining repository readers. Freeze the
# prefix so a surrounding shell condition cannot silently skip even the models.
ROOT_RECOVERY_STRUCTURE_BLOCK = """    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_root_recovery_policy_v1.py' -v
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_effect_readback_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_journal_cleanup.py -v
    python3 scripts/ci/test_pq_root_dependency_register.py
    python3 scripts/ci/pq_root_dependency_register.py
    python3 scripts/ci/test_run_pq_root_native_v3.py
    python3 scripts/ci/test_pq_root_custody_review_v1.py
    python3 scripts/ci/pq_root_custody_review_v1.py
    python3 scripts/ci/test_pq_root_custody_review_v2.py
    python3 scripts/ci/pq_root_custody_review_v2.py
    python3 scripts/ci/test_pq_root_migration_review_v1.py
    python3 scripts/ci/pq_root_migration_review_v1.py
    python3 scripts/ci/test_run_pq_root_continuation_v4.py
    python3 scripts/ci/test_run_pq_root_witness_v5.py
    python3 scripts/ci/test_ci_observation_process.py
    python3 scripts/ci/test_authenticated_suite_count.py
"""
ROOT_RECOVERY_TRUTH_PREFIX = CREDIT_MODEL_PREFIX + '''    python3 scripts/ci/test_project_boundary.py
    # Immutable dependency inspection keeps all native and production claims false.
    python3 scripts/ci/test_cross_repo_candidate.py -v
    # Synthetic launcher/cache reader controls do not execute or qualify SQLite.
    python3 scripts/ci/test_sqlite_build_requalification.py -v
    # Synthetic acquisition controls retain the current ready and absolute-deadline contract.
    python3 scripts/ci/test_llm_cell_acquisition.py -v
    # Explicit synthetic WAN accounting retains all external qualification flags false.
    python3 scripts/ci/test_pon_wan_evidence.py -v
    python3 scripts/ci/test_pon_decentralization_audit.py -v
    python3 scripts/ci/test_pon_wan_control_domains.py -v
    python3 scripts/ci/test_pq_lifetime_budget.py
    python3 scripts/ci/test_pq_lifetime_current_v2.py
    python3 scripts/ci/pq_lifetime_current_v2.py
    python3 scripts/ci/test_pq_authority_effect_register.py
    python3 scripts/ci/pq_authority_effect_register.py
''' + ROOT_RECOVERY_STRUCTURE_BLOCK
# Direct file execution makes a missing suite a hard failure.
# These entries have no skip or backend fallback.
ROOT_RECOVERY_NATIVE_BLOCK = '''    # Execute root components before the retained Host/control gate.
    # Its failure still vetoes this lane; original commands keep their order.
    # Missing pinned providers fail these mandatory native suites.
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_native_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_effect_readback_native_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_journal_native_v2.py -v
    python3 scripts/ci/run_pq_root_native_v3.py
    python3 scripts/ci/run_pq_root_continuation_v4.py
    python3 scripts/ci/run_pq_root_witness_v5.py
'''
ROOT_RECOVERY_TEST_FILES = (
    'formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_v2.py',
    'formal/pon-nakamoto-v1/test_pq_root_effect_readback_v2.py',
    'formal/pon-nakamoto-v1/test_pq_root_journal_cleanup.py',
    'formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_native_v2.py',
    'formal/pon-nakamoto-v1/test_pq_root_effect_readback_native_v2.py',
    'formal/pon-nakamoto-v1/test_pq_root_recovery_journal_native_v2.py',
    'scripts/ci/run_pq_root_native_v3.py',
    'scripts/ci/test_run_pq_root_native_v3.py',
    'scripts/ci/test_pq_root_dependency_register.py',
    'scripts/ci/run_pq_root_continuation_v4.py',
    'scripts/ci/test_run_pq_root_continuation_v4.py',
    'scripts/ci/run_pq_root_witness_v5.py',
    'scripts/ci/test_run_pq_root_witness_v5.py',
    'scripts/ci/ci_observation.py',
    'scripts/ci/test_ci_observation_process.py',
    'formal/pon-nakamoto-v1/bounded_process.py',
    'scripts/ci/test_authenticated_suite_count.py',
    'scripts/ci/test_pq_root_custody_review_v1.py',
    'scripts/ci/pq_root_custody_review_v1.py',
    'scripts/ci/test_pq_root_custody_review_v2.py',
    'scripts/ci/pq_root_custody_review_v2.py',
    'scripts/ci/test_pq_root_migration_review_v1.py',
    'scripts/ci/pq_root_migration_review_v1.py',
    'trillionnium/crates/trnm-pon-node/tests/recovery_floor_v4_native.rs',
    'trillionnium/crates/trnm-pon-node/tests/root_witness_v5_native.rs',
    'trillionnium/crates/trnm-pon-node/tests/root_witness_v5_durable_native.rs',
    'trillionnium/crates/trnm-pon-node/tests/root_effect_readback_v4_native.rs',
    'trillionnium/crates/trnm-pon-node/tests/root_budget_v4_native.rs',
    'trillionnium/crates/trnm-crypto-primitives/tests/pq_root_v3_native.rs',
    'trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3/tests.rs',
    'trillionnium/crates/trnm-release-bundle/src/root_recovery_v3_tests.rs',
    'trillionnium/crates/trnm-pon-node/tests/root_recovery_v3_native.rs',
)

# Freeze the complete straight-line lane independently of the file being checked.
# Presence/count checks alone also match commands skipped or swallowed by shell
# control flow. Keep their specific diagnostics before the full-lane comparison.
PQ_MIGRATION_CONFORMANCE_PREFIX = '''    # Actual offline signatures/SQLite and public fixture arithmetic only.
    # These checks grant no historical ownership, seed-proof or cutover authority.
    PYTHONWARNINGS=error::ResourceWarning python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_account_migration.py' -v
    PYTHONWARNINGS=error::ResourceWarning python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_migration_journal_owner.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_seed_relation_vectors_v1.py' -v
'''
PROTOCOL_CONTRACT_BLOCK = PQ_MIGRATION_CONFORMANCE_PREFIX + ROOT_RECOVERY_NATIVE_BLOCK + '''    python3 scripts/ci/run_from_zero_host.py -- python3 scripts/ci/run_from_zero_native.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/from-zero-native"
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pon_w1_lifecycle_cost_v4
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives -p trnm-checkpoint-types -p trnm-verification-profiles --all-targets --all-features
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-protocol --all-targets --all-features
    cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-protocol -p trnm-crypto-primitives -p trnm-mvcc-fee --examples
    TRNM_CONTINUITY_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_vectors")" python3 formal/pon-nakamoto-v1/test_continuity.py -v
    TRNM_CONTINUITY_TRANSITIONS_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_transition_vectors")" python3 formal/pon-nakamoto-v1/test_continuity_transitions.py -v
    TRNM_PAIRED_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_paired_io")" TRNM_PAIRED_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/paired-work" python3 formal/pon-nakamoto-v1/test_paired_work.py -v
    TRNM_ZERO_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" TRNM_ZERO_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/zero-work" python3 formal/pon-nakamoto-v1/test_zero_work.py -v
    MU1_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" MU1_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/mandatory_units_tests.py -v
    WLC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" WLC_NATIVE_PQ="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" python3 formal/pon-nakamoto-v1/work_lifecycle_tests.py -v
    python3 formal/pon-nakamoto-v1/work_lifecycle_observe.py --native-work "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" --native-pq "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/work-lifecycle"
    LQC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" LQC_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/lifecycle_query_evidence.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/lifecycle-query"
    TRNM_GROUPED_NATIVE="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_routed_int257_grouped")" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_grouped*.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fresh_work_query_floor_v0.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fresh_work_resource_transfer_v0.py' -v
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-transport proof_admission --all-targets
    python3 formal/pon-nakamoto-v1/test_contracts.py
    python3 formal/pon-nakamoto-v1/test_invariants.py
    cargo fetch --locked --manifest-path trillionnium/Cargo.toml
    cargo build --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --bins --examples
    python3 formal/pon-nakamoto-v1/test_account_archive_oracle.py -v
    python3 scripts/ci/run_account_archive_conformance.py
    python3 formal/pon-nakamoto-v1/test_account_execution_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_state_witness_oracle.py -v
    python3 scripts/ci/run_account_execution_conformance.py
    python3 -B formal/pon-nakamoto-v1/test_gsc2_native_readback_synthetic.py --source-root "$(pwd -P)"
    TRNM_NATIVE_OWNER_OBSERVATION="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_observation_v1")" TRNM_NATIVE_OWNER_RECORD_DIR="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge" python3 formal/pon-nakamoto-v1/test_native_owner_score_bridge.py -v
    python3 formal/pon-nakamoto-v1/certificate_observability_evidence.py --native-owner-json "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/native.json" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/observability.json"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_owner_journal
    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_journal_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal"
    NATIVE_OWNER_JOURNAL_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_owner_journal.py' -v
    python3 formal/pon-nakamoto-v1/native_owner_journal.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/checked.json"
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'certificate_composition_tests.py' -v
    python3 formal/pon-nakamoto-v1/certificate_composition_evidence.py --native-run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output-dir "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/certificate-composition"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_risk_ledger
    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_risk_ledger_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger"
    NATIVE_RISK_LEDGER_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_risk_ledger.py' -v
    python3 formal/pon-nakamoto-v1/native_risk_ledger.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/checked.json"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test qualified_tasks --test protected_ingress --test task_lifecycle --test task_lifecycle_v3 --test task_lifecycle_v4 --test public_evaluation --test public_intake_v2 --test public_cli --test local_mempool --test pool_mining --test public_pool_v3 --test public_pool_cli --test public_v3_observer --test pinned_peer_polling --test ancestry_long_sync --test distributed_roles --test cell_native_v1 --test grouped_fresh_admission_v0 --test grouped_verification_authority_v0
    TRNM_DISTRIBUTED_TEST_BINARY="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/distributed_pipeline" TRNM_DISTRIBUTED_TEST_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/distributed-conformance-$$" cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test distributed_roles -- --ignored --test-threads=1
    python3 scripts/run_public_v3_service_campaign.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/public-v3-service"
    python3 scripts/test_llm_runtime_pilot.py
    python3 scripts/test_llm_parent_material.py
    python3 scripts/test_llm_runtime_parent_step.py
    python3 scripts/test_llm_runtime_rss_owner.py
    python3 scripts/test_llm_runtime_exit_observation.py
    python3 scripts/test_llm_runtime_stop.py
    python3 scripts/test_llm_inherited_runtime.py
    python3 scripts/test_llm_neural_read_worker.py
    python3 scripts/test_llm_runtime_parent_step_v2.py
    python3 scripts/test_llm_runtime_parent_step_task_v2.py
    python3 scripts/test_llm_python_runtime_contract.py
    python3 formal/pon-nakamoto-v1/test_reward_budget_oracle.py
    python3 formal/pon-nakamoto-v1/test_demand_evidence.py -v
    python3 formal/pon-nakamoto-v1/test_upgrade_policy.py -v
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test no_gain_fees --test funded_service_contract --test native_demand_evidence --test native_task_operation_v2 --test native_active_anchor --all-features -- --test-threads=1
    python3 formal/pon-nakamoto-v1/test_model_attribution.py
    python3 formal/pon-nakamoto-v1/test_model_evolution_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_model_task_windows_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_work_utility.py
    python3 formal/pon-nakamoto-v1/test_four_propositions_v1.py -v
    python3 formal/pon-nakamoto-v1/test_four_propositions_w1_v2.py -v
    python3 formal/pon-nakamoto-v1/test_w1_execution_receipt_bridge_v1.py -v
    python3 formal/pon-nakamoto-v1/test_shared_cell_operator_v1.py
    python3 scripts/ci/test_shared_material_cost_v2.py
    python3 scripts/ci/test_shared_material_security_v1.py
    python3 scripts/ci/test_shared_material_campaign_v2.py
    python3 formal/pon-nakamoto-v1/test_public_evaluation_lifecycle.py
    python3 formal/pon-nakamoto-v1/test_llm_adapter_contract.py
    python3 formal/pon-nakamoto-v1/test_model_acceptance.py
    python3 formal/pon-nakamoto-v1/test_model_window_history.py -v
    python3 formal/pon-nakamoto-v1/test_native_evaluation_quorum_oracle.py -v
    python3 formal/pon-nakamoto-v1/native_evaluation_quorum_oracle.py
    "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuous_pipeline" "${RUNNER_TEMP:-/tmp}/trnm-pipeline-smoke-$$" 2 4 0 growth protected
    python3 formal/pon-nakamoto-v1/test_evaluation_round.py
    python3 formal/pon-nakamoto-v1/test_evaluation.py
    python3 formal/pon-nakamoto-v1/test_evaluation_bundle.py
    python3 formal/pon-nakamoto-v1/test_artifacts.py
    python3 formal/pon-nakamoto-v1/test_inference_receipt.py
    python3 formal/pon-nakamoto-v1/test_bounded_process.py
    python3 formal/pon-nakamoto-v1/test_kernel_process.py
    python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    python3 formal/pon-nakamoto-v1/test_native_session.py
    python3 formal/pon-nakamoto-v1/test_work_precheck.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_contracts.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_invariants.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_EXECUTOR="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    python3 formal/pon-nakamoto-v1/test_model_contract.py
    python3 formal/pon-nakamoto-v1/test_useful_cell_numeric_v1.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v1.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_execution_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v2_adversarial.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_source_guard_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_multimodal_execution_v3.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_multimodal_relation_v3.py -v
    python3 formal/pon-nakamoto-v1/test_lifecycle_cost_v1.py -v
    python3 formal/pon-nakamoto-v1/test_cell_lottery_cost_audit_v1.py -v
    python3 formal/pon-nakamoto-v1/test_service_work_settlement_v1.py -v
    python3 formal/pon-nakamoto-v1/test_work_backend.py
    python3 formal/pon-nakamoto-v1/test_strict_signature.py
    TRNM_NATIVE_MODE=release python3 formal/pon-nakamoto-v1/test_native_execution.py
    TRNM_NATIVE_EXECUTOR="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_contracts.py
    TRNM_NATIVE_MODE=release python3 formal/pon-nakamoto-v1/test_interop.py
    TRNM_NATIVE_MODE=release python3 scripts/ci/test_pon_accepted_block.py
    cargo build --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --bin trnm-cell
    trnm_cell_handoff_binary="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/trnm-cell")"
    test -x "$trnm_cell_handoff_binary"
    TRNM_CELL_BIN="$trnm_cell_handoff_binary" python3 scripts/ci/test_llm_cell_host_handoff.py -v
'''


PQ_RELEASE_WORKFLOW = '.github/workflows/pon-pq-system-continuation.yml'
PQ_RELEASE_MANIFEST = 'config/pon/pq-release-authority-required-tests-v2.json'
PQ_RELEASE_SCOPE = 'release-authority-initial-root-quorum-and-cch1-content-binding-unix-only'
# These are non-wire review pins for the complete, ordered names in each group.
# The original 37, initial-root 6 and quorum 9 remain unchanged; additions require
# an explicit manifest, registry, execution and contract review together.
PQ_RELEASE_GROUPS = {
    'original_release': (37, '41cdd3c0853db168ed869b10ce7579a48fde01d5053b08b7c658d315adbd0cc1'),
    'initial_root_material': (6, 'fc24ff07491d3a6a7fe8712e60ea148796e545ac624e3b3612699c6bc96289bb'),
    'quorum_preflight': (9, '1918b83edb3d238de38bdeac97a0ebc5a313c06a08c11abafcbcc66d233c83d5'),
    'cch1_content_binding': (3, '65079b3c8b33bc2df5850645bcb4c50d551b6050131c208d7601d1fdde9cc2aa'),
}
PQ_ROOT_HARNESS_FILES = (
    'formal/pon-nakamoto-v1/pq_root_quorum_research.py',
    'formal/pon-nakamoto-v1/test_pq_root_quorum_research.py',
)
PQ_ROOT_HARNESS_NAMES_SHA256 = '17ed290cc8ad7b988f012f4cd9119c4197ff8ac3d82c1f655525eb09ae27cac5'
PQ_RELEASE_JOB_HEADER = r'''    name: ML-DSA independent C implementation (${{ matrix.runner }}, ${{ matrix.source }})
    strategy:
      fail-fast: false
      matrix:
        runner: [ubuntu-24.04, ubuntu-24.04-arm]
        source: [head, prospective-merge]
    runs-on: ${{ matrix.runner }}
    timeout-minutes: 25
    defaults:
      run:
        working-directory: chain
    env:
      CARGO_BUILD_JOBS: "2"
      CARGO_INCREMENTAL: "0"
      PYTHONDONTWRITEBYTECODE: "1"
      SOURCE_KIND: ${{ matrix.source }}
      EXPECTED_HEAD: ${{ github.event.pull_request.head.sha }}
      EXPECTED_BASE: ${{ github.event.pull_request.base.sha }}
      EXPECTED_TESTED: ${{ matrix.source == 'head' && github.event.pull_request.head.sha || github.sha }}
    steps:
'''
# Preserve the actual source-recorded execution and refusal sequence, not a
# matching command hidden in comments or conditional shell flow.
PQ_CELL_CURRENT_API_STEP = r'''      - name: Run independent primitives on the exact candidate
        shell: bash
        run: |
          set -euo pipefail
          out="$RUNNER_TEMP/mldsa-interoperability"
          mkdir "$out"
          export CARGO_TARGET_DIR="$RUNNER_TEMP/mldsa-rust-target"
          source_args=(--kind "$SOURCE_KIND" --candidate "$EXPECTED_HEAD" --tested "$EXPECTED_TESTED")
          if test "$SOURCE_KIND" = prospective-merge; then
            source_args+=(--base "$EXPECTED_BASE")
          fi
          bash scripts/project-preflight.sh --audit
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label independent-source-guard --output "$out" -- \
            python3 trillionnium/crates/trnm-crypto-primitives/tests/independent_backend/test_mldsa_native_source.py \
            --source "$GITHUB_WORKSPACE/upstream-mldsa"
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label oracle-build --output "$out" -- \
            cargo +1.95.0 build --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives --example pq_message_oracle
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label tap21-metadata --output "$out" -- \
            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives --test tuf_tap21
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label cell-current-authority --output "$out" -- \
            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability cell::pq
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label cell-current-api-reader-controls --output "$out" -- \
            python3 -m unittest discover -s scripts/ci -p test_ci_contract.py -k CellCurrentApiReadbackTests -v
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label cell-current-api --output "$out" -- \
            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --doc cell::pq -- --show-output --test-threads=1
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label cell-current-api-readback --output "$out" -- \
            python3 scripts/ci/check_cell_current_api_readback.py "$out/cell-current-api.log" trillionnium/crates/trnm-data-availability/src/cell/pq.rs
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label recovery-release-components --output "$out" -- \
            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-checkpoint-store -p trnm-release-bundle --all-targets --no-fail-fast -- --test-threads=1
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label independent-c --output "$out" -- \
            python3 trillionnium/crates/trnm-crypto-primitives/tests/independent_backend/mldsa_native_differential.py \
            --source "$GITHUB_WORKSPACE/upstream-mldsa" \
            --chain-oracle "$CARGO_TARGET_DIR/debug/examples/pq_message_oracle" \
            --wycheproof trillionnium/crates/trnm-crypto-primitives/tests/fixtures/wycheproof/mldsa_65_verify_test.json \
            --build-dir "$out/c-build" --report "$out/differential.json"
'''
PQ_RELEASE_AUTHORITY_STEP = r'''      - name: Require all release authority and CCH1 controls from the complete Unix registry
        shell: bash
        run: |
          set -euo pipefail
          out="$RUNNER_TEMP/mldsa-interoperability"
          test -d "$out"
          export CARGO_TARGET_DIR="$RUNNER_TEMP/mldsa-rust-target"
          source_args=(--kind "$SOURCE_KIND" --candidate "$EXPECTED_HEAD" --tested "$EXPECTED_TESTED")
          if test "$SOURCE_KIND" = prospective-merge; then
            source_args+=(--base "$EXPECTED_BASE")
          fi
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label initial-root-release-registry --output "$out" -- \
            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-release-bundle --lib -- --list
          python3 - config/pon/pq-release-authority-required-tests-v2.json "$out" <<'PY'
          import json
          import re
          import sys
          from pathlib import Path

          manifest = json.loads(Path(sys.argv[1]).read_text())
          counts = {"original_release": 37, "initial_root_material": 6,
                    "quorum_preflight": 9, "cch1_content_binding": 3, "complete_release": 55}
          if (not isinstance(manifest, dict)
                  or manifest.get("schema") != "trnm-pq-release-authority-required-tests-v2"
                  or manifest.get("package") != "trnm-release-bundle"
                  or manifest.get("harness") != "lib"
                  or manifest.get("platform_scope") != "unix"
                  or manifest.get("scope") != "release-authority-initial-root-quorum-and-cch1-content-binding-unix-only"
                  or not isinstance(manifest.get("expected_controls"), dict)
                  or manifest["expected_controls"] != counts
                  or any(type(value) is not int for value in manifest["expected_controls"].values())
                  or any(manifest.get(key) is not False for key in (
                      "authorization_results_cached", "signature_results_cached", "performance_qualified",
                      "production_activation", "consensus_authority", "whole_chain_quantum_security_qualified"))):
              raise SystemExit("release-authority required-control manifest invalid")
          sets = {}
          for key, count in counts.items():
              names = manifest.get(key + "_tests")
              if (not isinstance(names, list) or len(names) != count
                      or any(not isinstance(name, str) or not re.fullmatch(
                          r"[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*", name) for name in names)
                      or len(set(names)) != count):
                  raise SystemExit("release-authority required-control names invalid")
              sets[key] = set(names)
          groups = ("original_release", "initial_root_material", "quorum_preflight", "cch1_content_binding")
          if (any(sets[left] & sets[right] for index, left in enumerate(groups)
                  for right in groups[index + 1:])
                  or sets["complete_release"] != set().union(*(sets[group] for group in groups))):
              raise SystemExit("release-authority required-control partition invalid")
          root = Path(sys.argv[2])
          log = (root / "initial-root-release-registry.log").read_text()
          names = re.findall(r"^([A-Za-z0-9_:]+): test$", log, re.M)
          summaries = re.findall(r"^([0-9]+) tests, ([0-9]+) benchmarks$", log, re.M)
          if (len(names) != 55 or len(set(names)) != 55 or set(names) != sets["complete_release"]
                  or summaries != [("55", "0")]):
              raise SystemExit("release-authority actual binary registry differs from the complete required Unix 55")
          prefixes = {"original_release": "original-release", "initial_root_material": "initial-root",
                      "quorum_preflight": "quorum-preflight", "cch1_content_binding": "cch1-content-binding"}
          (root / "release-authority-required.tsv").write_text("".join(
              f"{prefixes[group]}-{index:02d}\t{name}\n"
              for group in groups for index, name in enumerate(manifest[group + "_tests"])))
          print(json.dumps({"scope": "registry-presence-only", "required_controls": counts,
                            "production_activation": False}, sort_keys=True))
          PY
          failed=0
          while IFS=$'\t' read -r label selector; do
            if ! python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label "$label" --output "$out" -- \
              cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-release-bundle --lib "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$out/$label.log" --test "$selector" > "$out/$label-execution.json"; then
              failed=1
            fi
          done < "$out/release-authority-required.tsv"
          test "$failed" = 0
'''
PQ_ROOT_HARNESS_STEP = r'''      - name: Run root-quorum codec and policy test doubles without native crypto claims
        shell: bash
        run: |
          set -euo pipefail
          out="$RUNNER_TEMP/mldsa-interoperability"
          test -d "$out"
          source_args=(--kind "$SOURCE_KIND" --candidate "$EXPECTED_HEAD" --tested "$EXPECTED_TESTED")
          if test "$SOURCE_KIND" = prospective-merge; then
            source_args+=(--base "$EXPECTED_BASE")
          fi
          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label root-quorum-harness --output "$out" -- \
            python3 -B formal/pon-nakamoto-v1/test_pq_root_quorum_research.py -v
          python3 - "$out/root-quorum-harness.log" > "$out/root-quorum-harness-execution.json" <<'PY'
          import hashlib
          import json
          import re
          import sys
          from pathlib import Path

          text = Path(sys.argv[1]).read_text()
          rows = re.findall(r"^(test_[A-Za-z0-9_]+) \(__main__\.RootQuorumResearchTests\.([A-Za-z0-9_]+)\) \.\.\. (.*)$", text, re.M)
          names = [row[0] for row in rows]
          digest = hashlib.sha256(("\n".join(sorted(names)) + "\n").encode()).hexdigest()
          summaries = re.findall(r"^Ran ([0-9]+) tests? in [0-9]+(?:\.[0-9]+)?s$", text, re.M)
          outcomes = re.findall(r"^(?:OK(?: \(.*\))?|FAILED(?: \(.*\))?)$", text, re.M)
          if (len(rows) != 18 or len(set(names)) != 18
                  or any(name != method or outcome != "ok" for name, method, outcome in rows)
                  or digest != "17ed290cc8ad7b988f012f4cd9119c4197ff8ac3d82c1f655525eb09ae27cac5"
                  or summaries != ["18"] or outcomes != ["OK"]):
              raise SystemExit("root-quorum harness requires all 18 exact codec/policy test doubles")
          print(json.dumps({"result": "PASS", "executed_tests": 18,
                            "scope": "python-codec-policy-test-doubles-only",
                            "native_crypto_observed": False, "production_activation": False}, sort_keys=True))
          PY
'''
PQ_RELEASE_REGRESSION_COMMAND = '          python3 scripts/ci/record_pq_native_command.py "${source_args[@]}" --label recovery-release-components --output "$out" -- \\\n            cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-checkpoint-store -p trnm-release-bundle --all-targets --no-fail-fast -- --test-threads=1\n'


# Required post-win controls retain one literal executable lane and one actual
# saved-receipt verifier step. These source guards do not qualify a proof.
REPOSITORY_TRUTH_BLOCK = r'''    bash scripts/project-preflight.sh --audit
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_envelope_contract.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_normalized_search_cost.py' -v
    python3 scripts/ci/test_project_boundary.py
    # Immutable dependency inspection keeps all native and production claims false.
    python3 scripts/ci/test_cross_repo_candidate.py -v
    # Synthetic launcher/cache reader controls do not execute or qualify SQLite.
    python3 scripts/ci/test_sqlite_build_requalification.py -v
    # Synthetic acquisition controls retain the current ready and absolute-deadline contract.
    python3 scripts/ci/test_llm_cell_acquisition.py -v
    # Explicit synthetic WAN accounting retains all external qualification flags false.
    python3 scripts/ci/test_pon_wan_evidence.py -v
    python3 scripts/ci/test_pon_decentralization_audit.py -v
    python3 scripts/ci/test_pon_wan_control_domains.py -v
    # A passing HOLD check does not certify whole-chain PQ or PQ-128.
    python3 scripts/ci/test_pq_lifetime_budget.py
    python3 scripts/ci/test_pq_lifetime_current_v2.py
    python3 scripts/ci/pq_lifetime_current_v2.py
    python3 scripts/ci/test_pq_authority_effect_register.py
    python3 scripts/ci/pq_authority_effect_register.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_root_recovery_policy_v1.py' -v
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_effect_readback_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_journal_cleanup.py -v
    python3 scripts/ci/test_pq_root_dependency_register.py
    python3 scripts/ci/pq_root_dependency_register.py
    python3 scripts/ci/test_run_pq_root_native_v3.py
    python3 scripts/ci/test_pq_root_custody_review_v1.py
    python3 scripts/ci/pq_root_custody_review_v1.py
    python3 scripts/ci/test_pq_root_custody_review_v2.py
    python3 scripts/ci/pq_root_custody_review_v2.py
    python3 scripts/ci/test_pq_root_migration_review_v1.py
    python3 scripts/ci/pq_root_migration_review_v1.py
    python3 scripts/ci/test_run_pq_root_continuation_v4.py
    python3 scripts/ci/test_run_pq_root_witness_v5.py
    python3 scripts/ci/test_ci_observation_process.py
    python3 scripts/ci/test_authenticated_suite_count.py
    python3 scripts/ci/test_pq_chain_claim_guard.py
    # Current selected-source mapping retains the historical V1 refusal and all HOLD flags.
    python3 scripts/ci/test_w1_qrom_current_implementation_audit.py
    python3 scripts/w1_qrom_current_implementation_audit.py
    python3 scripts/ci/test_w1_upstream_security.py
    python3 scripts/ci/w1_upstream_security.py
    python3 scripts/ci/test_pq_proof_profile_binding.py
    python3 scripts/ci/pq_proof_profile_binding.py
    python3 scripts/ci/test_w1_qrom_current_ci.py
    # Exact field/source correspondence does not discharge STARK/QROM obligations.
    python3 scripts/ci/test_w1_stark_field_certificates.py
    python3 scripts/w1_stark_field_certificates.py
    python3 scripts/ci/test_w1_stark_route_audit.py
    python3 scripts/w1_stark_route_audit.py
    # Conditional iid counting does not establish the actual transcript distribution.
    python3 scripts/ci/test_w1_fri_ideal_sampler.py
    python3 scripts/w1_fri_query_replay.py --ideal-sampler-law
    # Current lifetime source observation is separate from historical positive replay.
    python3 scripts/ci/test_w1_lifetime_current_observation.py
    python3 scripts/w1_lifetime_current_observation.py
    python3 scripts/ci/test_w1_qrom_closure_current_controls.py
    python3 -m unittest discover -s scripts/ci -p 'test_pq_authority_surface_scan.py' -v
    python3 scripts/ci/pq_authority_surface_scan.py --summary-only
    python3 scripts/ci/test_hash_use_contract.py
    python3 scripts/ci/hash_use_contract.py
    python3 -m unittest discover -s scripts/ci -p 'test_pq_external_rollback_oracle.py' -v
    python3 -m unittest discover -s scripts/ci -p 'test_pq_quantum_daa_scenarios.py' -v
    # Public-input framing only: no seed proof or signature qualification.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_seed_recovery_v1.py' -v

    # Conditional resource/event models retain unknown W1 hardware and protocol gates.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_work_scale_contract.py' -v
    python3 scripts/ci/check_current_probability_joint.py fixed-tests
    python3 scripts/ci/test_current_probability_joint.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_feasibility.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential_independent.py' -v
    python3 scripts/ci/check_current_probability_joint.py fixed-check
    python3 formal/pon-nakamoto-v1/fixed_probability_reuse_probe.py --check
    python3 formal/pon-nakamoto-v1/stateful_tail.py
    python3 formal/pon-nakamoto-v1/test_stateful_tail_snapshot.py -v
    python3 formal/pon-nakamoto-v1/residual_grover.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_fork_witness.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_execution_certificate.py' -v
    python3 formal/pon-nakamoto-v1/mandatory_units_tests.py ContextContractTests QueryCertificateTests -v
    python3 formal/pon-nakamoto-v1/certificate_observability_tests.py -v
    python3 formal/pon-nakamoto-v1/lifecycle_query_tests.py -v
    python3 formal/pon-nakamoto-v1/finite_joint_state_tests.py -v
    python3 formal/pon-nakamoto-v1/test_joint_consensus_boundaries.py -v
    python3 scripts/ci/check_current_probability_joint.py joint-check
    python3 scripts/ci/check_current_probability_joint.py joint-tests
    python3 formal/pon-nakamoto-v1/test_dynamic_participation_v1.py
    python3 formal/pon-nakamoto-v1/test_joint_production_tail_v1.py
    python3 formal/pon-nakamoto-v1/test_joint_lifetime_service_v1.py
    python3 formal/pon-nakamoto-v1/certificate_event_coverage_tests.py -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_oracle_resources.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_network_sim.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_probability_sampling.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_joint_resource_competition_campaign.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_candidate_check_clock.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_adversarial_search.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_posterior_policy.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_resource_clock.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_oracle.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_marked_domain.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_restricted_oracle.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fast_daa_reference_component.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_parallel_variable_ohie.py' -v
    # Finite ordering and report consistency do not qualify a successor protocol.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_ghostdag_order_reference.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1/experiments -p 'test_architecture_compare.py' -v
    python3 scripts/ci/pq_chain_claim_guard.py
    python3 scripts/ci/check_repository.py
    python3 scripts/refresh_distributed_source_inventory.py --check
    python3 scripts/ci/test_repository.py
    python3 scripts/ci/test_invariants_registry.py
    python3 scripts/ci/test_responsibility_evidence.py
    python3 scripts/ci/test_applicability.py
    python3 scripts/test_dev_attempt_original_controls.py
    python3 scripts/test_dev_runtime_artifact_original_races.py
    python3 scripts/test_dev_paired_performance_fresh.py
    python3 scripts/test_dev_loop_identity_fresh.py
    python3 scripts/test_dev_frozen_evaluation_identity_fresh.py
    python3 scripts/test_dev_circuit_private_receipt.py
    python3 scripts/test_dev_hepta_head_owned_fresh.py
    python3 scripts/test_pft_raw_statistics_readback.py
    python3 scripts/ci/test_ci_contract.py
    python3 scripts/ci/test_ci_execution.py
    python3 scripts/ci/test_capture_chain_hepta_identity.py
    python3 scripts/ci/test_chain_hepta_qualification.py
    python3 scripts/ci/test_chain_system_security.py
    python3 scripts/ci/test_chain_hepta_command_binding.py
    python3 scripts/test_cell_learning_business_economics.py
    python3 scripts/test_cell_learning_business_join.py
    python3 scripts/test_cell_learning_training_no_update_join.py
    python3 scripts/ci/test_pon_daa_head_binding.py
    python3 -B scripts/ci/test_llm_hosted_once.py
    "${TRNM_RUNTIME_RELEASE_PYTHON:-python3}" scripts/test_llm_runtime_release.py
    python3 scripts/ci/test_replay_pinned_native.py
    python3 scripts/ci/test_cross_arch_cost.py
    python3 scripts/ci/test_zero_locality_cost.py
    python3 scripts/ci/test_zero_paired_cost.py
    python3 scripts/ci/test_one_zero_locality_cost.py
    python3 scripts/ci/test_maintenance_cost.py
    python3 scripts/ci/test_work_rejection_report.py
    python3 scripts/ci/test_six_workpackage_native_rosters.py
    python3 scripts/ci/test_w1_full_v2_disposition.py
    # Historical clocks and finite screening do not qualify a proof for block admission.
    python3 scripts/ci/test_pon_proof_latency.py
    python3 scripts/ci/test_w1_proof_latency_readback.py
    # Real signal/deadline controls and provider contracts do not generate a proof.
    (
      w1_contract_out="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/w1-postwin-contracts"
      test ! -e "$w1_contract_out"
      test ! -L "$w1_contract_out"
      mkdir -p "$(dirname "$w1_contract_out")"
      mkdir "$w1_contract_out"
      w1_contract_tmp="$(mktemp -d /dev/shm/trnm-w1-contract-XXXXXXXX)"
      trap 'rm -rf -- "$w1_contract_tmp"' EXIT
      export TMPDIR="$w1_contract_tmp"
      export PYTHONDONTWRITEBYTECODE=1
      python3 -m unittest discover -s scripts/ci -p test_w1_cancellation_handoff.py -v 2>&1 | tee "$w1_contract_out/cancellation-handoff.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_coordinator_contract.py -v 2>&1 | tee "$w1_contract_out/coordinator-contract.log"
      python3 -m unittest discover -s scripts -p test_kaggle_generation_contract_v2.py -v 2>&1 | tee "$w1_contract_out/provider-contract.log"
      python3 -m unittest discover -s scripts -p test_w1_generation_target_v2.py -v 2>&1 | tee "$w1_contract_out/generation-target.log"
      python3 -m unittest discover -s scripts -p test_w1_owner_cancellation_v1.py -v 2>&1 | tee "$w1_contract_out/owner-cancellation.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_kaggle_source_builder.py -v 2>&1 | tee "$w1_contract_out/source-builder.log"
      python3 -m unittest discover -s scripts -p test_w1_owned_generation_runtime_v2.py -v 2>&1 | tee "$w1_contract_out/owned-runtime-reader.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_kaggle_worker_contract.py -v 2>&1 | tee "$w1_contract_out/kaggle-worker-contract.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_postwin_identity.py -v 2>&1 | tee "$w1_contract_out/winner-identity.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_deployment_evidence_binding.py -v 2>&1 | tee "$w1_contract_out/deployment-evidence-binding.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_deployment_comparison_audit.py -v 2>&1 | tee "$w1_contract_out/deployment-comparison-audit.log"
      python3 scripts/test_w1_owned_process_collector_v1.py -v 2>&1 | tee "$w1_contract_out/owned-process-collector.log"
      python3 - "$w1_contract_out" <<'PY'
from pathlib import Path
import re, sys
root = Path(sys.argv[1])
expected = (("cancellation-handoff", 22), ("coordinator-contract", 20),
            ("provider-contract", 11), ("generation-target", 13), ("owner-cancellation", 8),
            ("source-builder", 8),
            ("owned-runtime-reader", 7), ("kaggle-worker-contract", 13), ("winner-identity", 4),
            ("deployment-evidence-binding", 12), ("deployment-comparison-audit", 20),
            ("owned-process-collector", 18))
for name, count in expected:
    text = (root / (name + ".log")).read_text()
    if (re.findall(r"^Ran ([0-9]+) tests in ", text, re.M) != [str(count)]
            or not re.search(r"^OK$", text, re.M) or "skipped=" in text):
        raise SystemExit(f"{name}: all {count} controls must execute without skips")
collector_expected = (
    "ClosedExecGateSignalControls.test_closed_unreleased_gate_defers_term_without_extending_original_kill_threshold",
    "ClosedExecGateSignalControls.test_released_root_or_unconfirmed_gate_keeps_original_term_cleanup",
    "CollectorControls.test_actual_cancel_after_original_deadline_keeps_original_terminal_priority",
    "CollectorControls.test_actual_cancel_before_deadline_keeps_priority_when_cleanup_crosses_it",
    "CollectorControls.test_actual_cancel_reaps_detached_ignoring_descendant",
    "CollectorControls.test_actual_collector_sigkill_is_unknown_even_after_guard_reaps_orphan",
    "CollectorControls.test_actual_double_fork_new_session_root_exits_before_descendants",
    "CollectorControls.test_actual_exec_closes_inherited_fd_and_rejects_direct_shebang",
    "CollectorControls.test_actual_generation_dispatch_worker_exec_chain_is_wrapped_without_status_theft",
    "CollectorControls.test_actual_internal_popen_status_and_external_sibling_are_preserved",
    "CollectorControls.test_actual_original_timeout_reaps_after_root_has_exited",
    "CollectorControls.test_actual_output_limit_is_bounded_and_fails_without_losing_root_status",
    "CollectorControls.test_actual_owner_lost_is_cleaned_without_treating_successful_root_as_success",
    "CollectorControls.test_actual_post_fork_identity_failure_reaps_gated_root_without_exec",
    "CollectorControls.test_actual_root_signal_is_not_translated_to_success",
    "CollectorControls.test_original_clock_gate_and_nonlinux_never_execute_payload",
    "CollectorControls.test_reader_strict_types_identity_clock_and_actual_terminal_binding",
    "CollectorControls.test_real_pidfd_rejects_wrong_birth_and_fifo_reads_do_not_block",
)
collector_text = (root / "owned-process-collector.log").read_text()
collector_observed = sorted(cls + "." + name for name, cls in re.findall(
    r"^(test_[A-Za-z0-9_]+) \(__main__\.([A-Za-z0-9_]+)\.\1\) \.\.\. ok$",
    collector_text, re.M))
if collector_observed != list(collector_expected):
    raise SystemExit("owned-process-collector: exact 18 named original/current controls required")
PY
    )
    python3 scripts/ci/test_pon_w1_preparation_strategy_reader_v4.py
    python3 scripts/ci/test_pon_w1_rank_batch_reader_v5.py
    python3 scripts/ci/test_run_w1_rank_batch_v5.py
    python3 scripts/ci/test_pon_w1_zero_paired_lazy_v1.py
    python3 scripts/ci/test_legacy_activation_tail_diagnostic.py
    python3 scripts/ci/test_run_legacy_reorg_root_abba.py
    python3 -B scripts/ci/test_w1_factorial_native_gate.py
    python3 -B scripts/ci/test_prepare_artifact_upload.py
    python3 -B scripts/ci/test_cell_storage_convergence_ci.py
    python3 -B scripts/ci/test_fresh_rejection_report.py
    # These in-memory counterexamples use unchanged retained inputs, not a new hardware observation.
    python3 scripts/ci/test_pon_w1_budget_readers.py --raw-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-p0-native-54
    python3 scripts/ci/test_pon_public_v3_phase_read.py
    python3 scripts/ci/test_pon_public_v3_policy_read.py
    python3 scripts/ci/test_pon_v3_cookie_cpu_study.py
    python3 scripts/ci/test_run_pon_w1_native_campaign.py
    python3 scripts/ci/test_read_validated_business_goodput.py
    python3 scripts/ci/test_read_failed_native_campaign_zip.py
    python3 scripts/ci/test_read_native_campaign_attempt.py
    python3 scripts/ci/test_pon_w1_cost_matrix_reader.py
    python3 scripts/ci/test_throughput_cost_coverage.py
    python3 scripts/ci/test_rust_source_tokens.py
    python3 scripts/ci/test_collected_unit_empty_v1.py
    python3 scripts/ci/test_collect_pinned_codeql_metadata_v1.py
    python3 scripts/ci/test_codeql_semantic_observations_v1.py
    python3 scripts/ci/test_pon_w1_reused_cost_reader_v3.py
    python3 scripts/ci/test_run_w1_reused_cost_v3.py
    python3 scripts/ci/test_w1_lifecycle_cost_v4.py
    python3 scripts/ci/test_llm_cell_handoff_deadline.py
    python3 scripts/test_llm_cell_release.py
    python3 scripts/ci/test_read_original_native_campaign.py \
      --artifact-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-pr327-original-campaign-39694587963 \
      --expected-manifest-sha256 12406cc156e57c130fa14af2b50b386031ec3640ce7f0234ed5bc9f0a700aac3 \
      --expected-head 9e705ccf75b7318dcc4bda4815956f58beb10e72 \
      --expected-tree 521ae87a28060d545979069b189eebbc74a71fd8 --retained-subset
    python3 scripts/ci/test_account_archive_conformance.py
    python3 scripts/ci/test_run_account_execution_conformance.py
    python3 scripts/ci/report_current_implementation.py --check
    python3 scripts/ci/test_work_cost_report.py
    # Retained source and arithmetic controls remain mandatory research-only gates.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_evidence_scope.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_native_bridge.py' -v
    python3 scripts/ci/test_w1_risc0_deep_event_audit.py
    python3 scripts/w1_risc0_deep_event_audit.py --repo-root .
    python3 scripts/ci/test_w1_p3_sampling_audit.py
    python3 scripts/w1_p3_sampling_audit.py
    python3 scripts/ci/test_pq_lifetime_composition.py
    python3 scripts/ci/pq_lifetime_composition.py
    python3 scripts/ci/test_pq_content_chain_review.py
    python3 scripts/ci/pq_content_chain_review.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fixed_success_query_frontier.py' -v
    python3 formal/pon-nakamoto-v1/fixed_success_query_frontier.py --check
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_cost_tail_transfer.py' -v
    python3 formal/pon-nakamoto-v1/cost_tail_transfer.py --check
    python3 formal/pon-nakamoto-v1/test_quantum_bernoulli_source_audit.py -v
    python3 scripts/ci/test_retained_research_ci.py
    python3 scripts/test_qualification_runtime.py
'''

# Independent literal for the existing external lane. A command inside a false
# branch or an errexit-suppressing shell condition is not an executed control.
EXTERNAL_EVIDENCE_CONTRACT_BLOCK = '''    python3 scripts/ci/prepare_evidence_sources.py
    python3 scripts/ci/test_evidence_sources.py
    python3 scripts/ci/check_repository.py
    python3 scripts/ci/test_repository.py EvidenceBoundaryTests
    python3 scripts/ci/check_pon_evidence.py
    python3 scripts/ci/test_pon_evidence.py
    python3 scripts/ci/check_invariant_evidence.py --historical
    python3 scripts/ci/test_invariant_evidence.py
    python3 scripts/ci/check_completion_evidence.py --historical
    python3 scripts/ci/test_completion_evidence.py
    python3 scripts/ci/check_evaluation_bundle_evidence.py --historical
    python3 scripts/ci/check_client_confirmation_evidence.py --historical
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-native-session-v1
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-native-node-v1
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-closed-round-v1
    python3 scripts/ci/check_public_readiness_evidence.py --historical --evidence evidence/pon-public-readiness-v1
    python3 scripts/ci/test_public_readiness_evidence.py
    python3 scripts/ci/check_native_node_supplements.py --historical
    python3 scripts/ci/test_native_node_supplements.py
    python3 scripts/ci/test_native_session_evidence.py
    python3 scripts/ci/test_client_confirmation_evidence.py
    python3 scripts/ci/test_evaluation_bundle_evidence.py
    python3 scripts/ci/report_module_evidence.py --format markdown
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-contract-authority-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-native-session-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-native-node-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-closed-round-v1/work-cost --historical
    python3 scripts/ci/check_four_priority_evidence.py
    python3 scripts/ci/test_four_priority_evidence.py
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-four-priority-audit-v1/work-cost --historical
'''


W1_POSTWIN_WORKFLOW_PREFIX = r'''name: PoN W1 transparent candidate observations
on:
  pull_request:
    paths:
      - formal/pon-nakamoto-v1/w1_hardened_verifier/**
      - formal/pon-nakamoto-v1/w1_v2_verifier/**
      - formal/pon-nakamoto-v1/w1_native_cost/**
      - formal/pon-nakamoto-v1/w1_zkvm/**
      - formal/pon-nakamoto-v1/experiments/w1_full_staged_run.py
      - formal/pon-nakamoto-v1/experiments/w1_stage_measure.py
      - formal/pon-nakamoto-v1/experiments/w1_local_payload.py
      - trillionnium/**
      - scripts/w1_transparent_compare.py
      - scripts/w1_profile_source_map.py
      - scripts/w1_security_budget.py
      - scripts/w1_v2_receipt_controls.py
      - scripts/run_w1_receiver.py
      - scripts/run_w1_postwin_proof.py
      - scripts/run_w1_deployment_comparison.py
      - scripts/audit_w1_deployment_comparison.py
      - scripts/build_w1_kaggle_source.py
      - scripts/kaggle_generation_contract_v2.py
      - scripts/test_kaggle_generation_contract_v2.py
      - scripts/w1_generation_target_v2.py
      - scripts/test_w1_generation_target_v2.py
      - scripts/w1_owner_cancellation_v1.py
      - scripts/test_w1_owner_cancellation_v1.py
      - scripts/w1_owned_generation_runtime_v2.py
      - scripts/test_w1_owned_generation_runtime_v2.py
      - scripts/w1_owned_process_collector_v1.py
      - scripts/test_w1_owned_process_collector_v1.py
      - evidence/pon-w1-full-v2-20261105/**
      - evidence/seven-gates-followup-20261108/research-ci-fix/transparent-bb-controls.tar.xz
      - evidence/pon-w1-fresh-runtime-20261107/**
      - evidence/pon-w1-backend-sdk-20261107/**
      - scripts/w1_kaggle_worker_template.py
      - scripts/ci/**
      - scripts/project-preflight.sh
      - evidence/pon-w1-complete-succinct-20261028/**
      - evidence/pon-w1-full-v2-20261105/**
      - evidence/seven-gates-followup-20261108/research-ci-fix/transparent-bb-controls.tar.xz
      - evidence/pon-w1-verifier-hardening-20261028/**
      - evidence/pon-w1-transparent-profile-20261104/**
      - evidence/pon-w1-stark-review-20261106/**
      - evidence/pon-w1-source-snapshot-20261106/**
      - evidence/pon-w1-statement-v2-20261105/**
      - evidence/pon-w1-qrom-budget-20261105/**
      - config/**
      - .cargo/**
      - rust-toolchain.toml
      - AGENTS.md
      - PROJECT_ID
      - PROJECT_BOUNDARY.json
      - .github/workflows/pon-w1-transparent-profile.yml
permissions:
  contents: read
concurrency:
  group: pon-w1-transparent-profile-${{ github.event.pull_request.number }}
  # Preserve failed and partial observations when a newer source arrives.
  cancel-in-progress: false
env:
  CI: "true"
  CARGO_INCREMENTAL: "0"
  CARGO_BUILD_JOBS: "2"
  RUST_TEST_THREADS: "1"
  CARGO_TERM_COLOR: never
  PYTHONDONTWRITEBYTECODE: "1"
jobs:
  transparent-profile:
    name: W1 transparent candidate (${{ matrix.source }}, x64)
    runs-on: ubuntu-24.04
    timeout-minutes: 60
    strategy:
      fail-fast: false
      matrix:
        source: [head, prospective-merge]
    env:
      SOURCE_KIND: ${{ matrix.source }}
      EXPECTED_SOURCE: ${{ matrix.source == 'head' && github.event.pull_request.head.sha || github.sha }}
      EXPECTED_HEAD: ${{ github.event.pull_request.head.sha }}
      EXPECTED_BASE: ${{ github.event.pull_request.base.sha }}
    steps:
'''

W1_POSTWIN_CRITICAL_STEPS = {
    "checkout": r'''      - name: Checkout exact candidate without persistent credentials
        id: checkout
        uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          ref: ${{ env.EXPECTED_SOURCE }}
          fetch-depth: 0
          persist-credentials: false
''',
    "source": r'''      - name: Reserve observations and verify ordered source identity
        id: source
        shell: bash
        run: |
          set -euo pipefail
          w1_profile_out="$RUNNER_TEMP/pon-w1-transparent-profile-$SOURCE_KIND-x64-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
          mkdir "$w1_profile_out"
          mkdir "$w1_profile_out/bin"
          printf 'W1_PROFILE_OUT=%s\n' "$w1_profile_out" >> "$GITHUB_ENV"
          printf 'CARGO_HOME=%s/cargo-w1-transparent-profile-%s-%s-%s\n' "$RUNNER_TEMP" "$SOURCE_KIND" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" >> "$GITHUB_ENV"
          printf 'CARGO_TARGET_DIR=%s/target-w1-transparent-profile-%s-%s-%s\n' "$RUNNER_TEMP" "$SOURCE_KIND" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" >> "$GITHUB_ENV"
          printf 'Continuous candidate checks and saved-proof observations only. No new proof, end-to-end benefit, quantum soundness, production or consensus-admission qualification is established.\n' > "$w1_profile_out/SCOPE.txt"
          args=(--kind "$SOURCE_KIND" --expected-head "$EXPECTED_HEAD")
          if test "$SOURCE_KIND" = prospective-merge; then
            args+=(--expected-base "$EXPECTED_BASE" --expected-merge "$EXPECTED_SOURCE")
          fi
          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$w1_profile_out/source-before.json" 2>&1 | tee "$w1_profile_out/source-before.log"
          bash scripts/project-preflight.sh --audit 2>&1 | tee "$w1_profile_out/preflight.log"
''',
    "toolchain": r'''      - name: Install pinned compiler and retain tool identities
        id: toolchain
        shell: bash
        run: |
          set -euo pipefail
          rustup toolchain install 1.95.0 --profile minimal --component rustfmt --component clippy 2>&1 | tee "$W1_PROFILE_OUT/toolchain-install.log"
          rustc +1.95.0 -Vv > "$W1_PROFILE_OUT/rustc-version.txt"
          cargo +1.95.0 -Vv > "$W1_PROFILE_OUT/cargo-version.txt"
          python3 --version > "$W1_PROFILE_OUT/python-version.txt"
''',
    "mapper_tests": r'''      - name: Execute all 15 offline source-map controls
        if: always() && steps.source.outcome == 'success'
        id: mapper_tests
        shell: bash
        run: |
          set -euo pipefail
          python3 -m unittest discover -s scripts/ci -p test_w1_profile_source_map.py -v 2>&1 | tee "$W1_PROFILE_OUT/mapper-tests.log"
          python3 - "$W1_PROFILE_OUT/mapper-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          expected = {
              'test_archive_and_selected_members_match_locked_checksum',
              'test_archive_replacement_does_not_change_the_inspected_snapshot',
              'test_archive_replacement_with_matching_changed_sources_is_refused',
              'test_duplicate_and_missing_locked_packages_are_refused',
              'test_duplicate_archive_member_is_refused',
              'test_existing_output_is_never_overwritten',
              'test_json_snapshot_keeps_the_digest_of_the_parsed_bytes',
              'test_json_snapshot_preserves_duplicate_key_refusal',
              'test_lock_snapshot_keeps_the_digest_of_the_parsed_bytes',
              'test_locked_archive_checksum_drift_is_refused',
              'test_modified_extracted_source_is_refused',
              'test_oversized_selected_archive_member_is_refused',
              'test_provenance_is_parsed_from_the_hashed_source_snapshot',
              'test_source_size_and_digest_describe_the_same_read',
              'test_stark_value_or_declaration_drift_is_refused',
          }
          rows = re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. (.*)$', text, re.M)
          required = sorted((name, f'test_w1_profile_source_map.SourceMapTests.{name}', 'ok')
                            for name in expected)
          if (sorted(rows) != required
                  or re.findall(r'^Ran ([0-9]+) tests in ', text, re.M) != ['15']
                  or re.findall(r'^OK(?: \(.*\))?$', text, re.M) != ['OK']):
              raise SystemExit('all 15 named source-map controls must execute exactly once without skips')
          PY
''',
    "v2_gate_tests": r'''      - name: Execute all 31 saved-v2 report consistency controls
        if: always() && steps.source.outcome == 'success'
        id: v2_gate_tests
        shell: bash
        run: |
          set -euo pipefail
          python3 -m unittest discover -s scripts/ci -p test_w1_v2_controls_gate.py -v 2>&1 | tee "$W1_PROFILE_OUT/v2-gate-tests.log"
          python3 - "$W1_PROFILE_OUT/v2-gate-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          expected = {
              'test_budget_and_qualification_cannot_be_widened',
              'test_cancellation_after_stage_snapshot_cannot_complete_the_controls',
              'test_case_command_must_use_pinned_verifier',
              'test_case_command_must_use_planned_inputs',
              'test_case_result_must_match_summary',
              'test_current_gate_rejects_legacy_without_explicit_replay',
              'test_current_gate_rejects_unknown_process_schema',
              'test_current_hosted_controls_bind_common_clock_and_summary_completion',
              'test_current_stage_cancellation_fields_are_mandatory_and_exact',
              'test_current_stage_cannot_skip_common_settlement_controls',
              'test_current_stage_clock_cannot_extend_original_budget',
              'test_current_stage_measurements_pass_without_proof_claim',
              'test_incomplete_session_observation_is_rejected',
              'test_integer_exit_codes_cannot_be_booleans',
              'test_mutation_identity_must_match_planned_bytes',
              'test_negative_process_acceptance_is_rejected',
              'test_nested_timeout_is_rejected',
              'test_original_control_order_and_count_are_required',
              'test_output_hashes_must_match_saved_logs',
              'test_positive_process_rejection_is_rejected',
              'test_positive_stdout_must_match_summary',
              'test_process_pid_must_belong_to_observed_groups',
              'test_process_scan_errors_are_rejected',
              'test_real_saved_controls_pass',
              'test_rejection_layer_must_match_saved_stderr',
              'test_required_rejection_text_must_be_present',
              'test_retained_process_must_match_summary',
              'test_saved_inputs_must_match_planned_bytes',
              'test_truncated_output_scans_are_rejected',
              'test_unsettled_owned_groups_are_rejected',
              'test_verifier_hash_must_match_pinned_identity',
          }
          rows = re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. (.*)$', text, re.M)
          required = sorted((name, f'test_w1_v2_controls_gate.V2ControlsGateTests.{name}', 'ok')
                            for name in expected)
          if (sorted(rows) != required
                  or re.findall(r'^Ran ([0-9]+) tests in ', text, re.M) != ['31']
                  or re.findall(r'^OK(?: \(.*\))?$', text, re.M) != ['OK']):
              raise SystemExit('all 31 named v2 report controls must execute exactly once without skips')
          PY
          python3 -m unittest discover -s scripts/ci -p test_w1_v2_current_stage_gate.py -v 2>&1 | tee "$W1_PROFILE_OUT/v3-gate-tests.log"
          python3 - "$W1_PROFILE_OUT/v3-gate-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          expected = {
              'test_current_cli_selects_current_schema_without_a_downgrade_option',
              'test_current_contract_accepts_actual_clean_expected_rejection',
              'test_current_contract_accepts_actual_clean_process_observation',
              'test_current_contract_refuses_deadline_exhaustion',
              'test_current_contract_refuses_legacy_and_unknown_observations',
              'test_current_contract_refuses_snapshot_cancellation',
              'test_current_contract_requires_every_new_snapshot_field',
              'test_current_contract_retains_unqualified_resource_and_proof_scope',
              'test_current_snapshot_fields_cannot_coerce_types',
              'test_version_selector_is_explicit_and_unknown_versions_are_refused',
          }
          rows = re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. (.*)$', text, re.M)
          required = sorted((name, f'test_w1_v2_current_stage_gate.CurrentStageV3ControlsGateTests.{name}', 'ok')
                            for name in expected)
          if (sorted(rows) != required
                  or re.findall(r'^Ran ([0-9]+) tests in ', text, re.M) != ['10']
                  or re.findall(r'^OK(?: \(.*\))?$', text, re.M) != ['OK']):
              raise SystemExit('all 10 current stage-v3 controls must execute exactly once without skips')
          PY
''',
    "staged_tests": r'''      - name: Execute staged lifecycle and complete-observation rejection controls
        if: always() && steps.source.outcome == 'success'
        id: staged_tests
        shell: bash
        run: |
          set -euo pipefail
          w1_staged_tmp="$(mktemp -d /dev/shm/trnm-w1-staged-ci-XXXXXXXX)"
          trap 'rm -rf -- "$w1_staged_tmp"' EXIT
          export TMPDIR="$w1_staged_tmp"
          python3 -m unittest discover -s scripts/ci -p test_w1_staged_observer.py -v 2>&1 | tee "$W1_PROFILE_OUT/staged-observer-tests.log"
          python3 - "$W1_PROFILE_OUT/staged-observer-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          counts = re.findall(r'^Ran ([0-9]+) tests in ', text, re.M)
          if counts != ['32'] or not re.search(r'^OK$', text, re.M) or 'skipped=' in text:
              raise SystemExit('all 32 retained staged-observer controls must execute without skips')
          PY
''',
    "native": r'''      - name: Verify and build the independent native crate
        if: always() && steps.source.outcome == 'success' && steps.toolchain.outcome == 'success'
        id: native
        shell: bash
        run: |
          set -euo pipefail
          w1_stage="$RUNNER_TEMP/trnm-w1-native-cost-host-$SOURCE_KIND-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
          python3 scripts/ci/stage_w1_current_host.py --repo "$GITHUB_WORKSPACE" --expected-head "$EXPECTED_SOURCE" --profile native-cost --destination "$w1_stage" --receipt "$W1_PROFILE_OUT/native-host-source-before.json" 2>&1 | tee "$W1_PROFILE_OUT/native-host-stage.log"
          w1_manifest="$w1_stage/formal/pon-nakamoto-v1/w1_native_cost/Cargo.toml"
          cargo +1.95.0 metadata --locked --manifest-path "$w1_manifest" --format-version 1 > "$W1_PROFILE_OUT/native-cargo-graph.json" 2> "$W1_PROFILE_OUT/native-metadata.stderr.log"
          cargo +1.95.0 fmt --manifest-path "$w1_manifest" --all -- --check 2>&1 | tee "$W1_PROFILE_OUT/native-format.log"
          cargo +1.95.0 test --locked --release --manifest-path "$w1_manifest" -- --test-threads=1 2>&1 | tee "$W1_PROFILE_OUT/native-tests.log"
          python3 - "$W1_PROFILE_OUT/native-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          rows = re.findall(r'^test result: ok\. ([0-9]+) passed; 0 failed; ([0-9]+) ignored;', Path(sys.argv[1]).read_text(), re.M)
          if sum(int(passed) for passed, _ in rows) < 6 or any(int(ignored) for _, ignored in rows):
              raise SystemExit('six retained native relation controls did not execute')
          PY
          cargo +1.95.0 clippy --locked --release --manifest-path "$w1_manifest" --all-targets -- -D warnings 2>&1 | tee "$W1_PROFILE_OUT/native-clippy.log"
          cargo +1.95.0 build --locked --release --manifest-path "$w1_manifest" 2>&1 | tee "$W1_PROFILE_OUT/native-build.log"
          cp "$CARGO_TARGET_DIR/release/w1-native-cost" "$W1_PROFILE_OUT/bin/w1-native-cost"
          sha256sum "$W1_PROFILE_OUT/bin/w1-native-cost" > "$W1_PROFILE_OUT/native-binary.sha256"
          python3 scripts/ci/stage_w1_current_host.py --repo "$GITHUB_WORKSPACE" --expected-head "$EXPECTED_SOURCE" --profile native-cost --destination "$w1_stage" --verify --receipt "$W1_PROFILE_OUT/native-host-source-after.json" 2>&1 | tee "$W1_PROFILE_OUT/native-host-source-after.log"
          cmp "$W1_PROFILE_OUT/native-host-source-before.json" "$W1_PROFILE_OUT/native-host-source-after.json"
''',
    "verifier_v2": r'''      - name: Verify and build the independent v2 verifier without a guest build
        if: always() && steps.source.outcome == 'success' && steps.toolchain.outcome == 'success'
        id: verifier_v2
        shell: bash
        run: |
          set -euo pipefail
          python3 -m unittest discover -s scripts/ci -p test_stage_w1_current_host.py -v 2>&1 | tee "$W1_PROFILE_OUT/v2-host-stage-tests.log"
          python3 - "$W1_PROFILE_OUT/v2-host-stage-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          expected = {
              'test_committed_symlink_refused_without_extracting',
              'test_exact_source_selected_lock_only_and_verify_after',
              'test_existing_destination_and_source_subdirectory_refused',
              'test_fixed_profiles_do_not_swap_historical_guest_or_proof_inputs',
              'test_selected_blob_reader_never_opens_unselected_missing_object',
              'test_selected_lock_sha_must_match_even_with_matching_git_blob',
              'test_symlinked_destination_parent_refused',
              'test_verify_rejects_extra_file_and_symlink',
              'test_verify_rejects_hardlink_even_with_exact_bytes',
              'test_verify_rejects_lock_or_source_mutation',
              'test_wrong_original_or_alternate_lock_refused',
              'test_wrong_source_head_refused_before_create',
          }
          rows = re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. (.*)$', text, re.M)
          required = sorted((name, f'test_stage_w1_current_host.HostStageTests.{name}', 'ok')
                            for name in expected)
          if (sorted(rows) != required
                  or re.findall(r'^Ran ([0-9]+) tests in ', text, re.M) != ['12']
                  or re.findall(r'^OK(?: \(.*\))?$', text, re.M) != ['OK']):
              raise SystemExit('all 12 exact current host source staging controls must execute without skips')
          PY
          w1_stage="$RUNNER_TEMP/trnm-w1-v2-host-$SOURCE_KIND-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
          python3 scripts/ci/stage_w1_current_host.py --repo "$GITHUB_WORKSPACE" --expected-head "$EXPECTED_SOURCE" --profile v2-verifier --destination "$w1_stage" --receipt "$W1_PROFILE_OUT/v2-host-source-before.json" 2>&1 | tee "$W1_PROFILE_OUT/v2-host-stage.log"
          w1_manifest="$w1_stage/formal/pon-nakamoto-v1/w1_v2_verifier/Cargo.toml"
          cargo +1.95.0 metadata --locked --manifest-path "$w1_manifest" --format-version 1 > "$W1_PROFILE_OUT/v2-cargo-graph.json" 2> "$W1_PROFILE_OUT/v2-metadata.stderr.log"
          python3 - "$W1_PROFILE_OUT/v2-cargo-graph.json" <<'PY'
          from pathlib import Path
          import json, sys
          graph = json.loads(Path(sys.argv[1]).read_text())
          packages = {package['name'] for package in graph['packages']}
          if packages.intersection({'risc0-build', 'trnm-w1-zk-methods', 'trnm-w1-zk-methods-v2',
                                    'trnm-w1-full-guest', 'trnm-w1-full-guest-v2'}):
              raise SystemExit('independent v2 verifier must not acquire a guest build dependency')
          PY
          cargo +1.95.0 fmt --manifest-path "$w1_manifest" --all -- --check 2>&1 | tee "$W1_PROFILE_OUT/v2-format.log"
          cargo +1.95.0 test --locked --release --manifest-path "$w1_manifest" -- --format=pretty --test-threads=1 2>&1 | tee "$W1_PROFILE_OUT/v2-tests.log"
          python3 - "$W1_PROFILE_OUT/v2-tests.log" <<'PY'
          from pathlib import Path
          import re, sys
          text = Path(sys.argv[1]).read_text()
          expected = {
              'tests::expected_artifacts_are_exact_and_never_derived_from_receipt',
              'tests::historical_full_receipt_cannot_satisfy_v2_statement',
              'tests::saved_full_v2_receipt_verifies_with_independent_artifacts',
          }
          rows = re.findall(r'^test ([A-Za-z0-9_:]+) \.\.\. (\S+)$', text, re.M)
          summaries = re.findall(r'^test result: (.*)$', text, re.M)
          if (len(rows) != 3 or {name for name, _ in rows} != expected
                  or any(outcome != 'ok' for _, outcome in rows)
                  or re.findall(r'^running ([0-9]+) tests$', text, re.M) != ['3']
                  or len(summaries) != 1 or not re.fullmatch(
                      r'ok\. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9]+(?:\.[0-9]+)?s',
                      summaries[0])):
              raise SystemExit('all three named v2 controls, including the actual saved proof, must execute without filtering')
          PY
          cargo +1.95.0 clippy --locked --release --manifest-path "$w1_manifest" --all-targets -- -D warnings 2>&1 | tee "$W1_PROFILE_OUT/v2-clippy.log"
          cargo +1.95.0 build --locked --release --manifest-path "$w1_manifest" 2>&1 | tee "$W1_PROFILE_OUT/v2-build.log"
          cp "$CARGO_TARGET_DIR/release/w1-verify-v2" "$W1_PROFILE_OUT/bin/w1-verify-v2"
          sha256sum "$W1_PROFILE_OUT/bin/w1-verify-v2" > "$W1_PROFILE_OUT/v2-binary.sha256"
          python3 scripts/ci/stage_w1_current_host.py --repo "$GITHUB_WORKSPACE" --expected-head "$EXPECTED_SOURCE" --profile v2-verifier --destination "$w1_stage" --verify --receipt "$W1_PROFILE_OUT/v2-host-source-after.json" 2>&1 | tee "$W1_PROFILE_OUT/v2-host-source-after.log"
          cmp "$W1_PROFILE_OUT/v2-host-source-before.json" "$W1_PROFILE_OUT/v2-host-source-after.json"
''',
    "real_receiver_controls": r'''      - name: Execute eleven actual full-v2 receiver and cancellation controls
        if: always() && steps.source.outcome == 'success' && steps.verifier_v2.outcome == 'success'
        id: real_receiver_controls
        shell: bash
        run: |
          set -euo pipefail
          w1_v2_fixture="$GITHUB_WORKSPACE/evidence/pon-w1-full-v2-20261105"
          w1_v2_verifier="$W1_PROFILE_OUT/bin/w1-verify-v2"
          w1_v2_verifier_sha="$(sha256sum "$w1_v2_verifier")"
          w1_v2_verifier_sha="${w1_v2_verifier_sha%% *}"
          python3 - "$w1_v2_fixture" <<'PY'
          from pathlib import Path
          import hashlib, sys
          root = Path(sys.argv[1])
          expected = {
              "succinct.bin": (257014, "6c72828c9d05a62175e08fa3e7e1d0d5e85e785ad96b5beb5ec7a2e2490c26ee"),
              "input.bin": (49506, "67b74fa2f417c0240d974e5ecea410d2b68d97d6dde667603aeb4d7ce59036cb"),
              "header.bin": (318, "7b96038f228a1eedccf7b29ffc54802aba691be7259e33937846c6bf6126d78f"),
              "expected-artifacts.bin": (64, "802adcdd951cfb4cd7271df22c3bca6af66fee9f40454c74f8b5ff2c98a1b683"),
          }
          for name, (size, digest) in expected.items():
              raw = (root / name).read_bytes()
              if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
                  raise SystemExit("historical full-v2 fixture changed: " + name)
          if (root / "input.bin").read_bytes()[:318] != (root / "header.bin").read_bytes():
              raise SystemExit("full-v2 input/header binding changed")
          PY
          python3 scripts/ci/test_w1_receiver_real.py \
            --verifier "$w1_v2_verifier" --verifier-sha256 "$w1_v2_verifier_sha" \
            --receipt "$w1_v2_fixture/succinct.bin" --input "$w1_v2_fixture/input.bin" \
            --header "$w1_v2_fixture/header.bin" --expected-artifacts "$w1_v2_fixture/expected-artifacts.bin" \
            --out "$W1_PROFILE_OUT/real-receiver-controls" 2>&1 | tee "$W1_PROFILE_OUT/real-receiver-controls.log"
          python3 - "$W1_PROFILE_OUT/real-receiver-controls/summary.json" "$w1_v2_verifier_sha" <<'PY'
          from pathlib import Path
          import json, sys
          report = json.loads(Path(sys.argv[1]).read_text())
          counts = {"tests_run": 11, "failures": 0, "errors": 0, "skipped": 0, "fresh_proof_generations": 0}
          if (report.get("schema") != "TRNM-W1-REAL-RECEIVER-CONTROLS1"
                  or any(type(report.get(key)) is not int or report[key] != value for key, value in counts.items())
                  or report.get("result") != "PASS" or report.get("actual_complete_receipt_used") is not True
                  or report.get("verifier_sha256") != sys.argv[2]
                  or report.get("receipt_sha256") != "6c72828c9d05a62175e08fa3e7e1d0d5e85e785ad96b5beb5ec7a2e2490c26ee"):
              raise SystemExit("all eleven actual receiver controls must execute with the declared saved receipt and zero proof generation")
          PY

''',
    "receipt_controls_v2": r'''      - name: Retain all 58 actual saved-v2 receipt controls
        if: always() && steps.source.outcome == 'success' && steps.verifier_v2.outcome == 'success'
        id: receipt_controls_v2
        timeout-minutes: 4
        shell: bash
        run: |
          set -euo pipefail
          w1_proof_dir="$GITHUB_WORKSPACE/evidence/pon-w1-full-v2-20261105"
          w1_verifier="$W1_PROFILE_OUT/bin/w1-verify-v2"
          RAYON_NUM_THREADS=8 python3 scripts/w1_v2_receipt_controls.py \
            --verifier "$w1_verifier" --receipt "$w1_proof_dir/succinct.bin" \
            --header "$w1_proof_dir/header.bin" --expected-artifacts "$w1_proof_dir/expected-artifacts.bin" \
            --out "$W1_PROFILE_OUT/v2-controls" 2>&1 | tee "$W1_PROFILE_OUT/v2-receipt-controls.log"
          python3 scripts/ci/w1_v2_controls_gate.py "$W1_PROFILE_OUT/v2-controls" "$w1_proof_dir" "$w1_verifier" \
            2>&1 | tee "$W1_PROFILE_OUT/v2-controls-validation.log"
''',
    "source_after": r'''      - name: Verify measured source after execution
        if: always() && steps.source.outcome == 'success'
        id: source_after
        shell: bash
        run: |
          set -euo pipefail
          args=(--kind "$SOURCE_KIND" --expected-head "$EXPECTED_HEAD")
          if test "$SOURCE_KIND" = prospective-merge; then
            args+=(--expected-base "$EXPECTED_BASE" --expected-merge "$EXPECTED_SOURCE")
          fi
          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$W1_PROFILE_OUT/source-after.json" 2>&1 | tee "$W1_PROFILE_OUT/source-after.log"
''',
}
W1_POSTWIN_REQUIRED_OUTCOMES_STEP = r'''      - name: Record completed, failed and skipped observations
        if: always()
        shell: bash
        env:
          W1_PROFILE_STEP_RESULTS: ${{ toJSON(steps) }}
        run: |
          set -euo pipefail
          w1_profile_out="$RUNNER_TEMP/pon-w1-transparent-profile-$SOURCE_KIND-x64-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
          mkdir -p "$w1_profile_out"
          python3 - "$w1_profile_out/ci-status.json" <<'PY'
          import json, os, sys
          report = {'schema': 'TRNM-W1-TRANSPARENT-CI-OBSERVATION1',
              'source_kind': os.environ['SOURCE_KIND'], 'expected_source': os.environ['EXPECTED_SOURCE'],
              'steps': json.loads(os.environ['W1_PROFILE_STEP_RESULTS']),
              'scope': 'Continuous candidate checks; failed and partial observations are retained.',
              'end_to_end_benefit_established': False, 'quantum_soundness_qualified': False,
              'production_qualified': False, 'consensus_admission': False}
          with open(sys.argv[1], 'x', encoding='utf-8') as stream:
              json.dump(report, stream, indent=2, sort_keys=True)
              stream.write('\n')
          required = ('checkout', 'source', 'toolchain', 'source_controls', 'observer_tests',
                      'mapper_tests', 'v2_gate_tests', 'staged_tests', 'budget_tests', 'native', 'hardened',
                      'verifier_v2', 'real_receiver_controls', 'receipt_controls_v2', 'component_budget', 'source_map',
                      'profile', 'receipt_controls', 'comparison', 'source_after')
          incomplete = [name for name in required if report['steps'].get(name, {}).get('outcome') != 'success']
          if incomplete:
              raise SystemExit('required W1 observations failed or were skipped: ' + ', '.join(incomplete))
          PY
'''
W1_POSTWIN_REQUIRED_STEP_IDS = ('checkout', 'source', 'toolchain', 'source_controls', 'observer_tests', 'mapper_tests', 'v2_gate_tests', 'staged_tests', 'budget_tests', 'native', 'hardened', 'verifier_v2', 'real_receiver_controls', 'receipt_controls_v2', 'component_budget', 'source_map', 'profile', 'receipt_controls', 'comparison', 'source_after')
W1_POSTWIN_REQUIRED_TEST_FILES = (
    "scripts/ci/test_w1_cancellation_handoff.py",
    "scripts/ci/test_w1_coordinator_contract.py",
    "scripts/test_kaggle_generation_contract_v2.py",
    "scripts/test_w1_generation_target_v2.py",
    "scripts/test_w1_owner_cancellation_v1.py",
    "scripts/ci/test_w1_kaggle_source_builder.py",
    "scripts/test_w1_owned_generation_runtime_v2.py",
    "scripts/ci/test_w1_kaggle_worker_contract.py",
    "scripts/ci/test_w1_postwin_identity.py",
    "scripts/ci/test_w1_deployment_evidence_binding.py",
    "scripts/ci/test_w1_deployment_comparison_audit.py",
    "scripts/test_w1_owned_process_collector_v1.py",
)

RESIDUAL_RESEARCH_COMMANDS = ("python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_evidence_scope.py' -v",
 "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_native_bridge.py' -v",
 'python3 scripts/ci/test_w1_risc0_deep_event_audit.py',
 'python3 scripts/w1_risc0_deep_event_audit.py --repo-root .',
 'python3 scripts/ci/test_w1_p3_sampling_audit.py',
 'python3 scripts/w1_p3_sampling_audit.py',
 'python3 scripts/ci/test_pq_lifetime_composition.py',
 'python3 scripts/ci/pq_lifetime_composition.py',
 'python3 scripts/ci/test_pq_content_chain_review.py',
 'python3 scripts/ci/pq_content_chain_review.py',
 "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fixed_success_query_frontier.py' "
 '-v',
 'python3 formal/pon-nakamoto-v1/fixed_success_query_frontier.py --check',
 "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_cost_tail_transfer.py' -v",
 'python3 formal/pon-nakamoto-v1/cost_tail_transfer.py --check',
 'python3 formal/pon-nakamoto-v1/test_quantum_bernoulli_source_audit.py -v',
 'python3 scripts/ci/test_retained_research_ci.py')

def check_w1_postwin_workflow(text: str) -> None:
    """Require the real saved-v2 verifier controls after their successful build."""
    require(text.startswith(W1_POSTWIN_WORKFLOW_PREFIX),
            'W1 post-win workflow retains exact triggers, source matrix, permissions and budgets')
    require(text.count('\njobs:\n') == 1
            and re.findall(r'^  ([a-z][a-z0-9-]*):\n', text.split('\njobs:\n')[1], re.M)
                == ['transparent-profile'],
            'W1 post-win controls retain their one transparent-profile job')
    require('continue-on-error' not in text and 'pull_request_target' not in text
            and 'contents: write' not in text and 'self-hosted' not in text,
            'W1 post-win workflow may not soften failures or gain privileges')
    blocks = re.findall(r'(?ms)^      - name: .*?(?=^      - name: |\Z)', text)
    steps = {}
    ordered = []
    for block in blocks:
        ids = re.findall(r'^        id: ([a-z][a-z0-9_]*)$', block, re.M)
        require(len(ids) <= 1, 'W1 post-win step has one identity')
        if ids:
            require(ids[0] not in steps, 'W1 post-win step identity is unique')
            steps[ids[0]] = block
            ordered.append(ids[0])
    for name, expected in W1_POSTWIN_CRITICAL_STEPS.items():
        require(steps.get(name) == expected,
                'W1 post-win ' + name + ' retains its exact executable source/build/control block')
    require(tuple(ordered) == W1_POSTWIN_REQUIRED_STEP_IDS,
            'W1 post-win retains every original stage and both receiver suites in their reviewed order')
    outcomes = [block for block in blocks if block.startswith(
        '      - name: Record completed, failed and skipped observations\n')]
    require(outcomes == [W1_POSTWIN_REQUIRED_OUTCOMES_STEP]
            and text.index(W1_POSTWIN_REQUIRED_OUTCOMES_STEP) > text.index(steps['source_after']),
            'W1 post-win final readback requires all stages, both receiver suites and retained failures')
    for command in ('python3 scripts/ci/test_w1_receiver_real.py',
                    'python3 -m unittest discover -s scripts/ci -p test_w1_staged_observer.py -v',
                    'python3 -m unittest discover -s scripts/ci -p test_w1_profile_source_map.py -v',
                    'python3 -m unittest discover -s scripts/ci -p test_w1_v2_controls_gate.py -v',
                    'python3 -m unittest discover -s scripts/ci -p test_w1_v2_current_stage_gate.py -v',
                    'python3 scripts/w1_v2_receipt_controls.py',
                    'python3 scripts/ci/w1_v2_controls_gate.py'):
        require(text.count(command) == 1,
                'W1 post-win saved-receipt and retained staged controls execute once')
    for name in W1_POSTWIN_REQUIRED_TEST_FILES:
        require(name.rsplit('/', 1)[1] not in ''.join(blocks),
                'W1 post-win required repository-truth controls cannot be duplicated into an optional workflow')


def code_lines(text: str) -> list[str]:
    """The fixed lane permits whole-line comments, not alternate shell control flow."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith('#')]


def check_independent_conformance(script: str, required: set[str]) -> None:
    require(script.startswith('#!/usr/bin/env bash\nset -euo pipefail\n'),
            'lane execution must propagate actual failures')
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*)\)\n(.*?)(?=^    ;;$)', script)
    lanes = dict(pairs)
    require(len(pairs) == len(lanes) and set(lanes) == required, 'exact five executable lane selectors')
    pq_commands = code_lines(PQ_MIGRATION_CONFORMANCE_PREFIX)
    require(code_lines(lanes['protocol-contract'])[:len(pq_commands)] == pq_commands
            and all(code_lines(script).count(command) == 1 for command in pq_commands),
            'offline migration and seed relation controls must execute exactly once at the start of protocol-contract with the fixed warning policy')
    parent_material = '    python3 scripts/test_llm_parent_material.py\n'
    parent_step = '    python3 scripts/test_llm_runtime_parent_step.py\n'
    for command in (parent_material, parent_step):
        require(command in lanes['protocol-contract'] and script.count(command) == 1,
                'parent material and parent-step byte checks must execute exactly once in protocol-contract')
    for command in (
            'python3 scripts/ci/test_cross_repo_candidate.py -v',
            'python3 scripts/ci/test_pon_wan_evidence.py -v',
            'python3 scripts/ci/test_pon_decentralization_audit.py -v',
            'python3 scripts/ci/test_pon_wan_control_domains.py -v'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'WAN and immutable cross-repository controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/test_dev_attempt_original_controls.py',
                    'python3 scripts/test_dev_runtime_artifact_original_races.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'original attempt and runtime artifact refusal controls must execute exactly once in repository-truth')
    command = 'python3 scripts/test_dev_paired_performance_fresh.py'
    require(code_lines(lanes['repository-truth']).count(command) == 1
            and code_lines(script).count(command) == 1,
            'original paired Circuit structural readback must execute exactly once in repository-truth')
    command = 'python3 scripts/test_dev_loop_identity_fresh.py'
    require(code_lines(lanes['repository-truth']).count(command) == 1
            and code_lines(script).count(command) == 1,
            'original paired loop identity controls must execute exactly once in repository-truth')
    # Restored original frozen/readback and owned admission controls, plus
    # independently authored PFT raw-statistics research relation. They must
    # execute as ordinary named source tests, not old private native campaigns.
    for command in ('python3 scripts/test_dev_frozen_evaluation_identity_fresh.py',
                    'python3 scripts/test_dev_circuit_private_receipt.py',
                    'python3 scripts/test_dev_hepta_head_owned_fresh.py',
                    'python3 scripts/test_pft_raw_statistics_readback.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'recovered frozen, private receipt, Hepta admission and PFT relation controls must execute exactly once in repository-truth')
    for command in CURRENT_READER_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'current cost, policy and cell deadline reader controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/test_cell_learning_business_economics.py',
                    'python3 scripts/test_cell_learning_business_join.py',
                    'python3 scripts/test_cell_learning_training_no_update_join.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'learning business readback controls must execute exactly once in repository-truth')
    for command in PROOF_LATENCY_READER_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'proof latency controls must execute exactly once in repository-truth')
    for path in W1_POSTWIN_REQUIRED_TEST_FILES:
        name = path.rsplit('/', 1)[1]
        require(sum(line.count(name) for line in code_lines(lanes['repository-truth'])) == 1
                and sum(line.count(name) for line in code_lines(script)) == 1,
                'W1 post-win controls must execute exactly once globally and in repository-truth')
    runtime_pilot = '    python3 scripts/test_llm_runtime_pilot.py\n'
    require(runtime_pilot + parent_material + parent_step + LLM_RUNTIME_TESTS in lanes['protocol-contract']
            and all(code_lines(script).count(command) == 1
                    for command in code_lines(LLM_RUNTIME_TESTS)),
            'runtime owner, exit, inheritance and neural worker controls must retain their straight-line command sequence exactly once after pilot, parent material and parent step in protocol-contract')
    reward_budgets = '    python3 formal/pon-nakamoto-v1/test_reward_budget_oracle.py\n'
    require(reward_budgets in lanes['protocol-contract'] and script.count(reward_budgets) == 1,
            'five-lane reward budget controls must execute exactly once in protocol-contract')
    require(reward_budgets + DEMAND_UPGRADE_CONTROLS in lanes['protocol-contract'] and
            all(script.count(command) == 1 for command in DEMAND_UPGRADE_CONTROLS.splitlines(keepends=True)),
            'demand evidence and continuous upgrade controls must execute exactly once after reward budgets in protocol-contract')
    require(DEMAND_UPGRADE_CONTROLS + NATIVE_DEMAND_CONTRACTS in lanes['protocol-contract']
            and script.count(NATIVE_DEMAND_CONTRACTS) == 1,
            'native demand and funded Task contract controls must execute exactly once after the reference controls')
    require(code_lines(lanes['protocol-contract']).count(GSC2_SYNTHETIC_ORACLE.strip()) == 1
            and code_lines(script).count(GSC2_SYNTHETIC_ORACLE.strip()) == 1,
            'GSC2 synthetic readback counterexamples must execute exactly once in protocol-contract with the current source root')
    continuity = CONTINUITY_BUILD + CONTINUITY_ORIGINAL + CONTINUITY_TRANSITIONS + PAIRED_WORK_ORACLE + ZERO_WORK_ORACLE
    require(continuity in lanes['protocol-contract'] and script.count(CONTINUITY_ORIGINAL) == 1
            and script.count(CONTINUITY_TRANSITIONS) == 1,
            'continuity and paired-work oracles must execute in protocol-contract after their actual release build')
    require(script.count(PAIRED_WORK_ORACLE) == 1,
            'one native paired-work byte comparison must retain its fresh current-lane output')
    require(script.count(ZERO_WORK_ORACLE) == 1,
            'one native zero-work byte comparison must retain its fresh current-lane output after its release build')
    require(code_lines(lanes['protocol-contract']).count(MANDATORY_UNITS_NATIVE.strip()) == 1
            and code_lines(script).count(MANDATORY_UNITS_NATIVE.strip()) == 1,
            'complete MU1 controls require both current native W1 binaries exactly once in protocol-contract')
    for block, build, label in ((WORK_LIFECYCLE_NATIVE, CONTINUITY_BUILD, 'W1/PQ lifecycle'),
                                (NATIVE_OWNER_SCORE_BRIDGE, NODE_EXAMPLE_BUILD, 'native owner score bridge'),
                                (LIFECYCLE_QUERY_NATIVE, CONTINUITY_BUILD, 'lifecycle query observation'),
                                (NATIVE_OWNER_JOURNAL, NODE_EXAMPLE_BUILD, 'durable native owner and composition'),
                                (NATIVE_RISK_LEDGER, NODE_EXAMPLE_BUILD, 'durable native confirmation risk bank')):
        require(block in lanes['protocol-contract']
                and all(code_lines(script).count(line) == 1 for line in code_lines(block))
                and build in lanes['protocol-contract']
                and lanes['protocol-contract'].index(build) < lanes['protocol-contract'].index(block),
                label + ' must execute current native binaries once after their build and retain fresh observations')
    for command in WORK_NATIVE_MODEL_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'work/native model controls must execute exactly once in repository-truth')
    for command in JOINT_CONSENSUS_QUALIFICATION_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'joint consensus qualification controls must execute exactly once in repository-truth')
    for command in JOINT_RESOURCE_COMPETITION_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'joint resource competition controls must execute exactly once in repository-truth')
    require(code_lines(lanes['protocol-contract']).count(W1_LIFECYCLE_NATIVE_CONTROLS) == 1
            and code_lines(script).count(W1_LIFECYCLE_NATIVE_CONTROLS) == 1,
            'native lifecycle cost controls must execute exactly once in protocol-contract')
    for command in (
            'python3 scripts/ci/test_pq_authority_effect_register.py',
            'python3 scripts/ci/pq_authority_effect_register.py',
            "python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_root_recovery_policy_v1.py' -v"):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'PQ authority effect and root recovery controls must execute exactly once in repository-truth')
    require(MODEL_WINDOW_ORACLE in lanes['protocol-contract'] and script.count(MODEL_WINDOW_ORACLE) == 1,
            'model-window history arithmetic and frozen evidence checks must execute once in protocol-contract')
    require(MODEL_WINDOW_ORACLE + EVALUATION_QUORUM_ORACLE in lanes['protocol-contract'] and
            all(script.count(command) == 1 for command in EVALUATION_QUORUM_ORACLE.splitlines(keepends=True)),
            'evaluation quorum oracle and exact retained vectors must execute once in protocol-contract without rewriting fixtures')
    for block, lane, label in [(MODEL_EVOLUTION_ORACLES, 'protocol-contract', 'model evolution and task-window oracles'),
                               (COST_BOUNDARY_READERS, 'repository-truth', 'work-cost and DAA reader controls'),
                               (ORIGINAL_CAMPAIGN_READER, 'repository-truth', 'original campaign source-pinned reader controls')]:
        require(block in lanes[lane] and all(script.count(command) == 1 for command in block.splitlines(keepends=True)),
                label + ' must execute once in their original lane')
    require(NODE_EXAMPLE_BUILD + ACCOUNT_ARCHIVE_ORACLE in lanes['protocol-contract'] and
            script.count(ACCOUNT_ARCHIVE_ORACLE) == 1,
            'native archive vectors and the independent read-only oracle must execute after their actual release build')
    require(NODE_EXAMPLE_BUILD + ACCOUNT_ARCHIVE_ORACLE + ACCOUNT_EXECUTION_ORACLE in lanes['protocol-contract'] and
            script.count(ACCOUNT_EXECUTION_ORACLE) == 1,
            'native account execution, complete state witness and independent JSON oracles must execute once after the actual Node release build')
    require(NODE_EXAMPLE_BUILD + ACCOUNT_ARCHIVE_ORACLE + ACCOUNT_EXECUTION_ORACLE +
            GSC2_SYNTHETIC_ORACLE in lanes['protocol-contract'],
            'GSC2 synthetic counterexamples must follow the unchanged native archive/execution oracle sequence')
    expected = ('    cargo fmt --manifest-path trillionnium/Cargo.toml --all -- --check\n'
                '    python3 scripts/ci/run_supply_chain.py\n' + MODEL_OBSERVATION_BLOCK +
                NATIVE_RELEASE_BLOCK + RUST_DOCS + RUST_CLIPPY)
    require(code_lines(lanes['rust-baseline']) == code_lines(expected),
            'one actual workspace test must collect fresh native observations, check every independent reader, explicitly execute all four release controls, then run docs/Clippy outside exports')
    require(NATIVE_GROWTH_RELEASE_BLOCK in lanes['rust-baseline'] and
            all(code_lines(script).count(command) == 1
                for command in code_lines(NATIVE_GROWTH_RELEASE_BLOCK)),
            'native 65537-account growth must execute once in rust-baseline with a fresh export, exact nonempty release test and independent SQLite readback')
    require(script.count('TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY') ==
            NATIVE_GROWTH_RELEASE_BLOCK.count('TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY'),
            'native growth export selector must remain in its one release/readback block')
    require(NATIVE_GROWTH_V2_RELEASE_BLOCK in lanes['rust-baseline'] and
            all(code_lines(script).count(command) == 1
                for command in code_lines(NATIVE_GROWTH_V2_RELEASE_BLOCK)),
            'bounded native growth must execute once in rust-baseline with its fresh export and exact nonempty release test')
    require(script.count('TRNM_NATIVE_GROWTH_V2_EXPORT_DIR') ==
            NATIVE_GROWTH_V2_RELEASE_BLOCK.count('TRNM_NATIVE_GROWTH_V2_EXPORT_DIR'),
            'bounded native growth export selector must remain in its one release block')
    require(script.count(RUST_ALL_TARGETS) == 1, 'the full workspace observation suite must execute exactly once')
    for selector in ['TRNM_MODEL_COMPOSITION_VECTORS', 'TRNM_MODEL_COMPOSITION_RUN_ID',
                     'TRNM_OBLIGATION_RANGE_VECTORS', 'TRNM_ZERO_PAIRED_PREFIX_OUTPUT',
                     'TRNM_DAA_EVIDENCE_DIR', 'TRNM_JOINT_DAA_EVIDENCE_DIR',
                     'TRNM_MONOTONE_DAA_EVIDENCE_DIR']:
        require(script.count(selector) == MODEL_OBSERVATION_BLOCK.count(selector),
                'native observation selectors must remain inside the single test/oracle subshell')
    require(script.count(NATIVE_RELEASE_BLOCK) == 1,
            'full-capacity, reference-growth, bounded-growth and account-verification release controls must execute once sequentially')
    for command in CREDIT_MODEL_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'credit model controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/ci/test_hash_use_contract.py',
                    'python3 scripts/ci/hash_use_contract.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'hash-purpose controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/ci/test_w1_qrom_current_implementation_audit.py',
                    'python3 scripts/w1_qrom_current_implementation_audit.py',
                    'python3 scripts/ci/test_w1_qrom_current_ci.py',
                    'python3 scripts/ci/test_w1_lifetime_current_observation.py',
                    'python3 scripts/w1_lifetime_current_observation.py',
                    'python3 scripts/ci/test_w1_qrom_closure_current_controls.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'current W1 source mapping controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/ci/test_w1_stark_field_certificates.py',
                    'python3 scripts/w1_stark_field_certificates.py',
                    'python3 scripts/ci/test_w1_stark_route_audit.py',
                    'python3 scripts/w1_stark_route_audit.py',
                    'python3 scripts/ci/test_w1_fri_ideal_sampler.py',
                    'python3 scripts/w1_fri_query_replay.py --ideal-sampler-law'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'STARK route and field controls must execute exactly once in repository-truth')
    for command in ('python3 scripts/ci/test_chain_hepta_qualification.py',
                    'python3 scripts/ci/test_chain_system_security.py'):
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'stage and system security reader controls must execute exactly once in repository-truth')
    # Preserve the preceding specific refusal diagnostics when an unrelated
    # required command is moved into this prefix.
    require(code_lines(lanes['repository-truth'])[:3] == code_lines(CREDIT_MODEL_PREFIX),
            'credit model prefix must execute immediately after preflight without shell control flow')
    for command in RESIDUAL_RESEARCH_COMMANDS:
        require(code_lines(lanes['repository-truth']).count(command) == 1
                and sum(code_lines(body).count(command) for body in lanes.values()) == 1,
                'retained research controls must execute exactly once in repository-truth')
    repository_commands = code_lines(re.sub(r'\\\n[ \t]*', ' ', lanes['repository-truth']))
    expected_repository_commands = code_lines(
        re.sub(r'\\\n[ \t]*', ' ', REPOSITORY_TRUTH_BLOCK))
    require(repository_commands == expected_repository_commands,
            'repository-truth controls must retain a straight-line command sequence')
    root_prefix = code_lines(ROOT_RECOVERY_TRUTH_PREFIX)
    require(code_lines(lanes['repository-truth'])[:len(root_prefix)] == root_prefix,
            'root recovery structure controls must execute in the straight-line repository-truth prefix')
    for block, lane in ((ROOT_RECOVERY_STRUCTURE_BLOCK, 'repository-truth'),
                        (ROOT_RECOVERY_NATIVE_BLOCK, 'protocol-contract')):
        require(block in lanes[lane] and
                all(code_lines(script).count(command) == 1 for command in code_lines(block)),
                'root recovery suites must execute exactly once in their assigned lane without fallback')
    native_prefix = code_lines(ROOT_RECOVERY_NATIVE_BLOCK)
    require(code_lines(lanes['protocol-contract'])[len(pq_commands):len(pq_commands) + len(native_prefix)] == native_prefix,
            'root native suites must execute before the unchanged mandatory Host/control gate')
    distributed_roles = 'TRNM_DISTRIBUTED_TEST_BINARY="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/distributed_pipeline" TRNM_DISTRIBUTED_TEST_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/distributed-conformance-$$" cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test distributed_roles -- --ignored --test-threads=1'
    require(code_lines(lanes['protocol-contract']).count(distributed_roles) == 1
            and code_lines(script).count(distributed_roles) == 1,
            'original ignored distributed-role receipts must execute once inside the uploaded receipt root')
    require(code_lines(lanes['protocol-contract']) == code_lines(PROTOCOL_CONTRACT_BLOCK),
            'protocol-contract must retain its complete straight-line command sequence without shell control flow that skips tests or swallows failures')
    require(code_lines(lanes['repository-truth']) == code_lines(REPOSITORY_TRUTH_BLOCK),
            'W1 post-win controls and all retained repository-truth commands require one straight-line lane without skipped or swallowed failures')
    require(code_lines(lanes['external-evidence-contract']) == code_lines(EXTERNAL_EVIDENCE_CONTRACT_BLOCK),
            'external-evidence-contract must retain its complete straight-line command sequence without skipped or swallowed failures')
    require(code_lines(lanes['fuzz-smoke']) == code_lines(NATIVE_CONSENSUS_ORACLE_BLOCK),
            'native-domain and historical oracles must retain the complete fuzz-smoke sequence without skipped or swallowed failures')
    require(script.count('python3 formal/pon-nakamoto-v1/test_native_consensus_reference_v1.py') == 1,
            'native-domain oracle must execute exactly once in fuzz-smoke')
    for command in ('python3 scripts/ci/check_completion_evidence.py --historical',
                    'python3 scripts/ci/test_completion_evidence.py'):
        require(code_lines(lanes['external-evidence-contract']).count(command) == 1
                and code_lines(script).count(command) == 1,
                'historical completion evidence controls must execute exactly once in external-evidence-contract')
    dispatch_prefix = ('#!/usr/bin/env bash\nset -euo pipefail\n'
                       'export RUST_TEST_THREADS="${RUST_TEST_THREADS:-1}"\n'
                       'case "${1:?required job}" in\n')
    dispatch_suffix = "  *) printf '%s\\n' 'unknown CI job' >&2; exit 2 ;;\nesac\n"
    reconstructed = dispatch_prefix + ''.join(
        '  ' + name + ')\n' + block + '    ;;\n' for name, block in pairs) + dispatch_suffix
    require(script == reconstructed,
            'straight-line lane dispatch must not wrap or swallow the selected lane')


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError('CI contract: ' + message)


def check_from_zero_host_call(text: str, exact_block: str) -> None:
    require(text.count('python3 scripts/ci/run_from_zero_native.py') == 1
            and text.count('python3 scripts/ci/run_from_zero_host.py') == 1
            and exact_block in text,
            'one unchanged from-zero argv must run through the original fixed Host parent')


HISTORY_HOST_STEPS = '''      - name: Build the original long-history test separately from measurement
        id: history_build
        if: ${{ !cancelled() && steps.source.outcome == 'success' && steps.toolchain.outcome == 'success' && matrix.campaign == 'history' }}
        run: python3 scripts/ci/run_history_native.py --prepare --out "$TRNM_CI_RECEIPT_DIR/history-native"
      - name: Execute 4105 real work blocks and paid public full sync
        if: ${{ !cancelled() && steps.history_build.outcome == 'success' && matrix.campaign == 'history' }}
        run: python3 scripts/ci/run_from_zero_host.py -- python3 scripts/ci/run_history_native.py --out "$TRNM_CI_RECEIPT_DIR/history-native"
'''
PUSH_SOURCE_HEAD = "${{ github.event_name == 'push' && needs.push-source-context.outputs.head || github.event.pull_request.head.sha }}"
PUSH_SOURCE_BASE = "${{ github.event_name == 'push' && needs.push-source-context.outputs.base || github.event.pull_request.base.sha }}"
PUSH_SOURCE_MERGE = "${{ github.event_name == 'push' && needs.push-source-context.outputs.merge || github.sha }}"
PUSH_SOURCE_SELECTED = ("${{ matrix.source == 'head' && (github.event_name == 'push' && "
    "needs.push-source-context.outputs.head || github.event.pull_request.head.sha) || "
    "(github.event_name == 'push' && needs.push-source-context.outputs.merge || github.sha) }}")
PUSH_SOURCE_JOB_GUARD = (
    "    needs: push-source-context\n"
    "    if: ${{ !cancelled() && (github.event_name == 'pull_request' || "
    "needs.push-source-context.result == 'success') }}\n")
HISTORY_EXPECTED_SOURCE = "      TRNM_EXPECTED_SOURCE_SHA: " + PUSH_SOURCE_SELECTED + "\n"
PUSH_SOURCE_LANES = {
    'pon-priority-acceptance.yml': {
        'native-priorities': '$RUNNER_TEMP/priority-observations'},
    'pon-w1-work-security.yml': {
        'false-trace-reuse': '$RUNNER_TEMP/w1-security-$SOURCE_KIND-${{ matrix.arch }}-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT',
        'legal-strategy': '$RUNNER_TEMP/$LEGAL_CAPTURE_PREFIX-$SOURCE_KIND-${{ matrix.arch }}-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT',
        'legal-factorial': '$RUNNER_TEMP/w1-legal-factorial-$SOURCE_KIND-${{ matrix.arch }}-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT',
        'fresh-challenge-service': '$RUNNER_TEMP/w1-fresh-service-$SOURCE_KIND-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT',
        'rank-batch-v5': '$RUNNER_TEMP/w1-rank-batch-$SOURCE_KIND-${{ matrix.arch }}-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT'},
}


def check_integration_push_workflow(text: str, name: str) -> None:
    """The added event must preserve PR sources and every original native lane."""
    header, body = text.split('\njobs:\n', 1)
    events = header.split('on:\n', 1)[1].split('\npermissions:', 1)[0]
    require(re.findall(r'(?m)^  ([a-z_]+):', events) == ['push', 'pull_request']
            and events.startswith('  push:\n    branches:\n      - fix/chain-six-axis-performance-20261103\n'),
            'only the original integration push is added alongside pull_request')
    require(all(value not in text for value in ('pull_request_target', 'continue-on-error',
                'contents: write', 'GITHUB_EVENT_NAME=', 'GITHUB_SHA=')),
            'push cannot gain writes, hide failures or impersonate a PR event')
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)', body)
    jobs, lanes = dict(pairs), PUSH_SOURCE_LANES[name]
    retained = {'retained-pressure-failure'} if name == 'pon-priority-acceptance.yml' else set()
    require(len(jobs) == len(pairs) and set(jobs) == set(lanes) | retained | {'push-source-context'},
            'all original jobs and one push resolver remain explicit')
    resolver = jobs['push-source-context']
    require("    if: github.event_name == 'push'\n" in resolver
            and '          ref: ${{ github.sha }}\n' in resolver
            and '          fetch-depth: 0\n' in resolver
            and '          persist-credentials: false\n' in resolver
            and 'integration_push_source.py resolve --output "$RUNNER_TEMP/integration-push-source/context.json"' in resolver
            and 'python3 scripts/ci/test_integration_push_source.py' in resolver
            and 'verify_ci_source.py --kind head --expected-head "$GITHUB_SHA"' in resolver
            and '        if: always()\n' in resolver,
            'one real push resolver freezes and retains independently checked source')
    for key in ('head', 'base', 'merge', 'context', 'context_sha256'):
        require(f'      {key}: ${{{{ steps.resolve.outputs.{key} }}}}\n' in resolver,
                'source outputs come only from the resolver')
    for lane, output in lanes.items():
        block = jobs[lane]
        require(PUSH_SOURCE_JOB_GUARD in block and 'source: [head, prospective-merge]\n' in block,
                'native head and merge lanes require their push resolver without skipping PRs')
        for key, expression in (('HEAD', PUSH_SOURCE_HEAD), ('BASE', PUSH_SOURCE_BASE),
                                ('MERGE', PUSH_SOURCE_MERGE)):
            require('      EXPECTED_' + key + ': ' + expression + '\n' in block,
                    'native lane preserves PR inputs and exact frozen push outputs')
        selected_key = 'TRNM_EXPECTED_SOURCE_SHA' if lane == 'native-priorities' else 'EXPECTED_SOURCE'
        require('      ' + selected_key + ': ' + PUSH_SOURCE_SELECTED + '\n' in block,
                'selected head or merge is bound to its source context')
        require("        if: github.event_name == 'push'\n" in block
                and 'PUSH_SOURCE_CONTEXT: ${{ needs.push-source-context.outputs.context }}\n' in block
                and 'PUSH_SOURCE_CONTEXT_SHA256: ${{ needs.push-source-context.outputs.context_sha256 }}\n' in block
                and block.count('integration_push_source.py materialize --kind "$SOURCE_KIND" --context-json "$PUSH_SOURCE_CONTEXT" --context-sha256 "$PUSH_SOURCE_CONTEXT_SHA256" --output "$RUNNER_TEMP/integration-push-context.json"') == 1
                and block.count('python3 scripts/ci/verify_ci_source.py "${args[@]}"') == 2,
                'each push lane reproduces the real merge before both original source checks')
        require("        if: always() && github.event_name == 'push'\n" in block
                and '          push_context_out="' + output + '"\n' in block
                and '          cp "$RUNNER_TEMP/integration-push-context.json" "$push_context_out/push-source-context.json"\n' in block,
                'each lane retains its context even after native or materialization failure')
        if lane == 'native-priorities':
            require('runner: [ubuntu-24.04, ubuntu-24.04-arm]\n' in block
                    and 'campaign: [service-model, state, history]\n' in block,
                    'all twelve original priority lanes remain')
        elif lane != 'fresh-challenge-service':
            require('arch: [x64, arm64]\n' in block, 'both original W1 architectures remain')
    require('version: [v1, v2]\n' in jobs.get('legal-strategy', '')
            or name == 'pon-priority-acceptance.yml', 'both original legal-strategy versions remain')


def check_history_host_call(text: str) -> str:
    require(text.count(HISTORY_HOST_STEPS) == 1
            and text.count('python3 scripts/ci/run_history_native.py') == 2,
            'history retains one exact build and one whole native test under the fixed Host')
    require(text.count(HISTORY_EXPECTED_SOURCE) == 1
            and text.count('    timeout-minutes: 180\n') == 1,
            'history retains the event-selected source and original 180-minute job budget')
    # Remove only the two exact checked history steps. The original from-zero
    # call must still occur exactly once; no arbitrary second Host command is allowed.
    return text.replace(HISTORY_HOST_STEPS, '')


def check_from_zero_host_callsites(root: Path) -> None:
    for name in PUSH_SOURCE_LANES:
        check_integration_push_workflow((root / '.github/workflows' / name).read_text(), name)
    command = ('python3 scripts/ci/run_from_zero_host.py -- '
               'python3 scripts/ci/run_from_zero_native.py --out ')
    workflow_command = '        run: ' + command + '"$TRNM_CI_RECEIPT_DIR/from-zero-native"\n'
    script = (root / 'scripts/ci/ci_job.sh').read_text()
    check_from_zero_host_call(script,
        '  protocol-contract)\n' + PQ_MIGRATION_CONFORMANCE_PREFIX + ROOT_RECOVERY_NATIVE_BLOCK + '    ' + command
        + '"${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/from-zero-native"\n')
    protocol = re.search(r'(?ms)^  protocol-contract\)\n(.*?)(?=^    ;;$)', script)
    native_prefix = code_lines(PQ_MIGRATION_CONFORMANCE_PREFIX + ROOT_RECOVERY_NATIVE_BLOCK)
    require(protocol is not None and code_lines(protocol[1])[:len(native_prefix)] == native_prefix,
            'root native suites precede the retained original Host call in protocol-contract')
    check_from_zero_host_call((root / '.github/workflows/trnm-required-baseline.yml').read_text(),
        '      - name: Execute exact native from-zero service controls\n'
        '        if: always()\n' + workflow_command)
    priority = check_history_host_call((root / '.github/workflows/pon-priority-acceptance.yml').read_text())
    check_from_zero_host_call(priority,
        '      - name: Execute original release from-zero controls\n'
        "        if: ${{ !cancelled() && steps.source.outcome == 'success' && "
        "steps.toolchain.outcome == 'success' && matrix.campaign == 'service-model' }}\n"
        + workflow_command)
    require('        run: python3 scripts/ci/test_from_zero_host_ci.py\n' in
            (root / '.github/workflows/trnm-required-baseline.yml').read_text(),
            'required repository-truth retains public Host CI refusal controls')


def check_w1_reuse_v3(block: str) -> None:
    # This explicit observation lane cannot replace any retained work/cost gate.
    # Exact steps bind the original runner, budgets and fail-closed raw reader.
    require(block == W1_REUSE_V3_JOB.split("\n", 1)[1],
            'four exact W1 V3 head/merge native lanes with retained failure artifacts')


MANUAL_RESEARCH_WORKFLOWS = {
    'pon-native-campaign-qualification.yml': 'PoN original native campaign',
    'pon-fixed-host-root-f0.yml': 'PoN fixed Host ROOT F0 diagnostic',
}


def check_manual_research_workflows(root: Path) -> None:
    """Keep these two historical experiments behind their explicit manual event.

    This is a narrow static trigger contract, not experiment execution or
    qualification. The original jobs, source guards and failure readers remain.
    """
    for name, title in MANUAL_RESEARCH_WORKFLOWS.items():
        source = root / '.github/workflows' / name
        require(source.is_file() and not source.is_symlink(),
                'manual research workflow must be a regular file: ' + name)
        text = source.read_text()
        prefix = ('name: ' + title + '\n'
                  'on:\n'
                  '  workflow_dispatch:\n'
                  'permissions:\n')
        require(text.startswith(prefix),
                'manual research workflow requires its sole explicit dispatch event: ' + name)
        # A second event mapping after jobs, quoted/aliased root key, or another
        # YAML document must not override the already checked event block.
        top_level = [line for line in text.splitlines()
                     if line and not line[0].isspace() and not line.startswith('#')]
        require(top_level == ['name: ' + title, 'on:', 'permissions:',
                              'concurrency:', 'jobs:'],
                'manual research workflow has noncanonical top-level structure: ' + name)


def check_inline_source_pins(root: Path) -> int:
    """Check existing literal blob guards before CI spends a native build.

    This does not add pins or authenticate source execution. The workflow's
    original guard remains authoritative; a reviewed source edit must update
    its corresponding literal rather than silently skipping the guard.
    """
    count = 0
    pattern = re.compile(r'test "\$\(git hash-object ([A-Za-z0-9_./-]+)\)" = ([0-9a-f]{40})')
    for workflow in sorted((root / '.github/workflows').glob('*.yml')):
        for line_number, line in enumerate(workflow.read_text().splitlines(), 1):
            line = line.strip()
            if line.startswith('#') or 'git hash-object' not in line:
                continue
            context = f'{workflow.relative_to(root)}:{line_number}'
            match = pattern.fullmatch(line)
            require(match is not None, 'unsupported inline source guard: ' + context)
            path, expected = match.groups()
            require(not path.startswith('/') and all(part not in ('', '.', '..')
                    for part in path.split('/')), 'noncanonical inline source path: ' + context)
            source = root / path
            require(source.is_file() and not source.is_symlink(),
                    'missing regular inline source: ' + context)
            raw = source.read_bytes()
            actual = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                                  usedforsecurity=False).hexdigest()
            require(actual == expected, f'inline source pin differs: {context}: {path}: '
                    f'expected {expected}, observed {actual}')
            count += 1
    return count



# Keep the original 52-control roster and the first seven supplemental names.
# Four additional PQ account-scope controls extend the source-reviewed
# supplement without reinterpreting any prior execution.
PQ_SYSTEM_REQUIRED_MANIFEST = 'config/pon/pq-system-required-tests-v1.json'
PQ_SYSTEM_SUPPLEMENTAL_MANIFEST = 'config/pon/pq-system-supplemental-tests-v1.json'
PQ_SYSTEM_REQUIRED_NAMES_SHA256 = '98eb15dbccb48e365771ce98dd611d1a6786bbd53af5d120fbe2c92a53ffbbed'
PQ_SYSTEM_SUPPLEMENTAL_NAMES = (
    "ingress::account_scope_tests::invalid_account_scope_refuses_classical_session_and_signed_request",
    "ingress::account_scope_tests::current_local_scope_refuses_previously_valid_classical_request",
    "ingress::account_scope_tests::invalid_account_scope_never_connects_or_advances_classical_clients",
    "ingress::account_scope_tests::valid_development_scope_retains_classical_signature_and_socket_path",
    "ingress::account_scope_tests::explicit_pq_selector_retains_classical_route_refusal_precedence",
    "pq_rollback_witness::tests::live_retry_refuses_changed_durable_predecessor_at_the_same_head",
    "pq_rollback_witness::tests::cold_reopen_refuses_database_retry_history_and_accepts_new_successors",
    "ingress::account_scope_tests::invalid_account_scope_refuses_pq_network_policy",
    "ingress::account_scope_tests::invalid_account_scope_never_connects_pq_history_client",
    "ingress::account_scope_tests::changed_native_pq_configuration_refuses_network_entry",
    "ingress::account_scope_tests::valid_account_scope_retains_pq_policy_and_history_socket_path",
)
PQ_SYSTEM_JOB_HEADER = r'''    name: PQ network and witness (${{ matrix.runner }}, ${{ matrix.source }})
    strategy:
      fail-fast: false
      matrix:
        runner: [ubuntu-24.04, ubuntu-24.04-arm]
        source: [head, prospective-merge]
    runs-on: ${{ matrix.runner }}
    timeout-minutes: 90
    env:
      CARGO_BUILD_JOBS: "2"
      CARGO_INCREMENTAL: "0"
      RUST_TEST_THREADS: "1"
      PYTHONDONTWRITEBYTECODE: "1"
      SOURCE_KIND: ${{ matrix.source }}
      EXPECTED_HEAD: ${{ github.event.pull_request.head.sha }}
      EXPECTED_BASE: ${{ github.event.pull_request.base.sha }}
      EXPECTED_TESTED: ${{ matrix.source == 'head' && github.event.pull_request.head.sha || github.sha }}
    steps:
'''
PQ_SYSTEM_BUILD_STEP = r'''      - name: Record compiler, exact locked graph and formatting
        id: pq_build
        shell: bash
        run: |
          set -euo pipefail
          bash "$PQ_OUT/run-command.sh" compiler rustc +1.95.0 -Vv
          bash "$PQ_OUT/run-command.sh" locked-graph cargo +1.95.0 metadata --locked --manifest-path trillionnium/Cargo.toml --format-version 1
          bash "$PQ_OUT/run-command.sh" format cargo +1.95.0 fmt --manifest-path trillionnium/Cargo.toml --all -- --check
          bash "$PQ_OUT/run-command.sh" build cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib --all-features --no-run --message-format=json
'''
PQ_SYSTEM_REQUIRED_STEP = r'''      - name: Execute every required native effect and rejection control
        shell: bash
        run: |
          set -euo pipefail
          bash "$PQ_OUT/run-command.sh" native-registry cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib --all-features -- --list
          python3 - "$PQ_OUT/required-tests.tsv" "$PQ_OUT/native-registry.log" <<'PY'
          import json, re, sys
          from pathlib import Path
          value = json.loads(Path('config/pon/pq-system-required-tests-v1.json').read_text())
          assert value['schema'] == 'trnm-pq-system-required-tests-v1'
          assert all(value.get(key) is False for key in (
              'whole_chain_quantum_security_qualified', 'original_business_budgets_changed'))
          tests = value['tests']
          assert type(value['expected_meaningful_controls']) is int
          assert len(tests) == value['expected_meaningful_controls'] and len(set(tests)) == len(tests)
          assert len(tests) == 52
          assert all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*', x) for x in tests)
          assert not set(tests) & set(value['child_process_harnesses_not_counted'])
          registered = re.findall(r'^([A-Za-z0-9_:]+): test$', Path(sys.argv[2]).read_text(), re.M)
          assert len(registered) == len(set(registered)) and all(registered.count(name) == 1 for name in tests)
          with Path(sys.argv[1]).open('x') as output:
              output.write(''.join(f'native-{i:02d}\t{name}\n' for i, name in enumerate(tests)))
          print(json.dumps({'scope': 'registry-presence-only', 'required_controls': 52,
              'whole_chain_quantum_security_qualified': False}, sort_keys=True))
          PY
          failed=0
          while IFS=$'\t' read -r label selector; do
            if ! bash "$PQ_OUT/run-command.sh" "$label" cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib --all-features "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$PQ_OUT/$label.log" --test "$selector" > "$PQ_OUT/$label-execution.json"; then
              failed=1
            fi
          done < "$PQ_OUT/required-tests.tsv"
          test "$failed" = 0
'''
PQ_SYSTEM_SUPPLEMENTAL_STEP = r'''      - name: Execute supplemental account scope and witness retry controls
        if: ${{ !cancelled() && steps.pq_build.outcome == 'success' }}
        shell: bash
        run: |
          set -euo pipefail
          python3 - "$PQ_OUT/supplemental-tests.tsv" <<'PY'
          import json, re, sys
          from pathlib import Path
          retained_path = 'config/pon/pq-system-required-tests-v1.json'
          retained = json.loads(Path(retained_path).read_text())
          value = json.loads(Path('config/pon/pq-system-supplemental-tests-v1.json').read_text())
          assert value['schema'] == 'trnm-pq-system-supplemental-tests-v1'
          assert value['scope'] == 'account-scope-and-witness-retry-provenance-only'
          assert value['whole_chain_quantum_security_qualified'] is False
          assert value['original_business_budgets_changed'] is False
          assert value['retained_roster'] == retained_path
          assert type(value['retained_meaningful_controls']) is int and value['retained_meaningful_controls'] == 52
          assert retained['schema'] == 'trnm-pq-system-required-tests-v1'
          assert retained['expected_meaningful_controls'] == len(retained['tests']) == 52
          tests = value['tests']
          assert type(value['expected_meaningful_controls']) is int and value['expected_meaningful_controls'] == 11
          assert isinstance(tests, list) and len(tests) == len(set(tests)) == 11
          assert all(isinstance(x, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*', x) for x in tests)
          assert not set(tests) & (set(retained['tests']) | set(retained['child_process_harnesses_not_counted']))
          Path(sys.argv[1]).write_text(''.join(f'native-supplemental-{i:02d}\t{name}\n' for i, name in enumerate(tests)))
          PY
          failed=0
          while IFS=$'\t' read -r label selector; do
            if ! bash "$PQ_OUT/run-command.sh" "$label" cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib --all-features "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$PQ_OUT/$label.log" --test "$selector" > "$PQ_OUT/$label-execution.json"; then
              failed=1
            fi
          done < "$PQ_OUT/supplemental-tests.tsv"
          test "$failed" = 0
'''

# Pin live-owner continuity, complete-request fencing and bounded probe policy.
# This source contract does not qualify any native execution or security bound.
PQ_CHECKPOINT_OWNERSHIP_STEP = r'''      - name: Require admitted migration handoff and checkpoint endpoint ownership
        if: ${{ !cancelled() && steps.pq_build.outcome == 'success' }}
        shell: bash
        run: |
          set -euo pipefail
          failed=0
          for selector in \
            store::pq_migration_inventory::handoff_tests::admitted_restricted_source_handoff_preserves_nonce_liability_and_claim_on_cold_open \
            store::pq_migration_inventory::handoff_tests::admitted_source_handoff_refuses_wrong_registry_pins_and_unsupported_source_rows; do
            label="migration-${selector##*::}"
            if ! bash "$PQ_OUT/run-command.sh" "$label" cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib --all-features "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$PQ_OUT/$label.log" --test "$selector" > "$PQ_OUT/$label-execution.json"; then
              failed=1
            fi
          done
          for selector in \
            rejected_nonprivate_socket_parent_does_not_unlink_existing_listener \
            different_admitted_journal_cannot_replace_a_live_checkpoint_endpoint \
            copied_lease_record_cannot_replace_a_live_checkpoint_endpoint \
            connect_only_probe_preserves_live_owner_and_journal \
            complete_checkpoint_request_rejects_a_copied_lease_replacement; do
            label="checkpoint-$selector"
            if ! bash "$PQ_OUT/run-command.sh" "$label" cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-checkpoint-store --test socket_ownership "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$PQ_OUT/$label.log" --test "$selector" > "$PQ_OUT/$label-execution.json"; then
              failed=1
            fi
          done
          for selector in \
            socket_owner_v1::tests::saturated_copied_lease_refuses_without_unlink_and_allows_dead_recovery \
            socket_owner_v1::tests::endpoint_lease_prevents_live_socket_replacement_and_permits_owner_restart \
            socket_owner_v1::probe_policy_tests::connected_listener_is_not_stale \
            socket_owner_v1::probe_policy_tests::explicit_refusal_is_only_recovery_case \
            socket_owner_v1::probe_policy_tests::every_other_error_stays_refused \
            socket_owner_v1::probe_policy_tests::linux_eagain_and_einprogress_are_not_dead_listener \
            socket_owner_v1::unsupported_probe_tests::other_unix_policy_never_probes_or_authorizes_replacement; do
            label="checkpoint-probe-${selector##*::}"
            if ! bash "$PQ_OUT/run-command.sh" "$label" cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml -p trnm-checkpoint-store --lib "$selector" -- --exact --show-output --test-threads=1; then
              failed=1
            elif ! python3 scripts/ci/check_required_native_test.py "$PQ_OUT/$label.log" --test "$selector" > "$PQ_OUT/$label-execution.json"; then
              failed=1
            fi
          done
          test "$failed" = 0
'''

def check_cell_current_api_workflow(text: str) -> None:
    """Require the source-bound reader in its complete executable native step."""
    header, separator, body = text.partition('\njobs:\n')
    require(bool(separator), 'cell current API workflow requires explicit jobs')
    paths = re.findall(r'^      - ([A-Za-z0-9_./*-]+)$', header, re.M)
    require(paths.count('scripts/ci/check_cell_current_api_readback.py') == 1,
            'cell current API reader changes must trigger its native workflow')
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)', body)
    jobs = dict(pairs)
    require(len(jobs) == len(pairs), 'cell current API workflow jobs must be unique')
    job = jobs.get('primitive-interoperability', '')
    steps = re.findall(r'(?ms)^      - name: .*?(?=^      - |\Z)', job)
    marker = '      - name: Run independent primitives on the exact candidate\n'
    observed = [step for step in steps if step.startswith(marker)]
    require(len(observed) == 1 and code_lines(observed[0]) == code_lines(PQ_CELL_CURRENT_API_STEP),
            'cell current API controls, native doctest and reader require the complete executable step without skipped or swallowed failures')
    for label in ('cell-current-api-reader-controls', 'cell-current-api', 'cell-current-api-readback'):
        command = next(line for line in code_lines(PQ_CELL_CURRENT_API_STEP)
                       if '--label ' + label + ' --output ' in line)
        require(code_lines(text).count(command) == 1,
                'cell current API command must execute once in its original source recorder: ' + label)


def check_pq_release_authority_controls(root: Path) -> dict:
    """Pin the complete release roster and its actual hosted execution wiring.

    This is a source contract, not a native test observation. The workflow must
    independently compare the real binary registry and read back each exact run.
    The separate Python suite is explicitly limited to codec/policy test doubles.
    """
    for relative in (PQ_RELEASE_WORKFLOW, PQ_RELEASE_MANIFEST, *PQ_ROOT_HARNESS_FILES):
        source = root / relative
        require(source.is_file() and not source.is_symlink(),
                'PQ release controls require a regular source: ' + relative)
    manifest = json.loads((root / PQ_RELEASE_MANIFEST).read_text())
    counts = {group: count for group, (count, _) in PQ_RELEASE_GROUPS.items()}
    counts['complete_release'] = 55
    require(isinstance(manifest, dict)
            and manifest.get('schema') == 'trnm-pq-release-authority-required-tests-v2'
            and manifest.get('package') == 'trnm-release-bundle'
            and manifest.get('harness') == 'lib'
            and manifest.get('platform_scope') == 'unix'
            and manifest.get('scope') == PQ_RELEASE_SCOPE
            and isinstance(manifest.get('expected_controls'), dict)
            and manifest['expected_controls'] == counts
            and all(type(value) is int for value in manifest['expected_controls'].values())
            and all(manifest.get(key) is False for key in (
                'authorization_results_cached', 'signature_results_cached', 'performance_qualified',
                'production_activation', 'consensus_authority', 'whole_chain_quantum_security_qualified')),
            'PQ release manifest must retain the exact Unix 37 + 6 + 9 + 3 partition and limited scope')
    groups = {}
    for group, (count, expected) in PQ_RELEASE_GROUPS.items():
        names = manifest.get(group + '_tests')
        require(isinstance(names, list) and len(names) == count
                and all(isinstance(name, str) and re.fullmatch(
                    r'[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*', name) for name in names)
                and len(set(names)) == count
                and hashlib.sha256(('\n'.join(names) + '\n').encode()).hexdigest() == expected,
                'PQ release reviewed test names changed: ' + group)
        groups[group] = set(names)
    complete = manifest.get('complete_release_tests')
    require(sum(len(names) for names in groups.values()) == len(set().union(*groups.values())) == 55
            and complete == sorted(set().union(*groups.values())),
            'PQ release complete registry must contain exactly all 55 distinct reviewed Unix tests')

    module = ast.parse((root / PQ_ROOT_HARNESS_FILES[1]).read_text())
    classes = [node for node in module.body
               if isinstance(node, ast.ClassDef) and node.name == 'RootQuorumResearchTests']
    require(len(classes) == 1, 'PQ root harness requires its one explicit test-double class')
    names = sorted(node.name for node in classes[0].body
                   if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
    require(len(names) == len(set(names)) == 18
            and hashlib.sha256(('\n'.join(names) + '\n').encode()).hexdigest()
            == PQ_ROOT_HARNESS_NAMES_SHA256,
            'PQ root harness must retain the exact 18 codec/policy test doubles')

    text = (root / PQ_RELEASE_WORKFLOW).read_text()
    check_cell_current_api_workflow(text)
    header, separator, body = text.partition('\njobs:\n')
    require(bool(separator), 'PQ workflow requires an explicit jobs mapping')
    paths = re.findall(r'^      - ([A-Za-z0-9_./*-]+)$', header, re.M)
    for relative in ('trillionnium/**', PQ_RELEASE_MANIFEST, PQ_RELEASE_WORKFLOW,
                     *PQ_ROOT_HARNESS_FILES, 'scripts/ci/check_ci_contract.py',
                     'scripts/ci/test_ci_contract.py', 'scripts/ci/check_required_native_test.py',
                     'scripts/ci/pinned_native_process.py'):
        require(paths.count(relative) == 1,
                'PQ workflow must trigger for each release/harness control source: ' + relative)
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)', body)
    jobs = dict(pairs)
    job = jobs.get('primitive-interoperability', '')
    require(len(jobs) == len(pairs) and job.startswith(PQ_RELEASE_JOB_HEADER)
            and 'continue-on-error' not in job and not re.search(r'^    if:', job, re.M),
            'PQ release controls retain both native runners and head/merge sources without skipped failures')
    for step in (PQ_RELEASE_AUTHORITY_STEP, PQ_ROOT_HARNESS_STEP):
        require(job.count(step) == text.count(step) == 1,
                'PQ release registry, exact execution and harness readback must remain complete')
    require(job.count(PQ_RELEASE_REGRESSION_COMMAND) == 1
            and job.index(PQ_RELEASE_REGRESSION_COMMAND) < job.index(PQ_RELEASE_AUTHORITY_STEP)
            < job.index(PQ_ROOT_HARNESS_STEP),
            'PQ complete component regression precedes all 55 exact Unix executions and 18 Python controls')
    return {'complete_release': 55, 'platform_scope': 'unix', 'groups': {group: count for group, (count, _) in PQ_RELEASE_GROUPS.items()},
            'python_test_doubles': 18, 'tests_executed': False}



def check_pq_system_required_controls(root: Path) -> dict:
    """Keep 52 retained controls and eleven supplemental exact runs mandatory.

    This inspects source selection and failure propagation only. Each hosted
    native run still needs the existing per-command source recorder and the
    named-libtest transcript reader; this function does not execute Rust tests.
    """
    for relative in (PQ_RELEASE_WORKFLOW, PQ_SYSTEM_REQUIRED_MANIFEST,
                     PQ_SYSTEM_SUPPLEMENTAL_MANIFEST):
        source = root / relative
        require(source.is_file() and not source.is_symlink(),
                'PQ system controls require a regular source: ' + relative)
    retained = json.loads((root / PQ_SYSTEM_REQUIRED_MANIFEST).read_text())
    require(isinstance(retained, dict)
            and retained.get('schema') == 'trnm-pq-system-required-tests-v1'
            and retained.get('scope') ==
            'explicit PNQ2/PqWitnessV4 component controls; no whole-system qualification'
            and type(retained.get('expected_meaningful_controls')) is int
            and retained['expected_meaningful_controls'] == 52
            and all(retained.get(key) is False for key in (
                'whole_chain_quantum_security_qualified', 'original_business_budgets_changed'))
            and retained.get('child_process_harnesses_not_counted') == [
                'store::pq_rollback_witness::combined_tests::independent_witness_process_child'],
            'PQ system controls must retain the original 52-control scope and counters')
    names = retained.get('tests')
    require(isinstance(names, list) and len(names) == 52
            and all(isinstance(name, str) and re.fullmatch(
                r'[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*', name) for name in names)
            and len(set(names)) == 52
            and hashlib.sha256(('\n'.join(names) + '\n').encode()).hexdigest()
            == PQ_SYSTEM_REQUIRED_NAMES_SHA256,
            'PQ system original 52 reviewed test names changed')

    supplement = json.loads((root / PQ_SYSTEM_SUPPLEMENTAL_MANIFEST).read_text())
    require(isinstance(supplement, dict)
            and supplement.get('schema') == 'trnm-pq-system-supplemental-tests-v1'
            and supplement.get('scope') == 'account-scope-and-witness-retry-provenance-only'
            and supplement.get('retained_roster') == PQ_SYSTEM_REQUIRED_MANIFEST
            and type(supplement.get('retained_meaningful_controls')) is int
            and supplement['retained_meaningful_controls'] == 52
            and type(supplement.get('expected_meaningful_controls')) is int
            and supplement['expected_meaningful_controls'] == 11
            and supplement.get('tests') == list(PQ_SYSTEM_SUPPLEMENTAL_NAMES)
            and not set(PQ_SYSTEM_SUPPLEMENTAL_NAMES) & (
                set(names) | set(retained['child_process_harnesses_not_counted']))
            and all(supplement.get(key) is False for key in (
                'whole_chain_quantum_security_qualified', 'original_business_budgets_changed')),
            'PQ system supplement must require all eleven distinct reviewed full-name controls')

    text = (root / PQ_RELEASE_WORKFLOW).read_text()
    header, separator, body = text.partition('\njobs:\n')
    require(bool(separator), 'PQ system workflow requires an explicit jobs mapping')
    paths = re.findall(r'^      - ([A-Za-z0-9_./*-]+)$', header, re.M)
    for relative in ('trillionnium/**', PQ_SYSTEM_REQUIRED_MANIFEST,
                     PQ_SYSTEM_SUPPLEMENTAL_MANIFEST, PQ_RELEASE_WORKFLOW,
                     'scripts/ci/check_ci_contract.py', 'scripts/ci/test_ci_contract.py',
                     'scripts/ci/check_required_native_test.py',
                     'scripts/ci/record_pq_native_command.py', 'scripts/ci/pinned_native_process.py'):
        require(paths.count(relative) == 1,
                'PQ workflow must trigger for each system control source: ' + relative)
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)', body)
    jobs = dict(pairs)
    job = jobs.get('native', '')
    require(len(jobs) == len(pairs) and job.startswith(PQ_SYSTEM_JOB_HEADER)
            and 'continue-on-error' not in job and not re.search(r'^    if:', job, re.M),
            'PQ system controls retain both native runners, head/merge sources and original budgets')
    for step in (PQ_SYSTEM_BUILD_STEP, PQ_SYSTEM_REQUIRED_STEP, PQ_SYSTEM_SUPPLEMENTAL_STEP):
        require(job.count(step) == text.count(step) == 1,
                'PQ system build and both exact execution/readback steps must remain complete')
    require(PQ_SYSTEM_BUILD_STEP + PQ_SYSTEM_REQUIRED_STEP + PQ_SYSTEM_SUPPLEMENTAL_STEP in job,
            'PQ system build must precede the retained 52 and separate eleven exact control runs')
    require(job.count(PQ_CHECKPOINT_OWNERSHIP_STEP)
            == text.count(PQ_CHECKPOINT_OWNERSHIP_STEP) == 1,
            'PQ checkpoint controls require all four exact runs and failure readback')
    require(PQ_SYSTEM_SUPPLEMENTAL_STEP + PQ_CHECKPOINT_OWNERSHIP_STEP in job,
            'PQ checkpoint controls must follow the unchanged 52-plus-eleven runs')
    return {'retained_meaningful_controls': 52, 'supplemental_meaningful_controls': 11,
            'selected_meaningful_controls': 63, 'tests_executed': False}



# Original typed-pending controls enter the existing pilot command once.
# This checks registration, not execution or resource-owner qualification.
LLM_TYPED_PENDING_TESTS = {
    "test_llm_runtime_exit_initial_pending": {
        "class": "InitialTerminalPendingTests",
        "methods": [
            "test_initial_task_set_shrink_keeps_pending_until_exact_wait4",
            "test_initial_worker_stat_enoent_retains_validated_prefix_without_full_proof",
            "test_constructor_refusal_is_retained_in_same_owner_slot_before_racing_terminal_wait4",
            "test_pending_late_wait4_uses_both_original_deadlines",
            "test_pending_requires_exact_wait4_and_valid_nonzero_resources",
            "test_pending_full_owner_rejects_overcap_nonzero_exit_and_timeout_despite_final_exit0",
            "test_observed_bad_status_or_stat_cannot_be_erased_by_later_enoent",
            "test_successful_task_count_decrease_cannot_rebound_before_or_after_enoent",
            "test_unknown_reads_malformed_fields_and_partial_constructor_fds_refuse",
            "test_pending_new_tid_reappearance_changed_birth_and_reused_fd_are_sticky",
            "test_actual_current_rss_failed_constructor_blocks_immediate_terminal_in_import_and_main",
            "test_failed_slot_never_overwrites_an_earlier_result_or_foreign_owner",
            "test_frozen_original_model_and_v2_v3_bytes_and_old_v4_profile_refusal",
            "test_real_owned_wait4_closes_only_synthetic_initial_roster_gap"
        ]
    },
    "test_llm_runtime_exit_binding_pending": {
        "class": "BindingTerminalPendingTests",
        "methods": [
            "test_held_worker_enoent_in_each_acquisition_read_keeps_original_pending",
            "test_successfully_read_bad_status_is_sticky_before_later_stat_enoent",
            "test_other_task_read_errors_and_enoent_without_roster_loss_refuse",
            "test_pidfd_open_or_fdinfo_failure_is_not_a_held_task_read",
            "test_group_or_leader_read_failure_never_creates_binding_pending",
            "test_real_supervise_and_owned_wait4_close_only_with_original_resource_rules",
            "test_pending_unknown_wrong_wait_and_missing_receipts_cannot_close",
            "test_original_whole_deadline_cannot_be_replaced_by_new_pending_window",
            "test_constructor_failure_diagnostic_comes_from_actual_current_rss_call",
            "test_legacy_sources_unchanged_and_previous_v4_source_receipt_refused"
        ]
    },
    "test_llm_runtime_exit_post_binding_retirement": {
        "class": "PostBindingRetirementTests",
        "methods": [
            "test_bound_esrch_in_each_postbinding_read_retains_only_pending",
            "test_unbound_esrch_and_postbinding_other_errors_still_refuse",
            "test_bound_esrch_requires_exact_original_worker_terminal_event",
            "test_terminal_event_cannot_replace_original_binding_or_held_identity",
            "test_event_does_not_qualify_live_reappearing_or_other_missing_worker",
            "test_successful_bad_status_is_not_erased_by_later_bound_esrch",
            "test_postbinding_leader_and_group_esrch_still_refuse",
            "test_roster_change_after_first_retention_check_is_not_hidden",
            "test_one_loss_from_three_threads_does_not_cover_a_later_other_loss",
            "test_previous_v4_source_receipt_remains_closed",
            "test_native_held_proc_read_esrch_and_pidfd_event_use_actual_owned_wait4",
            "test_native_terminal_event_does_not_bypass_exit_rss_or_original_deadline"
        ]
    }
}


def check_typed_pending_worker_controls(root: Path) -> dict:
    pilot_path = root / 'scripts/test_llm_runtime_pilot.py'
    require(pilot_path.is_file() and not pilot_path.is_symlink(),
            'typed pending controls require the regular pilot entry')
    pilot = ast.parse(pilot_path.read_text())
    counts = {}
    for module_name, expected in LLM_TYPED_PENDING_TESTS.items():
        imports = [node for node in ast.walk(pilot)
                   if isinstance(node, ast.ImportFrom) and node.module == module_name]
        require(len(imports) == 1 and imports[0] in pilot.body
                and imports[0].level == 0
                and [(alias.name, alias.asname) for alias in imports[0].names]
                == [(expected['class'], None)],
                'typed pending controls require one unconditional original class import: ' + module_name)
        source = root / 'scripts' / (module_name + '.py')
        require(source.is_file() and not source.is_symlink(),
                'typed pending original control source missing: ' + module_name)
        tree = ast.parse(source.read_text())
        classes = [node for node in tree.body
                   if isinstance(node, ast.ClassDef) and node.name == expected['class']]
        require(len(classes) == 1 and not classes[0].decorator_list
                and [ast.unparse(base) for base in classes[0].bases] == ['unittest.TestCase'],
                'typed pending controls require their undecorated original TestCase: ' + module_name)
        methods = [node for node in classes[0].body
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and node.name.startswith('test_')]
        names = [node.name for node in methods]
        require(len(names) == len(set(names)) == len(expected['methods'])
                and set(names) == set(expected['methods'])
                and all(isinstance(node, ast.FunctionDef) and not node.decorator_list
                        and any(not isinstance(statement, ast.Pass)
                                and not (isinstance(statement, ast.Expr)
                                         and isinstance(statement.value, ast.Constant))
                                for statement in node.body)
                        for node in methods),
                'typed pending controls must retain every original non-skipped method: ' + module_name)
        counts[module_name] = len(methods)
    return {'original_controls': counts, 'selected_original_controls': sum(counts.values()),
            'tests_executed': False}


CHAIN_HEPTA_HISTORY_CPU_PATHS = (
    'scripts/test_pon_history_kernel_cpu_observation.py',
    'scripts/pon_public_v3_phase_read.py',
    'scripts/pon_public_v3_policy_read.py',
    'scripts/ci/run_from_zero_native.py',
)


def check_chain_hepta_history_cpu_workflow(text: str) -> None:
    # Original campaign-reader data-contract tests run on both exact source lanes.
    # An occurrence in an inactive branch, comment or success-masked shell is not a gate.
    header, separator, jobs = text.partition('\npermissions:\n')
    require(bool(separator) and header.startswith(
            'name: Chain Hepta closure evidence contracts\non:\n  pull_request:\n    paths:\n'),
            'Chain Hepta original pull-request source scope')
    for path in CHAIN_HEPTA_HISTORY_CPU_PATHS:
        require(header.count('      - ' + path + '\n') == 1,
                'Chain Hepta original history CPU trigger: ' + path)
    require('continue-on-error' not in text and text.count('\non:\n') == 1 and
            text.count('\njobs:\n') == 1 and
            'jobs:\n  contracts:\n    runs-on: ubuntu-24.04\n' in jobs and
            '        suite: [scope, proof-profile, campaign-reader]\n' in jobs and
            '        lane: [head, prospective-merge]\n' in jobs,
            'Chain Hepta original history CPU exact failure-propagating lanes')
    step = ('      - name: Check the selected evidence contract\n'
            '        run: |\n'
            '          set -euo pipefail\n'
            '          case "$SUITE" in\n'
            '            scope)\n'
            '              python3 scripts/test_cell_learning_scope_join.py -v\n'
            '              python3 scripts/test_cell_learning_training_no_update_join.py -v\n'
            '              ;;\n'
            '            proof-profile)\n'
            '              python3 scripts/ci/test_pq_proof_profile_binding.py -v\n'
            '              python3 scripts/ci/pq_proof_profile_binding.py \\\n'
            '                --expected-profile-descriptor-sha256 ')
    end = ('\n              ;;\n'
           '            campaign-reader)\n'
           '              python3 scripts/ci/test_audit_native_campaign_outcomes.py -v\n'
           '              python3 -B scripts/test_pon_history_kernel_cpu_observation.py -v\n'
           '              ;;\n'
           '            *) exit 2 ;;\n'
           '          esac\n')
    expected = (re.escape(step) + r'[0-9a-f]{64}' + re.escape(end) +
                re.escape('      - name: Recheck the actual source\n'))
    require(len(re.findall(expected, text)) == 1 and
            text.count('      - name: Check the selected evidence contract\n') == 1 and
            text.count('python3 -B scripts/test_pon_history_kernel_cpu_observation.py -v') == 1,
            'Chain Hepta original history CPU command must execute once in campaign-reader')


def validate(root: Path = ROOT) -> dict:
    # Discovery can exit successfully with zero tests when a pattern disappears.
    # These mandatory files are executed explicitly and must also exist at review.
    for name in ('test_useful_cell_numeric_v1.py', 'test_useful_cell_relation_v1.py',
                 'test_useful_cell_execution_v2.py', 'test_useful_cell_relation_v2.py',
                 'test_useful_cell_relation_v2_adversarial.py', 'test_useful_cell_source_guard_v2.py',
                 'test_useful_cell_multimodal_execution_v3.py',
                 'test_useful_cell_multimodal_relation_v3.py',
                 'test_lifecycle_cost_v1.py', 'test_cell_lottery_cost_audit_v1.py',
                 'test_service_work_settlement_v1.py', 'test_four_propositions_v1.py',
                 'test_four_propositions_w1_v2.py',
                 'test_w1_execution_receipt_bridge_v1.py'):
        source = root / 'formal/pon-nakamoto-v1' / name
        require(source.is_file() and not source.is_symlink(),
                'required useful Cell test source is missing: ' + name)
    check_manual_research_workflows(root)
    for relative in CHAIN_HEPTA_HISTORY_CPU_PATHS:
        source = root / relative
        require(source.is_file() and not source.is_symlink(),
                'Chain Hepta original history CPU source is missing: ' + relative)
    check_chain_hepta_history_cpu_workflow(
        (root / '.github/workflows/chain-hepta-closure-candidate.yml').read_text())
    typed_pending_worker_controls = check_typed_pending_worker_controls(root)
    inline_source_pins = check_inline_source_pins(root)
    pq_release_authority_controls = check_pq_release_authority_controls(root)
    pq_system_controls = check_pq_system_required_controls(root)
    check_from_zero_host_callsites(root)
    check_w1_postwin_workflow((root / '.github/workflows/pon-w1-transparent-profile.yml').read_text())
    text = (root / WORKFLOW).read_text()
    body = text.split('\njobs:\n', 1)
    require(len(body) == 2, 'one explicit jobs mapping required')
    pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)', body[1])
    jobs = dict(pairs)
    runtime_requirements = (root / 'scripts/ci/runtime-release-requirements.txt').read_text()
    runtime_pins = '\n'.join(line for line in runtime_requirements.splitlines()
                             if line.strip() and not line.lstrip().startswith('#'))
    require(runtime_pins == RUNTIME_RELEASE_REQUIREMENT and RUNTIME_RELEASE_REQUIREMENT in
            (root / 'scripts/ci/model-runtime-cpu-requirements.txt').read_text(),
            'runtime verifier reuses exactly the reviewed packaging wheel and hash')
    for job, step, execution in (
            ('repository-truth', RUNTIME_RELEASE_PYTHON,
             '      - name: Run actual repository-truth checks\n'),
            ('prospective-merge', MERGE_RUNTIME_RELEASE_PYTHON,
             '      - name: Execute the same lane on the prospective merge\n')):
        require(jobs.get(job, '').count(step) == 1 and step + execution in jobs[job],
                'both repository-truth lanes install the pinned verifier dependency before execution')
    required = json.loads((root / 'config/repository-policy-v1.json').read_text())['required_check_names']
    require(len(jobs) == len(pairs) and set(jobs) == set(required) |
            {'prospective-merge', 'cross-arch-cost', 'cross-arch-cost-consistency',
             'rust-baseline-shards', 'prospective-rust-shards', 'prospective-rust-baseline',
             'cross-arch-w1-reuse-v3'},
            'required head jobs, separate merge matrix and actual cross-architecture costs must remain explicit')
    require('continue-on-error' not in text and 'pull_request_target' not in text and
            'contents: write' not in text and 'self-hosted' not in text,
            'untrusted source may not gain privilege or discard failures')
    require('  contents: read\n' in text, 'read-only repository permission')
    for name, block in jobs.items():
        expected_runner = '${{ matrix.runner }}' if name in {'cross-arch-cost', 'cross-arch-w1-reuse-v3'} else 'ubuntu-24.04'
        require('    runs-on: ' + expected_runner + '\n' in block, name + ' hosted runner')
        require('uses: ' + CHECKOUT in block and '          fetch-depth: 0\n' in block and
                '          persist-credentials: false\n' in block and
                '          ref: ${{ env.TRNM_EXPECTED_SOURCE_SHA }}\n' in block,
                name + ' immutable credential-free checkout')
        if name not in {'cross-arch-cost-consistency', 'rust-baseline', 'prospective-rust-baseline'}:
            require(block.count('name: Set isolated Cargo paths after runner allocation') == 1,
                    name + ' runner-stage isolation')
            require(block.count('"$RUNNER_TEMP" "$GITHUB_JOB" >> "$GITHUB_ENV"') == 2,
                    name + ' isolated Cargo directories')
        require('uses: ' + UPLOAD in block and '        if: always()\n' in block and
                '          if-no-files-found: error\n' in block,
                name + ' retained observations on success and failure')
        if name not in {'prospective-merge', 'prospective-rust-shards', 'prospective-rust-baseline',
                        'cross-arch-w1-reuse-v3'}:
            require(block.count('verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA"') == 2,
                    name + ' exact head before and after execution')
        if name in set(required) - {'rust-baseline'}:
            require(not re.search(r'^    if:', block, re.M), name + ' cannot be conditionally skipped')
            require('        run: bash scripts/ci/ci_job.sh ' + name + '\n' in block,
                    name + ' must execute its actual lane')
    check_w1_reuse_v3(jobs['cross-arch-w1-reuse-v3'])
    costs = jobs['cross-arch-cost']
    require(not re.search(r'^    if:', costs, re.M), 'native architecture execution cannot be skipped')
    require(f'    timeout-minutes: {COST_JOB_TIMEOUT_MINUTES}\n' in costs and
            '      fail-fast: false\n' in costs,
            'architecture job must cover four generation suites and the separate rejection experiment')
    require(COST_JOB_OVERHEAD_SECONDS >= 27 * 60 and
            COST_JOB_TIMEOUT_MINUTES * 60 >= cost_job_budget_seconds(),
            'all generation/rejection capture budgets, termination grace and setup/source/artifact margin must fit')
    require('''        include:
          - arch: x64
            runner: ubuntu-24.04
          - arch: arm64
            runner: ubuntu-24.04-arm
''' in costs, 'two explicit native hosted runner architectures required')
    require('      TRNM_COST_RUNNER_LABEL: ${{ matrix.runner }}\n' in costs and
            '        run: rustup toolchain install 1.95.0 --profile minimal\n' in costs,
            'observed runner label and pinned native release compiler required')
    require('        run: env -u CARGO_INCREMENTAL python3 scripts/ci/run_cross_arch_cost.py --arch "${{ matrix.arch }}"\n' in costs,
            'architecture names are not a substitute for native cost execution')
    require(ZERO_RUN_STEP in costs and text.count(ZERO_RUN_STEP) == 1,
            'separate zero locality native execution must run once in each existing architecture job, including after reused failure')
    require(ZERO_RUN_STEP + ONE_ZERO_RUN_STEP in costs and text.count(ONE_ZERO_RUN_STEP) == 1,
            'one-zero locality must run once after the zero suite, including after either preceding suite failed')
    require(ONE_ZERO_RUN_STEP + MAINTENANCE_RUN_STEP in costs and text.count(MAINTENANCE_RUN_STEP) == 1,
            'fixed maintenance must execute once after the three retained suites including their failure paths')
    require(MAINTENANCE_RUN_STEP + REJECTION_RUN_STEP in costs and text.count(REJECTION_RUN_STEP) == 1,
            'actual legal/Transcript/Product measurements must execute after retained generation suites even on failure')
    require('          name: cost-${{ matrix.arch }}-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_attempt }}\n' in costs,
            'architecture artifacts must be bound to the same head and attempt')
    comparison = jobs['cross-arch-cost-consistency']
    require('    needs: cross-arch-cost\n    if: always()\n' in comparison,
            'comparison must inspect both success and failure outcomes')
    require('uses: ' + DOWNLOAD in comparison and
            '          pattern: cost-*-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_attempt }}\n' in comparison and
            '          merge-multiple: false\n' in comparison,
            'comparison must retrieve both actual current-run artifacts without overwriting either')
    require('        run: python3 scripts/ci/check_cross_arch_cost.py --artifacts "$RUNNER_TEMP/cost-inputs" '
            '--expected-source "$TRNM_EXPECTED_SOURCE_SHA" --output '
            '"$RUNNER_TEMP/ci-observations/cross-arch-comparison.json"\n' in comparison,
            'same-source cross-architecture streams must be checked from actual artifacts')
    require(ZERO_COMPARE_STEP in comparison and text.count(ZERO_COMPARE_STEP) == 1,
            'separate zero locality comparison must inspect actual current-run artifacts even after reused comparison failure')
    require(ZERO_COMPARE_STEP + ONE_ZERO_COMPARE_STEP in comparison and text.count(ONE_ZERO_COMPARE_STEP) == 1,
            'one-zero comparison must inspect its own current-run artifacts after the zero comparison even on earlier failure')
    require(ONE_ZERO_COMPARE_STEP + MAINTENANCE_COMPARE_STEP in comparison and
            text.count(MAINTENANCE_COMPARE_STEP) == 1,
            'fixed maintenance comparison must inspect its separate current-run artifacts after earlier failure')
    require(MAINTENANCE_COMPARE_STEP + REJECTION_COMPARE_STEP in comparison and
            text.count(REJECTION_COMPARE_STEP) == 1,
            'actual rejection comparison must bind both native architectures to this head/run/attempt even on earlier failure')
    merge = jobs['prospective-merge']
    require(re.findall(r'^    timeout-minutes: (.+)$', jobs['protocol-contract'], re.M) ==
            [str(PROTOCOL_JOB_TIMEOUT_MINUTES)],
            'the complete head protocol lane requires its explicit 240-minute orchestration budget')
    require(re.findall(r'^    timeout-minutes: (.+)$', jobs['rust-baseline'], re.M) == ['180'],
            'the complete head Rust suite requires its explicit 180-minute job budget')
    require(re.findall(r'^    timeout-minutes: (.+)$', merge, re.M) ==
            ["${{ matrix.lane == 'protocol-contract' && 240 || matrix.lane == 'rust-baseline' && 180 || 45 }}"],
            'merge protocol and Rust retain their 240/180-minute orchestration budgets; other merge lanes retain 45 minutes')
    require("    if: github.event_name == 'pull_request'\n" in merge, 'merge lane event boundary')
    require('      fail-fast: false\n' in merge, 'all merge lanes retain their outcomes')
    lanes = re.search(r'^        lane: \[([^\]]+)\]$', merge, re.M)
    require(lanes is not None and {p.strip() for p in lanes[1].split(',')} == set(required) - {'rust-baseline'},
            'prospective merge retains four lanes; required Rust uses its separate fail-closed fan-in')
    for line in ['TRNM_EXPECTED_SOURCE_SHA: ${{ github.sha }}',
                 'TRNM_EXPECTED_CANDIDATE_SHA: ${{ github.event.pull_request.head.sha }}',
                 'TRNM_EXPECTED_BASE_SHA: ${{ github.event.pull_request.base.sha }}']:
        require('      ' + line + '\n' in merge, 'merge event identity binding')
    command = ('verify_ci_source.py --kind prospective-merge --expected-head "$TRNM_EXPECTED_CANDIDATE_SHA" '
               '--expected-base "$TRNM_EXPECTED_BASE_SHA" --expected-merge "$TRNM_EXPECTED_SOURCE_SHA"')
    require(merge.count(command) == 2, 'merge parents and source checked before and after execution')
    require('        run: bash scripts/ci/ci_job.sh "${{ matrix.lane }}"\n' in merge,
            'merge uses actual lane execution, not only a source checker')
    # Both required names remain real jobs, even when a dependency failed or
    # was cancelled/skipped. A receipt cannot replace the aggregate job result.
    for kind, worker, fanin in [('head', 'rust-baseline-shards', 'rust-baseline'),
                                ('prospective-merge', 'prospective-rust-shards', 'prospective-rust-baseline')]:
        work, gate = jobs[worker], jobs[fanin]
        for block in (work, gate):
            require(re.findall(r'^    timeout-minutes: (.+)$', block, re.M) == ['180'],
                    'each Rust shard and fan-in retains its original 180-minute budget')
        event = "github.event_name == 'pull_request'"
        conditions = re.findall(r'^    if: (.+)$', work, re.M)
        require(conditions == ([event] if kind == 'prospective-merge' else []), 'Rust shard event boundary')
        condition = "${{ always() && " + event + " }}" if kind == 'prospective-merge' else 'always()'
        require(re.findall(r'^    if: (.+)$', gate, re.M) == [condition] and
                re.findall(r'^    needs: (.+)$', gate, re.M) == [worker], 'Rust fan-in must run after all outcomes')
        require(re.findall(r'^    name: (.+)$', gate, re.M) ==
                ['prospective-merge (rust-baseline)' if kind == 'prospective-merge' else 'rust-baseline'],
                'original required Rust check name')
        require('      fail-fast: false\n      matrix:\n        shard: [runtime, quality]\n' in work and
                '    strategy:' not in gate, 'both required Rust shards execute without fail-fast')
        args = '--kind head --candidate "$TRNM_EXPECTED_SOURCE_SHA" --tested "$TRNM_EXPECTED_SOURCE_SHA"'
        if kind == 'prospective-merge':
            args = '--kind prospective-merge --candidate "$TRNM_EXPECTED_CANDIDATE_SHA" --base "$TRNM_EXPECTED_BASE_SHA" --tested "$TRNM_EXPECTED_SOURCE_SHA"'
            for block in (work, gate):
                for line in ['TRNM_EXPECTED_SOURCE_SHA: ${{ github.sha }}',
                             'TRNM_EXPECTED_CANDIDATE_SHA: ${{ github.event.pull_request.head.sha }}',
                             'TRNM_EXPECTED_BASE_SHA: ${{ github.event.pull_request.base.sha }}']:
                    require('      ' + line + '\n' in block, 'Rust shard merge identity')
                require(block.count(command) == 2, 'Rust merge checked before and after')
        run = 'python3 scripts/ci/rust_baseline_shards.py run ' + args + ' --shard "${{ matrix.shard }}" --output "$RUNNER_TEMP/ci-observations/rust-shard.json"'
        check = 'python3 scripts/ci/rust_baseline_shards.py check ' + args + ' --inputs "$RUNNER_TEMP/rust-shards" --dependency-result "$TRNM_RUST_SHARD_RESULT" --output "$RUNNER_TEMP/ci-observations/rust-fanin.json"'
        require('      - name: Run retained Rust shard\n        run: ' + run + '\n' in work and
                work.count('rust_baseline_shards.py ') == 1, 'real retained Rust shard execution')
        require('      - name: Require both successful exact-source Rust shards\n        if: always()\n        run: ' + check + '\n' in gate and
                gate.count('rust_baseline_shards.py ') == 1 and
                '      TRNM_RUST_SHARD_RESULT: ${{ needs.' + worker + '.result }}\n' in gate,
                'Rust fan-in must require dependency success and exact receipts after failure')
        artifact = 'rust-shard-' + kind + '-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_attempt }}'
        require('          name: rust-observations-' + kind + '-${{ env.TRNM_EXPECTED_SOURCE_SHA }}-${{ github.run_attempt }}-${{ matrix.shard }}\n' in work and
                '          path: ${{ runner.temp }}/ci-observations/\n' in work and
                '          path: |\n            ${{ runner.temp }}/ci-observations/rust-shard.json\n            ${{ runner.temp }}/ci-observations/rust-shard.sh\n' in work,
                'full native evidence retained separately from lightweight fan-in proof')
        require('          name: ' + artifact + '-${{ matrix.shard }}\n' in work and
                '          pattern: ' + artifact + '-*\n' in gate and
                'uses: ' + DOWNLOAD in gate and '          path: ${{ runner.temp }}/rust-shards/\n' in gate and
                '          merge-multiple: false\n' in gate, 'distinct current-source current-attempt shard artifacts')
    for suite in ROOT_RECOVERY_TEST_FILES:
        path = root / suite
        require(path.is_file() and not path.is_symlink(),
                'root recovery CI suite must remain a regular source file: ' + suite)
    script = (root / 'scripts/ci/ci_job.sh').read_text()
    check_independent_conformance(script, set(required))
    require('    python3 scripts/ci/run_fuzz_smoke.py\n' in script,
            'instrumented fuzz execution missing')
    require(all(SIGNED_STATE_PYTHON in jobs[name] for name in
                ('rust-baseline-shards', 'prospective-rust-shards')) and
            "if: matrix.lane == 'protocol-contract' || matrix.lane == 'external-evidence-contract' || matrix.lane == 'rust-baseline'" in merge,
            'both Rust lanes require the pinned isolated signed-state oracle dependencies')
    require('    python3 scripts/ci/run_supply_chain.py\n' in script,
            'locked dependency checks missing')
    require('    python3 scripts/ci/test_cross_arch_cost.py\n' in script,
            'cross-architecture evidence negative checks missing')
    lane_pairs = re.findall(r'(?ms)^  ([a-z][a-z0-9-]*)\)\n(.*?)(?=^    ;;$)', script)
    for budget_command in ('    python3 scripts/ci/test_pq_lifetime_budget.py\n',
                           '    python3 scripts/ci/test_pq_lifetime_current_v2.py\n',
                           '    python3 scripts/ci/pq_lifetime_current_v2.py\n',
                           '    python3 scripts/ci/test_pq_authority_effect_register.py\n',
                           '    python3 scripts/ci/pq_authority_effect_register.py\n',
                           "    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_root_recovery_policy_v1.py' -v\n"):
        require(budget_command in dict(lane_pairs)['repository-truth'] and
                script.count(budget_command) == 1,
                'PQ lifetime and root recovery refusal controls execute once in repository-truth')
    require(RUNTIME_RELEASE_COMMAND in dict(lane_pairs)['repository-truth']
            and script.count(RUNTIME_RELEASE_COMMAND) == 1,
            'runtime material controls execute once with the configured verifier interpreter')
    zero_negative = '    python3 scripts/ci/test_zero_locality_cost.py\n'
    require(zero_negative in dict(lane_pairs)['repository-truth'] and script.count(zero_negative) == 1,
            'zero locality evidence negative checks must execute in repository-truth')
    one_zero_negative = '    python3 scripts/ci/test_one_zero_locality_cost.py\n'
    require(one_zero_negative in dict(lane_pairs)['repository-truth'] and script.count(one_zero_negative) == 1,
            'one-zero locality evidence negative checks must execute in repository-truth')
    maintenance_negative = '    python3 scripts/ci/test_maintenance_cost.py\n'
    require(maintenance_negative in dict(lane_pairs)['repository-truth'] and
            script.count(maintenance_negative) == 1,
            'fixed maintenance evidence negative checks must execute once in repository-truth')
    rejection_negative = '    python3 scripts/ci/test_work_rejection_report.py\n'
    require(rejection_negative in dict(lane_pairs)['repository-truth'] and
            script.count(rejection_negative) == 1,
            'actual rejection cost evidence negatives must execute once in repository-truth')
    for reader in ('test_six_workpackage_native_rosters.py',
                   'test_w1_full_v2_disposition.py',
                   'test_pon_w1_preparation_strategy_reader_v4.py'):
        command = '    python3 scripts/ci/' + reader + '\n'
        require(command in dict(lane_pairs)['repository-truth'] and
                script.count(command) == 1,
                'six-workpackage reader must execute once in repository-truth: ' + reader)
    archive_negative = '    python3 scripts/ci/test_account_archive_conformance.py\n'
    require(archive_negative in dict(lane_pairs)['repository-truth'] and script.count(archive_negative) == 1,
            'archive native/oracle receipt negatives must execute once in repository-truth')
    execution_negative = '    python3 scripts/ci/test_run_account_execution_conformance.py\n'
    require(execution_negative in dict(lane_pairs)['repository-truth'] and script.count(execution_negative) == 1,
            'account execution receipt negatives must execute once in repository-truth')
    require('    python3 scripts/run_public_v3_service_campaign.py --out ' in script,
            'source-bound mixed-service campaign and retained refusal checks missing')
    require(jobs['fuzz-smoke'].count('run: bash scripts/ci/install_ci_tools.sh fuzz') == 1 and
            merge.count('run: bash scripts/ci/install_ci_tools.sh fuzz') == 1, 'pinned fuzz installation missing')
    require(all(jobs[name].count('run: bash scripts/ci/install_ci_tools.sh supply-chain') == 1 for name in
                ('rust-baseline-shards', 'prospective-rust-shards')) and
            merge.count('run: bash scripts/ci/install_ci_tools.sh supply-chain') == 1,
            'pinned dependency auditor installation missing')
    versions = dict(line.split('=', 1) for line in (root / 'scripts/ci/tool-versions.env').read_text().splitlines()
                    if line and not line.startswith('#'))
    require(set(versions) == {'TRNM_CARGO_FUZZ_VERSION', 'TRNM_FUZZ_TOOLCHAIN', 'TRNM_CARGO_DENY_VERSION'},
            'explicit tool inventory')
    require(all(re.fullmatch(r'\d+\.\d+\.\d+', versions[key]) for key in
                ('TRNM_CARGO_FUZZ_VERSION', 'TRNM_CARGO_DENY_VERSION')) and
            re.fullmatch(r'nightly-\d{4}-\d{2}-\d{2}', versions['TRNM_FUZZ_TOOLCHAIN']) is not None,
            'floating toolchain/tool version')
    require((root / 'tests/fuzz/Cargo.lock').is_file(), 'isolated fuzz lockfile missing')
    normal = tomllib.loads((root / 'trillionnium/Cargo.lock').read_text())['package']
    fuzz = tomllib.loads((root / 'tests/fuzz/Cargo.lock').read_text())['package']
    resolved = {}
    for package in normal:
        resolved.setdefault((package['name'], package.get('source')), set()).add(package['version'])
    for package in fuzz:
        key = (package['name'], package.get('source'))
        require(key not in resolved or package['version'] in resolved[key],
                'fuzz must instrument the same shared dependency versions as the native lockfile: ' + package['name'])
    # A lock may preserve every version yet omit a newly required dependency
    # edge of a local crate. Check unconditional nonoptional normal dependencies;
    # dev/target/optional edges remain Cargo's responsibility, not inferred here.
    workspace = tomllib.loads((root / 'trillionnium/Cargo.toml').read_text())
    inherited = workspace.get('workspace', {}).get('dependencies', {})
    local = {}
    for member in workspace['workspace']['members']:
        manifest = tomllib.loads((root / 'trillionnium' / member / 'Cargo.toml').read_text())
        local[manifest['package']['name']] = manifest
    for package in fuzz:
        if package.get('source') is not None or package['name'] not in local:
            continue
        edges = {edge.split(' ', 1)[0] for edge in package.get('dependencies', [])}
        for alias, specification in local[package['name']].get('dependencies', {}).items():
            detail = specification if isinstance(specification, dict) else {}
            if detail.get('optional', False):
                continue
            parent_detail = inherited.get(alias, {}) if detail.get('workspace', False) else {}
            parent_detail = parent_detail if isinstance(parent_detail, dict) else {}
            dependency = detail.get('package', parent_detail.get('package', alias))
            require(dependency in edges,
                    'fuzz lock missing required local dependency edge: '
                    + package['name'] + ' -> ' + dependency)
    return {'head_jobs': len(required), 'merge_lanes': len(required),
            'native_cost_architectures': 2, 'artifact_comparison_jobs': 1,
            'w1_actual_reuse_v3_cells': 4, 'inline_source_pins': inline_source_pins,
            'pq_release_authority_controls': pq_release_authority_controls,
            'pq_system_controls': pq_system_controls,
            'typed_pending_worker_controls': typed_pending_worker_controls,
            'tests_executed': False}


if __name__ == '__main__':
    print(json.dumps(validate(), sort_keys=True))
