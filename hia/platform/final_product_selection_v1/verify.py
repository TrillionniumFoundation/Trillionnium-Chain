"""Read-only final Cargo selection and complete native ELF text verification.

This additional gate does not replace source admission, full product tests,
native compilation qualification, or publication postflight. Component receipts
are insufficient for the public audit API and are used only for module controls.
"""
from __future__ import annotations
import hashlib,json,os,re,stat,struct
from pathlib import Path
ACTUAL_PARENT={"commit":"4fa93f305488edd3adb7192d3d4683c93f53e6af","tree":"f7a3b2991627c06a563a83196b565ddb9feec0c3"}
WORKER_MODES=("default","feature-unselected","task-lock","ack","log-and-ack","ingress","four-combined","decisions","all-current")
COMPONENTS = {
  "tcp_frame": {
    "package": "trnm-pon-node",
    "feature": "hia-tcp-frame-io-native",
    "selector": "TRNM_TCP_FRAME_IO_PROFILE",
    "prefix": "trnm_tcp_frame_",
    "manifest": "trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json",
    "stem": "tcp_frame_io",
    "native_dir": "trillionnium/crates/trnm-sqlite-io-boundary/native/",
    "result_schema": "trnm.tcp-frame-composition.static-artifacts.v1",
    "manifest_schema": "trnm.tcp-frame-composition.static-build.v1",
    "step": "hia/platform/tcp_frame_io_v1/step.hepta",
    "assembly": "hia/platform/tcp_frame_composition_v1/linux_x64.S",
    "object_symbols": {
      "tcp-frame-step.o": [
        "trnm_tcp_frame_step_hia_v1"
      ],
      "tcp-frame-transport.o": [
        "trnm_tcp_frame_timeout_once_v1",
        "trnm_tcp_frame_recv_once_v1",
        "trnm_tcp_frame_send_once_v1"
      ]
    },
    "sources": [
      "hia/components.json",
      "hia/platform/tcp_frame_composition_v1/CONTRACT.md",
      "hia/platform/tcp_frame_composition_v1/linux_x64.S",
      "hia/platform/tcp_frame_composition_v1/static_build.py",
      "hia/platform/tcp_frame_io_v1/CONTRACT.md",
      "hia/platform/tcp_frame_io_v1/ingress-original-exact.rs",
      "hia/platform/tcp_frame_io_v1/step.hepta",
      "hia/toolchain.lock.json",
      "hia/tools/toolchain.py",
      "trillionnium/crates/trnm-pon-node/Cargo.toml",
      "trillionnium/crates/trnm-pon-node/src/ingress.rs",
      "trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_original.rs",
      "trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_tests.rs",
      "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
      "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
      "trillionnium/crates/trnm-sqlite-io-boundary/build_tcp_frame.rs",
      "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
      "trillionnium/crates/trnm-sqlite-io-boundary/src/tcp_frame_io.rs"
    ]
  },
  "worker_pipe": {
    "package": "trnm-worker-agent",
    "feature": "worker-pipe-drain-candidate",
    "selector": "TRNM_WORKER_PIPE_DRAIN_PROFILE",
    "prefix": "trnm_worker_pipe_",
    "manifest": "trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_manifest.json",
    "stem": "worker_pipe_drain",
    "native_dir": "trillionnium/crates/trnm-worker-agent/native/",
    "result_schema": "trnm.worker-pipe-borrowed.static-artifacts.v1",
    "manifest_schema": "trnm.worker-pipe-borrowed.static-build.v1",
    "step": "hia/platform/worker_pipe_borrowed_v1/step.hepta",
    "assembly": "hia/platform/worker_pipe_borrowed_v1/linux_x64.S",
    "object_symbols": {
      "worker-pipe-step.o": [
        "trnm_worker_pipe_step_hia_v1"
      ],
      "worker-pipe-transport.o": [
        "trnm_worker_pipe_read_once_v1",
        "trnm_worker_pipe_fcntl_once_v1"
      ]
    },
    "sources": [
      "hia/components.json",
      "hia/platform/worker_pipe_borrowed_v1/CONTRACT.md",
      "hia/platform/worker_pipe_borrowed_v1/linux_x64.S",
      "hia/platform/worker_pipe_borrowed_v1/static_build.py",
      "hia/platform/worker_pipe_borrowed_v1/step.hepta",
      "hia/toolchain.lock.json",
      "hia/tools/toolchain.py",
      "trillionnium/crates/trnm-worker-agent/Cargo.toml",
      "trillionnium/crates/trnm-worker-agent/build.rs",
      "trillionnium/crates/trnm-worker-agent/build_worker_pipe.rs",
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_pipe_hia.rs",
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_pipe_hia_tests.rs"
    ]
  }
}

class SelectionError(ValueError):
    pass
def require(value,message):
    if not value:raise SelectionError(message)
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def _pin(row):
    require(isinstance(row,dict),"Byte identity must be an object")
    value=row.get("identity",row)
    require(isinstance(value,dict) and type(value.get("bytes")) is int and value["bytes"]>=0
            and isinstance(value.get("sha256"),str) and re.fullmatch("[0-9a-f]{64}",value["sha256"]),
            "Exact byte length and SHA256 are required")
    return {k:value[k] for k in ("bytes","sha256")}
