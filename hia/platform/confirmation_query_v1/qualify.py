"""Qualify the actual bounded HIA query path through both existing Node owners."""
from pathlib import Path
import argparse,hashlib,json,os,re,signal,stat,struct,subprocess,sys,time,traceback
from . import build_static as publish
ROOT=publish.ROOT
FEATURE="hia-confirmation-query-native"
PROFILE="TRNM_CONFIRMATION_QUERY_PROFILE"
ENTRY="trnm_confirmation_query_step_hia_v1"
NODE="trillionnium/crates/trnm-pon-node"
PROTOCOL="trillionnium/crates/trnm-protocol"
def identity(raw):return publish.identity(raw)
def encoded(value):return (json.dumps(value,indent=2,sort_keys=True)+"\n").encode()
class Elf:
    def __init__(self,raw):
        self.raw=raw
        assert raw[:7]==b"\x7fELF\x02\x01\x01" and len(raw)>=64,"ELF64 little-endian"
        self.kind,self.machine=struct.unpack_from("<HH",raw,16);assert self.machine==62
        ph,sh=struct.unpack_from("<QQ",raw,32)
        phsize,phnum,shsize,shnum,shstr=struct.unpack_from("<HHHHH",raw,54)
        assert shsize==64 and 0<shnum<65536 and sh+shnum*64<=len(raw)
        self.sections=[struct.unpack_from("<IIQQQQIIQQ",raw,sh+64*n) for n in range(shnum)]
        names=self.section_bytes(self.sections[shstr])
        self.by_name={}
        for row in self.sections:
            name=self.string(names,row[0])
            assert name not in self.by_name,"duplicate ELF section"
            self.by_name[name]=row
        self.programs=[]
        if phnum:
            assert phsize==56 and ph+phnum*56<=len(raw)
            self.programs=[(ph+56*n,struct.unpack_from("<IIQQQQQQ",raw,ph+56*n)) for n in range(phnum)]
    @staticmethod
    def string(raw,offset):
        assert offset<len(raw)
        end=raw.index(b"\0",offset)
        return raw[offset:end].decode("utf-8")
    def section_bytes(self,row):
        assert row[4]+row[5]<=len(self.raw)
        return self.raw[row[4]:row[4]+row[5]]
    def symbols(self):
        row=self.by_name[".symtab"];assert row[9]==24 and row[5]%24==0
        names=self.section_bytes(self.sections[row[6]]);result=[]
        for offset in range(row[4],row[4]+row[5],24):
            name,info,other,section,address,size=struct.unpack_from("<IBBHQQ",self.raw,offset)
            result.append({"name":self.string(names,name),"info":info,"other":other,"section":section,"address":address,"size":size,"offset":offset})
        return result
def object_text(raw):
    elf=Elf(raw);assert elf.kind==1 and not elf.programs
    assert not any(row[1] in (4,9) and row[5] for row in elf.sections),"unexpected native relocation"
    symbols=[row for row in elf.symbols() if row["name"]==ENTRY]
    assert len(symbols)==1 and symbols[0]["info"]==0x12 and symbols[0]["address"]==0
    text=elf.by_name[".text"];assert text[2]&6==6 and not text[2]&1
    return elf.section_bytes(text),symbols[0]["size"]
def inspect_elf(raw,text,entry_size,selected):
    elf=Elf(raw);assert elf.kind in (2,3)
    rows=[row for row in elf.symbols() if row["name"]==ENTRY]
    if not selected:
        assert not rows and text not in raw,"default ELF selected HIA query code"
        return {"mode":"default","native_symbol_absent":True,"native_complete_text_absent":True}
    assert len(rows)==1,"query entry missing or duplicated"
    symbol=rows[0];assert symbol["info"]==0x12 and symbol["size"]==entry_size
    section=elf.sections[symbol["section"]];assert section[2]&6==6 and not section[2]&1
    section_offset=section[4]+symbol["address"]-section[3]
    assert section[3]<=symbol["address"] and symbol["address"]+len(text)<=section[3]+section[5]
    assert raw[section_offset:section_offset+len(text)]==text,"complete query text changed"
    segments=[]
    for location,row in elf.programs:
        kind,flags,offset,address,_,filesz,memsz,_=row
        if kind==1 and address<=symbol["address"] and symbol["address"]+len(text)<=address+filesz:
            assert flags&5==5 and not flags&2 and filesz<=memsz
            at=offset+symbol["address"]-address
            assert at==section_offset and raw[at:at+len(text)]==text,"query PT_LOAD mapping changed"
            segments.append({"header_offset":location,"file_offset":at,"flags":flags})
    assert len(segments)==1,"query load segment missing or ambiguous"
    return {"mode":"selected","entry":symbol,"complete_text":identity(text),"segment":segments[0]}
def elf_controls(raw,text,size):
    baseline=inspect_elf(raw,text,size,True);cases=[]
    for name,offset in [("entry-byte",baseline["segment"]["file_offset"]),("body-byte",baseline["segment"]["file_offset"]+size),("last-byte",baseline["segment"]["file_offset"]+len(text)-1),("symbol-name",baseline["entry"]["offset"]),("load-offset",baseline["segment"]["header_offset"]+8)]:
        changed=bytearray(raw);changed[offset]^=1
        try:inspect_elf(bytes(changed),text,size,True)
        except (AssertionError,KeyError,ValueError,UnicodeDecodeError,struct.error):cases.append({"name":name,"rejected":True,"offset":offset})
        else:raise AssertionError("ELF control accepted: "+name)
    try:inspect_elf(raw,text,size,False)
    except AssertionError:cases.append({"name":"selected-as-default","rejected":True})
    else:raise AssertionError("selected-as-default accepted")
    return cases
