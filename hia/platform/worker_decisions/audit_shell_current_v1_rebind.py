"""Derive a new current CLI source lock only from explicit reviewed deltas and actual installed producers.

This never modifies the predecessor lock/report and never claims a new CLI run.
Review every changed identity; then install the two generated files in the next
current qualification checkout and execute fresh build + 556 actual CLI cases.
"""
import argparse
import json
from pathlib import Path
import subprocess

from hia.platform.worker_decisions import audit_shell_current_v1 as current

def derive(root, predecessor, review_path, output):
    root=Path(root).resolve()
    output=Path(output).absolute()
    current.require(not output.is_relative_to(root) and not output.exists()
                    and not any(p.is_symlink() for p in output.parents),
                    "New CLI lock output must be fresh/external")
    old_raw=current.regular(predecessor)
    old=json.loads(old_raw)
    review=json.loads(current.regular(review_path))
    current.require(old["schema"]=="trnm.worker-audit-shell-current-source-lock.v1"
                    and review["schema"]=="trnm.worker-audit-shell-current-reviewed-delta.v1"
                    and review["predecessor"]==current.identity(old_raw),
                    "CLI reviewed predecessor identity differs")
    modified,added=review["modified"],review["added"]
    expected_fields={"schema","predecessor","modified","added"}
    if modified or added:
        expected_fields.add("target_base_commit")
    current.require(set(review)==expected_fields,"CLI review schema or unknown fields differ")
    if modified or added:
        target_base=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
        current.require(review["target_base_commit"]==target_base,
                        "CLI reviewed target base commit differs")
    current.require(set(modified)<=set(old["sources"]) and not(set(added)&set(old["sources"]))
                    and not(set(modified)&set(added)),
                    "CLI reviewed delta has unknown/overlapping source paths")
    current.require(not(set(modified)&set(old["frozen_helpers"])),
                    "Frozen historical CLI helper source must never change")
    sources={}
    for name,expected in old["sources"].items():
        actual=current.identity(current.regular(root/name))
        if name in modified:
            current.require(modified[name]=={"old":expected,"new":actual} and actual!=expected,
                            "CLI reviewed modification identity differs: "+name)
        else:
            current.require(actual==expected,"Unreviewed CLI source drift: "+name)
        sources[name]=actual
    for name,expected in added.items():
        current.require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                        "Invalid new CLI source path")
        actual=current.identity(current.regular(root/name))
        current.require(actual==expected,"CLI reviewed added source differs: "+name)
        sources[name]=actual
    build_sources={name:sources[name] for name in old["build_sources"]}
    # Compiler-input additions are explicitly included in the reviewed delta;
    # all actual installed current-profile publications are independently checked.
    for relative in old["producer_manifests"]:
        producer=json.loads(current.regular(root/relative))
        for name,expected in producer["sources"].items():
            current.require(sources.get(name)==expected,
                            "New actual producer source absent or differs: "+name)
        if relative.endswith("worker_decisions_source.json"):
            selected=[row for row in producer["objects"] if row["symbol"]!="trnm_worker_adapter_retry_policy_hia_v1"]
            current.require([{"member":r["object_name"],"symbol":r["symbol"],"code":r["code"]} for r in selected]
                            ==old["import_free_objects"][0]["objects"],
                            "Decision native text changed: separate explicit object-roster review required")
        if relative.endswith("shell_program_manifest.json"):
            selected=[{"member":"shell_program.o","symbol":producer["symbol"],"code":producer["code"]}]
            current.require(selected==old["import_free_objects"][1]["objects"],
                            "Shell native text changed: separate explicit object-roster review required")
    # Existing compilation carrier files must remain Build source inputs.
    for name in added:
        if name.startswith("trillionnium/crates/trnm-worker-") or name in ("trillionnium/Cargo.toml","trillionnium/Cargo.lock"):
            build_sources[name]=sources[name]
    new={**old,"sources":dict(sorted(sources.items())),"build_sources":dict(sorted(build_sources.items()))}
    if modified or added:
        # The changed lock is a new source identity, not a repackaging of the
        # previous execution. Record exact base plus review lineage.
        new["parent_commit"]=target_base
        new["predecessor_lock"]=current.identity(old_raw)
        new["reviewed_delta"]=current.identity(current.regular(review_path))
    raw=(json.dumps(new,indent=2,sort_keys=True)+"\n").encode()
    output.mkdir(mode=0o700)
    (output/current.LOCK.name).write_bytes(raw)
    (output/current.BINDING.name).write_text(json.dumps({
        "schema":"trnm.worker-audit-shell-current-source-binding.v1","lock":current.identity(raw)},
        indent=2,sort_keys=True)+"\n")
    result={"status":"DERIVED_NOT_EXECUTED","predecessor":current.identity(old_raw),
            "new_lock":current.identity(raw),"modified":len(modified),"added":len(added),
            "actual_cli_invocations":0}
    (output/"derivation.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=current.ROOT)
    parser.add_argument("--predecessor",type=Path,required=True)
    parser.add_argument("--reviewed-delta",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(derive(args.root,args.predecessor,args.reviewed_delta,args.output),sort_keys=True))
