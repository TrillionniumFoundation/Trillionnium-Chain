"""Current ordinary Worker audit CLI qualification, distinct from frozen historical helpers.

The old modules own immutable fixture builders and independent byte validators.
Their historical REVIEWED maps and qualification/binding entrypoints are never
modified or invoked by this successor. The current source lock binds the new
selected code, producer inputs, all archive carriers, helpers, and test sources;
both executable builds and every CLI invocation are independently verified.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from hia.platform.worker_decisions import audit_query_offsets_cli as query
from hia.platform.worker_decisions import audit_provenance_cli as provenance
from hia.platform.worker_decisions import audit_lookup_cli as lookup
from hia.platform.worker_decisions import audit_index_validation_cli as validation
from hia.platform.worker_decisions import audit_query_cli as original_query

ROOT = Path(__file__).resolve().parents[3]
LOCK = Path(__file__).with_name("audit_journal_framing_current_v5_sources.json")
BINDING = Path(__file__).with_name("audit_journal_framing_current_v5_binding.json")
SCHEMA = "trnm.worker-audit-journal-framing-current-cli.v5"
MODES = ("default", "selfhost")
INDEPENDENT_MODE = "generic-append-line-break"
BUILD_MODES = (*MODES, INDEPENDENT_MODE)
INDEPENDENT_PROFILES = ("TRNM_WORKER_JOURNAL_APPEND_LINE_BREAK_PROFILE",)
INDEPENDENT_FEATURES = "worker-journal-append-line-break-candidate"
INDEPENDENT_SYMBOL = "trnm_worker_journal_append_line_break_hia_v1"
INDEPENDENT_SCOPE = "generic append ordinary profile; specialized selected ack/log owners bypass generic append"
PROFILES = (
    "TRNM_WORKER_DECISIONS_PROFILE", "TRNM_WORKER_TASK_LOCK_PROFILE",
    "TRNM_WORKER_ACK_APPEND_PROFILE", "TRNM_WORKER_LOG_APPEND_PROFILE",
    "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE", "TRNM_WORKER_SHELL_PROFILE",
    "TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE",
    "TRNM_WORKER_JOURNAL_BYTE_EXTENT_PROFILE",
    "TRNM_WORKER_JOURNAL_APPEND_LINE_BREAK_PROFILE", "TRNM_WORKER_JOURNAL_BLANK_RECORD_PROFILE",
    "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE",
)
FEATURES = "worker-decisions-candidate,worker-task-lock-candidate,worker-task-state-candidate,worker-shell-program-candidate,worker-journal-record-capacity-candidate,worker-journal-byte-extent-candidate,worker-journal-append-line-break-candidate,worker-journal-blank-record-candidate,worker-journal-read-framing-candidate"
NATIVE = "trillionnium/crates/trnm-worker-task-state-boundary/native"
V6 = NATIVE + "/current_profiles_v6"
transport = query.transport
require = transport.require
FAMILIES = (original_query, validation, lookup, query, provenance)
FROZEN = tuple("hia/platform/worker_decisions/" + name + ".py" for name in (
    "audit_query_cli", "audit_index_validation_cli", "audit_lookup_cli",
    "audit_query_offsets_cli", "audit_provenance_cli", "audit_jsonl_cli",
    "audit_index_cli", "audit_display_cli", "audit_selection_cli",
))
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def regular(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Current CLI input missing or aliased: " + str(path))
    return path.read_bytes()

def current_lock(root=ROOT):
    root = Path(root)
    lock = regular(root / LOCK.relative_to(ROOT))
    binding = json.loads(regular(root / BINDING.relative_to(ROOT)))
    require(binding["schema"] == "trnm.worker-audit-journal-framing-current-source-binding.v5"
            and binding["lock"] == identity(lock), "Current CLI source lock identity differs")
    manifest = json.loads(lock)
    require(manifest["schema"] == "trnm.worker-audit-journal-framing-current-source-lock.v5",
            "Current CLI source lock schema differs")
    profiles = ("ack_append","ingress_flush_update","log_append","task_lock","worker_clock","worker_decisions")
    expected_manifests = [V6+"/"+name+"_source.json" for name in profiles]+[
        V6+"/shell_program_manifest.json",V6+"/journal_record_capacity_manifest.json",V6+"/journal_byte_extent_manifest.json",V6+"/journal_append_line_break_manifest.json",V6+"/journal_blank_record_manifest.json",NATIVE+"/journal_read_framing_manifest.json"]
    independent=manifest["independent_profile"]
    require(manifest["producer_manifests"] == expected_manifests
            and len(set(manifest["ordinary_native_symbols"])) == 45
            and "trnm_worker_journal_record_capacity_hia_v1" in manifest["ordinary_native_symbols"]
            and "trnm_worker_journal_byte_extent_hia_v1" in manifest["ordinary_native_symbols"]
            and "trnm_worker_journal_blank_record_hia_v1" in manifest["ordinary_native_symbols"]
            and "trnm_worker_journal_read_framing_hia_v1" in manifest["ordinary_native_symbols"]
            and INDEPENDENT_SYMBOL not in manifest["ordinary_native_symbols"]
            and len(manifest["import_free_objects"]) == 6
            and sum(len(g["objects"]) for g in manifest["import_free_objects"])==34
            and set(independent)=={"mode","profiles","features","ordinary_native_symbols","import_free_objects","all_profile_linked","scope"}
            and independent["mode"]==INDEPENDENT_MODE
            and independent["profiles"]==list(INDEPENDENT_PROFILES)
            and independent["features"]==INDEPENDENT_FEATURES
            and independent["ordinary_native_symbols"]==[INDEPENDENT_SYMBOL]
            and independent["all_profile_linked"] is False
            and independent["scope"]==INDEPENDENT_SCOPE
            and len(independent["import_free_objects"])==1
            and independent["import_free_objects"][0]["archive"]==V6+"/journal_append_line_break_archive.hex"
            and [obj["symbol"] for obj in independent["import_free_objects"][0]["objects"]]==[INDEPENDENT_SYMBOL],
            "Current actual journal/Worker producer and linked profile scope differs")
    required = set(FROZEN) | {name for module in FAMILIES for name in module.SOURCE_PATHS}
    require(required <= set(manifest["sources"]), "Current CLI frozen fixture source roster incomplete")
    for name, expected in manifest["sources"].items():
        require(identity(regular(root / name)) == expected,
                "Current CLI source identity differs: " + name)
    for name in FROZEN:
        require(manifest["frozen_helpers"][name] == manifest["sources"][name],
                "Frozen historical helper identity differs: " + name)
    # Every selected archive must be still bound to exact current sources. The
    # manifest identities were generated by the six actual retained producers.
    for relative in manifest["producer_manifests"]:
        producer = json.loads(regular(root / relative))
        require(all(manifest["sources"].get(name) == expected
                    for name, expected in producer["sources"].items()),
                "Current CLI producer source binding differs: " + relative)
    return manifest

def strict_binding(root=ROOT):
    source = current_lock(root)
    from hia.tests import worker_audit_original, worker_retry_main_original, worker_journal_original_v7
    require(Path(worker_audit_original.__file__).resolve().is_relative_to(Path(root))
            and Path(worker_retry_main_original.__file__).resolve().is_relative_to(Path(root)),
            "Current CLI reader imported from another checkout")
    for module in FAMILIES:
        require(Path(module.__file__).resolve() == Path(root) / (
            "hia/platform/worker_decisions/" + module.__name__.rsplit(".",1)[-1] + ".py"),
            "Current CLI fixture helper imported from another checkout")
    audit = worker_audit_original.original_audit_binding(root)
    retry = worker_retry_main_original.original_main_binding(root)
    require(audit.get("shell_program_projection_applied") is True
            and retry.get("shell_program_projection_applied") is True
            and all(audit.get(name + "_projection_applied") is True for name in
                    ("query_offsets","lookup","index_validation","query","provenance")),
            "Current CLI full active consumer inverse absent")
    journal = worker_journal_original_v7.original_journal_binding(root)
    require(journal["projection_applied"] is True and journal["input"]["sha256"] == worker_journal_original_v7.CANDIDATE["sha256"],
            "Current CLI exact journal read-framing inverse absent")
    return {"journal":journal, "source_lock": identity(regular(Path(root) / LOCK.relative_to(ROOT))),
            "source_count":len(source["sources"]), "audit":audit, "retry":retry}

def inspect_binary(path, mode, manifest):
    from hia.platform.worker_journal_write.contract import elf
    raw = regular(path)
    head, sections, symbols, _ = elf(raw)
    require(head[1] in (2,3), "Worker binary is not an executable ELF")
    table = symbols(".symtab")
    shell_symbol = "trnm_worker_shell_program_hia_v1"
    entries = [row for row in table if row["name"]==shell_symbol and row["section"]]
    require(len(entries)==(1 if mode=="selfhost" else 0),
            "Current Worker shell static symbol selection differs")
    # For ordinary selected CLI, independently observe actual native symbols
    # and compare complete import-free decision/shell object text. Clock and
    # journal objects can have relocations: verify their exported roles, not
    # falsely claim whole unrelocated code equals linked text.
    active=set(manifest["ordinary_native_symbols"])
    independent=set(manifest["independent_profile"]["ordinary_native_symbols"])
    names={row["name"] for row in table if row["section"]}
    require(mode in BUILD_MODES,"Unknown current Worker binary profile")
    if mode=="selfhost":
        required,forbidden,groups=active,independent,manifest["import_free_objects"]
    elif mode==INDEPENDENT_MODE:
        required,forbidden,groups=independent,active,manifest["independent_profile"]["import_free_objects"]
    else:
        required,forbidden,groups=set(),active|independent,[]
    require(required<=names and not(forbidden&names),
            "Current Worker native profile exact linked/absent roster differs")
    code_rows = {}
    if groups:
        with tempfile.TemporaryDirectory(prefix="trnm-worker-cli-native-text-") as tmp:
            folder=Path(tmp)
            for group in groups:
                archive=folder/group["archive"].rsplit("/",1)[-1].removesuffix(".hex")
                archive.write_bytes(bytes.fromhex(regular(ROOT/group["archive"]).decode()))
                for item in group["objects"]:
                    obj=subprocess.check_output(["ar","p",str(archive),item["member"]])
                    oh, osct, osym, _ = elf(obj)
                    symbol=item["symbol"]
                    exported=[row for row in osym(".symtab") if row["name"]==symbol and row["section"]]
                    linked=[row for row in table if row["name"]==symbol and row["section"]]
                    require(len(exported)==len(linked)==1 and oh[1]==1,
                            "Native Worker symbol duplicated or absent")
                    text=osct[".text"]["data"]
                    require(identity(text)==item["code"], "Native Worker object text identity differs")
                    destination=[section for section in sections.values() if section["index"]==linked[0]["section"]]
                    require(len(destination)==1 and destination[0]["flags"]==6,
                            "Native Worker entry outside executable text")
                    offset=linked[0]["value"]-exported[0]["value"]-destination[0]["address"]
                    require(offset>=0 and destination[0]["data"][offset:offset+len(text)]==text,
                            "Complete native Worker linked instructions differ: "+symbol)
                    code_rows[symbol]=identity(text)
    return {"binary":identity(raw),"required_native_symbols":sorted(required & names),
            "required_absent_native_symbols":sorted(forbidden),
            "complete_import_free_native_text":code_rows,"whole_worker_native":False}

def bind_builds(directory, manifest):
    directory=Path(directory)
    before=json.loads(regular(directory/"build-source-before.json"))
    after=json.loads(regular(directory/"build-source-after.json"))
    require(before==after==manifest["build_sources"], "Worker actual build source map differs")
    receipts=json.loads(regular(directory/"build-receipts.json"))
    require(set(receipts)==set(BUILD_MODES), "Worker build mode roster differs")
    workers={}
    verified={}
    for mode in BUILD_MODES:
        row=receipts[mode]
        chosen_features=FEATURES if mode=="selfhost" else INDEPENDENT_FEATURES if mode==INDEPENDENT_MODE else ""
        chosen_profiles=PROFILES if mode=="selfhost" else INDEPENDENT_PROFILES if mode==INDEPENDENT_MODE else ()
        suffix=["--features",chosen_features] if chosen_features else []
        expected=["build","--locked","--offline","--manifest-path","trillionnium/Cargo.toml",
                  "-p","trnm-worker-agent","--bin","trnm-worker-agent","--message-format=json"]+suffix
        require(row["argv"][1:]==expected and row["returncode"]==0,
                "Worker actual build command differs")
        require(all(row["env"].get(key)==("selfhost" if key in chosen_profiles else None)
                    for key in PROFILES), "Worker actual build profile environment differs")
        messages=regular(directory/(mode+"-cargo.jsonl"))
        stderr=regular(directory/(mode+"-cargo.stderr"))
        require(identity(messages)==row["compiler_messages"] and identity(stderr)==row["stderr"],
                "Worker build logs differ")
        events=[json.loads(line) for line in messages.splitlines() if line.startswith(b"{")]
        finished=[item for item in events if item.get("reason")=="build-finished"]
        artifacts=[item for item in events if item.get("reason")=="compiler-artifact"
                    and item.get("target",{}).get("name")=="trnm-worker-agent" and item.get("executable")]
        require(len(finished)==1 and finished[0]["success"] is True and len(artifacts)==1,
                "Worker compile artifact roster differs")
        require(sorted(artifacts[0]["features"])==(sorted(chosen_features.split(",")) if chosen_features else []),
                "Worker actual compile features differ")
        workers[mode]=directory/(mode+"-worker")
        check=inspect_binary(workers[mode],mode,manifest)
        require(check["binary"]==row["binary"], "Worker build executable identity differs")
        verified[mode]=check
    require(len({row["binary"]["sha256"] for row in verified.values()})==len(BUILD_MODES),
            "Worker actual ordinary binary scopes must differ")
    # The independent generic-append profile proves actual ordinary linkage,
    # but it is not a third cohort of the historical 556 audit observations.
    return {mode:workers[mode] for mode in MODES},verified

def run_query(output,workers,report,save):
    output.mkdir(mode=0o700)
    for name in ("fixtures","invocations","expectations"): (output/name).mkdir(mode=0o700)
    counts={"success":0,"refusal":0}; successes={}; refusals={}
    # The latest exact offset roster includes every scenario of query/index
    # validation/lookup. This executes their current behaviors once, not three
    # duplicate historical qualifications with relabeled records.
    for family in (original_query,validation,lookup):
        require(set(family.SUCCESS_SCENARIOS)<=set(query.SUCCESS_SCENARIOS)
                and set(family.REFUSAL_SCENARIOS)<=set(query.REFUSAL_SCENARIOS)
                and family.QUERY_NAMES==query.QUERY_NAMES,
                "Current query family roster does not retain earlier semantics")
    for name in query.SUCCESS_SCENARIOS:
        case=query.success_fixture(name);fixture=query.prepare_fixture(output/"fixtures"/name,case)
        specs=query.spec_list(case)
        row={"fixture":fixture,"specs":[list(spec) for spec in specs],"observations":{},
             "expectations":{},"verified":{}}
        for spec in specs:
            expected=query.pretty(query.query_value(case["rows"],case["index"],spec))+b"\n"
            path=output/"expectations"/(name+"-"+spec[0]+".stdout")
            transport.write_new(path,expected)
            row["expectations"][spec[0]]={"path":str(path),"identity":identity(expected)}
        del case,expected
        successes[name]=row
        for mode in MODES:
            row["observations"][mode]={};row["verified"][mode]={}
            for spec in specs:
                obs=query.invoke(output/"invocations"/(name+"-"+mode+"-"+spec[0]),
                                 workers[mode],fixture,list(spec[1:3]),spec[0])
                row["observations"][mode][spec[0]]=obs;counts["success"]+=1
                require(obs["name"]==spec[0] and obs["args"]==list(spec[1:3]),"Current query filter differs")
                expectation=row["expectations"][spec[0]]
                expected=regular(expectation["path"])
                require(identity(expected)==expectation["identity"],"Current query expectation changed")
                row["verified"][mode][spec[0]]=query.validate_observation(obs,workers[mode],returncode=0,stdout=expected,stderr=b"")
                del expected
        query.validate_fixture(fixture)
        for spec in specs:
            wanted=row["expectations"][spec[0]]
            expected=regular(wanted["path"])
            require(identity(expected)==wanted["identity"],"Current final query expectation changed")
            for mode in MODES:
                require(query.validate_observation(row["observations"][mode][spec[0]],workers[mode],returncode=0,stdout=expected,stderr=b"")==row["verified"][mode][spec[0]],
                        "Current final query verification changed")
            paths=[Path(row["observations"][mode][spec[0]]["process"]["directory"])/"stdout.raw" for mode in MODES]
            require(transport.equal_files(*paths),"Current actual Worker query outputs differ")
        report["query"]={"counts":counts,"successes":successes,"refusals":refusals};save()
    for name in query.REFUSAL_SCENARIOS:
        case=query.refusal_fixture(name);fixture=query.prepare_fixture(output/"fixtures"/name,case)
        diagnostic=query.refusal_diagnostic(case,fixture)
        row={"fixture":fixture,"args":case["args"],"diagnostic":diagnostic.decode("utf-8"),"observations":{},"verified":{}}
        refusals[name]=row
        for mode in MODES:
            obs=query.invoke(output/"invocations"/(name+"-"+mode),workers[mode],fixture,case["args"],name)
            row["observations"][mode]=obs;counts["refusal"]+=1
            require(obs["name"]==name and obs["args"]==case["args"],"Current refusal filter differs")
            row["verified"][mode]=query.validate_observation(obs,workers[mode],returncode=1,stdout=b"",stderr=diagnostic)
        query.validate_fixture(fixture)
        for mode in MODES:
            require(query.validate_observation(row["observations"][mode],workers[mode],returncode=1,stdout=b"",stderr=diagnostic)==row["verified"][mode],
                    "Current final refusal verification changed")
        report["query"]={"counts":counts,"successes":successes,"refusals":refusals};save()
    require(set(successes)==set(query.SUCCESS_SCENARIOS) and set(refusals)==set(query.REFUSAL_SCENARIOS)
            and counts=={"success":query.SUCCESS_INVOCATIONS,"refusal":query.REFUSAL_INVOCATIONS},
            "Current query full denominator differs")
    return counts

def run_provenance(output,workers,report,save):
    output.mkdir(mode=0o700)
    for name in ("fixtures","invocations","queries"): (output/name).mkdir(mode=0o700)
    counts={"exports":0,"queries":0}; successes={}
    for scenario in provenance.SCENARIOS:
        cases=provenance.success_cases(scenario)
        source=transport.encode([case["row"] for case in cases])
        expected=provenance.expectations(cases)
        summary=provenance.fixture_summary(scenario,cases,source,expected)
        summary["fixture"]=transport.prepare_fixture(output/"fixtures"/scenario,source)
        summary["expectation_files"]=provenance.index.expectation_files(output/"fixtures"/scenario,expected)
        del cases,source
        summary["observations"],summary["verification"],summary["queries"]={},{},{}
        successes[scenario]=summary
        for mode in MODES:
            summary["observations"][mode],summary["verification"][mode]={},{}
            for extension in provenance.FORMATS:
                obs=transport.invoke(output/"invocations"/f"{scenario}-{mode}-{extension}",
                    workers[mode],summary["fixture"],extension,"absent-parent")
                summary["observations"][mode][extension]=obs;counts["exports"]+=1
                verified,_=provenance.validate_observation(obs,expected,summary["fixture"],workers[mode])
                summary["verification"][mode][extension]=verified
            summary["queries"][mode]=[]
            if scenario in provenance.QUERY_SCENARIOS:
                for spec in provenance.index.query_specs(expected):
                    obs=provenance.index.invoke_query(output/"queries"/f"{scenario}-{mode}-{spec[0]}",
                        workers[mode],summary["observations"][mode]["jsonl"]["destination"],expected,spec)
                    summary["queries"][mode].append(obs);counts["queries"]+=1
                    provenance.validate_query(obs,workers[mode],expected)
        summary["comparison"]=transport.compare_success(summary["observations"])
        summary["query_comparison"]=provenance.compare_queries(summary["queries"])
        recovered=provenance.index.read_expectation(summary)
        require(identity(provenance.jsonl_bytes(recovered))==summary["expected_complete_jsonl"],
                "Current complete provenance expectation changed")
        for mode in MODES:
            for extension in provenance.FORMATS:
                provenance.validate_observation(summary["observations"][mode][extension],recovered,summary["fixture"],workers[mode])
            for obs in summary["queries"][mode]:
                provenance.validate_query(obs,workers[mode],recovered)
        require(provenance.compare_queries(summary["queries"])==summary["query_comparison"],
                "Current final provenance comparison changed")
        report["provenance"]={"counts":counts,"successes":successes};save()
    require(set(successes)==set(provenance.SCENARIOS)
            and counts=={"exports":provenance.EXPORT_INVOCATIONS,"queries":provenance.QUERY_INVOCATIONS},
            "Current provenance full denominator differs")
    return counts

def qualify(output,build_directory):
    output=Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and not any(p.is_symlink() for p in output.parents),
            "Current CLI evidence must be a new external directory")
    manifest=current_lock()
    binding=strict_binding()
    workers,verified=bind_builds(build_directory,manifest)
    output.mkdir(mode=0o700)
    report={"schema":SCHEMA,"status":"RUNNING","binding_before":binding,"workers_before":verified,
            "historical_qualification_or_binding_invoked":False,"synthetic_worker_observations":False,
            "whole_worker_native":False,"query":{},"provenance":{}}
    def save():transport.save(output/"result.json",report)
    save()
    try:
        query_counts=run_query(output/"query",workers,report,save)
        provenance_counts=run_provenance(output/"provenance",workers,report,save)
        report["binding_after"]=strict_binding()
        _,report["workers_after"]=bind_builds(build_directory,manifest)
        require(report["binding_before"]==report["binding_after"]
                and report["workers_before"]==report["workers_after"],
                "Current sources or actual CLI binary changed around execution")
        report["actual_invocations"]=sum(query_counts.values())+sum(provenance_counts.values())
        report["status"]="PASS"
    except Exception as error:
        report["status"]="FAIL";report["error"]=f"{type(error).__name__}: {error}"
        save();raise
    save();return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--build-directory",type=Path,required=True)
    args=parser.parse_args()
    result=qualify(args.output,args.build_directory)
    print(json.dumps({"status":result["status"],"actual_invocations":result["actual_invocations"]},sort_keys=True))
