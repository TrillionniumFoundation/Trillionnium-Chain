"""Strict independent current V9 static and actual ordinary Cargo role admission."""
from pathlib import Path
import re, subprocess
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6
from hia.platform.node_initialization_successor_v7 import schedule_admission as sm

CURRENT_LOCK={"bytes":42774,"sha256":"7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"}
PARENT="838730c7859569cd116378aeee9060f521efb1ac"
TREE="23d62ca166649b2f8dcf620f60e2a98d3eeafc0f"
DA="trnm-data-availability"
BRIDGE="trnm-pq-public-verify-bridge"
M04="trnm-transport"
DA_ARCHIVES={
 "libtrnm_manifest_hash32_hia.a":("trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex",{"bytes":5070,"sha256":"c5d615ed06aec35174818f37e4894facb71009f07f1ced7f1a4b03736e5a4cf5"}),
 "libtrnm_pq_public_spki_id_hia.a":("trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex",{"bytes":186180,"sha256":"e4fbee7fb578cf9a120b20280f1c28dd135356ea6abc9035425bdd8200c4d1a3"}),
 "libtrnm_pq_public_signature_verify_hia.a":("trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex",{"bytes":125204,"sha256":"b4311a673d47ca6b6383dec282d086172a74a1ee2498a778029a6f5b1641a7e4"}),
}
DA_REPORT="hia/qualification/da-public-crypto-current-serde157-v9-dot/observation.json"
DA_REPORT_ID={"bytes":35592,"sha256":"827c3499f4cf3f2de1ca01498461f8096dfb0533fc0b1ad5fb978669b5e8d614"}
DA_RAW_ROLE_COUNTS={"DA_cli":131,"crypto":91,"bridge":15}
DA_ROLE_PKGS={"DA_cli":{DA,BRIDGE},"crypto":{BRIDGE},"bridge":{BRIDGE}}
M04_COUNTS={"tcp":27,"nonblock":23,"nodelay":27,"peer":33,"timeout":27,"all-five":137}

def external(value):
    p=Path(value)
    a.require(p.is_absolute() and p.resolve(strict=True)==p,"actual current raw locator must be canonical")
    return p,a.read_regular(p.parent,p.name)[0]

def source_identity(root,expected,name):
    a.require(name in expected,"unreviewed current independent source "+name)
    raw=a.read_regular(root,name)[0]
    a.require(a.identity(raw)==expected[name],"current independent source identity differs "+name)
    return raw

def normalized_paths(root,producer,package,output,expected):
    producer=Path(producer)
    a.require(producer.is_absolute() and producer.resolve(strict=True)==producer and producer!=root,
              "actual current producer root must be independent")
    names=[]
    package_dir=producer/"trillionnium/crates"/package
    for line in output.decode().splitlines():
        m=re.fullmatch(r"cargo::?rerun-if-changed=(.*)",line)
        if not m:continue
        p=Path(m[1]);p=p if p.is_absolute() else package_dir/p
        resolved=p.resolve(strict=True)
        a.require(resolved.is_relative_to(producer),"external/unreviewed current build source path")
        name=resolved.relative_to(producer).as_posix()
        a.require(a.read_regular(producer,name)[0]==source_identity(root,expected,name),
                  "actual current producer source bytes differ "+name)
        names.append(name)
    return names

def cargo_rows(path,identity,expected_count=None):
    p,raw=external(path);a.require(a.identity(raw)==identity,"actual current Cargo raw identity differs")
    rows=[a.json_exact(line) for line in raw.splitlines()]
    a.require(rows[-1]=={"reason":"build-finished","success":True}
             and sum(x.get("reason")=="build-finished" for x in rows)==1,
              "actual current Cargo did not finish successfully")
    if expected_count is not None:a.require(len(rows)==expected_count,"actual current Cargo row count differs")
    return rows

