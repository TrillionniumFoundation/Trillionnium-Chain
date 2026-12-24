"""Recheck existing native and consumer fixtures in separate processes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import public_version as check
from public_version_build import HERE,CHAIN,HASHES,VECTOR,git_bytes
from public_consumer import LOCKS


PLAN = "7093644cff3f13ba248d4d72f93cec6d03861f2d"
PROTOCOL = "9dce2c920b1bbe7ce1656182639d3bbf075d622dff4ee00937adeae61778b2d6"
FORMAL = ("contract_wire","llm_adapter_contract","model_acceptance","model_consumer_context",
          "model_window_history","strict_signature","test_llm_adapter_contract",
          "test_model_acceptance","test_model_consumer_context","test_model_window_history",
          "model_generation_sequence","test_model_generation_sequence_context",
          "test_model_generation_sequence_parent")
READ_ONLY = ("trillionnium/crates/trnm-pon-node/Cargo.toml",
             "trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs",
             "trillionnium/crates/trnm-pon-node/src/release_owner/consumer.rs",
             "trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs",
             "scripts/cell_learning_iteration_join.py")
FILES = ("public_version.py","public_version_probe.rs","public_version_run.py",
         "public_version_history.py","public_version_build.py","public_consumer_build.py")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pins():
    check.require(digest(HERE/"public_version_protocol.md")==PROTOCOL,"changed protocol")
    check.require(check.pin(check.FIXTURE)==check.FIXED_MAP,"changed mapping")
    for name,expected in HASHES.items():
        raw = git_bytes(CHAIN,"HEAD",name)
        check.require(sha256(raw).hexdigest()==expected
                      and (name==VECTOR or raw==(CHAIN/name).read_bytes()),"changed native source")
    items = {name:digest(HERE/name) for name in FILES}
    formal = {name+".py":digest(CHAIN/"formal/pon-nakamoto-v1"/(name+".py")) for name in FORMAL}
    return dict(plan=PLAN,protocol=PROTOCOL,fixtures=HASHES,files=items,formal=formal,
                source_review={n:sha256(git_bytes(CHAIN,'HEAD',n)).hexdigest() for n in READ_ONLY},
                native=check.NATIVE,history=check.HISTORY,mapping=check.FIXED_MAP)


def receipt(arguments):
    raw = subprocess.check_output(arguments,cwd=HERE,timeout=90,stdin=subprocess.DEVNULL)
    check.require(0<len(raw)<=16384,"unexpected fixture output")
    return json.loads(raw)


def history_check():
    result = receipt([sys.executable,"-B",HERE/"public_version_history.py"])
    check.require(check.pin(result)==check.HISTORY,"unexpected history sample")
    return result


def run(binary,lock):
    files = pins()
    lock_hash = digest(lock)
    check.require(lock_hash in LOCKS.values(),"unrecognized lock")
    binary_hash = digest(binary)
    native = receipt([binary.resolve()])
    check.require(check.pin(native)==check.NATIVE,"unexpected native sample")
    history = history_check()
    controls = check.controls(native,history)
    check.require(check.pin(receipt([binary.resolve()]))==check.NATIVE
                  and pins()==files and digest(binary)==binary_hash and digest(lock)==lock_hash,
                  "inconsistent probe")
    tcv = native["separate_tcv_fixture"]
    selected = history["generations"][check.FIXTURE["compared_report"]-1]
    labels = dict(native_generation=native["native"]["model_generation"],
                  native_version_bytes=len(bytes.fromhex(native["native"]["model_version"])),
                  prepared_commitment_bytes=len(bytes.fromhex(native["native"]["model_commitment"])),
                  registry_sequence=native["native"]["registry_sequence"],
                  tcv_selected_generation=tcv["selected_generation"],
                  tcv_environment_generation=tcv["environment_generation"],
                  tcv_commitment_bytes=len(bytes.fromhex(tcv["commitment"])),
                  consumer_comparison_ordinal=check.FIXTURE["compared_report"],
                  reported_candidate_bytes=len(bytes.fromhex(selected["candidate_model"])))
    return dict(schema="synthetic-version-observation-v1",pins=files,binary_sha256=binary_hash,
                supplied_lock=lock_hash,uses_original_lock=lock_hash==LOCKS["original"],
                native_runs=2,labels=labels,
                native={k:v for k,v in native.items() if k not in ("native","separate_tcv_fixture")},
                history={k:v for k,v in history.items() if k not in ("history","context","generations")},
                comparison=controls,external_mapping_provided=False,
                authority=False,execution=False,reward=False,production=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe",type=Path)
    parser.add_argument("lock",type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.probe,args.lock),sort_keys=True,indent=2,allow_nan=False))
