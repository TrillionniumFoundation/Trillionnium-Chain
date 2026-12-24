"""Derive an explicit new journal CLI lock; historical v4 lock never modified."""
from pathlib import Path
import argparse
import json
import subprocess
from hia.platform.worker_decisions import audit_journal_framing_current_v5 as current

BASE = "hia/platform/worker_decisions/"
NATIVE = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
PREVIOUS = BASE+"audit_journal_records_current_v4_sources.json"
PREVIOUS_BINDING = BASE+"audit_journal_records_current_v4_binding.json"
PROFILES = ("ack_append","ingress_flush_update","log_append","task_lock","worker_clock","worker_decisions")
CARRIER = NATIVE+"current_profiles_v6/"
MANIFESTS = [CARRIER+n+"_source.json" for n in PROFILES]+[CARRIER+"shell_program_manifest.json",CARRIER+"journal_record_capacity_manifest.json",CARRIER+"journal_byte_extent_manifest.json",CARRIER+"journal_append_line_break_manifest.json",CARRIER+"journal_blank_record_manifest.json",NATIVE+"journal_read_framing_manifest.json"]
JOURNAL_ARCHIVE = CARRIER+"journal_record_capacity_archive.hex"
EXTENT_ARCHIVE = CARRIER+"journal_byte_extent_archive.hex"
LINE_ARCHIVE = CARRIER+"journal_append_line_break_archive.hex"
LINE_SYMBOL = "trnm_worker_journal_append_line_break_hia_v1"
BLANK_ARCHIVE = CARRIER+"journal_blank_record_archive.hex"
BLANK_SYMBOL = "trnm_worker_journal_blank_record_hia_v1"
FRAMING_ARCHIVE = NATIVE+"journal_read_framing_archive.hex"
FRAMING_SYMBOL = "trnm_worker_journal_read_framing_hia_v1"
EXTENT_SYMBOL = "trnm_worker_journal_byte_extent_hia_v1"
JOURNAL_SYMBOL = "trnm_worker_journal_record_capacity_hia_v1"
SCHEMA = "trnm.worker-audit-journal-framing-current-reviewed-delta.v5"
require,identity,regular = current.require,current.identity,current.regular