def _frame(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def _root(value):
    p=Path(value)
    require(p.is_absolute() and str(p)==str(value) and p.resolve(strict=True)==p and p.is_dir(),
            "A canonical actual worktree is required")
    return p
def _relative(value):
    require(isinstance(value,str) and value and not value.startswith("/")
            and "\x00" not in value and "\n" not in value and "\r" not in value
            and all(x not in ("",".","..") for x in value.split("/")),
            "Invalid repository-relative source path")
    return value
class Reader:
    def __init__(self):
        self.seen={};self.small={}
    def read(self,path,pin=None,*,single_link=True):
        p=Path(path)
        require(p.is_absolute() and str(p)==str(path) and p.resolve(strict=True)==p,
                "Input path is not canonical: "+str(p))
        s=p.lstat()
        require(stat.S_ISREG(s.st_mode) and (s.st_nlink==1 or not single_link),
                "Input is not an admitted regular file: "+str(p))
        before=_frame(s);old=self.seen.get(str(p))
        require(old is None or old["frame"]==before,"Input changed since its first read: "+str(p))
        if str(p) in self.small:raw=self.small[str(p)]
        else:
            fd=os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
            with os.fdopen(fd,"rb") as f:
                require(_frame(os.fstat(f.fileno()))==before,"Input open race: "+str(p))
                raw=f.read()
                require(_frame(os.fstat(f.fileno()))==before,"Input read race: "+str(p))
        require(_frame(p.lstat())==before,"Input replacement during read: "+str(p))
        found=identity(raw)
        if pin is not None:
            require(found==_pin(pin),"Pinned bytes differ: "+str(p))
            if "mode" in pin:
                require(type(pin["mode"]) is int and stat.S_IMODE(s.st_mode)==pin["mode"],
                        "Pinned physical mode differs: "+str(p))
        self.seen[str(p)]={"path":str(p),"identity":found,"frame":before}
        if len(raw)<=1048576:self.small[str(p)]=raw
        return raw
    def ref(self,row,*,single_link=True):
        require(isinstance(row,dict) and isinstance(row.get("path"),str),"Pinned absolute file reference required")
        return self.read(row["path"],row,single_link=single_link)
    def json(self,row):
        return json.loads(self.ref(row))
    def finish(self):
        for path,row in self.seen.items():
            require(_frame(Path(path).lstat())==row["frame"],"Input changed during final selection audit: "+path)
        return [{"path":k,"identity":v["identity"]} for k,v in sorted(self.seen.items())]
def _range(raw,start,length,label):
    require(type(start) is int and type(length) is int and start>=0 and length>=0
            and start+length<=len(raw),"ELF bounds differ: "+label)
    return raw[start:start+length]

class Elf:
    def __init__(self,raw,kind):
        self.raw=raw
        require(len(raw)>=64,"ELF header is truncated")
        h=struct.unpack_from("<16sHHIQQQIHHHHHH",raw,0)
        require(h[0][:7]==b"\x7fELF\x02\x01\x01" and h[2]==62 and h[3]==1
                and h[8]==64 and h[11]==64 and 0<h[12]<0xff00 and 0<h[13]<h[12],
                "Expected ordinary x86_64 ELF64 layout")
        require(h[1] in ((1,) if kind=="object" else (2,3)),"ELF object/executable role differs")
        self.kind=kind;self.sections=[];self.named={}
        _range(raw,h[6],h[12]*64,"section header table")
        for n in range(h[12]):
            q=struct.unpack_from("<IIQQQQIIQQ",raw,h[6]+64*n)
            row=dict(index=n,name_offset=q[0],type=q[1],flags=q[2],address=q[3],offset=q[4],
                     size=q[5],link=q[6],info=q[7],alignment=q[8],entry_size=q[9])
            if q[1]!=8:_range(raw,q[4],q[5],"section "+str(n))
            self.sections.append(row)
        names=self.sections[h[13]]
        require(names["type"]==3,"ELF section names are not a string table")
        name_data=self.data(names)
        for row in self.sections:
            row["name"]=self.cstring(name_data,row["name_offset"])
            if row["name"]:
                require(row["name"] not in self.named,"Duplicate ELF section name")
                self.named[row["name"]]=row
        require(".text" in self.named and ".symtab" in self.named,"ELF text/symbol evidence is missing")
        self.text=self.named[".text"]
        require(self.text["type"]==1 and self.text["flags"]==6 and self.text["size"]>0,
                "ELF .text must be nonempty allocated executable read-only bytes")
        self.symbols=self.symbol_table(self.named[".symtab"]);self.all_symbols=list(self.symbols)
        if ".dynsym" in self.named:self.all_symbols+=self.symbol_table(self.named[".dynsym"])
        self.loads=[]
        if kind=="object":
            require(h[10]==0,"Relocatable native object unexpectedly has load headers")
            require(not any(s["type"] in (4,9) and s["size"] for s in self.sections),
                    "Unexpected native object relocation")
            require(not any(s["flags"]&4 and s["size"] and s["index"]!=self.text["index"] for s in self.sections),
                    "Additional native executable section is outside the complete text proof")
        else:
            require(h[9]==56 and h[10]>0,"Executable program-header layout differs")
            _range(raw,h[5],h[10]*56,"program header table")
            for n in range(h[10]):
                q=struct.unpack_from("<IIQQQQQQ",raw,h[5]+56*n)
                if q[0]!=1:continue
                require(q[5]<=q[6] and q[3]+q[6]<=1<<64,"ELF load range differs")
                _range(raw,q[2],q[5],"load "+str(n))
                require(not (q[1]&1 and q[1]&2),"Writable executable load is not admitted")
                if q[7]>1:
                    require(q[7]&(q[7]-1)==0 and (q[2]-q[3])%q[7]==0,"ELF load alignment differs")
                self.loads.append(dict(index=n,flags=q[1],offset=q[2],address=q[3],
                                       file_bytes=q[5],memory_bytes=q[6],alignment=q[7]))
    @staticmethod
    def cstring(raw,at):
        require(0<=at<len(raw),"ELF string offset differs")
        end=raw.find(b"\0",at);require(end>=0,"ELF string is unterminated")
        return raw[at:end].decode("utf-8")
    def data(self,row):
        return _range(self.raw,row["offset"],row["size"],row.get("name","section"))
    def symbol_table(self,row):
        require(row["type"] in (2,11) and row["entry_size"]==24 and row["size"]%24==0
                and 0<row["link"]<len(self.sections),"ELF symbol table layout differs")
        strings=self.sections[row["link"]]
        require(strings["type"]==3,"ELF symbol-name link differs")
        names=self.data(strings);out=[]
        for at in range(row["offset"],row["offset"]+row["size"],24):
            name,info,other,section,value,size=struct.unpack_from("<IBBHQQ",self.raw,at)
            out.append(dict(name=self.cstring(names,name),binding=info>>4,type=info&15,
                            visibility=other&3,other=other,section=section,value=value,size=size))
        return out
    def unique(self,name):
        found=[x for x in self.symbols if x["name"]==name and x["section"]!=0]
        require(len(found)==1,"Native symbol missing or duplicated: "+name)
        return found[0]

def _archive_members(raw):
    require(raw.startswith(b"!<arch>\n"),"Expected an ordinary ar archive")
    at=8;longnames=None;rows=[]
    while at<len(raw):
        header=_range(raw,at,60,"archive member header")
        require(header[58:60]==b"\x60\n","Archive member header differs")
        name=header[:16].decode("ascii").rstrip();field=header[48:58].decode("ascii").strip()
        require(re.fullmatch("[0-9]+",field),"Archive member size differs")
        size=int(field);data=_range(raw,at+60,size,"archive member");at+=60+size
        if at%2:
            require(_range(raw,at,1,"archive padding")==b"\n","Archive padding differs");at+=1
        if name=="//":
            require(longnames is None,"Duplicate archive long-name table");longnames=data
        elif name in ("/","/SYM64/"):continue
        else:
            if name.startswith("/") and name[1:].isdigit():
                require(longnames is not None,"Archive long-name table is missing")
                begin=int(name[1:]);end=longnames.find(b"/\n",begin)
                require(0<=begin<len(longnames) and end>=begin,"Archive long-name offset differs")
                name=longnames[begin:end].decode("ascii")
            else:
                require(name.endswith("/"),"Unexpected archive name encoding");name=name[:-1]
            require(name and "/" not in name and name not in [x[0] for x in rows],
                    "Unexpected or duplicate native archive member")
            rows.append((name,data))
    require(at==len(raw),"Archive has trailing bytes")
    return rows

def _record(reader,row):
    require(isinstance(row,dict),"Actual command record required")
    if "record" in row:
        original=reader.json(row["record"]);expected={k:v for k,v in row.items() if k!="record"}
    elif "directory" in row:
        original=json.loads(reader.read(Path(row["directory"])/"command.json"))
        expected={k:v for k,v in row.items() if k!="directory"}
    else:
        require(isinstance(row.get("stdout"),dict) and "path" in row["stdout"],"Original command location is missing")
        original=json.loads(reader.read(Path(row["stdout"]["path"]).parent/"command.json"));expected=row
    require(original==expected,"Actual command record differs from original command.json")
    code=original.get("returncode",original.get("exit_code"))
    require(type(code) is int and code==0 and original.get("process_returncode",0)==0
            and original.get("timed_out",False) is False and original.get("launch_error") is None
            and "error" not in original,"Actual command did not finish naturally with exit 0")
    streams={}
    for name in ("stdout","stderr"):
        value=original[name]
        if "path" in value:streams[name]=reader.ref(value)
        else:
            require("directory" in row,"Command stream has no original path")
            streams[name]=reader.read(Path(row["directory"])/(name+".raw"),value)
    if "stdin" in original:reader.ref(original["stdin"])
    if "source_unchanged" in original:
        require(original["source_unchanged"] is True,"Cargo source interval changed")
        require("directory" in row,"Source interval receipt has no directory")
        left=reader.read(Path(row["directory"])/"source-before.json",original["source_before"])
        right=reader.read(Path(row["directory"])/"source-after.json",original["source_after"])
        require(left==right,"Actual Cargo source-before/source-after bytes differ")
    return original,streams
def _environment(record):
    env=dict(record.get("env",record.get("environment",{})))
    require(all(isinstance(k,str) and isinstance(v,str) for k,v in env.items()),"Invalid recorded environment")
    for k,v in record.get("selected_profiles",{}).items():
        require(k not in env or env[k]==v,"Recorded profile environments disagree");env[k]=v
    return env
def _option(argv,key):
    values=[]
    for i,item in enumerate(argv):
        if item==key:
            require(i+1<len(argv),"Cargo option has no value: "+key);values.append(argv[i+1])
        elif item.startswith(key+"="):values.append(item[len(key)+1:])
    return values
def _features(argv,package):
    values=[]
    for value in _option(argv,"--features"):values+=re.split(r"[,\s]+",value.strip())
    return {v.removeprefix(package+"/") for v in values if v}
def _cargo_selection(root,record,component,enabled,feature_enabled):
    c=COMPONENTS[component];argv=record["argv"];env=_environment(record)
    require(isinstance(argv,list) and len(argv)>1 and Path(argv[0]).name=="cargo"
            and argv[1] in ("build","test","clippy"),"Actual Cargo build/test command required")
    require("--all-features" not in argv and "--locked" in argv and "--offline" in argv,
            "Cargo must retain its explicit locked offline feature selection")
    require(_option(argv,"--manifest-path")==[str(root/"trillionnium/Cargo.toml")],
            "Cargo manifest does not belong to this actual worktree")
    packages=_option(argv,"-p")+_option(argv,"--package")
    require(c["package"] in packages,"Cargo did not build the actual consumer package")
    require(record["cwd"] in (str(root),str(root/"trillionnium")),"Cargo ran in another source cohort")
    require((c["feature"] in _features(argv,c["package"]))==feature_enabled,
            "Actual Cargo feature selection differs for "+component)
    require(env.get(c["selector"])==("selfhost" if enabled else None),
            "Actual native profile environment differs for "+component)
    return env
def _events(raw):
    result=[]
    for line in raw.splitlines():
        if not line.strip():continue
        try:row=json.loads(line)
        except (ValueError,UnicodeError):continue
        if isinstance(row,dict):result.append(row)
    return result

def _fresh_bundle(reader,root,refs,component):
    require(isinstance(refs,dict) and set(refs)=={"schema","component","static_result","source_admission"}
            and refs["schema"]=="trnm.final-product-selection.native-inputs.v1"
            and refs["component"]==component,"Exact current native-input contract required")
    c=COMPONENTS[component];admission=reader.json(refs["source_admission"])
    require(admission.get("schema")=="trnm.fixed4fa.combined-source-admission.v1"
            and admission.get("status")=="SOURCE_ADMITTED_NOT_QUALIFIED"
            and admission.get("worktree")==str(root) and admission.get("actual_git_parent")==ACTUAL_PARENT,
            "A genuine fixed4fa combined source admission is required; component evidence is insufficient")
    initial=reader.json(admission["initial_source_manifest"])
    require(isinstance(initial.get("files"),dict) and initial["files"]
            and isinstance(initial.get("physical_modes"),dict),"Initial complete admitted source manifest required")
    result=reader.json(refs["static_result"])
    require(result.get("schema")==c["result_schema"] and result.get("status")=="PASS",
            "Actual fresh native static-artifacts result is missing")
    required_meta={c["native_dir"]+c["stem"]+suffix for suffix in ("_manifest.json","_archive.hex","_binding.rs")}
    require(set(result["metadata"])==required_meta
            and required_meta.issubset(set(admission["expected_generated_metadata_paths"])),
            "Current native generated metadata roster differs")
    native_dir=Path(refs["static_result"]["path"]).parent;metadata={}
    for name,row in sorted(result["metadata"].items()):
        _relative(name);require(Path(row["path"]).parent==native_dir,"Fresh metadata producer directory differs")
        original=reader.ref(row)
        require(reader.read(root/name)==original,"Actual worktree metadata differs from its fresh native output")
        metadata[name]=identity(original)
    manifest=json.loads(reader.read(root/c["manifest"]))
    require(manifest.get("schema")==c["manifest_schema"] and manifest.get("status")=="PASS_STATIC_BUILD",
            "Actual current generated native manifest is missing")
    require(set(manifest["source_map"])==set(c["sources"]) and result["source_map"]==manifest["source_map"],
            "Native source context roster differs")
    for name,pin in sorted(manifest["source_map"].items()):
        _relative(name)
        require(name in initial["files"] and _pin(initial["files"][name])==_pin(pin)
                and initial["physical_modes"].get(name)==pin.get("mode"),
                "Native input was not admitted as an exact current source: "+name)
        reader.read(root/name,pin)
    require(result["commands"]==manifest["commands"] and result["emission"]==manifest["emission"]
            and result["compiler"]==manifest["compiler"],"Native producer records disagree")
    emission=result["emission"];claims=emission.get("claims",{})
    require(emission.get("ok") is True and emission.get("kind")=="object"
            and emission.get("output_profile_selection")=="selfhost_elf"
            and claims.get("self_hosted") is True and claims.get("direct_machine_code") is True
            and all(claims.get(k) is False for k in ("fallback_used","python_emitter_used","external_linker_used")),
            "Actual pinned Selfhost compilation is required")
    require(emission["chain_migration"]["source_sha256"]==manifest["source_map"][c["step"]]["sha256"]
            and emission["compiler_sha256"]==manifest["compiler"]["sha256"],
            "Native emission source/compiler binding differs")
    original=Path(emission["output"])
    require(original.parent==native_dir,"Native emission comes from another build")
    raw_original=reader.read(original,{"bytes":emission["artifact_bytes"],"sha256":emission["object_sha256"]})
    commands=[];compiler_rows=[];assembly_rows=[];rename_rows=[]
    for row in manifest["commands"]:
        record,streams=_record(reader,row)
        require(Path(row["record"]["path"]).parent==native_dir
                and record["cwd"] in (str(root),str(root/"trillionnium")),
                "Native command is from another source cohort")
        commands.append({"record":row["record"],"argv":record["argv"],"cwd":record["cwd"]})
        if "stdin" in record and _pin(record["stdin"])["sha256"]==emission["compiler_wire_sha256"]:
            require(streams["stdout"]==raw_original,"Actual compiler stdout differs from native object")
            compiler_rows.append(record)
        if Path(record["argv"][0]).name.endswith("-as"):assembly_rows.append(record)
        if Path(record["argv"][0]).name.endswith("-objcopy"):rename_rows.append(record)
    require(len(compiler_rows)==len(assembly_rows)==len(rename_rows)==1,
            "Exact native compiler/assembler/rename record required")
    assembly=assembly_rows[0]["argv"];rename=rename_rows[0]["argv"];object_names=list(c["object_symbols"])
    require(assembly[1:]==["--64","-o",str(native_dir/object_names[1]),str(root/c["assembly"])],
            "Native transport was not assembled from the admitted worktree source")
    require(rename[1:]==["--redefine-sym","f0="+c["object_symbols"][object_names[0]][0],
                         str(original),str(native_dir/object_names[0])],
            "Native entry rename does not bind this actual Selfhost object")
    require(list(manifest["members"])==object_names and set(result["objects"])==set(object_names)
            and set(manifest["objects"])==set(object_names),"Current two-object roster differs")

    objects={};object_raw={}
    for name,names in c["object_symbols"].items():
        ref=result["objects"][name]
        require(Path(ref["path"])==native_dir/name and _pin(ref)==_pin(manifest["objects"][name]),
                "Current native object identity/path differs")
        raw=reader.ref(ref);elf=Elf(raw,"object")
        globals_=[x for x in elf.symbols if x["binding"] in (1,2) and x["section"] and x["name"]]
        require({x["name"] for x in globals_}==set(names) and len(globals_)==len(names),
                "Current native public symbol roster differs")
        for symbol in globals_:
            require(symbol["binding"]==1 and symbol["type"] in (0,2) and symbol["visibility"]==0
                    and symbol["section"]==elf.text["index"] and 0<=symbol["value"]<elf.text["size"],
                    "Native entry ownership differs")
        objects[name]=elf;object_raw[name]=raw
    require(set(manifest["public_symbols"])=={n for rows in c["object_symbols"].values() for n in rows},
            "Declared public native symbols differ")
    archive=reader.ref(result["archive"])
    require(_pin(result["archive"])==_pin(manifest["archive"]),"Native archive identities disagree")
    members=_archive_members(archive)
    require([name for name,_ in members]==object_names
            and all(raw==object_raw[name] for name,raw in members),"Archive members differ from current two native objects")
    encoded=reader.read(root/(c["native_dir"]+c["stem"]+"_archive.hex"))
    require(encoded==archive.hex().encode()+b"\n","Generated archive encoding differs")
    return objects,{"source_admission":refs["source_admission"],"initial_source_manifest":admission["initial_source_manifest"],
                    "static_result":refs["static_result"],"generated_metadata":metadata,
                    "objects":result["objects"],"archive":result["archive"],"native_commands":commands,
                    "actual_git_parent":ACTUAL_PARENT,"source_context_files":len(manifest["source_map"])}

def inspect_image_bytes(raw,objects,component,selected):
    """Inspect actual ELF bytes; separate use is limited to module validation."""
    c=COMPONENTS[component];elf=Elf(raw,"image")
    present={x["name"] for x in elf.all_symbols if x["name"].startswith(c["prefix"])}
    expected={n for names in c["object_symbols"].values() for n in names}
    if not selected:
        require(not present,"Unselected artifact contains native symbols: "+repr(sorted(present)))
        return {"selected":False,"all_native_symbols_absent":True,"image":identity(raw),"objects":[]}
    require(present==expected,"Selected artifact native public symbol roster differs")
    proofs=[]
    for name,names in c["object_symbols"].items():
        obj=objects[name];old=obj.unique(names[0]);linked=elf.unique(names[0])
        start=linked["value"]-old["value"];extent=obj.text["size"]
        require(0<=start and start+extent<=1<<64,"Native text address range differs")
        for symbol_name in names:
            before=obj.unique(symbol_name);after=elf.unique(symbol_name)
            require(after["binding"]==1 and after["type"]==before["type"] and after["visibility"]==0
                    and after["section"]==elf.text["index"] and after["value"]==start+before["value"]
                    and after["size"]==before["size"],"Linked native symbol binding differs: "+symbol_name)
        matching=[s for s in elf.sections if s["type"]==1 and s["flags"]==6
                  and s["address"]<=start and start+extent<=s["address"]+s["size"]]
        require(len(matching)==1 and matching[0]["index"]==elf.text["index"],
                "Complete native text has no unique executable .text section")
        loads=[p for p in elf.loads if p["address"]<=start and start+extent<=p["address"]+p["file_bytes"]]
        require(len(loads)==1 and loads[0]["flags"]==5,"Complete native text has no exact read-execute PT_LOAD")
        segment=loads[0];offset=elf.text["offset"]+start-elf.text["address"]
        loaded=segment["offset"]+start-segment["address"];expected_text=obj.data(obj.text)
        require(offset==loaded and _range(raw,loaded,extent,"loaded native text")==expected_text,
                "Actual loaded native bytes differ from the complete fresh object .text")
        proofs.append({"member":name,"symbols":names,"text":identity(expected_text),"address":start,
                       "file_offset":loaded,"segment":segment,"complete_text_equal":True})
    return {"selected":True,"image":identity(raw),"objects":proofs}
def _artifact(reader,row,*,cargo=False):
    require(isinstance(row,dict) and isinstance(row.get("path"),str),"Actual preserved artifact reference required")
    return reader.ref(row,single_link=not cargo)

def _node_build(reader,root,mode,role,row,records,enabled):
    actions={"ordinary":"ordinary-build","unit":"unit-build","integration":"integration-build"}
    found=[r for r in records if r.get("label")==mode+"-"+actions[role]]
    require(len(found)==1,"Exact current Node Cargo command is missing or duplicated")
    record,streams=_record(reader,found[0])
    _cargo_selection(root,record,"tcp_frame",enabled,enabled);event=row["cargo_event"]
    require(sum(x==event for x in _events(streams["stdout"]))==1
            and event.get("reason")=="compiler-artifact" and event.get("executable")==row["cargo_path"],
            "Actual Node executable is not bound to its original Cargo event")
    shapes={"ordinary":("trnm-pon-node",["bin"],"src/main.rs",False),
            "unit":("trnm_pon_node",["lib"],"src/lib.rs",True),
            "integration":("native_node",["test"],"tests/native_node.rs",True)}
    name,kind,path,test=shapes[role]
    require(event["target"]["name"]==name and event["target"]["kind"]==kind
            and event["target"]["src_path"]==str(root/"trillionnium/crates/trnm-pon-node"/path)
            and event["profile"]["test"] is test
            and (COMPONENTS["tcp_frame"]["feature"] in event.get("features",[]))==enabled,
            "Actual Node Cargo target/feature role differs")
    target=_environment(record).get("CARGO_TARGET_DIR")
    require(target is not None and Path(row["cargo_path"]).is_relative_to(Path(target)),
            "Node executable leaves its dedicated Cargo target")
    raw=_artifact(reader,row)
    require(reader.read(row["cargo_path"],row,single_link=False)==raw,"Preserved Node ELF differs from actual Cargo ELF")
    return raw,{"label":record["label"],"argv":record["argv"],"cwd":record["cwd"],
                "native_profile":_environment(record).get(COMPONENTS["tcp_frame"]["selector"]),
                "cargo_event":event,"stdout":record["stdout"]}
def audit_node_mode(root,mode_report,actual_command_records,fresh_native_refs):
    root=_root(root);reader=Reader();mode=mode_report.get("mode")
    require(mode in ("default","selected") and set(mode_report["artifacts"])=={"ordinary","unit","integration"},
            "Node mode or complete artifact roster differs")
    objects,bundle=_fresh_bundle(reader,root,fresh_native_refs,"tcp_frame")
    enabled=mode=="selected";products={}
    for role in ("ordinary","unit","integration"):
        row=mode_report["artifacts"][role]
        raw,command=_node_build(reader,root,mode,role,row,actual_command_records,enabled)
        products[role]={"artifact":{"path":row["path"],"identity":identity(raw)},"command":command,
                        "elf":inspect_image_bytes(raw,objects,"tcp_frame",enabled)}
    originals=reader.finish()
    return {"schema":"trnm.fixed4fa.final-node-tcp-selection.v1","status":"PASS_SELECTION_AND_LOADED_TEXT",
            "mode":mode,"worktree":str(root),"fresh_native":bundle,"products":products,
            "original_inputs":originals,"full_node_qualification_claimed":False,"research_targets":[]}
def _worker_builds(reader,root,mode,mode_report,path,records,enabled,feature_enabled):
    result=[];profile=mode_report["selected_profiles"]
    for row in records:
        argv=row.get("argv",[])
        if len(argv)<2 or Path(argv[0]).name!="cargo" or argv[1] not in ("build","test"):continue
        env=_environment(row)
        selected={k:v for k,v in env.items() if k.startswith("TRNM_") and k.endswith("_PROFILE")}
        if selected!=profile or (COMPONENTS["worker_pipe"]["feature"] in _features(argv,"trnm-worker-agent"))!=feature_enabled:continue
        record,streams=_record(reader,row)
        _cargo_selection(root,record,"worker_pipe",enabled,feature_enabled)
        events=[e for e in _events(streams["stdout"]) if e.get("reason")=="compiler-artifact" and e.get("executable")==path]
        for event in events:
            require(event["target"]["src_path"].startswith(str(root/"trillionnium/crates/trnm-worker-agent")+"/")
                    and (COMPONENTS["worker_pipe"]["feature"] in event.get("features",[]))==feature_enabled,
                    "Worker Cargo event source/feature role differs")
            targets=_option(argv,"--target-dir")
            target=targets[0] if len(targets)==1 else env.get("CARGO_TARGET_DIR")
            require(target is not None and Path(path).is_relative_to(Path(target)),
                    "Worker artifact leaves its actual Cargo target directory")
            result.append({"name":record.get("name",record.get("label")),"argv":argv,"cwd":record["cwd"],
                           "native_profile":env.get(COMPONENTS["worker_pipe"]["selector"]),
                           "cargo_event":event,"command_directory":row.get("directory"),"stdout":record["stdout"]})
    require(result,"No current Cargo event/argv/environment binds the actual Worker artifact")
    return result

def _worker_epoch_object(path):
    p=Path(path);s=p.lstat()
    require(p.is_absolute() and p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode),
            "Actual ordinary Worker epoch must be a canonical regular Cargo image")
    # Cargo may unlink the top-level hard link during its later test build.
    # The retained deps object's inode, bytes, mode and mtime must remain exact.
    return {"device":s.st_dev,"inode":s.st_ino,"mode":s.st_mode,
            "bytes":s.st_size,"mtime_ns":s.st_mtime_ns}