def cargo_build_event(rows,package,output):
    matches=[x for x in rows if x.get("reason")=="build-script-executed"
             and x["package_id"].endswith("#"+package+"@0.1.0")]
    # Cargo path package IDs may spell only #0.1.0, retaining the exact path URL.
    if not matches:
        matches=[x for x in rows if x.get("reason")=="build-script-executed"
                 and ("/"+package+"#") in x["package_id"]]
    a.require(len(matches)==1,"actual current exact build-script package event differs "+package)
    x=matches[0];d=Path(x["out_dir"])
    a.require(d.is_absolute() and d.resolve(strict=True)==d and d.parent/"output"==output,
              "actual current Cargo OUT_DIR/output differs")
    return x,d

def physical_archive(root,expected,archive_path,pin,actual):
    encoded=source_identity(root,expected,archive_path)
    data=bytes.fromhex(encoded.decode().strip())
    a.require(a.identity(data)==pin and actual==data,"actual current static archive bytes differ "+archive_path)

def verify_m04(root,scope,oldscope,expected,locator):
    record=scope["m04_report"];j=a.json_exact(source_identity(root,expected,record["path"]))
    a.require(a.identity(a.read_regular(root,record["path"])[0])==record["identity"]
      and j["schema"]=="TRNM-M04-TRANSPORT-CURRENT-LOCK-RAW-ROLE-OBSERVATION-v1"
      and j["status"]=="PASS_ACTUAL_FIVE_STATIC_REEMITS_SIX_SELECTED_LOCKED_CARGO_ROLES"
      and j["current_root_parent"]==PARENT and j["workspace_lock"]==CURRENT_LOCK
      and j["authority"]=="HOLD" and j["previous_machine_archives_exactly_equal"] is True
      and all(j[k] is False for k in ("production_activation","whole_chain_qualified","physical_arm_qualified","current_runtime_behavior_tested_by_this_report")),
      "current M04 actual bounded report differs")
    names=m6.verify_transport(root,scope["transport"],oldscope["transport"],expected)
    a.require(set(j["producers"])==set(m6.M04_PROFILES) and set(j["actual_cargo_roles"])==set(M04_COUNTS)
      and set(locator["roles"])==set(M04_COUNTS) and set(locator["static_receipts"])==set(m6.M04_PROFILES),
      "current M04 exact producer/role roster differs")
    for role,spec in m6.M04_PROFILES.items():
        art=scope["transport"][role];prior=oldscope["transport"][role];r=j["producers"][role]
        a.require(all(art[k]==prior[k] for k in ("archive","encoded","members","path"))
          and r["archive_path"]==art["path"] and r["manifest_path"]==art["receipt"]["path"]
          and r["archive_hex"]==art["encoded"] and r["manifest"]==art["receipt"]["identity"] and r["machine"]==art["archive"],
          "M04 current exact predecessor machine/manifest role differs "+role)
        _,raw=external(locator["static_receipts"][role]);a.require(a.identity(raw)==r["receipt"],
              "actual current M04 static producer receipt differs")
        a.require(r["expected_ordered_rerun_paths"]==[art["receipt"]["path"],art["path"],*spec["sources"]],
              "M04 current manifest ordered source roster differs")
    total=0
    for label,spec in j["actual_cargo_roles"].items():
        loc=locator["roles"][label];a.require(set(loc)=={"archives","build_output","cargo_jsonl"},"current M04 raw fields")
        rows=cargo_rows(loc["cargo_jsonl"],spec["actual_cargo_raw_jsonl"])
        p,raw=external(loc["build_output"]);a.require(a.identity(raw)==spec["actual_build_script_output"],"M04 actual output bytes differ")
        event,out=cargo_build_event(rows,M04,p)
        paths=normalized_paths(root,locator["producer_root"],M04,raw,expected)
        labels=("tcp","nonblock","nodelay","peer","timeout") if label=="all-five" else (label,)
        a.require(paths==[n for x in labels for n in j["producers"][x]["expected_ordered_rerun_paths"]]
          and paths==spec["ordered_rerun_sources"] and len(paths)==spec["rerun_source_count"]==M04_COUNTS[label],
          "current M04 actual ordered rerun source identity differs")
        a.require(event["linked_libs"]==spec["linked_libs"] and set(loc["archives"])==set(spec["archives"]),
                  "current M04 linked archive role differs")
        expected_libs={"libtrnm_"+m6.M04_PROFILES[x]["stem"]+"_selfhost.a":x for x in labels}
        a.require(set(expected_libs)==set(loc["archives"]),"current M04 exact five selected library role differs")
        for name,x in expected_libs.items():
            f,actual=external(loc["archives"][name]);ar=spec["archives"][name]
            a.require(f==out/name and a.identity(actual)=={k:ar[k] for k in ("bytes","sha256")},
                      "M04 current actual physical archive path/identity differs")
            art=scope["transport"][x];physical_archive(root,expected,art["path"],art["archive"],actual)
            total+=1
        names.update(paths)
    a.require(total==j["total_actual_archive_roles"]==10,"current M04 actual archive role count differs")
    a.require(set(j["source_identities"])<=names,"current M04 independent report source union differs")
    for n,identity in j["source_identities"].items():
        a.require(a.full_identity(source_identity(root,expected,n))==identity,"current M04 exact source report differs")
    return names|{record["path"]}

