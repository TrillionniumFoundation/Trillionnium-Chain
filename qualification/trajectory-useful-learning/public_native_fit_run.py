"""Replay the original controlled training experiment and two local development nodes."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import public_native_fit as fit
import public_native_fit_node as node
from public_native_fit import ROOT,HERE,FORMAL,SOURCE,require,identity,limited
from evaluation_bundle import MAX_TASK_BYTES,MAX_BUNDLE_BYTES,evaluate_bundle,verify_bundle,partition_manifest


PLAN = "b0b8aab14f19597026faa6a5809e4f9a6deec669"
PROTOCOL = "f39d2ad173bc32ef0f57ddc096e627d511f2b9573b1e0434c442b34cbf686914"
BUNDLE = "579b9a311007b785fc2d836ebd65a34d1b4bcbf567d7d27af63e4f2197dca89e"
ARTIFACT = "03c7231077e8da4cab09bdc224773e7986546c722e75bc71433b60f70c569223"
CURRENT = "a28eb3b34351e6e1e0c4e5d67ae270370afaf247"
HISTORICAL = "9419c4fe87b5f490c8490dfcbdbd01e951f90215"
LOCKS = {
    "historical":"994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87",
    "compatibility":"a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e",
    "original":"be7d5521b370a9417e52359c31cced04b0cbc1a004e06030cad5fb6141f8baa8",
}
PUBLIC = ("experiments/model_loop.py","evaluation_bundle.py","evaluation.py","model_contract.py",
          "contract_wire.py","ledger.py")
NATIVE = ("src/main.rs","src/cell_native_cli.rs","src/cell_native_v1.rs",
          "src/cell_native_v1/source.rs","src/cell_native_v1/execution.rs",
          "src/cell_native_v1/work.rs","tests/cell_native_v1.rs","tests/data/cell_native_v1_oracle.json")


def sha(file):
    with file.open("rb") as source:
        return file_digest(source,"sha256").hexdigest()


def pins():
    require(sha(HERE/"public_native_fit_protocol.md")==PROTOCOL,"wrong plan")
    common = {}
    for directory,files in ((FORMAL,PUBLIC),(ROOT/"trillionnium/crates/trnm-pon-node",NATIVE)):
        for name in files:
            path = directory/name
            rel = str(path.relative_to(ROOT))
            raw = fit.git(rel)
            require(raw==fit.git(rel,"HEAD") and (rel==fit.FIXTURE or path.read_bytes()==raw),
                    "changed shared interface "+rel)
            common[rel] = identity(raw)
    for version,expected in ((SOURCE,HISTORICAL),("HEAD",CURRENT)):
        found = subprocess.check_output(["git","-C",ROOT,"rev-parse",version+":trillionnium/crates"],
                                        text=True,timeout=30).strip()
        require(found==expected,"different native workspace")
    return dict(plan=PLAN,protocol=PROTOCOL,public_source=SOURCE,common_interfaces=common,
                crate_trees=dict(historical=HISTORICAL,current=CURRENT),
                programs={name:sha(HERE/name) for name in ("public_native_fit.py",
                         "public_native_fit_node.py","public_native_fit_run.py")})


def binaries(args):
    old,current,lock = args.historical,args.current,args.current_lock
    lock_id = sha(lock)
    require(lock_id in (LOCKS["compatibility"],LOCKS["original"]) and
            identity(fit.git("trillionnium/Cargo.lock","HEAD"))==LOCKS["original"]
            and identity(fit.git("trillionnium/Cargo.lock"))==LOCKS["historical"],"unrecognized graph")
    a,b = sha(old),sha(current)
    require(a==args.historical_pin and b==args.current_pin and a!=b,"unrecognized local binary")
    return dict(historical=dict(binary=a,declared_lock=LOCKS["historical"]),
                current=dict(binary=b,declared_lock=lock_id,original_lock=lock_id==LOCKS["original"]))


def read_experiment(folder):
    raw = limited(folder/"evaluation-bundle.json",MAX_BUNDLE_BYTES)
    bundle = verify_bundle(raw,BUNDLE)
    encoded = limited(folder/"model.json",65536)
    model,native = fit.represent(encoded,bytes.fromhex(ARTIFACT))
    require(bundle["candidate"]==model and bundle["candidate_artifact"]==ARTIFACT and
            bundle["source_commit"]==SOURCE,"wrong candidate")
    groups = {part:json.loads(limited(folder/(part+".json"),MAX_TASK_BYTES),
                               object_pairs_hook=fit.unique) for part in bundle["partitions"]}
    require(all(partition_manifest(groups[k])==manifest for k,manifest in bundle["partitions"].items()),
            "changed partition")
    panels = {}
    for part in ("evaluation_a","evaluation_b","consumer"):
        rows = groups[part]
        observed = evaluate_bundle(raw,BUNDLE,rows,part,calibration_rows=groups["calibration"])
        report = json.loads(limited(folder/(part+"-result.json"),MAX_TASK_BYTES),object_pairs_hook=fit.unique)
        require(observed["predictions"]==report["predictions"]
                and observed["control_correct"]==report["control_correct"]
                and observed["public_reward_eligible"] is False
                and observed["independent_accepted"] is False,"unreproduced assessment")
        values = observed["value_claim"]
        panels[part] = dict(rows=len(rows),correct=sum(row["label"]==pred for row,pred in
                             zip(rows,observed["predictions"],strict=True)),controls=observed["control_correct"],
                             group_accuracy=values["candidate_value"],reference_accuracy=values["reference_value"],
                             original_test=observed["primary"])
    summary = dict(artifact=ARTIFACT,bundle=BUNDLE,artifact_bytes=len(encoded),
                   native_artifact=fit.native_id(native),native_bytes=len(fit.canonical(native)),
                   integer_parameters=5*3*257,reference=bundle["selected"],assessments=panels,
                   groups={k:dict(rows=v["rows"],files=len(v["groups"])) for k,v in bundle["partitions"].items()})
    return model,native,groups["consumer"],summary,bundle


def experiment():
    with TemporaryDirectory(prefix="public-native-train-") as d:
        root = Path(d)/"trial"
        env = dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1",
                   GIT_NO_LAZY_FETCH="1",PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable,"-B",FORMAL/"experiments/model_loop.py",
                        "--source",SOURCE,"--out",root],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                       cwd=FORMAL,env=env,check=True,timeout=600)
        return read_experiment(root)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    for item in ("historical","current","current_lock"):
        p.add_argument(item,type=Path)
    p.add_argument("--historical-pin",required=True)
    p.add_argument("--current-pin",required=True)
    return p


def run(args):
    sources,programs = pins(),binaries(args)
    model,native,rows,metrics,_ = experiment()
    items,counts = fit.choose(rows)
    results = {name:node.execute(getattr(args,name),model,native,items)
               for name in ("historical","current")}
    require(results["historical"]==results["current"] and programs==binaries(args) and sources==pins(),
            "different observations or changed scope")
    return dict(schema="public-native-integer-model-fixture-v1",pins=sources,builds=programs,
                controlled_training=metrics,sampled_by_class=counts,
                sampled_files=len({r["file"] for r,b in items}),observations=results,
                deployment=False,qualification=False,independent_groups_added=0,authority=False,reward=False)


if __name__=="__main__":
    print(json.dumps(run(parser().parse_args()),sort_keys=True,indent=2,allow_nan=False))
