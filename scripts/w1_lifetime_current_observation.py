#!/usr/bin/env python3
"""Observe explicitly reviewed current sources without changing historical V1.

The old ledger is byte-pinned and stays unchanged. Its finite accounting
functions are reused without mutation. The explicit current source survey
preserves its original anchor roster and separately verifies the reviewed
current provider profile against the separately pinned current source set. This does not turn
source text into execution, a complete hash-use inventory or a security bound.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tomllib
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_CONTRACT = 'config/pon/w1-lifetime-current-source-v2.json'
PREVIOUS_CONTRACT_SHA256 = 'ea0f8e2a0c82a01c0601e627cf64d8df34682457904fb00a65639138a0be46fa'
CONTRACT = 'config/pon/w1-lifetime-current-source-v2-continuation-20261226.json'
CONTRACT_SHA256 = '3304c5fb30a54b8df875f63d428d823a0e8a9362cf7b074caf2d81e8728c907d'
CURRENT_SOURCE_CONTINUATION_PATHS = frozenset((
    'trillionnium/Cargo.lock',
    'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs',
    'trillionnium/crates/trnm-pon-node/src/store.rs',
))
# Exact offline evidence fixture from 1a14f7d4; its SOURCE_BASE stays 7150d96a.
# scripts/w1_lifetime_ledger.py is the separate current successor, left unchanged.
LEGACY = 'tests/fixtures/w1-lifetime-historical-7150/ledger.py'
LEGACY_SHA256 = '7e494ba406c63442dfbd17147d006b967cb07d7f6c886ce5779a0f2f05fceef6'
# Historical revision anchors retain review lineage, not current source identity.
# The reviewed map binds current candidate bytes, including uncommitted changes.
# It does not establish exact git-show identity at an anchor or a candidate commit.
# Source consistency does not authenticate provenance or grant qualification.
# CURRENT and the emitted source_base_commit retain the historical base label;
# the current_source_contract hash binds the current selected-source overlay.
CURRENT = '5c04c60e463462d9df8884786e0d5bb32af08a64'
HISTORICAL = '7150d96a2112875b4afcf3023361a5cef4a0e4b1'
CHANGED = (
    'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
    'trillionnium/Cargo.lock',
    'trillionnium/crates/trnm-mvcc-fee/src/pon_executor/pq_accounts_v2.rs',
    'trillionnium/crates/trnm-pon-node/src/pq_application_v6.rs',
    'trillionnium/crates/trnm-pon-node/src/store.rs',
    'trillionnium/crates/trnm-pon-node/src/consensus.rs',
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs',
    'formal/pon-nakamoto-v1/quantum_oracle_resources.py',
)
MAX_BYTES = 2 * 1024 * 1024
QUALIFICATION = {
    'production_activation': False, 'consensus_admission': False,
    'whole_chain_post_quantum_qualified': False, 'actual_lifetime_failure_bound': None,
    'coverage_exhaustiveness_proved': False, 'composition_theorem_instantiated': False,
}


class ObservationError(ValueError):
    """A current source contract differs; never a cryptographic result."""


def require(value, message):
    if not value:
        raise ObservationError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(root, relative, limit=MAX_BYTES):
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), 'source root/ancestor alias')
    parts = PurePosixPath(relative)
    require(not parts.is_absolute() and parts.as_posix() == relative and bool(parts.parts)
            and all(part not in ('.', '..') for part in parts.parts), 'source path syntax')
    current = root
    for part in parts.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), 'nonregular source ancestor: ' + relative)
    path = root / relative
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit,
                'nonregular or oversized source: ' + relative)
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, visible = os.fstat(descriptor), path.lstat()
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns)
        require(identity(before) == identity(after) == identity(visible)
                and len(raw) == before.st_size, 'source changed during read: ' + relative)
        return raw
    finally:
        os.close(descriptor)


def load(root):
    raw = read_regular(root, LEGACY)
    require(sha(raw) == LEGACY_SHA256, 'historical reader bytes changed')
    legacy = ModuleType('_trnm_lifetime_historical_v1')
    legacy.__file__ = str(Path(root) / LEGACY)
    exec(compile(raw, legacy.__file__, 'exec'), legacy.__dict__)
    require(legacy.SOURCE_BASE == HISTORICAL, 'historical source identity changed')
    previous_raw = read_regular(root, PREVIOUS_CONTRACT, 128 * 1024)
    require(sha(previous_raw) == PREVIOUS_CONTRACT_SHA256,
            'preceding current lifetime source contract changed')
    previous = legacy.strict_json(previous_raw)
    contract_raw = read_regular(root, CONTRACT, 128 * 1024)
    require(sha(contract_raw) == CONTRACT_SHA256, 'unreviewed current source contract')
    contract = legacy.strict_json(contract_raw)
    require(set(contract) == set(previous), 'current lifetime continuation fields differ')
    for key in set(previous) - {'sources'}:
        require(contract[key] == previous[key], 'preceding lifetime section differs: ' + key)
    old_rows, new_rows = previous['sources'], contract['sources']
    require([row['path'] for row in old_rows] == [row['path'] for row in new_rows]
            and len(old_rows) == len(new_rows) == 20,
            'preceding lifetime selected source roster differs')
    changed_continuation = set()
    for before, after in zip(old_rows, new_rows):
        require(set(before) == set(after) and
                before['historical_sha256'] == after['historical_sha256'],
                'historical lifetime source pin changed')
        if before != after:
            changed_continuation.add(after['path'])
    require(changed_continuation == CURRENT_SOURCE_CONTINUATION_PATHS,
            'unreviewed current lifetime source continuation')
    require(set(contract) == {'schema', 'source_base_commit', 'historical_source_base_commit',
                             'historical_reader', 'selected_source_scope', 'changed_paths',
                             'sources', 'qualification'}, 'current contract fields')
    require(contract['schema'] == 'TRNM-W1-LIFETIME-CURRENT-SOURCE-CONTRACT2'
            and contract['source_base_commit'] == CURRENT
            and contract['historical_source_base_commit'] == HISTORICAL,
            'current source namespace')
    require(contract['historical_reader'] == {'path': LEGACY, 'sha256': LEGACY_SHA256}
            and contract['changed_paths'] == list(CHANGED)
            and contract['selected_source_scope'] == '20_selected_paths_not_full_dependency_or_execution_closure',
            'current source scope')
    require(type(contract['qualification']) is dict
            and set(contract['qualification']) == set(QUALIFICATION)
            and all(contract['qualification'][key] is value for key, value in QUALIFICATION.items()),
            'unsupported qualification')
    rows = contract['sources']
    require(type(rows) is list and [row['path'] for row in rows] == list(legacy.SOURCE_PINS),
            'current selected source roster')
    sources, pins, changed = {}, {}, []
    for row in rows:
        require(type(row) is dict and set(row) == {'path', 'bytes', 'historical_sha256', 'current_sha256'},
                'source row fields')
        name = row['path']
        require(row['historical_sha256'] == legacy.SOURCE_PINS[name], 'historical pin changed')
        require(type(row['bytes']) is int and 0 < row['bytes'] <= MAX_BYTES, 'source byte bound')
        raw = read_regular(root, name, row['bytes'])
        require(len(raw) == row['bytes'] and sha(raw) == row['current_sha256'],
                'current source identity mismatch: ' + name)
        if row['historical_sha256'] != row['current_sha256']:
            changed.append(name)
        sources[name], pins[name] = raw, row['current_sha256']
    require(tuple(changed) == CHANGED, 'unreviewed changed source set')
    return legacy, contract, sources, pins


def current_source_survey(legacy, sources, pins):
    """Explicit current provider source observation; never historical replay.

    Preserve the original selected-source anchor roster and development
    arithmetic, while independently checking the one reviewed current provider.
    The original V1 source_survey and all its inputs remain untouched.
    """
    exact = legacy.exact
    strict_json = legacy.strict_json
    work_lottery = legacy.work_lottery
    exact(sources, pins, "selected sources")
    records = []
    texts = {}
    for path, expected in pins.items():
        value = sources[path]
        require(type(value) is bytes and len(value) <= 2 * 1024 * 1024, "source bytes: " + path)
        require(hashlib.sha256(value).hexdigest() == expected, "source identity mismatch: " + path)
        texts[path] = value.decode("utf-8")
        records.append({"path": path, "sha256": expected, "bytes": len(value)})
    lock = tomllib.loads(texts["trillionnium/Cargo.lock"])
    mldsa = [item for item in lock["package"] if item["name"] == "ml-dsa"]
    require(len(mldsa) == 1 and mldsa[0]["version"] == "0.1.3"
            and mldsa[0].get("source") == "registry+https://github.com/rust-lang/crates.io-index"
            and mldsa[0].get("checksum") == "38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f"
            and "shake" in mldsa[0]["dependencies"], "current locked ML-DSA graph")
    declared = tomllib.loads(texts["trillionnium/crates/trnm-crypto-primitives/Cargo.toml"])["dependencies"]["ml-dsa"]
    require(type(declared) is dict and declared.get("version") == "=0.1.3"
            and declared.get("default-features") is False
            and sorted(declared.get("features", [])) == ["alloc", "zeroize"]
            and declared.get("optional", False) is False,
            "current reviewed ML-DSA provider features")
    node = "trillionnium/crates/trnm-pon-node/src/"
    crypto = "trillionnium/crates/trnm-crypto-primitives/src/"
    protocol = "trillionnium/crates/trnm-protocol/src/"
    formal = "formal/pon-nakamoto-v1/"
    anchors = (
        ("canonical_mldsa_verifier", crypto + "pq_auth.rs", "pub fn verify_exact_message",
         "One RustCrypto MlDsa65 message verifier; optional OpenSSL is a signing source, not an OR-verification fallback."),
        ("application_authority_and_failed_attempt_charge",
         "trillionnium/crates/trnm-mvcc-fee/src/pon_executor/pq_accounts_v2.rs",
         "pub fn prepare_signature_metered",
         "Resolve current witness authority, charge the shared signature counter, then verify the role/context/generation/nonce-bound TPQ1."),
        ("key_identity_sha256", protocol + "pq_frame.rs", "pub fn ml_dsa_65_key_id_from_spki",
         "Canonical ML-DSA-65 SPKI identity remains domain-separated SHA-256."),
        ("payload_sha384", protocol + "pq_frame.rs", "pub fn payload_commitment",
         "TPQ1 payload uses SHA-384 with domain and big-endian length."),
        ("profile_identity_sha512", protocol + "crypto_profile.rs",
         "bound.id = CryptoProfileId(Sha512::digest",
         "Profile configuration ID uses SHA-512; separate candidates do not migrate native W1 hashes."),
        ("native_work_verifier", node + "store.rs",
         "let work = pon_work::verify(h.challenge(), h.work_task, h.target, &packet.proof)",
         "The selected ordinary Node path obtains VerifiedWork from native PNW1, not a STARK receipt."),
        ("npq6_packet_native_work_length", node + "pq_application_v6.rs",
         "packet.proof.len() == pon_work::PROOF_BYTES",
         "PQ packet encoding retains the native complete witness length."),
        ("required_work_formula", node + "consensus.rs", "pub fn required_work(",
         "Required work is floor(2^256/(T+1)), using checked 512-bit arithmetic."),
        ("cumulative_weight", node + "store.rs",
         ".checked_add(consensus::required_work(h.target)?)",
         "Each admitted block adds branch-target required work; no quantum resource meter replaces this weight."),
        ("actual_target_rule", node + "consensus.rs", "pub fn retarget(",
         "Periodic branch-window retarget, not ASERT; arithmetic limits are not an economic security theorem."),
        ("legal_task_reuse", crypto + "pon_work.rs", "let product = producer_mul(a, b, N, N, N);",
         "PreparedTask computes public A B once and retains canonical proof prefix; challenge-specific transcript still must be produced."),
        ("classical_query_bound", formal + "work_query_bound.py", "First moment.",
         "Expected credit <= first ideal distinct classical queries under predictable target; not quantum or physical-resource security."),
        ("constructive_quantum_oracle", formal + "w1_quantum_oracle.py",
         "Constructive, deliberately nonoptimal reversible W1 winner phase oracle.",
         "A full fixed-template reversible winner construction exists; native eligibility is a classical precondition and costs are construction upper bounds."),
        ("restricted_quantum_strategy", formal + "w1_quantum_restricted_oracle.py",
         "Circuit\nresources must be coupled to THIS subset's marked count",
         "A legal prefix-restricted search strategy exists; use its own marked set, not the full predicate's success probability."),
        ("resource_accounting", formal + "quantum_oracle_resources.py",
         "Each completed measurement is followed by a classical recheck",
         "Resource model charges compute/inverse, independent processors, preprocessing, and failed-candidate rechecks; inputs are premises."),
        ("physical_clock", formal + "quantum_resource_clock.py",
         "trials = bounded(1 + case.max_events * case.max_blocks)",
         "Campaign envelope is conservative and pays all processors; serial physical clock depends on caller hardware/error assumptions."),
        ("sqrt_cost_is_assumption", formal + "quantum_daa_model.py", "def cost_ratio(",
         "Square-root cost scaling is a model choice, not a measured complete W1 oracle rate."),
        ("isolated_stark_verifier", formal + "w1_hardened_verifier/src/main.rs",
         "fn verify(",
         "Isolated hardened succinct verifier is separate from native Node admission; this survey does not rerun cryptographic verification."),
        ("fri_geometry_only", "scripts/w1_fri_transcript_audit.py",
         "This is NOT a receipt verifier or a QROM instantiation.",
         "Saved-seal geometry and native RNG permutation counts are not lifetime adversary queries."),
        ("implementation_map_only", "scripts/w1_qrom_implementation_audit.py",
         "or consensus authority.",
         "Fixed-source mapping leaves QROM reduction, lifetime policy and authority unestablished."),
    )
    observations = {}
    for name, path, needle, statement in anchors:
        require(needle in texts[path], "reviewed source anchor missing: " + name)
        position = texts[path].index(needle)
        observations[name] = {
            "path": path, "sha256": pins[path],
            "anchor_line": texts[path][:position].count("\n") + 1,
            "observation": statement,
            "evidence_kind": "reviewed_fixed_source_not_fresh_execution",
        }
    config = strict_json(sources["config/pon/devnet-v1.json"])
    desired = (config["retarget_interval"] - 1) * config["target_spacing_seconds"]
    return {
        "base_commit": CURRENT,
        "coverage": "selected_implementation_coverage_not_exhaustive",
        "all_selected_source_bytes_match": True,
        "whole_repository_build_or_behavior_verified": False,
        "sources": records,
        "observations": observations,
        "canonical_signature": {
            "algorithm": "ML-DSA-65", "crate_version": mldsa[0]["version"],
            "crate_checksum": mldsa[0]["checksum"],
            "public_key_bytes": 1952, "canonical_spki_bytes": 1974, "signature_bytes": 3309,
            "message_interface": "pure ML-DSA, empty context; versioned application bytes",
        },
        "native_development_arithmetic": {
            "initial_target_lottery": work_lottery(int(config["initial_target_hex"], 16)),
            "retarget_interval": config["retarget_interval"],
            "target_spacing_seconds": config["target_spacing_seconds"],
            "desired_span_seconds": desired, "clamp_lower_seconds": (desired + 3) // 4,
            "clamp_upper_seconds": 4 * desired,
            "median_time_width": config["median_time_width"],
            "future_skew_seconds": config["future_skew_seconds"],
            "native_daa_or_chain_attack_proved": False,
        },
    }



def report(root=ROOT, raw=None):
    legacy, contract, sources, pins = load(root)
    historical_pins = dict(legacy.SOURCE_PINS)
    # Historical arithmetic remains the exact byte-pinned function. Its old
    # source survey requires 0.1.1; never relabel or substitute those historical
    # dependency inputs to pass a 0.1.3 current source. Use the explicit current
    # source-only provider survey above, with the original anchor roster.
    survey = current_source_survey(legacy, sources, pins)
    require(legacy.SOURCE_PINS == historical_pins and legacy.SOURCE_BASE == HISTORICAL,
            'historical reader context was changed')
    ledger = legacy.evaluate(legacy.template() if raw is None else raw)
    return legacy.serializable({
        'schema': 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2',
        'status': 'CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD',
        'current_source_contract': {'path': CONTRACT, 'sha256': CONTRACT_SHA256,
                                    'source_base_commit': CURRENT},
        'preceding_current_source_contract': {'path': PREVIOUS_CONTRACT,
                                               'sha256': PREVIOUS_CONTRACT_SHA256},
        'historical_reader': contract['historical_reader'],
        'historical_source_base_commit': HISTORICAL,
        'changed_source_paths': list(CHANGED),
        'survey_logic_scope': 'explicit_current_provider_survey_preserving_original_anchors_and_historical_arithmetic',
        'historical_reader_or_pin_bytes_changed': False,
        'historical_positive_replay_established': False,
        'current_source_observation_is_historical_reproduction': False,
        'selected_source_survey': survey,
        'lifetime_ledger': ledger,
        'independent_acceptance': legacy.independent_acceptance_lines(survey),
        'counterexamples': legacy.counterexamples(),
        'qualification': dict(QUALIFICATION),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    try:
        raw = None
        if args.input:
            legacy, _, _, _ = load(args.root)
            require(not args.input.is_symlink(), 'input symlink')
            with args.input.open('rb') as stream:
                raw = legacy.strict_json(stream.read(legacy.MAX_INPUT_BYTES + 1))
        value = report(args.root, raw)
        print(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, RecursionError) as error:
        print(json.dumps({'schema': 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION2',
                          'status': 'REFUSED', 'error': str(error),
                          'qualification': QUALIFICATION}), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