def verify_da(root,scope,expected,locator):
    report=scope["da_report"];a.require(report=={"path":DA_REPORT,"identity":DA_REPORT_ID},"current DA exact report role differs")
    j=a.json_exact(source_identity(root,expected,DA_REPORT))
    a.require(expected[DA_REPORT]==DA_REPORT_ID and j["schema"]=="trnm.da-public-crypto-lock-transition-current-cargo-observation.v2"
      and j["status"]=="PASS_BOUNDED_CURRENT_SELECTED_BUILD_ROLES_ONLY"
      and j["parent_commit"]==PARENT and j["parent_tree"]==TREE and j["current_lock"]==CURRENT_LOCK
      and j["all_three_archive_identities_retained"] is True and j["source_controls_passed"]==2
      and all(j[k] is False for k in ("native_runtime_executed","node_integration_complete","production_activation","retirement_accepted","whole_node_qualified","whole_chain_native")),
      "current DA/bridge bounded role report differs")
    q=j["actual_selected_cargo_roles"];a.require(set(q)==set(DA_ROLE_PKGS) and set(locator["roles"])==set(q),"current DA exact three role roster differs")
    names={DA_REPORT};role_archives={DA:set(DA_ARCHIVES)-{"libtrnm_pq_public_signature_verify_hia.a"},BRIDGE:{"libtrnm_pq_public_signature_verify_hia.a"}}
    for label,row in q.items():
        loc=locator["roles"][label];rows=cargo_rows(loc["cargo"],row["stdout"],DA_RAW_ROLE_COUNTS[label])
        a.require(set(loc["packages"])==DA_ROLE_PKGS[label] and {x["package"] for x in row["captures"]}==DA_ROLE_PKGS[label],
                  "current DA actual package role roster differs")
        for cap in row["captures"]:
            pkg=cap["package"];l=loc["packages"][pkg];p,raw=external(l["output"])
            a.require(a.identity(raw)==cap["raw_output"],"current DA actual build output bytes differ")
            event,out=cargo_build_event(rows,pkg,p)
            paths=normalized_paths(root,locator["producer_root"],pkg,raw,expected)
            build="trillionnium/crates/"+pkg+"/build.rs";build_raw=source_identity(root,expected,build)
            pins=[(n.decode(),int(size),sha.decode()) for n,size,sha in re.findall(rb'\(\s*"([^"]+)",\s*(\d+),\s*"([0-9a-f]{64})",?\s*\)',build_raw)]
            a.require(paths==[n for n,_,_ in pins] and paths==[x["path"] for x in cap["ordered_rerun_sources"]]
              and len(paths)==cap["rerun_row_count"]==(32 if pkg==DA else 23),
              "current DA exact active build source rerun roster differs")
            for n,size,sha in pins:a.require(expected[n]=={"bytes":size,"sha256":sha},"current DA exact source pin differs")
            for x in cap["ordered_rerun_sources"]:a.require(x["identity"]==expected[x["path"]],"current DA ordered actual source identification differs")
            a.require(event["cfgs"]==cap["cfgs"] and event["linked_libs"]==cap["linked_libs"]
              and set(l["archives"])==set(cap["physical_archives"])==role_archives[pkg],"current DA exact actual selected link role differs")
            if pkg==DA:
                a.require({x for x in raw.decode().splitlines() if x.startswith("cargo:rustc-link-arg-bin=")}==
                   {"cargo:rustc-link-arg-bin=trnm-cell="+str(out/n) for n in role_archives[pkg]},
                    "current DA bin-only native archive link differs")
            else:
                a.require(event["linked_libs"]==["static=trnm_pq_public_signature_verify_hia"],"current bridge native link selection differs")
            for name,path in l["archives"].items():
                f,actual=external(path);archive,identity=DA_ARCHIVES[name]
                a.require(f==out/name and a.identity(actual)==cap["physical_archives"][name]==identity,
                          "current DA actual OUT_DIR archive differs")
                physical_archive(root,expected,archive,identity,actual)
                names.add(archive)
            names.update(paths);names.add(build)
    a.require(set(locator["static"])==set(j["actual_static_producers"]),"current DA actual static producer roster differs")
    for label,row in j["actual_static_producers"].items():
        loc=locator["static"][label]
        for k in ("stdout","stderr"):
            _,raw=external(loc[k]);a.require(a.identity(raw)==row[k],"current DA actual static producer raw identity differs")
        for n,pin in row["archives"].items():
            _,actual=external(loc["archives"][n]);archive,identity=DA_ARCHIVES[n]
            a.require(a.identity(actual)==pin==identity,"current DA actual static archive identity differs")
            physical_archive(root,expected,archive,identity,actual)
    return names