class Commands:
    def __init__(self,out):
        self.out=out;self.rows=[];(out/"commands").mkdir()
    def run(self,name,argv,env,timeout=1800,expected=0):
        assert name and "/" not in name and name not in [r["name"] for r in self.rows]
        directory=self.out/"commands"/(f"{len(self.rows):03d}-"+name);directory.mkdir()
        started=time.monotonic();expired=False
        with (directory/"stdout.raw").open("xb") as stdout,(directory/"stderr.raw").open("xb") as stderr:
            process=subprocess.Popen(list(map(str,argv)),cwd=ROOT,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            try:rc=process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                expired=True
                for signum,bound in [(signal.SIGTERM,5),(signal.SIGKILL,15)]:
                    try:os.killpg(process.pid,signum)
                    except ProcessLookupError:pass
                    try:rc=process.wait(timeout=bound);break
                    except subprocess.TimeoutExpired:continue
                else:raise RuntimeError("native command group did not terminate")
        out=(directory/"stdout.raw").read_bytes();err=(directory/"stderr.raw").read_bytes()
        row={"name":name,"argv":list(map(str,argv)),"returncode":rc,"timeout_seconds":timeout,"timed_out":expired,"seconds":time.monotonic()-started,"stdout":identity(out),"stderr":identity(err)}
        self.rows.append(row);(directory/"result.json").write_bytes(encoded(row))
        assert not expired and (rc==0 if expected==0 else rc!=0),(name,rc,err[-4000:])
        return out,err

def file_bytes(path):
    path=Path(path);assert path.is_absolute() and path.resolve(strict=True)==path
    before=path.lstat();assert stat.S_ISREG(before.st_mode) and before.st_size<=1024**3
    raw=path.read_bytes();after=path.lstat()
    signature=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mode,s.st_mtime_ns,s.st_ctime_ns)
    assert signature(before)==signature(after) and len(raw)==before.st_size
    return raw,{**identity(raw),"mode":stat.S_IMODE(before.st_mode),"links":before.st_nlink}
def git_context(env,root=ROOT):
    root=Path(root);rows={}
    for name,argv in {"head":["rev-parse","HEAD"],"stage":["ls-files","--stage","-z"],"flags":["ls-files","-v","-z"],"refs":["show-ref"]}.items():
        p=subprocess.run(["git","--no-replace-objects",*argv],cwd=root,env=env,capture_output=True,check=True,timeout=60)
        rows[name]=identity(p.stdout)
    # Linked worktrees keep their index under the common repository's worktrees
    # directory. Ask Git for the index selected by this exact cwd/environment.
    p=subprocess.run(["git","--no-replace-objects","rev-parse","--path-format=absolute","--git-path","index"],
                     cwd=root,env=env,capture_output=True,check=True,timeout=60)
    index=Path(os.fsdecode(p.stdout.removesuffix(b"\n")))
    rows["index"]=identity(file_bytes(index)[0]);return rows

def source_snapshot():
    result={}
    for folder,dirs,names in os.walk(ROOT,followlinks=False):
        if Path(folder)==ROOT:dirs[:]=[name for name in dirs if name!=".git"]
        for name in dirs:assert not (Path(folder)/name).is_symlink()
        for name in names:
            path=Path(folder)/name;raw,pin=file_bytes(path);assert pin.pop("links")==1
            result[path.relative_to(ROOT).as_posix()]=pin
    return result