def derive(root, review_path, review_sha, output):
    root=Path(root).resolve()
    output=Path(output).absolute()
    require(not output.is_relative_to(root) and not output.exists()
            and not any(p.is_symlink() for p in output.parents),"Fresh external new CLI lock required")
    previous=regular(root/PREVIOUS)
    old=json.loads(previous)
    old_binding=json.loads(regular(root/PREVIOUS_BINDING))
    require(old["schema"]=="trnm.worker-audit-journal-records-current-source-lock.v4"
            and old_binding["schema"]=="trnm.worker-audit-journal-records-current-source-binding.v4"
            and old_binding["lock"]==identity(previous),"Prior CLI lock binding differs")
    review_raw=regular(review_path)
    require(identity(review_raw)["sha256"]==review_sha,"Explicit review digest differs")
    review=json.loads(review_raw)
    parent=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    require(set(review)=={"schema","predecessor","target_base_commit","modified","added"}
            and review["schema"]==SCHEMA and review["target_base_commit"]==parent
            and review["predecessor"]==identity(previous),"Explicit CLI predecessor/review differs")
    modified,added=review["modified"],review["added"]
    require(set(modified)<=set(old["sources"]) and not(set(added)&set(old["sources"]))
            and not(set(modified)&set(old["frozen_helpers"])),"Unknown or frozen source modification")
    sources={}
    for name,expected in old["sources"].items():
        actual=identity(regular(root/name))
        require((modified[name]=={"old":expected,"new":actual} and actual!=expected)
                if name in modified else actual==expected,"Unreviewed/incorrect CLI source: "+name)
        sources[name]=actual
    for name,expected in added.items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts
                and name not in {str(current.LOCK.relative_to(root)),str(current.BINDING.relative_to(root))}
                and identity(regular(root/name))==expected,"Reviewed addition differs: "+name)
        sources[name]=expected
    require({PREVIOUS,PREVIOUS_BINDING,*MANIFESTS}<=set(sources),"CLI successor carriers absent from source closure")
    for relative in MANIFESTS:
        producer=json.loads(regular(root/relative))
        require(all(sources.get(p)==row for p,row in producer["sources"].items()),
                "Actual successor producer source omitted/differs: "+relative)
    decision=json.loads(regular(root/(CARRIER+"worker_decisions_source.json")))
    decision_rows=[{"member":r["object_name"],"symbol":r["symbol"],"code":r["code"]} for r in decision["objects"] if r["symbol"]!="trnm_worker_adapter_retry_policy_hia_v1"]
    shell=json.loads(regular(root/(CARRIER+"shell_program_manifest.json")))
    shell_rows=[{"member":"shell_program.o","symbol":shell["symbol"],"code":shell["code"]}]
    require(decision_rows==old["import_free_objects"][0]["objects"] and shell_rows==old["import_free_objects"][1]["objects"],
            "Retained exact native text changed")
    def import_free_group(manifest_path,archive_path,symbol):
        manifest=json.loads(regular(root/manifest_path))
        require(manifest["symbol"]==symbol and archive_path in sources,"Actual journal entry differs")
        archive=bytes.fromhex(regular(root/archive_path).decode())
        require(identity(archive)==manifest["archive"],"Actual journal archive differs")
        import tempfile
        from hia.platform.worker_journal_write.contract import elf
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"journal.a";path.write_bytes(archive)
            roster=subprocess.check_output(["ar","t",str(path)],text=True).splitlines()
            require(len(roster)==1,"Journal archive contains unexpected members")
            member=roster[0]
            obj=subprocess.check_output(["ar","p",str(path),member])
            _,sections,symbols,_=elf(obj)
            require(identity(obj)==manifest["object"] and identity(sections[".text"]["data"])==manifest["code"]
                    and not any(s["bytes"] for s in sections.values() if s["type"] in (4,9))
                    and [r["name"] for r in symbols(".symtab") if r["section"] and r["info"]>>4==1]==[symbol]
                    and not any(r["name"] and not r["section"] for r in symbols(".symtab")),
                    "Actual complete journal object identity or import-free roster differs")
        return {"archive":archive_path,"objects":[{"member":member,"symbol":symbol,"code":manifest["code"]}]}
    record_group=import_free_group(MANIFESTS[-5],JOURNAL_ARCHIVE,JOURNAL_SYMBOL)
    require(record_group["objects"]==old["import_free_objects"][2]["objects"],
            "Retained record capacity native text changed")
    extent_group=import_free_group(MANIFESTS[-4],EXTENT_ARCHIVE,EXTENT_SYMBOL)
    require(extent_group["objects"]==old["import_free_objects"][3]["objects"],"Retained byte-extent native text changed")
    line_group=import_free_group(MANIFESTS[-3],LINE_ARCHIVE,LINE_SYMBOL)
    require(line_group["objects"]==old["independent_profile"]["import_free_objects"][0]["objects"] and old["independent_profile"]["all_profile_linked"] is False,
            "Retained independent raw line-break native text/scope changed")
    blank_group=import_free_group(MANIFESTS[-2],BLANK_ARCHIVE,BLANK_SYMBOL)
    require(blank_group["objects"]==old["import_free_objects"][4]["objects"],"Retained blank-record native text changed")
    framing_group=import_free_group(MANIFESTS[-1],FRAMING_ARCHIVE,FRAMING_SYMBOL)
    build_sources={name:sources[name] for name in old["build_sources"]}
    for name in added:
        if name.startswith("trillionnium/crates/trnm-worker-") or name in ("trillionnium/Cargo.toml","trillionnium/Cargo.lock"):
            build_sources[name]=sources[name]
    result={**old,"schema":"trnm.worker-audit-journal-framing-current-source-lock.v5","parent_commit":parent,
            "predecessor_lock":identity(previous),"reviewed_delta":identity(review_raw),
            "sources":sources,"build_sources":build_sources,"producer_manifests":MANIFESTS,
            "ordinary_native_symbols":sorted(set(old["ordinary_native_symbols"])|{FRAMING_SYMBOL}),
            "import_free_objects":[{"archive":CARRIER+"worker_decisions_selfhost.hex","objects":decision_rows},
                                   {"archive":CARRIER+"shell_program_archive.hex","objects":shell_rows},
                                   record_group,extent_group,blank_group,framing_group],
            "independent_profile":{"mode":current.INDEPENDENT_MODE,"profiles":list(current.INDEPENDENT_PROFILES),
                "features":current.INDEPENDENT_FEATURES,"ordinary_native_symbols":[LINE_SYMBOL],
                "import_free_objects":[line_group],"all_profile_linked":False,"scope":current.INDEPENDENT_SCOPE}}
    raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    output.mkdir(mode=0o700)
    (output/current.LOCK.name).write_bytes(raw)
    (output/current.BINDING.name).write_text(json.dumps({"schema":"trnm.worker-audit-journal-framing-current-source-binding.v5","lock":identity(raw)},sort_keys=True,indent=2)+"\n")
    require(regular(root/PREVIOUS)==previous and regular(review_path)==review_raw,"Prior source interval changed")
    return {"status":"DERIVED_NOT_EXECUTED","new_lock":identity(raw),"actual_cli_invocations":0,"source_count":len(sources)}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review",type=Path,required=True)
    parser.add_argument("--review-sha",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(derive(current.ROOT,args.review,args.review_sha,args.output),sort_keys=True))