SCHEDULE_REPORT="hia/qualification/schedule-auth-current-serde157-v9-dot/observation.json"
SCHEDULE_REPORT_ID={"bytes":24569,"sha256":"6f69257518e59e8e9032bad971f98316fb16ae86684ec0343a78fac62dfa6b0a"}
SCHEDULE_SOURCE_COUNTS={"precheck":16,"composed":29,"auth-ready":48}
SCHEDULE_MANIFESTS={"precheck":sm.SCHEDULE_PATHS["manifest"],"composed":sm.COMPOSED_PATHS["manifest"],"auth-ready":sm.AUTH_MANIFEST}
SCHEDULE_ARTIFACTS={
 "precheck":{sm.SCHEDULE_PATHS[k] for k in ("image","binding")},
 "composed":{sm.COMPOSED_PATHS[k] for k in ("route","window","anchor","binding")},
 "auth-ready":{sm.AUTH_PREFIX+n+"_ready_v1.elf" for n in sm.AUTH_READY_SPEC["images"]},
}
SCHEDULE_AUTH_RUST="hia/platform/transport_request/rust_oracle.py"

def verify_schedule_current(root,history,proof,scope,expected,review,locator):
    a.require(scope["report"]=={"path":SCHEDULE_REPORT,"identity":SCHEDULE_REPORT_ID},
              "current schedule exact report role differs")
    j=a.json_exact(source_identity(root,expected,SCHEDULE_REPORT))
    a.require(expected[SCHEDULE_REPORT]==SCHEDULE_REPORT_ID
       and j["schema"]=="trnm.v9.current-schedule-auth-direct-static-source-reemit-observation.v1"
       and j["authority"]=="HOLD" and j["current_workspace_lock"]==CURRENT_LOCK
       and j["machine_bytes_all_unchanged"] is True and j["machine_image_count"]==7
       and j["production_activation"] is False and j["selected_node_runtime_qualified"] is False,
       "current schedule/auth bounded static claim differs")
    a.require(set(j["roles"])==set(SCHEDULE_SOURCE_COUNTS) and set(locator)=={"actual_result","roles"}
       and set(locator["roles"])==set(j["roles"]),"current schedule actual producer role roster differs")
    _,raw=external(locator["actual_result"]);actual=a.json_exact(raw)
    a.require(actual=={n:r["actual_process"] for n,r in j["roles"].items()},
              "current schedule actual process receipt differs")
    names={SCHEDULE_REPORT}
    for name,row in j["roles"].items():
        loc=locator["roles"][name];manifest=SCHEDULE_MANIFESTS[name]
        a.require(row["manifest_path"]==manifest and set(loc)=={"manifest","stdout","stderr","artifacts"},
                  "current schedule exact artifact locator role differs")
        current=source_identity(root,expected,manifest)
        old=proof["capture"][manifest][0]
        a.require(a.read_regular(history,manifest)[0]==old and a.identity(old)==row["historical_manifest"],
                  "historic schedule manifest changed")
        _,emitted=external(loc["manifest"])
        a.require(emitted==current and a.identity(current)==row["actual_current_manifest"]==actual[name]["manifest"]
          and actual[name]["exit"]==0 and actual[name]["source_count"]==SCHEDULE_SOURCE_COUNTS[name],
          "actual current fresh schedule manifest/emission differs")
        for key in ("stdout","stderr"):
            _,observed=external(loc[key]);a.require(a.identity(observed)==actual[name][key],
                  "actual current schedule native producer stream differs")
        cm,om=a.json_exact(current),a.json_exact(old)
        source_key="source_inputs" if name=="auth-ready" else "sources"
        new_sources,old_sources=cm[source_key],om[source_key]
        a.require({k:v for k,v in cm.items() if k!=source_key}=={k:v for k,v in om.items() if k!=source_key},
                  "actual current schedule machine/semantic metadata drift")
        a.require(set(new_sources)==set(old_sources) and len(new_sources)==SCHEDULE_SOURCE_COUNTS[name]
                  and new_sources==row["current_source_map"],
                  "actual current schedule exact source roster differs")
        drift={n:{"before":old_sources[n],"after":new_sources[n]} for n in new_sources if old_sources[n]!=new_sources[n]}
        wanted={"trillionnium/Cargo.lock"}|({SCHEDULE_AUTH_RUST} if name=="auth-ready" else set())
        a.require(set(drift)==wanted and drift==row["changed_source_identity"]
                  and all(review["modified"][n]==x for n,x in drift.items()),
                  "actual current schedule independently reviewed source delta differs")
        for n,pin in new_sources.items():
            a.require(a.identity(source_identity(root,expected,n))==pin,"actual current schedule source pin differs "+n)
        artifacts=SCHEDULE_ARTIFACTS[name]
        a.require(set(loc["artifacts"])==set(row["unchanged_machine_or_binding"])==artifacts,
                  "actual current exact seven image/two binding roles differ")
        for n in artifacts:
            current=source_identity(root,expected,n);old=proof["capture"][n][0]
            _,emitted=external(loc["artifacts"][n])
            a.require(current==old==emitted and a.identity(current)==row["unchanged_machine_or_binding"][n],
                      "actual current schedule/archive machine identity differs")
            if n.endswith(".elf"):sm.elf_x64(current)
        names.update(new_sources);names.update(artifacts);names.add(manifest)
    return names