def capture_worker_ordinary_build(root,mode_report,path,preserved,actual_command_records):
    root=_root(root);reader=Reader();mode=mode_report.get("mode")
    require(mode in WORKER_MODES and actual_command_records,
            "An actual original Worker build must precede epoch capture")
    row=actual_command_records[-1]
    require(row.get("name")==mode+"-build" and row.get("argv",[None,None])[1]=="build",
            "Capture must immediately follow the original ordinary Cargo build")
    enabled=mode=="all-current";feature_enabled=mode in ("feature-unselected","all-current")
    builds=_worker_builds(reader,root,mode,mode_report,path,[row],enabled,feature_enabled)
    require(len(builds)==1 and builds[0]["cargo_event"]["profile"]["test"] is False
            and builds[0]["cargo_event"]["target"]["name"]=="trnm-worker-agent"
            and builds[0]["cargo_event"]["target"]["kind"]==["bin"]
            and builds[0]["cargo_event"]["target"]["src_path"]==
                str(root/"trillionnium/crates/trnm-worker-agent/src/main.rs"),
            "The first ordinary epoch must bind its one original Cargo bin event")
    raw=_artifact(reader,preserved);actual=reader.read(path,preserved,single_link=False)
    require(actual==raw,"Preserved first Worker ELF differs at original build completion")
    origin=_worker_epoch_object(path);deps=Path(path).parent/"deps"
    require(deps.resolve(strict=True)==deps and deps.is_dir(),"Actual Cargo deps directory differs")
    aliases=[]
    for candidate in deps.iterdir():
        if re.fullmatch(r"trnm_worker_agent-[0-9a-f]{16}",candidate.name):
            current=_worker_epoch_object(candidate)
            if (current["device"],current["inode"])==(origin["device"],origin["inode"]):
                aliases.append(candidate)
    require(len(aliases)==1,"One actual same-inode Cargo deps image is required")
    alias=aliases[0];require(_worker_epoch_object(alias)==origin,
                           "Original ordinary Cargo path and deps object differ")
    require(reader.read(alias,preserved,single_link=False)==actual,
            "Actual same-inode ordinary Cargo bytes differ")
    command=Path(row["directory"])/"command.json"
    epoch={"schema":"trnm.actual-worker-ordinary-build-epoch.v1",
           "status":"CAPTURED_ACTUAL_CARGO_IMAGE_NOT_EXECUTED","worktree":str(root),"mode":mode,
           "cargo_path":path,"image":{"path":str(alias),"identity":identity(actual)},
           "object_at_capture":origin,"same_inode_at_capture":True,
           "capture_point":"after-original-ordinary-build-before-test-build",
           "command":{"path":str(command),"identity":identity(reader.read(command))},
           "commands":builds,"original_inputs":reader.finish()}
    require(_worker_epoch_object(path)==_worker_epoch_object(alias)==origin,
            "Actual original Worker epoch changed during capture")
    return epoch