def environment(settings,out,mode):
    rust=Path(settings["rust_bin"])
    env=dict(HOME=str(Path.home()),PATH=str(rust)+":/usr/bin:/bin",
        CARGO_HOME=settings["cargo_home"],CARGO_BUILD_JOBS="2",CARGO_INCREMENTAL="0",
        CARGO_NET_OFFLINE="true",CARGO_PROFILE_DEV_DEBUG="0",CARGO_TERM_COLOR="never",
        CARGO_TARGET_DIR=str(out/"targets"/mode),TMPDIR=str(out/"tmp"/mode),
        RUSTC=str(rust/"rustc"),RUSTDOC=str(rust/"rustdoc"),
        TRNM_HIA_RUSTC=str(rust/"rustc"),LD_LIBRARY_PATH=str(rust.parent/"lib"),
        HIA_TOOLCHAIN_ROOT=settings["toolchain_root"],HIA_NATIVE_COMPILER=settings["compiler"],
        HIA_NATIVE_COMPILER_SHA256=publish.COMPILER_SHA,PYTHONDONTWRITEBYTECODE="1",
        GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",LC_ALL="C.UTF-8",LANG="C.UTF-8")
    if mode=="selected":env[PROFILE]="selfhost"
    return env
def events(raw):
    rows=[json.loads(line) for line in raw.splitlines() if line]
    finished=[row for row in rows if row.get("reason")=="build-finished"]
    assert finished==[{"reason":"build-finished","success":True}]
    return rows
def package(data,name):
    found=[row for row in data["packages"] if row["name"]==name and row["source"] is None]
    assert len(found)==1;return found[0]
def metadata(commands,settings,out,env,mode):
    argv=[str(Path(settings["rust_bin"])/"cargo"),"metadata","--manifest-path",str(ROOT/"trillionnium/Cargo.toml"),"--locked","--offline","--format-version","1","--filter-platform","x86_64-unknown-linux-gnu"]
    if mode=="selected":argv+=["--features","trnm-pon-node/"+FEATURE]
    raw,_=commands.run(mode+"-metadata",argv,env)
    data=json.loads(raw);(out/(mode+"-metadata.json")).write_bytes(encoded(data))
    resolve={row["id"]:row for row in data["resolve"]["nodes"]};ids={}
    for name,directory in [("trnm-pon-node",NODE),("trnm-protocol",PROTOCOL)]:
        row=package(data,name);assert Path(row["manifest_path"])==ROOT/directory/"Cargo.toml"
        features=set(resolve[row["id"]]["features"])
        assert features<=set(("default",FEATURE)) and (FEATURE in features)==(mode=="selected")
        ids[name]=row["id"]
    return ids
def retain_artifact(out,name,path,entry_text,entry_size,selected):
    raw,pin=file_bytes(path);inspection=inspect_elf(raw,entry_text,entry_size,selected)
    destination=out/"retained"/(name+".elf");destination.parent.mkdir(exist_ok=True)
    with destination.open("xb") as f:f.write(raw)
    destination.chmod(0o700)
    assert file_bytes(path)==(raw,pin) and destination.read_bytes()==raw and destination.stat().st_nlink==1
    return {"original_path":str(path),"retained_path":str(destination),**identity(raw),"original_mode":pin["mode"],"original_links":pin["links"],"inspection":inspection}

def build_binding(rows,package_id,mode,env,out,label):
    values=[row for row in rows if row.get("reason")=="build-script-executed" and row.get("package_id")==package_id]
    assert len(values)==1,"one actual query build script event required"
    event=values[0];cfg=event.get("cfgs",[])
    libraries=[name for name in event.get("linked_libs",[]) if "trnm_confirmation_query_hia_" in name]
    if mode=="default":assert "confirmation_query_hia" not in cfg and not libraries
    else:
        assert "confirmation_query_hia" in cfg and libraries==["static=trnm_confirmation_query_hia_2f085e7ed36c9830"]
        candidates=[]
        for item in event.get("linked_paths",[]):
            path=Path(item.removeprefix("native="))
            assert path.is_absolute() and path.resolve()==path and path.is_relative_to(Path(env["CARGO_TARGET_DIR"]))
            archive=path/"libtrnm_confirmation_query_hia_2f085e7ed36c9830.a"
            if archive.exists():candidates.append(archive)
        assert len(candidates)==1
        raw,pin=file_bytes(candidates[0]);assert (pin["bytes"],pin["sha256"])==publish.PINS["libtrnm_confirmation_query_selfhost.a"]
    directory=Path(event["out_dir"]);assert directory.is_relative_to(Path(env["CARGO_TARGET_DIR"]))
    output=file_bytes(directory.parent/"output")[0];(out/(label+"-build-output.raw")).write_bytes(output)
    return {"event":event,"output":identity(output)}
def cargo(commands,settings,out,env,mode,action,ids,text,size):
    package_name="trnm-protocol" if action=="protocol-unit" else "trnm-pon-node"
    flags={"ordinary":["build","--bin","trnm-pon-node"],"unit":["test","--lib","--no-run"],"integration":["test","--test","native_node","--no-run"],"protocol-unit":["test","--lib","--no-run"]}
    first,*rest=flags[action]
    argv=[str(Path(settings["rust_bin"])/"cargo"),first,"--manifest-path",str(ROOT/"trillionnium/Cargo.toml"),"--locked","--offline","-p",package_name,*rest]
    if mode=="selected":argv+=["--features",FEATURE]
    argv+=["--message-format=json-render-diagnostics"];label=mode+"-"+action
    raw,_=commands.run(label,argv,env);rows=events(raw);wanted=[]
    for row in rows:
        if row.get("reason")!="compiler-artifact" or not row.get("executable") or row.get("package_id")!=ids[package_name]:continue
        if action=="ordinary" and row["target"]["kind"]==["bin"] and not row["profile"]["test"]:wanted.append(row)
        if action in ("unit","protocol-unit") and row["target"]["kind"]==["lib"] and row["profile"]["test"]:wanted.append(row)
        if action=="integration" and row["target"]["kind"]==["test"] and row["target"]["name"]=="native_node":wanted.append(row)
    assert len(wanted)==1,(label,"Cargo executable inventory")
    path=Path(wanted[0]["executable"]);assert path.is_relative_to(Path(env["CARGO_TARGET_DIR"]))
    retained=retain_artifact(out,label,path,text,size,mode=="selected")
    retained["cargo_event"]=wanted[0];retained["build_binding"]=build_binding(rows,ids["trnm-protocol"],mode,env,out,label)
    if action=="integration":
        binaries=[row for row in rows if row.get("reason")=="compiler-artifact" and row.get("package_id")==ids["trnm-pon-node"] and row.get("executable") and row["target"]["kind"]==["bin"] and not row["profile"]["test"]]
        assert len(binaries)==1
        retained["compiled_cli"]=retain_artifact(out,label+"-compiled-cli",Path(binaries[0]["executable"]),text,size,mode=="selected")
    scripts=[row for row in rows if row.get("reason")=="compiler-artifact" and row.get("package_id")==ids["trnm-protocol"] and row["target"]["kind"]==["custom-build"]]
    assert len(scripts)==1 and len(scripts[0]["filenames"])==1
    script=Path(scripts[0]["filenames"][0]);script_raw,script_pin=file_bytes(script)
    target=out/"retained"/(label+"-build-script.elf");target.write_bytes(script_raw);target.chmod(0o700)
    retained["build_script"]={"path":str(target),**identity(script_raw),"actual_cargo_event":scripts[0],"source_path":str(script),"source_mode":script_pin["mode"]}
    return retained
def roster(commands,label,binary,env):
    raw,_=commands.run(label,[binary,"--list"],env,120)
    names=[line[:-6] for line in raw.decode().splitlines() if line.endswith(": test")]
    assert names and len(names)==len(set(names));return names
def actual_test(commands,label,binary,name,env):
    stdout,stderr=commands.run(label,[binary,"--exact",name,"--nocapture","--test-threads=1"],env,300)
    assert re.search(rb"test result: ok\. 1 passed; 0 failed; 0 ignored;",stdout)
    assert ("test "+name+" ...").encode() in stdout
    return {"name":name,"stdout":identity(stdout),"stderr":identity(stderr),"actual_passed":1}

def profile_controls(commands,out,env,default_script,selected_script):
    rows=[]
    baseline={name:publish.read(ROOT/name) for name in (*publish.SOURCES,*publish.OUTPUTS)}
    cases=[
        ("accepted",selected_script,"selfhost",None,None),
        ("feature-alone",selected_script,None,None,"confirmation query native feature requires selfhost profile"),
        ("default-unselected",default_script,None,None,None),
        ("missing-feature",default_script,"selfhost",None,"selfhost profile requires feature"),
        ("unknown-profile",selected_script,"wrong",None,"unqualified confirmation query profile"),
        ("wrong-target",selected_script,"selfhost","target","unqualified query target"),
        ("source-byte",selected_script,"selfhost","source","confirmation query source pin"),
        ("source-mode",selected_script,"selfhost","mode","query source mode"),
        ("source-symlink",selected_script,"selfhost","symlink","aliased query source"),
        ("source-hardlink",selected_script,"selfhost","hardlink","hardlinked query source"),
        ("source-missing",selected_script,"selfhost","missing","query pin component"),
        ("archive-byte",selected_script,"selfhost","archive","confirmation query archive pin"),
        ("extra-manifest-row",selected_script,"selfhost","row","extra query source row"),
    ]
    for name,script,profile,mutation,diagnostic in cases:
        fixture=out/"profile-controls"/name;fixture.mkdir(parents=True)
        for relative,(raw,pin) in baseline.items():
            path=fixture/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);path.chmod(pin["mode"])
        source=fixture/"hia/platform/confirmation_query_v1/CONTRACT.md"
        if mutation=="source":
            raw=source.read_bytes();source.write_bytes(bytes([raw[0]^1])+raw[1:])
        if mutation=="mode":source.chmod(0o600)
        if mutation in ("symlink","hardlink"):
            original=fixture/"control-original";original.write_bytes(source.read_bytes());original.chmod(0o644);source.unlink()
            if mutation=="symlink":source.symlink_to(original)
            else:os.link(original,source)
        if mutation=="missing":source.unlink()
        if mutation=="archive":
            path=fixture/publish.OUTPUTS[0];raw=bytearray(path.read_bytes());raw[0]=ord("0") if raw[0]!=ord("0") else ord("1");path.write_bytes(raw)
        if mutation=="row":
            path=fixture/publish.OUTPUTS[1];path.write_bytes(path.read_bytes()+b"extra\n")
        output=fixture/"cargo-output";output.mkdir()
        current=dict(env,CARGO_MANIFEST_DIR=str(fixture/PROTOCOL),OUT_DIR=str(output),TARGET="x86_64-unknown-linux-gnu",HOST="x86_64-unknown-linux-gnu")
        current.pop(PROFILE,None)
        if profile is not None:current[PROFILE]=profile
        if mutation=="target":current["TARGET"]="aarch64-unknown-linux-gnu"
        raw_before=file_bytes(script)[0]
        stdout,stderr=commands.run("profile-control-"+name,[script],current,60,1 if diagnostic else 0)
        assert file_bytes(script)[0]==raw_before
        produced={path.name:identity(path.read_bytes()) for path in output.iterdir()}
        if diagnostic:assert diagnostic.encode() in stderr and not produced,(name,stderr)
        elif profile is None:assert not produced and b"cargo:rustc-cfg=confirmation_query_hia" not in stdout
        else:
            assert produced=={"libtrnm_confirmation_query_hia_2f085e7ed36c9830.a":{"bytes":7798,"sha256":"2f085e7ed36c983034f1430c61b92f81e9bf3a4617e39c5ce39fd487df479c06"}}
            assert b"cargo:rustc-cfg=confirmation_query_hia\n" in stdout
        rows.append({"name":name,"expected_diagnostic":diagnostic,"produced":produced,"actual_cargo_build_script":identity(raw_before)})
    assert {name:publish.read(ROOT/name) for name in baseline}==baseline
    return rows