RESERVE_EARLY_ID={"bytes":6284,"sha256":"5996f9e41f84691ca9cf054691b9e6e8bdffdb1bfdd610df6500b875d74236fa"}
RESERVE_WITNESS={"bytes":151944,"sha256":"36a4493b6d847a1778a42bb45e13f1a45d8426b6898fdb6a872aeffbb785e239"}
RESERVE_WITNESS_MEMBER="db3b6bfb95261072-unix_layout_witness.o"

def verify_reserve(root,proof,scope,oldscope,expected,locator):
    art=scope["artifact"];old=oldscope["persistent"]["artifact"]
    a.require(all(art[k]==old[k] for k in ("archive","encoded","members","path"))
              and art["receipt"]["path"]==m6.M15_MANIFEST,
              "current reserve-only exact original machine bytes changed")
    names=m6.static_manifest(root,art,m6.M15_SPEC,expected)
    a.require(set(locator)=={"early","static_receipt","dynamic"},"current reserve actual raw locator fields")
    _,early_raw=external(locator["early"]);early=a.json_exact(early_raw)
    a.require(a.identity(early_raw)==RESERVE_EARLY_ID and early["schema"]=="trnm.sqlite-reserve-growth-v9-current-serde157-reserve-role.v1"
      and early["status"]=="PASS_RESERVE_ONLY_DYNAMIC_ROLE" and early["parent"]=={"commit":PARENT,"tree":TREE}
      and early["production_activation"] is False and early["whole_node"] is False
      and early["dynamic_roles"]==locator["dynamic"],
      "current reserve actual dynamic early receipt differs")
    _,sr=external(locator["static_receipt"]);a.require(a.identity(sr)==early["static_receipt"],"reserve current static actual receipt differs")
    a.require(early["sources"]=={n:expected[n] for n in m6.M15_SPEC["sources"]}
              and early["native_files"]=={"reserve_growth_selfhost.hex":art["encoded"],"reserve_growth_selfhost.manifest":art["receipt"]["identity"]},
              "current reserve exact static source/artifact map differs")
    loc=locator["dynamic"];p,raw=external(loc["output"])
    actual=m6.resolve_m15_actual_dynamic(root,raw,loc,proof["outputs"])
    a.require(actual==scope["dynamic"],"current reserve exact actual dynamic source rows differ")
    q=early["dynamic_identities"]
    a.require(a.identity(raw)==q["output"],"reserve current actual raw output identity differs")
    rows=cargo_rows(loc["cargo_output"],q["cargo_output"])
    event,out=cargo_build_event(rows,"trnm-sqlite-io-boundary",p)
    a.require(event["cfgs"]==early["cfgs"] and event["linked_libs"]==early["linked_libs"]
              and sorted(event["cfgs"])==actual["cfgs"] and sorted(event["linked_libs"])==actual["link_libs"],
              "current reserve actual current selected cfg/link role differs")
    files=q["out_dir_files"]
    expected_files={RESERVE_WITNESS_MEMBER,"libtrnm_sqlite_layout_witness.a","libtrnm_sqlite_reserve_growth_selfhost.a","trnm-witness-symbols.stderr","trnm-witness-symbols.stdout"}
    a.require(set(files)==expected_files and files["libtrnm_sqlite_layout_witness.a"]==RESERVE_WITNESS,
              "current actual witness output roster/identity differs")
    for name,pin in files.items():a.require(a.identity(a.read_regular(out,name)[0])==pin,
             "current reserve actual physical OUT_DIR artifact differs "+name)
    reserve=a.read_regular(out,"libtrnm_sqlite_reserve_growth_selfhost.a")[0]
    physical_archive(root,expected,art["path"],art["archive"],reserve)
    witness=out/"libtrnm_sqlite_layout_witness.a"
    a.require(subprocess.check_output(["ar","t",str(witness)],timeout=30).decode().splitlines()==[RESERVE_WITNESS_MEMBER]
      and subprocess.check_output(["ar","p",str(witness),RESERVE_WITNESS_MEMBER],timeout=30)==a.read_regular(out,RESERVE_WITNESS_MEMBER)[0],
      "actual current exact bundled SQLite layout witness archive member differs")
    names.update(actual["paths"])
    for n in names:source_identity(root,expected,n)
    report=scope["report"];j=a.json_exact(source_identity(root,expected,report["path"]))
    a.require(expected[report["path"]]==report["identity"] and all(j.get(k)==v for k,v in report["fields"].items()),
              "current reserve-only sanitized report differs")
    return names|{report["path"]}