def _worker_ordinary_epoch(reader,root,mode,mode_report,records,enabled,feature_enabled):
    epoch=mode_report.get("ordinary_build_epoch")
    require(isinstance(epoch,dict) and epoch.get("schema")=="trnm.actual-worker-ordinary-build-epoch.v1"
            and epoch.get("status")=="CAPTURED_ACTUAL_CARGO_IMAGE_NOT_EXECUTED"
            and epoch.get("worktree")==str(root) and epoch.get("mode")==mode
            and epoch.get("cargo_path")==mode_report["actual_worker_path"]
            and epoch.get("same_inode_at_capture") is True
            and epoch.get("capture_point")=="after-original-ordinary-build-before-test-build",
            "Actual first ordinary Cargo build epoch is required")
    image=epoch["image"];path=Path(image["path"]);origin=Path(epoch["cargo_path"])
    require(path.parent==origin.parent/"deps"
            and re.fullmatch(r"trnm_worker_agent-[0-9a-f]{16}",path.name)
            and _pin(image)==_pin(mode_report["preserved_worker"])
            and _worker_epoch_object(path)==epoch["object_at_capture"],
            "First ordinary Cargo deps object or original byte identity changed")
    first=[(i,r) for i,r in enumerate(records) if r.get("name")==mode+"-build"]
    tests=[(i,r) for i,r in enumerate(records) if r.get("name")==mode+"-tests-build"]
    require(len(first)==len(tests)==1 and first[0][0]<tests[0][0]
            and first[0][1]["argv"][1]=="build" and tests[0][1]["argv"][1]=="test",
            "Complete ordered original ordinary and test Cargo builds are required")
    row=first[0][1];command=Path(row["directory"])/"command.json"
    require(epoch["command"]["path"]==str(command)
            and reader.ref(epoch["command"])==reader.read(command),
            "First ordinary epoch is not bound to the actual original command")
    builds=_worker_builds(reader,root,mode,mode_report,epoch["cargo_path"],[row],enabled,feature_enabled)
    require(builds==epoch["commands"] and len(builds)==1
            and builds[0]["cargo_event"]["profile"]["test"] is False,
            "First ordinary epoch's original Cargo event changed")
    require(reader.ref(image,single_link=False)==_artifact(reader,mode_report["preserved_worker"]),
            "Preserved first Worker ELF differs from its actual original Cargo object")
    return str(path),builds,tests[0][1]