ORIGINAL_UNIT=["full_width_retained_work_corruption_refuses_tip_inclusion_and_middle","a_common_work_offset_cannot_replace_the_zero_work_genesis_anchor","final_callback_same_connection_write_cannot_return_a_stale_confirmation","final_callback_foreign_commit_cannot_return_a_stale_confirmation","growth_confirmation_reaches_independent_native_receiver_and_cold_reopen","growth_confirmation_batch_shares_body_and_rejects_missing_or_duplicate_membership","growth_confirmation_cancellation_keeps_native_work_execution_and_snapshot_boundaries","growth_confirmation_rechecks_future_ancestor_even_when_tip_and_old_clock_pass","growth_confirmation_uses_required_work_after_legal_difficulty_decrease","growth_confirmation_tracks_actual_reorg_and_re_adoption_without_rewriting_history","growth_confirmation_replays_included_work_even_with_unchanged_header_and_trace","growth_confirmation_refuses_foreign_wal_commits_hidden_inside_the_read_snapshot"]
NEW_UNIT=["legacy_query_gate_preserves_error_precedence_progress_and_zero_sql","growth_query_gate_preserves_error_precedence_progress_and_zero_sql"]
INTEGRATION=["test_cached_work_never_reuses_an_old_clock_verdict","test_confirmed_transfer_is_removed_by_a_real_heavier_fork","test_packet_status_non_tip_height_and_512_bit_work_match_one_active_ancestry","test_packet_status_observes_exact_durable_packet_without_replaying_or_creating_store","test_native_batch_checks_one_history_and_one_shared_body","test_history_batches_cross_boundaries_cancel_and_recheck_actual_rows","test_joined_history_projection_rejects_corrupt_genesis_record_shapes","test_active_state_cancellation_does_not_publish_a_commitment_or_change_generation","test_active_state_rechecks_generation_before_publishing_a_derived_snapshot","test_native_batch_invalid_tail_duplicate_and_limits_return_no_partial_success","test_native_batch_and_history_cancel_after_traversal_without_writes_or_cache","test_native_batch_rechecks_future_ancestor_below_all_inclusions","test_native_batch_generation_change_is_detected_before_any_response","test_native_batch_actual_heavier_reorg_removes_all_confirmations","test_native_batch_cli_uses_the_real_persisted_owner","test_socket_false_transcripts_and_honest_native_batch_use_the_actual_entry","test_native_header_projection_rejects_changed_header_or_trace","test_native_body_membership_is_still_checked_after_header_projection"]
def execute_roster(commands,out,label,binary,short_names,env,sink,checkpoint,roster_names=None):
    names=roster(commands,label+"-roster",binary,env) if roster_names is None else roster_names;selected=[]
    for short in short_names:
        found=[name for name in names if name==short or name.endswith("::"+short)]
        assert len(found)==1,(label,short,found);selected.append(found[0])
    assert len(selected)==len(set(selected))
    record={"complete_roster":names,"exact_selected":selected,"executed":[],"status":"RUNNING"}
    path=out/(label+"-actual-tests.json")
    path.write_bytes(encoded(record))
    for index,name in enumerate(selected):
        try:
            row=actual_test(commands,label+"-"+str(index),binary,name,env)
        except BaseException as error:
            record.update(status="FAIL",failed_method=name,failed_command=label+"-"+str(index),error=str(error),traceback=traceback.format_exc())
            path.write_bytes(encoded(record));checkpoint();raise
        record["executed"].append(row);sink.append(row)
        path.write_bytes(encoded(record));checkpoint()
    record["status"]="PASS";path.write_bytes(encoded(record))
    return record["executed"]

