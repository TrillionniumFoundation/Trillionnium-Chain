#!/usr/bin/env python3
"""Observe the exact W1 V3 transport lock edge, without requalifying V2."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
import tomllib
from types import FunctionType, ModuleType

ROOT = Path(__file__).resolve().parents[1]
PRIOR = "scripts/w1_lifetime_current_observation.py"
PRIOR_SHA = "fd88e47ca37a97b08e265d4e285f522b564b7831e989ad5aa9f44c83a6a4b57d"
TRANSITION = "config/pon/w1-lifetime-current-lock-transition-v3.json"
TRANSITION_SHA = "1e83c77fbfdfbc8332767734396f87212c81ac276166b54118844656b1ed78f6"
LOCK = "trillionnium/Cargo.lock"
OLD = "tests/fixtures/w1-lifetime-current-v2-lock-4e6de45/Cargo.lock"
OLD_ID = {"bytes": 42586, "sha256": "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87",
          "git_blob": "b13a73603073e6f97c5f5ec309d967b5e378db6a"}
CURRENT_ID = {"bytes": 42602, "sha256": "478531ed8f2309b53ca1c2357f7987a43a2ac08d8b32ee0a8e7a976f76cd2119",
              "git_blob": "7dbb4377e74572c566ec9d58f9231aad21f4c3c9"}
SCHEMA = "TRNM-W1-LIFETIME-CURRENT-OBSERVATION3"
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
    require(stat.S_ISREG(local.lstat().st_mode) and not local.is_symlink(), "prior reader is nonregular")
    raw = local.read_bytes()
    require(sha(raw) == PRIOR_SHA, "prior reader bytes changed")
    prior = ModuleType("_trnm_w1_lifetime_current_v2_immutable")
    prior.__file__ = str(Path(root) / PRIOR)
    exec(compile(raw, PRIOR, "exec"), prior.__dict__)
    require(prior.read_regular(root, PRIOR, len(raw)) == raw, "prior reader source differs")
    require(type(prior.QUALIFICATION) is dict and set(prior.QUALIFICATION) == set(QUALIFICATION)
            and all(prior.QUALIFICATION[k] is v for k, v in QUALIFICATION.items()),
            "prior qualification differs")
    return prior


def transition(prior, root):
    raw = prior.read_regular(root, TRANSITION, 128 * 1024)
    require(sha(raw) == TRANSITION_SHA, "unreviewed lock transition")
    expected = {
        "schema": "TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION3", "path": LOCK,
        "previous_source_contract_sha256": prior.CONTRACT_SHA256, "previous_reader_sha256": PRIOR_SHA,
        "previous": OLD_ID | {"commit": "4e6de45cde63be5df266388683c2470d046eb5bd", "fixture": OLD},
        "current": CURRENT_ID | {"first_reviewed_commit": "8edffc81ada275d16c6c0f118f63d83fa84e7daf",
                                 "current_base": "a148b0c21cc5433bcb06a5e684516be0747b0261"},
        "exact_dependency_edge": {"package": "trnm-transport", "version": "0.1.0", "added": "sha2 0.10.9"},
        "prior_observation_is_current_acceptance": False,
    }
    doc = json.loads(raw)
    require(doc == expected and doc["prior_observation_is_current_acceptance"] is False,
            "lock transition fields or authority differ")
    old = prior.read_regular(root, OLD, OLD_ID["bytes"])
    current = prior.read_regular(root, LOCK, CURRENT_ID["bytes"])
    require(identity(old) == OLD_ID, "historical V2 lock identity differs")
    require(identity(current) == CURRENT_ID, "current V3 lock identity differs")
    # Preserve every other actual lock byte, not just the abstract package set.
    old_context = b'name = "trnm-transport"\nversion = "0.1.0"\ndependencies = [\n "trnm-crypto-primitives",\n]'
    new_context = old_context.replace(b'dependencies = [\n', b'dependencies = [\n "sha2 0.10.9",\n')
    require(old.count(old_context) == 1 and old.replace(old_context, new_context, 1) == current,
            "unreviewed lock byte difference")
    a, b = tomllib.loads(old.decode()), tomllib.loads(current.decode())
    package = [p for p in a["package"] if p["name"] == "trnm-transport" and p["version"] == "0.1.0"]
    require(len(package) == 1 and package[0]["dependencies"] == ["trnm-crypto-primitives"],
            "historical transport dependency roster differs")
    package[0]["dependencies"] = ["sha2 0.10.9", "trnm-crypto-primitives"]
    require(a == b, "unreviewed lock graph difference")
    return doc, old, current


def load(root):
    prior = prior_reader(root)
    doc, old, current = transition(prior, root)
    old_load = prior.load
    original_globals = old_load.__globals__
    original_read = prior.read_regular

    def exact_v2_fixture(root_path, relative, limit=prior.MAX_BYTES):
        if relative == LOCK:
            # The genuine V2 old lock remains under its exact original pin.
            # This private context checks all V2 controls; it is NOT a V3
            # source observation. Substitute physical current V3 bytes only
            # after independently validating the explicit successor.
            raw = original_read(root_path, OLD, limit)
            require(raw == old, "historical V2 lock changed during read")
            return raw
        return original_read(root_path, relative, limit)

    private = dict(original_globals)
    private["read_regular"] = exact_v2_fixture
    old_fixture_load = FunctionType(old_load.__code__, private, "exact_v2_fixture_load",
                                   old_load.__defaults__)
    legacy, contract, sources, pins = old_fixture_load(root)
    require(sources[LOCK] == old and pins[LOCK] == OLD_ID["sha256"], "V2 lock proof differs")
    require(len(sources) == 20 and set(sources) == set(pins) and old_load.__globals__ is original_globals
            and prior.read_regular is original_read, "V2 roster or reader context changed")
    require(transition(prior, root) == (doc, old, current), "lock/source transition interval differs")
    actual, current_pins = dict(sources), dict(pins)
    actual[LOCK], current_pins[LOCK] = current, CURRENT_ID["sha256"]
    return prior, legacy, contract, actual, current_pins, doc


def report(root=ROOT, raw=None):
    prior, legacy, contract, sources, pins, doc = load(root)
    original = prior.report.__globals__
    # Use the exact prior report implementation over the explicitly admitted
    # *physical current* source bytes; no mutation of V2 or V1 context.
    context = dict(original)
    context["load"] = lambda requested_root: (legacy, contract, sources, pins)
    build = FunctionType(prior.report.__code__, context, "current_v3_report",
                         prior.report.__defaults__)
    result = build(root, raw)
    require(prior.report.__globals__ is original, "prior report context altered")
    result["schema"] = SCHEMA
    result["lock_transition_contract"] = {"path": TRANSITION, "sha256": TRANSITION_SHA}
    result["current_lock_transition"] = doc
    require(load(root)[3:] == (sources, pins, doc), "current source interval differs")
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
        print(json.dumps({"schema": SCHEMA, "status": "REFUSED", "error": str(error),
                          "qualification": QUALIFICATION}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