def audit_worker_mode(root,mode_report,actual_command_records,fresh_native_refs):
    root=_root(root);reader=Reader();mode=mode_report.get("mode")
    require(mode in WORKER_MODES and mode_report.get("status")=="PASS"
            and len(mode_report.get("suites",{}))==3 and "trnm-worker-agent" in mode_report["suites"],
            "Original complete Worker profile/suite roster differs")
    enabled=mode=="all-current";feature_enabled=mode in ("feature-unselected","all-current")
    require(mode_report.get("selected_profiles",{}).get(COMPONENTS["worker_pipe"]["selector"])==
            ("selfhost" if enabled else None),"Worker mode's native selection differs")
    objects,bundle=_fresh_bundle(reader,root,fresh_native_refs,"worker_pipe")
    ordinary_path,ordinary_builds,test_build=_worker_ordinary_epoch(
        reader,root,mode,mode_report,actual_command_records,enabled,feature_enabled)
    entries=[("ordinary",ordinary_path,mode_report["preserved_worker"],enabled),
             ("ordinary-after-test-build",mode_report["actual_worker_path"],mode_report["preserved_test_worker"],enabled)]
    for suite,row in sorted(mode_report["suites"].items()):
        require(row.get("filtered") is False and row["execution"].get("status")=="PASS",
                "Worker original complete suite was filtered or failed")
        entries.append((suite,mode_report["actual_test_paths"][suite],row["preserved"],
                        enabled and suite=="trnm-worker-agent"))
    products={}
    for role,path,preserved,selected in entries:
        raw=_artifact(reader,preserved)
        actual_pin=(mode_report["ordinary_build_epoch"]["image"]["identity"] if role=="ordinary"
                    else mode_report["actual_image_identities"][path])
        actual=reader.read(path,actual_pin,single_link=False)
        require(actual==raw,"Preserved Worker ELF differs from the actual executed image")
        builds=(ordinary_builds if role=="ordinary" else
                _worker_builds(reader,root,mode,mode_report,path,[test_build],enabled,feature_enabled))
        require(len(builds)==1,"Exactly one original Cargo build event must bind each Worker role")
        event=builds[0]["cargo_event"]
        test_role=role not in ("ordinary","ordinary-after-test-build")
        target_name=role if test_role else "trnm-worker-agent"
        expected_kind=["test"] if test_role and role!="trnm-worker-agent" else ["bin"]
        expected_source=("tests/"+role+".rs" if expected_kind==["test"] else "src/main.rs")
        require(event["profile"]["test"] is test_role and event["target"]["name"]==target_name
                and event["target"]["kind"]==expected_kind and event["target"]["src_path"]==
                    str(root/"trillionnium/crates/trnm-worker-agent"/expected_source),
                "Original Cargo event does not match the precise Worker build or suite role")
        products[role]={"artifact":{"path":preserved["path"],"identity":identity(raw)},"actual_path":path,
                        "commands":builds,"elf":inspect_image_bytes(raw,objects,"worker_pipe",selected)}
    originals=reader.finish()
    return {"schema":"trnm.fixed4fa.final-worker-pipe-selection.v1","status":"PASS_SELECTION_AND_LOADED_TEXT",
            "mode":mode,"worktree":str(root),"fresh_native":bundle,"products":products,
            "ordinary_build_epoch":mode_report["ordinary_build_epoch"],
            "original_inputs":originals,"full_worker_qualification_claimed":False,"research_targets":[]}