def publication_controls(output):
    """Run the actual installer against owned physical fixtures and real I/O faults."""
    import importlib.util
    output=Path(output);output.mkdir(mode=0o700)
    before={name:publish.read(ROOT/name) for name in (*publish.SOURCES,*publish.OUTPUTS)}
    source_rows=publish.snapshot()
    payloads={name:before[name][0] for name in publish.OUTPUTS}
    results=[]
    names=("fresh","unchanged","replacement","preparation-refused","postflight-source-change","unwritten-destination-race","written-destination-conflict","prepared-file-conflict","same-value-foreign-write")
    for index,case in enumerate(names):
        case_root=output/case;fixture=case_root/"source";fixture.mkdir(parents=True)
        for name in publish.SOURCES:
            raw,pin=before[name];p=fixture/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);p.chmod(pin["mode"])
        module_path=fixture/"hia/platform/confirmation_query_v1/build_static.py"
        spec=importlib.util.spec_from_file_location("m14_publication_control_"+str(index),module_path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        assert module.ROOT==fixture and module.snapshot()==source_rows
        parent=fixture/Path(publish.OUTPUTS[0]).parent
        if case=="fresh":
            assert not parent.exists()
            try:module.verify_existing()
            except FileNotFoundError:pass
            else:raise AssertionError("missing publication accepted")
            assert not parent.exists(),"read-only verification created output directory"
            old={name:None for name in publish.OUTPUTS}
        else:
            parent.mkdir(parents=True,exist_ok=True);old={}
            for ordinal,name in enumerate(publish.OUTPUTS):
                raw=payloads[name] if case=="unchanged" else ("PRIOR-"+str(ordinal)+"\n").encode()
                p=fixture/name;p.write_bytes(raw);p.chmod(0o644);old[name]=module.state(p)
        receipt=case_root/"receipt";receipt.mkdir()
        actual_replace=os.replace;fault={};count=0
        def replace(source,destination):
            nonlocal count
            destination=Path(destination)
            if destination in [fixture/name for name in publish.OUTPUTS]:
                count+=1
                if case=="unwritten-destination-race" and count==1:
                    p=fixture/publish.OUTPUTS[1];p.write_bytes(b"FOREIGN-UNWRITTEN\n");fault["foreign"]=module.state(p)
                if case=="prepared-file-conflict" and count==1:
                    other=[p for p in parent.glob(".confirmation-query-*") if p!=Path(source)]
                    assert len(other)==1
                    other[0].write_bytes(b"FOREIGN-PREPARED\n");fault["prepared_path"]=str(other[0]);fault["prepared"]=module.state(other[0])
                actual_replace(source,destination)
                if count==2 and case=="postflight-source-change":
                    p=fixture/"hia/platform/confirmation_query_v1/CONTRACT.md";raw=p.read_bytes();p.write_bytes(bytes([raw[0]^1])+raw[1:]);fault["source_changed"]=True
                if count==2 and case=="written-destination-conflict":
                    p=fixture/publish.OUTPUTS[0];p.write_bytes(b"FOREIGN-WRITTEN\n");fault["foreign"]=module.state(p)
                if count==2 and case=="same-value-foreign-write":
                    p=fixture/publish.OUTPUTS[0];installed=module.state(p);time.sleep(0.003)
                    with p.open("wb") as stream:stream.write(installed["raw"]);stream.flush();os.fsync(stream.fileno())
                    fault["foreign"]=module.state(p)
                    assert fault["foreign"]["raw"]==installed["raw"] and fault["foreign"]["identity"]==installed["identity"]
                    assert fault["foreign"]["physical"][:2]==installed["physical"][:2] and fault["foreign"]["physical"]!=installed["physical"]
                    p=fixture/"hia/platform/confirmation_query_v1/CONTRACT.md";raw=p.read_bytes();p.write_bytes(bytes([raw[0]^1])+raw[1:])
            else:actual_replace(source,destination)
        if case=="preparation-refused":parent.chmod(0o500)
        failure=None
        try:
            os.replace=replace
            try:journal=module.install_payloads(payloads,source_rows,receipt)
            except BaseException as error:failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        finally:os.replace=actual_replace
        if case in ("fresh","unchanged","replacement"):
            assert failure is None and journal["status"]=="PASS_INSTALLED_AND_COMPLETE_READER_VERIFIED"
            assert module.verify_existing()["outputs"]=={name:before[name][1] for name in publish.OUTPUTS}
            if case=="unchanged":
                assert journal["written"]==[] and {n:module.state(fixture/n) for n in publish.OUTPUTS}==old
            else:assert journal["written"]==list(publish.OUTPUTS)
        else:
            assert failure is not None
            journal=json.loads((receipt/"install-journal.json").read_bytes())
            original=json.loads((receipt/"install-original-failure.json").read_bytes())
            assert original==journal["original_failure"]
            if case=="preparation-refused":
                assert original["type"] in ("PermissionError","RuntimeError") and ("PermissionError" in original["traceback"] or "Permission denied" in original["traceback"])
                assert not journal["written"] and {n:module.state(fixture/n) for n in publish.OUTPUTS}==old
            elif case=="postflight-source-change":
                assert fault["source_changed"] and "verify_payloads" in original["traceback"]
                assert len(journal["rollback"])==2 and not journal["conflicts"]
                assert all(module.read(fixture/n)==(old[n]["raw"],old[n]["identity"]) for n in publish.OUTPUTS)
            elif case=="unwritten-destination-race":
                assert "compare-and-swap refused" in original["message"]
                assert journal["written"]==[publish.OUTPUTS[0]] and len(journal["rollback"])==1
                assert module.read(fixture/publish.OUTPUTS[0])==(old[publish.OUTPUTS[0]]["raw"],old[publish.OUTPUTS[0]]["identity"])
                assert module.state(fixture/publish.OUTPUTS[1])==fault["foreign"]
            elif case in ("written-destination-conflict","same-value-foreign-write"):
                assert journal["status"]=="FAILED_WITH_RETAINED_CONFLICTS"
                assert any(row["path"]==publish.OUTPUTS[0] and row["kind"]=="written-destination-changed" for row in journal["conflicts"])
                assert module.state(fixture/publish.OUTPUTS[0])==fault["foreign"]
                assert module.read(fixture/publish.OUTPUTS[1])==(old[publish.OUTPUTS[1]]["raw"],old[publish.OUTPUTS[1]]["identity"])
                if case=="same-value-foreign-write":
                    assert "verify_payloads" in original["traceback"] and fault["foreign"]["raw"]==payloads[publish.OUTPUTS[0]]
                    assert len(journal["rollback"])==1 and journal["rollback"][0]["path"]==publish.OUTPUTS[1]
            else:
                assert "prepared publication changed" in original["message"]
                assert any(row["kind"]=="prepared-file-changed" for row in journal["conflicts"])
                assert module.state(Path(fault["prepared_path"]))==fault["prepared"]
                assert all(module.read(fixture/n)==(old[n]["raw"],old[n]["identity"]) for n in publish.OUTPUTS)
        assert module_path.read_bytes()==before["hia/platform/confirmation_query_v1/build_static.py"][0]
        row={"name":case,"status":"PASS","actual_failure":failure,"journal":identity((receipt/"install-journal.json").read_bytes()),"root_fixture":str(fixture),"real_installer_source":identity(module_path.read_bytes())}
        results.append(row);(case_root/"result.json").write_bytes(encoded(row))
    assert {name:publish.read(ROOT/name) for name in before}==before
    report={"status":"PASS","cases":results,"case_count":len(results),"actual_installer_executions":len(results),"caller_root_source_and_outputs_unchanged":True,"native_qualification_claimed":False}
    (output/"result.json").write_bytes(encoded(report));return report

def native_cfg_controls(commands,out,env):
    source=ROOT/PROTOCOL/"src/confirmation_query/mod.rs"
    before=publish.read(source)
    root=out/"native-cfg-controls";root.mkdir()
    rows=[]
    cases=[
        ("feature-without-cfg",'feature="hia-confirmation-query-native"',"confirmation query native feature requires source-bound native cfg"),
        ("cfg-without-feature","confirmation_query_hia","confirmation query native cfg requires explicit native feature"),
    ]
    for name,flag,diagnostic in cases:
        directory=root/name;directory.mkdir()
        harness=directory/"control.rs"
        text='mod pon_wire { pub type Hash = [u8; 32]; }\n#[path='+json.dumps(str(source))+']\nmod confirmation_query;\n'
        harness.write_text(text);metadata=directory/"control.rmeta"
        argv=[env["RUSTC"],"--crate-name","confirmation_query_cfg_control","--crate-type","lib","--edition","2021","--emit","metadata","--error-format","json","--cfg",flag,str(harness),"-o",str(metadata)]
        stdout,stderr=commands.run("native-cfg-"+name,argv,env,60,1)
        messages=[json.loads(line) for line in stderr.splitlines() if line]
        errors=[row for row in messages if row.get("level")=="error"]
        exact=[row for row in errors if row["message"]==diagnostic]
        assert len(exact)==1 and any(Path(span["file_name"])==source for span in exact[0]["spans"])
        assert all(row["message"]==diagnostic or row["message"].startswith("aborting due to ") for row in errors)
        assert not metadata.exists() and publish.read(source)==before
        row={"name":name,"required_compile_error":diagnostic,"source":before[1],"argv":argv,"stdout":identity(stdout),"stderr":identity(stderr)}
        rows.append(row);(directory/"result.json").write_bytes(encoded(row))
    return rows

def run(output,settings):
    output=Path(output).absolute()
    assert not output.exists() and not output.is_relative_to(ROOT) and output.parent.resolve()==output.parent
    output.mkdir(mode=0o700);commands=Commands(output);started=time.monotonic()
    report={"schema":"trnm.m14-confirmation-query-native.v2","status":"FAIL","commands":commands.rows,"modes":{},"production_activation":False,"whole_node_qualified":False}
    def save(): (output/"result.json").write_bytes(encoded(report))
    try:
        before=source_snapshot();(output/"source-before.json").write_bytes(encoded(before))
        bound=publish.verify_existing();(output/"publication-before.json").write_bytes(encoded(bound))
        tools=[Path(settings["compiler"])]+[Path(settings["rust_bin"])/name for name in ("rustc","rustdoc","cargo","cargo-clippy","clippy-driver","rustfmt")]
        tool_before={str(path):file_bytes(path)[1] for path in tools}
        assert tool_before[settings["compiler"]]["sha256"]==publish.COMPILER_SHA
        env=environment(settings,output,"default")
        for name in ("TMPDIR","CARGO_TARGET_DIR"):Path(env[name]).mkdir(parents=True)
        git_before=git_context(env)
        version,_=commands.run("rust-version",[env["RUSTC"],"--version","--verbose"],env,30)
        assert b"release: 1.95.0\n" in version and b"host: x86_64-unknown-linux-gnu\n" in version
        commands.run("preflight",["bash","scripts/project-preflight.sh","--audit"],env,120)
        reproduced=output/"reproduced"
        commands.run("native-reproduction",[sys.executable,"-B","-m","hia.platform.confirmation_query_v1.build_static","--output",reproduced,"--compiler",settings["compiler"]],env,1800)
        native=json.loads((reproduced/"result.json").read_bytes());assert native["source_interval_unchanged"] and not native["installed"]
        assert native["outputs"]==bound["outputs"] and native["sources"]==bound["sources"]
        text,entry_size=object_text((reproduced/"confirmation_query.o").read_bytes())
        shared=output/"confirmation_query.so"
        commands.run("link-native-abi",["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none",reproduced/"confirmation_query.o","-o",shared],env,30)
        commands.run("protected-native-abi",[sys.executable,"-B","-m","hia.platform.confirmation_query_v1.native_abi_controls","--library",shared,"--output",output/"native-abi"],env,300)
        abi=json.loads((output/"native-abi/result.json").read_bytes());assert abi["status"]=="PASS" and abi["actual_native_calls"]==1924
        report["actual_native_abi"]=abi
        installer_output=output/"publication-controls"
        installer_code="from pathlib import Path; from hia.platform.confirmation_query_v1.qualify import publication_controls; import sys; publication_controls(Path(sys.argv[1]))"
        commands.run("actual-publication-controls",[sys.executable,"-B","-c",installer_code,installer_output],env,300)
        installer=json.loads((installer_output/"result.json").read_bytes())
        assert installer["status"]=="PASS" and installer["actual_installer_executions"]==9 and installer["case_count"]==9
        report["publication_controls"]=installer
        report["native_cfg_controls"]=native_cfg_controls(commands,output,env)
        assert len(report["native_cfg_controls"])==2
        save()
        for mode in ("default","selected"):
            env=environment(settings,output,mode)
            for name in ("TMPDIR","CARGO_TARGET_DIR"):Path(env[name]).mkdir(parents=True,exist_ok=True)
            ids=metadata(commands,settings,output,env,mode);mode_report={"artifacts":{},"tests":[]};report["modes"][mode]=mode_report
            for action in ("ordinary","unit","integration","protocol-unit"):
                artifact=cargo(commands,settings,output,env,mode,action,ids,text,entry_size)
                mode_report["artifacts"][action]=artifact;save()
                binary=artifact["retained_path"]
                if action=="unit":
                    execute_roster(commands,output,mode+"-node-unit",binary,ORIGINAL_UNIT+NEW_UNIT,env,mode_report["tests"],save)
                elif action=="integration":
                    execute_roster(commands,output,mode+"-node-integration",binary,INTEGRATION,env,mode_report["tests"],save)
                    cli=artifact["compiled_cli"];assert identity(file_bytes(cli["original_path"])[0])=={k:cli[k] for k in ("bytes","sha256")}
                elif action=="protocol-unit":
                    names=roster(commands,mode+"-protocol-roster",binary,env)
                    wanted=[name for name in names if name.startswith("confirmation_query::")]
                    assert len(wanted)==(3 if mode=="default" else 4)
                    execute_roster(commands,output,mode+"-protocol",binary,wanted,env,mode_report["tests"],save,roster_names=names)
                assert identity(file_bytes(binary)[0])=={k:artifact[k] for k in ("bytes","sha256")}
                if mode=="selected":
                    controls=elf_controls(file_bytes(binary)[0],text,entry_size)
                    mode_report.setdefault("elf_controls",{})[action]=controls
                save()
            for package_name,flags in [("trnm-pon-node",["--lib","--bin","trnm-pon-node","--test","native_node"]),("trnm-protocol",["--lib","--tests"])]:
                argv=[str(Path(settings["rust_bin"])/"cargo"),"clippy","--manifest-path",str(ROOT/"trillionnium/Cargo.toml"),"--locked","--offline","-p",package_name,*flags]
                if mode=="selected":argv+=["--features",FEATURE]
                argv+=["--message-format=json-render-diagnostics","--","-D","warnings"]
                raw,_=commands.run(mode+"-"+package_name+"-strict-clippy",argv,env);events(raw)
            mode_report["strict_clippy"]="PASS";save()

        default_script=report["modes"]["default"]["artifacts"]["ordinary"]["build_script"]["path"]
        selected_script=report["modes"]["selected"]["artifacts"]["ordinary"]["build_script"]["path"]
        report["profile_controls"]=profile_controls(commands,output,environment(settings,output,"selected"),default_script,selected_script)
        assert len(report["profile_controls"])==13
        retained={}
        for mode,mode_report in report["modes"].items():
            expected=35 if mode=="default" else 36
            assert len(mode_report["tests"])==expected and all(row["actual_passed"]==1 for row in mode_report["tests"])
            for role,artifact in mode_report["artifacts"].items():
                rows=[artifact]+([artifact["compiled_cli"]] if "compiled_cli" in artifact else [])
                for row in rows:
                    raw,pin=file_bytes(row["retained_path"]);assert pin["links"]==1 and identity(raw)=={k:row[k] for k in ("bytes","sha256")}
                    inspect_elf(raw,text,entry_size,mode=="selected");retained[row["retained_path"]]=identity(raw)
                script=artifact["build_script"];assert identity(file_bytes(script["path"])[0])=={k:script[k] for k in ("bytes","sha256")}
        after=source_snapshot();assert after==before
        assert publish.verify_existing()==bound and git_context(env)==git_before
        assert {str(path):file_bytes(path)[1] for path in tools}==tool_before
        (output/"source-after.json").write_bytes(encoded(after))
        report.update(status="PASS_M14_CONFIRMATION_QUERY_NATIVE",actual_rust_tests=71,original_downstream_tests=60,new_owner_boundary_tests=4,protocol_differential_and_closed_result_tests=7,retained_cargo_elf_count=len(retained),retained_cargo_elf=retained,source_count=len(before),source_interval_unchanged=True,git_context=git_before,tool_identities=tool_before,tools_interval_unchanged=True,publication=bound,scope="bounded count and exact pair admission through both original confirmation owners")
    except BaseException as error:
        report.update(error=str(error),traceback=traceback.format_exc())
    report["seconds"]=time.monotonic()-started;save();return report
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("output","rust-bin","cargo-home","compiler","toolchain-root"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();settings={name:getattr(args,name) for name in ("rust_bin","cargo_home","compiler","toolchain_root")}
    report=run(args.output,settings);print(json.dumps({"status":report["status"],"actual_rust_tests":report.get("actual_rust_tests"),"seconds":report["seconds"]},sort_keys=True))
    raise SystemExit(0 if report["status"]=="PASS_M14_CONFIRMATION_QUERY_NATIVE" else 1)
