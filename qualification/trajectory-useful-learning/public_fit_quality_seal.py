"""Rebuild the public corpus and pin integer candidates before new evaluation."""
import json
from time import monotonic_ns,process_time_ns

import numpy as np

import public_native_fit as raw
import public_native_fit_run as first
import public_fit_quality as quality
from public_native_fit import require,HERE,canonical
from evaluation_bundle import (artifact_id,control_models,freeze_bundle,partition_manifest,
                               verify_bundle,verify_calibration)
from experiments.model_loop import corpus


PLAN = "7ea64e68c7576969dfbdf501c8f37bd983117e6a"
PROTOCOL = "4c21b0f67608ddba792a802822f230627deb6737eea29c4abcecda3676002f80"
FULL = "8bc7c5f5ee5e926bad6e2fda47694ddc1b68bf264d64e866c3ed824adf839aeb"
PARTS = ("evaluation_a","evaluation_b","consumer")


def pins():
    require(first.sha(HERE/"public_fit_quality_protocol.md")==PROTOCOL and
            first.sha(HERE/"public_native_fit_full_results.json")==FULL,"prerequisite changed")
    base = first.pins()
    return dict(plan=PLAN,protocol=PROTOCOL,full_observations=FULL,source=base["public_source"],
                pinned_interfaces=raw.identity(canonical(base)),numpy_version=np.__version__,
                programs={name:first.sha(HERE/name) for name in ("public_fit_quality.py",
                                                               "public_fit_quality_seal.py")})


def freeze(groups,original,new,pooled,training):
    current = original["controls"]["current"]
    require(new["base"]==original["candidate"]["base"]==current["base"],"seed")
    controls = control_models(current,new,groups["calibration"],pooled)
    payload,digest = freeze_bundle(source_commit=raw.SOURCE,round_number=original["round"],
                    parent_release=original["parent_release"],current=current,
                    candidate=new,controls=controls,partitions=groups)
    locked = verify_bundle(payload,digest,expected_parent=artifact_id(current))
    verify_calibration(locked,groups["calibration"])
    require(locked["partitions"]==original["partitions"],"different tasks")
    check,native = raw.represent(canonical(new),bytes.fromhex(locked["candidate_artifact"]))
    require(check==new and all(native[k]==new[k] for k in ("base","router","deltas")),"conversion")
    result = dict(schema="public-file-weighted-ridge-lock-v1",pins=pins(),original_bundle=first.BUNDLE,
                  old_candidate=first.ARTIFACT,bundle=digest,candidate=locked["candidate_artifact"],
                  control_artifacts=locked["control_artifacts"],chosen=locked["selected"],
                  original_chosen=original["selected"],calibration_scores=locked["control_macro_scores"],
                  native_id=raw.native_id(native),native_bytes=len(canonical(native)),training=training,
                  partitions={k:dict(rows=v["rows"],files=len(v["groups"]),tasks_digest=v["tasks_digest"])
                              for k,v in locked["partitions"].items()},
                  new_independent_files=0,authority=False,payment=False,production=False)
    return result,payload,locked


def measure(train,seed):
    cpu,start = process_time_ns(),monotonic_ns()
    model,pooled,training = quality.fit(train,seed)
    cost = dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-start)
    return model,pooled,training,cost


def setup():
    before = pins()
    _,_,_,_,original = first.experiment()
    all_rows = corpus(raw.SOURCE)
    groups = {name:[r for r in all_rows if r["split"]==name] for name in original["partitions"]}
    require(sum(map(len,groups.values()))==len(all_rows) and
            {k:partition_manifest(v) for k,v in groups.items()}==original["partitions"],"source split")
    model,pooled,training,cost = measure(groups["train"],original["controls"]["current"]["base"])
    lock,payload,locked = freeze(groups,original,model,pooled,training)
    require(before==lock["pins"],"scope moved")
    return lock,payload,locked,original,groups,cost


def serialize(value):
    return json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n"


if __name__=="__main__":
    print(serialize(setup()[0]),end="")
