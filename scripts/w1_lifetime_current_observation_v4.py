#!/usr/bin/env python3
"""Observe exact W1 V4 lock successor; keep the V3 observation historical."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import stat
import tomllib
from types import FunctionType, ModuleType

ROOT = Path(__file__).resolve().parents[1]
PRIOR = "scripts/w1_lifetime_current_observation_v3.py"
PRIOR_SHA = "9b8f64306873ca90cc7fb04778df63a9037496f9a9e9f4aae4f716cfa398c1e9"
PRIOR_TRANSITION_SHA = "1e83c77fbfdfbc8332767734396f87212c81ac276166b54118844656b1ed78f6"
TRANSITION = "config/pon/w1-lifetime-current-lock-transition-v4.json"
TRANSITION_SHA = "53ff8937241e02cddfcc31429b95f35cb86dd2d5dd68842985553a602a50e0db"
LOCK = "trillionnium/Cargo.lock"
OLD = "tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock"
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
STORE_HELPER = "scripts/w1_lifetime_historical_store_fixture.py"
STORE_HELPER_SHA = "b4b8261db331d8e2718e0c1d635e926e4ad0da369050062fff00e4bd78e7da2d"
STORE_CURRENT_ID = {'bytes': 403945, 'sha256': 'ee9fa2d36ce33021803888625154079550634a7ba528c055547db1474d8ab4eb', 'git_blob': 'efcc0e603583556eabb3879375307c9b2235afb7'}
OLD_ID = {"bytes": 42602, "sha256": "478531ed8f2309b53ca1c2357f7987a43a2ac08d8b32ee0a8e7a976f76cd2119",
          "git_blob": "7dbb4377e74572c566ec9d58f9231aad21f4c3c9"}
CURRENT_ID = {'bytes': 42774, 'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2', 'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03'}
SCHEMA = "TRNM-W1-LIFETIME-CURRENT-OBSERVATION4"
QUALIFICATION = {
    "production_activation": False, "consensus_admission": False,
    "whole_chain_post_quantum_qualified": False, "actual_lifetime_failure_bound": None,
    "coverage_exhaustiveness_proved": False, "composition_theorem_instantiated": False,
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}

def prior_reader(root):
    local = Path(__file__).absolute().with_name(Path(PRIOR).name)
    require(stat.S_ISREG(local.lstat().st_mode) and not local.is_symlink(), "V3 reader is nonregular")
    raw = local.read_bytes()
    require(sha(raw) == PRIOR_SHA, "V3 reader bytes changed")
    v3 = ModuleType("_trnm_w1_lifetime_current_v3_immutable")
    v3.__file__ = str(Path(root) / PRIOR)
    exec(compile(raw, PRIOR, "exec"), v3.__dict__)
    v2 = v3.prior_reader(root)
    require(v2.read_regular(root, PRIOR, len(raw)) == raw, "V3 reader source differs")
    require(v3.TRANSITION_SHA == PRIOR_TRANSITION_SHA and v3.CURRENT_ID == OLD_ID,
            "V3 transition/lock pin differs")
    require(type(v3.QUALIFICATION) is dict and set(v3.QUALIFICATION) == set(QUALIFICATION)
            and all(v3.QUALIFICATION[k] is v for k, v in QUALIFICATION.items()),
            "V3 qualification differs")
    return v3, v2

def store_helper(root, v2):
    local = Path(__file__).absolute().with_name(Path(STORE_HELPER).name)
    require(stat.S_ISREG(local.lstat().st_mode) and not local.is_symlink(), "historical Store helper is nonregular")
    raw = local.read_bytes()
    require(sha(raw) == STORE_HELPER_SHA and v2.read_regular(root, STORE_HELPER, len(raw)) == raw,
            "historical Store helper bytes changed")
    helper = ModuleType("_trnm_w1_exact_historical_store")
    exec(compile(raw, STORE_HELPER, "exec"), helper.__dict__)
    return helper

def transition(v3, v2, root):
    raw = v2.read_regular(root, TRANSITION, 128 * 1024)
    require(sha(raw) == TRANSITION_SHA, "unreviewed V4 lock transition")
    doc = json.loads(raw)
    expected = {'current': {'bytes': 42774,
             'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03',
             'previous_published_commit': 'c6cc005c9bb30a6051c1392f9c910ea6c5ea10e5',
             'scope': 'V7_CURRENT_LOCK_AND_STORE_SOURCE',
             'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2'},
 'exact_added_packages': [{'index': 138,
                           'package': {'dependencies': ['sha2 0.10.9'],
                                       'name': 'trnm-pq-public-verify-bridge',
                                       'version': '0.1.0'}}],
 'exact_byte_edits': [{'after': ' "rustix",\n'
                                ' "serde_json",\n'
                                ' "sha2 0.10.9",\n'
                                ' "trnm-pq-public-verify-bridge",\n'
                                ' "trnm-protocol",\n'
                                ' "trnm-w1-tile-bridge",\n',
                       'before': ' "rustix",\n'
                                 ' "serde_json",\n'
                                 ' "sha2 0.10.9",\n'
                                 ' "trnm-protocol",\n'
                                 ' "trnm-w1-tile-bridge",\n'},
                      {'after': 'name = "trnm-mempool"\n'
                                'version = "0.1.0"\n'
                                'dependencies = [\n'
                                ' "sha2 0.10.9",\n'
                                ']\n',
                       'before': 'name = "trnm-mempool"\nversion = "0.1.0"\n'},
                      {'after': '[[package]]\n'
                                'name = "trnm-pq-public-verify-bridge"\n'
                                'version = "0.1.0"\n'
                                'dependencies = [\n'
                                ' "sha2 0.10.9",\n'
                                ']\n'
                                '\n'
                                '[[package]]\n'
                                'name = "trnm-protocol"\n'
                                'version = "0.1.0"\n',
                       'before': '[[package]]\nname = "trnm-protocol"\nversion = "0.1.0"\n'}],
 'exact_dependency_edits': [{'current': ['anyhow',
                                         'ed25519-dalek',
                                         'hex',
                                         'ml-dsa',
                                         'openssl',
                                         'rustix',
                                         'serde_json',
                                         'sha2 0.10.9',
                                         'trnm-pq-public-verify-bridge',
                                         'trnm-protocol',
                                         'trnm-w1-tile-bridge',
                                         'zeroize'],
                             'package': 'trnm-crypto-primitives',
                             'previous': ['anyhow',
                                          'ed25519-dalek',
                                          'hex',
                                          'ml-dsa',
                                          'openssl',
                                          'rustix',
                                          'serde_json',
                                          'sha2 0.10.9',
                                          'trnm-protocol',
                                          'trnm-w1-tile-bridge',
                                          'zeroize'],
                             'version': '0.1.0'},
                            {'current': ['sha2 0.10.9'],
                             'package': 'trnm-mempool',
                             'previous': [],
                             'version': '0.1.0'}],
 'path': 'trillionnium/Cargo.lock',
 'previous': {'bytes': 42602,
              'first_reviewed_commit': '8edffc81ada275d16c6c0f118f63d83fa84e7daf',
              'fixture': 'tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock',
              'git_blob': '7dbb4377e74572c566ec9d58f9231aad21f4c3c9',
              'sha256': '478531ed8f2309b53ca1c2357f7987a43a2ac08d8b32ee0a8e7a976f76cd2119'},
 'previous_lock_transition_sha256': '1e83c77fbfdfbc8332767734396f87212c81ac276166b54118844656b1ed78f6',
 'previous_reader_sha256': '9b8f64306873ca90cc7fb04778df63a9037496f9a9e9f4aae4f716cfa398c1e9',
 'prior_observation_is_current_acceptance': False,
 'schema': 'TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION4',
 'store_transition': {'current': {'bytes': 403945,
                                  'git_blob': 'efcc0e603583556eabb3879375307c9b2235afb7',
                                  'sha256': 'ee9fa2d36ce33021803888625154079550634a7ba528c055547db1474d8ab4eb'},
                      'exact_byte_edits': [{'after': '        {\n'
                                                     '            #[cfg(any(\n'
                                                     '                feature = '
                                                     '"hia-research-schedule-precheck-native",\n'
                                                     '                feature = '
                                                     '"hia-classical-auth-native"\n'
                                                     '            ))]\n'
                                                     '            let _spawn_fence = '
                                                     'crate::native_process_owner_fence::acquire()?;\n'
                                                     '            owner\n'
                                                     '                .try_lock_exclusive()\n'
                                                     '                .map_err(|_| '
                                                     'Error::from("WRITER_BUSY"))?;\n'
                                                     '        }\n',
                                            'before': '        owner\n'
                                                      '            .try_lock_exclusive()\n'
                                                      '            .map_err(|_| '
                                                      'Error::from("WRITER_BUSY"))?;\n'}],
                      'path': 'trillionnium/crates/trnm-pon-node/src/store.rs',
                      'previous': {'bytes': 403675,
                                   'fixture': 'config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz',
                                   'git_blob': '77726fa5bcb0b260cbe67bce42c47a8459d191a8',
                                   'manifest': 'config/pon/pq128-v3-historical-event-source-fixture/manifest.json',
                                   'manifest_sha256': '83070f40b953bbeeeecd7738e248d75283039d927cb8a05d1dd025cdab9941e1',
                                   'sha256': '57c3c0482db08af5af51e037131ef667ed697ad7f320c5c3f99a9254e8f6b5eb'},
                      'prior_observation_is_current_acceptance': False,
                      'schema': 'TRNM-W1-LIFETIME-CURRENT-STORE-TRANSITION2'}}
    require(doc == expected and doc["prior_observation_is_current_acceptance"] is False,
            "V4 lock transition fields or authority differ")
    old = v2.read_regular(root, OLD, OLD_ID["bytes"])
    current = v2.read_regular(root, LOCK, CURRENT_ID["bytes"])
    require(identity(old) == OLD_ID, "historical V3 lock identity differs")
    require(identity(current) == CURRENT_ID, "current V4 lock identity differs")
    # Exact byte edits and exact parsed package graph, not a wholesale repin.
    edited = old
    for edit in doc["exact_byte_edits"]:
        before, after = edit["before"].encode("ascii"), edit["after"].encode("ascii")
        require(before != after and edited.count(before) == 1, "unreviewed/ambiguous lock edit")
        edited = edited.replace(before, after, 1)
    require(edited == current, "unreviewed V4 lock byte difference")
    a, b = tomllib.loads(old.decode()), tomllib.loads(current.decode())
    for edit in doc["exact_dependency_edits"]:
        row = [p for p in a["package"] if p["name"] == edit["package"] and p["version"] == edit["version"]]
        require(len(row) == 1 and row[0].get("dependencies", []) == edit["previous"],
                "historical package dependency roster differs")
        row[0]["dependencies"] = edit["current"]
    for entry in doc["exact_added_packages"]:
        require(entry["index"] <= len(a["package"]) and
                not any(p["name"] == entry["package"]["name"] and p["version"] == entry["package"]["version"] for p in a["package"]),
                "unexpected duplicate added package")
        a["package"].insert(entry["index"], entry["package"])
    require(a == b, "unreviewed V4 lock graph difference")
    helper = store_helper(root, v2)
    old_store = helper.read(root, v2.read_regular)
    current_store = v2.read_regular(root, STORE, STORE_CURRENT_ID["bytes"])
    require(identity(current_store) == STORE_CURRENT_ID, "current V4 Store identity differs")
    store = doc["store_transition"]
    require(store["previous"]["sha256"] == helper.RAW["sha256"] and store["current"] == STORE_CURRENT_ID
            and store["prior_observation_is_current_acceptance"] is False, "historical/current Store pins differ")
    edited = old_store
    for edit in store["exact_byte_edits"]:
        before, after = edit["before"].encode("utf-8"), edit["after"].encode("utf-8")
        require(before != after and edited.count(before) == 1, "unreviewed/ambiguous Store edit")
        edited = edited.replace(before, after, 1)
    require(edited == current_store, "unreviewed V4 Store byte difference")
    return doc, old, current, old_store, current_store

def load(root):
    v3, v2 = prior_reader(root)
    doc, old, current, old_store, current_store = transition(v3, v2, root)
    original_transition = v3.transition
    original_prior_reader = v3.prior_reader
    original_globals = v3.load.__globals__

    def exact_v3_transition(prior, root_path):
        original_read = prior.read_regular
        def exact_fixture_read(requested_root, relative, limit=prior.MAX_BYTES):
            if relative == LOCK:
                fixture = original_read(requested_root, OLD, limit)
                require(fixture == old, "historical V3 fixture changed during read")
                return fixture
            return original_read(requested_root, relative, limit)
        # Only this private V3 transition sees the V3 fixture bytes. V3's
        # independent V2 fixture/legacy validation remains unmodified.
        proxy = ModuleType("_trnm_w1_v2_v3_fixture_read")
        proxy.__dict__.update(prior.__dict__)
        proxy.read_regular = exact_fixture_read
        result = original_transition(proxy, root_path)
        require(prior.read_regular is original_read, "V3 prior reader context changed")
        return result

    def exact_v3_prior_reader(root_path):
        prior = original_prior_reader(root_path)
        original_read = prior.read_regular
        helper = store_helper(root_path, prior)
        def exact_store_read(requested_root, relative, limit=prior.MAX_BYTES):
            if relative == STORE:
                raw = helper.read(requested_root, original_read)
                require(raw == old_store and len(raw) <= limit, "historical V3 Store fixture changed")
                return raw
            return original_read(requested_root, relative, limit)
        proxy = ModuleType("_trnm_w1_v2_store_fixture_read")
        proxy.__dict__.update(prior.__dict__)
        proxy.read_regular = exact_store_read
        require(prior.read_regular is original_read, "V2 prior reader context changed")
        return proxy

    private = dict(original_globals)
    private["transition"] = exact_v3_transition
    private["prior_reader"] = exact_v3_prior_reader
    historical = FunctionType(v3.load.__code__, private, "exact_v3_fixture_load", v3.load.__defaults__)
    prior, legacy, contract, sources, pins, old_doc = historical(root)
    require(sources[LOCK] == old and pins[LOCK] == OLD_ID["sha256"] and
            sources[STORE] == old_store and pins[STORE] == identity(old_store)["sha256"], "V3 fixture source proof differs")
    require(len(sources) == 20 and set(sources) == set(pins) and
            v3.load.__globals__ is original_globals and v3.transition is original_transition and v3.prior_reader is original_prior_reader,
            "V3 roster or reader context changed")
    require(transition(v3, v2, root) == (doc, old, current, old_store, current_store), "V4 lock/source interval differs")
    actual, current_pins = dict(sources), dict(pins)
    actual[LOCK], current_pins[LOCK] = current, CURRENT_ID["sha256"]
    actual[STORE], current_pins[STORE] = current_store, STORE_CURRENT_ID["sha256"]
    return prior, legacy, contract, actual, current_pins, doc

def report(root=ROOT, raw=None):
    v3, _ = prior_reader(root)
    original = v3.report.__globals__
    context = dict(original)
    context.update(load=load, SCHEMA=SCHEMA, TRANSITION=TRANSITION, TRANSITION_SHA=TRANSITION_SHA)
    build = FunctionType(v3.report.__code__, context, "current_v4_report", v3.report.__defaults__)
    result = build(root, raw)
    require(v3.report.__globals__ is original, "V3 report context altered")
    result["previous_store_transition"] = result["current_source_transition"]
    result["current_source_transition"] = result["current_lock_transition"]["store_transition"]
    require(result["schema"] == SCHEMA and result["qualification"] == QUALIFICATION,
            "V4 observation or qualification differs")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    try:
        raw = None
        if args.input:
            _, legacy, _, _, _, _ = load(args.root)
            require(not args.input.is_symlink(), "input symlink")
            with args.input.open("rb") as stream:
                raw = legacy.strict_json(stream.read(legacy.MAX_INPUT_BYTES + 1))
        print(json.dumps(report(args.root, raw), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, RecursionError) as error:
        import sys
        print(json.dumps({"schema": SCHEMA, "status": "REFUSED", "error": str(error),
                          "qualification": QUALIFICATION}), file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