def verify_package(root,scope,oldscope,v8scope,expected,locator):
    from hia.platform.node_initialization_successor_v8 import m00_admission as m00
    from hia.platform.node_initialization_successor_v7 import package_admission as p7
    specs={"market":m00.SPECS["market"],"request":m00.SPECS["request"],"m05":p7.SPECS["m05"]}
    old={"market":v8scope["m00"]["market"],"request":v8scope["m00"]["request"],"m05":oldscope["package_artifacts"]["m05"]}
    a.require(set(scope["artifacts"])==set(specs) and set(locator)=={"producer_root","cargo_output","roles","static_receipts"}
              and set(locator["static_receipts"])==set(specs),"current exact M00/M05 three static role roster differs")
    report=scope["report"];j=a.json_exact(source_identity(root,expected,report["path"]))
    a.require(expected[report["path"]]==report["identity"] and all(j.get(k)==v for k,v in report["fields"].items()),
              "current package exact bounded report differs")
    names={report["path"]}
    for name,spec in specs.items():
        art=scope["artifacts"][name];prior=old[name]
        prefix=spec["package"]+"/native/"+spec["stem"]+"_selfhost."
        a.require(art["path"]==prefix+"hex" and art["receipt"]["path"]==prefix+"manifest"
          and all(art[k]==prior[k] for k in ("archive","encoded","members","path"))
          and art["members"]==spec["members"],"current package exact prior archive machine role differs")
        names.update(m6.static_manifest(root,art,spec,expected))
        p,raw=external(locator["static_receipts"][name]);rec=a.json_exact(raw)
        a.require(a.identity(raw)==scope["static_receipt_identities"][name] and rec["production_activation"] is False,
              "actual current static package receipt differs")
        src=rec["source_identities"] if name=="m05" else rec["sources"]
        a.require(set(src)==set(spec["sources"]) and all(src[n]==[expected[n]["bytes"],expected[n]["sha256"]] for n in src),
                  "current exact static package receipt source roster differs")
        archive=rec["archive"] if name=="m05" else rec["artifacts"]["lib"+spec["lib"]+".a"]
        a.require(archive==[art["archive"]["bytes"],art["archive"]["sha256"]],"actual static package archive receipt differs")
        files=sorted(p.parent.glob("*.a"))
        a.require(len(files)==1,"actual static package archive output roster differs")
        physical_archive(root,expected,art["path"],art["archive"],a.read_regular(p.parent,files[0].name)[0])
    roles={"m00":("trnm-types",("market","request")),"m05":("trnm-mempool",("m05",))}
    a.require(set(locator["roles"])==set(roles) and set(scope["dynamic_roles"])==set(roles),
              "current actual package Cargo role roster differs")
    rows=cargo_rows(locator["cargo_output"],scope["cargo_raw"],scope["cargo_record_count"])
    for label,(package,labels) in roles.items():
        loc=locator["roles"][label];p,raw=external(loc["output"]);q=scope["dynamic_roles"][label]
        a.require(a.identity(raw)==q["raw"],"current actual package build output differs")
        event,out=cargo_build_event(rows,package,p)
        path_list=[n for x in labels for n in ((scope["artifacts"][x]["receipt"]["path"],*specs[x]["sources"],scope["artifacts"][x]["path"]) if label=="m00" else (scope["artifacts"][x]["receipt"]["path"],scope["artifacts"][x]["path"],*specs[x]["sources"]))]
        paths=normalized_paths(root,locator["producer_root"],package,raw,expected)
        a.require(paths==path_list==q["ordered_rerun_sources"] and len(paths)==(37 if label=="m00" else 20),
                  "current actual package exact ordered rerun source rows differ")
        a.require(event["cfgs"]==[specs[x]["cfg"] for x in labels] and event["linked_libs"]==["static="+specs[x]["lib"] for x in labels]
                  and event["cfgs"]==q["cfgs"] and event["linked_libs"]==q["linked_libs"],
                  "actual current package selected cfg/link role differs")
        for x in labels:
            name="lib"+specs[x]["lib"]+".a";art=scope["artifacts"][x]
            actual=a.read_regular(out,name)[0]
            a.require(a.identity(actual)==q["archives"][name]==art["archive"],
                      "actual current selected package generated archive differs")
            physical_archive(root,expected,art["path"],art["archive"],actual)
        names.update(paths)
    return names
