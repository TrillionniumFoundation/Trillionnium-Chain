"""Separate observed Cargo dependency labels from original finite interop results."""
import argparse
import json
from pathlib import Path
import re
import tomllib

import bind

D = bind.D
need = bind.need
c = bind.c
KEYS = ("metadata","artifacts","differential")
ORIGINAL = "RustCrypto ml-dsa 0.1.1; pure, empty context"


def tag(v):
    need(type(v) is str and re.fullmatch("[0-9a-f]{64}",v),"digest shape")


def check(doc, source=None):
    mode = doc["mode"]
    need(mode in ("dev","release") and doc["commit"] == c.REV and doc["tree"] == bind.TREE,"source")
    need(all(doc[k] is False for k in ("production","hosted","independently_attested")), "scope")
    lock = doc["lock"]
    need(lock["dependency"] == bind.LIB and lock["crate"] == bind.NAME
         and lock["source"] == bind.SOURCE and lock["version"] == "0.1.3"
         and doc["resolved"] == bind.SOURCE + "#" + bind.LIB + "@" + lock["version"], "locked id")
    tag(lock["checksum"])
    for k in ("binary","c_binary","lock_sha256","report_sha256"):
        tag(doc[k])
    need(set(doc["logs"]) == set(KEYS), "steps")
    for k in KEYS:
        tag(doc["logs"][k])
    original = doc["original"]
    need(original["schema"] == "trnm.pq.mldsa-native-differential.v1"
         and original["result"] == "PASS" and original["independent_security_accepted"] is False
         and original["production_activation"] is False and original["canonical_backend"] == ORIGINAL,
         "unchanged original")
    need(original["native_verification_cases"] == 391 and original["rust_verification_cases"] == 396
         and original["fixed_seed_signatures"] == 20 and original["wycheproof"] ==
         {"total":210,"valid":79,"invalid":131} and original["upstream"]["files"] == 112 and
         original["upstream"]["commit"] == "834a90d5e846ffa1e1611bd24e160bb2e9b86d35","observations")
    targets = doc["cargo"]
    need(set(targets) == {"ml_dsa","trnm_crypto_primitives",bind.EXAMPLE}, "targets")
    for k,r in targets.items():
        tag(r["sha256"])
        need(r["fresh"] is (mode == "dev") and r["profile"]["test"] is False and
             r["profile"]["opt_level"] == ("0" if mode == "dev" else "3"), "observed profile")
        if k == bind.EXAMPLE:
            need(r["filename"] == k and r["sha256"] == doc["binary"] and r["kind"] == "example",
                 "executed example")
        else:
            need(re.fullmatch("lib"+k+"-[0-9a-f]+[.]rlib",r["filename"]) and r["kind"] == "lib", "rlib")
    if source:
        need(c.digest(source/bind.LOCK) == doc["lock_sha256"] and
             bind.lock_version(tomllib.loads((source/bind.LOCK).read_text())) == lock, "lock contents")
        for k, rel in (("runner_sha256",bind.RUNNER),("adapter_sha256",bind.ADAPTER),
                       ("vector_sha256",bind.VECTOR)):
            need(c.digest(source/rel) == original[k], "observed input")
        need((source/bind.RUNNER).read_text().count(ORIGINAL) == 1, "source label")
    expected = bind.label(lock["version"])
    need(doc["observation"] == expected and doc["agrees"] is (expected == original["canonical_backend"]),
         "annotation")
    return dict(build=mode, binary=doc["binary"], linked_observation=expected,
                original=original["canonical_backend"], label_match=doc["agrees"], production=False)


def compare(dev, release, source=None):
    need([dev["mode"],release["mode"]] == ["dev","release"], "two profiles")
    labels = [check(d,source) for d in (dev,release)]
    need(all(dev[k] == release[k] for k in ("lock","lock_sha256","resolved","original")),
         "matched projection")
    need(all(dev[k] != release[k] for k in ("binary","report_sha256")), "distinct profile evidence")
    return dict(profiles=labels, independent_c_image_equal=dev["c_binary"]==release["c_binary"],
                original_cases_per_build=dev["original"]["wycheproof"]["total"],
                version_label_correction_required=any(not x["label_match"] for x in labels),
                original_report_modified=False, host_attested=False, whole_chain_pq_qualified=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",type=Path)
    args = ap.parse_args()
    print(json.dumps(compare(c.read(D/"dev.json"),c.read(D/"release.json"),args.source),
                     sort_keys=True,indent=2))
