"""Source-bound ARM Profile publication after all actual native/oracle checks."""
from __future__ import annotations
import argparse,json,os,re,stat,subprocess,tempfile,traceback
from pathlib import Path
from . import build as native,common,image_identity
from .source_roster import SOURCES
ROOT=Path(__file__).resolve().parents[3]
PREFIX=native.PREFIX
CRATE="trillionnium/crates/trnm-executor/"
LOADER=CRATE+"build_profile_aarch64_native.rs"
NATIVE=CRATE+"native/"
MANIFEST="executor_profile_aarch64_slices.manifest"
HEX="executor_profile_aarch64_slices.hex"
BINDING="executor_profile_aarch64_slices_binding.rs"
OUTPUTS=(NATIVE+MANIFEST,NATIVE+HEX,NATIVE+BINDING)
HISTORY="a20a6c24e4e5ae888892f2923f74974f0356a587"
HISTORY_TREE="5d3f2b79f7aa43b2af899519bef3c2db58a6df1a"
ORIGINAL_OWNER=CRATE+"src/lib.rs"
ORIGINAL_SHA256="d5cf48dfe4daa00bd739b39bd3dbbc2148f6bddf171eb0e356b0f1df434db5f4"
REQUIRED=frozenset(SOURCES)
LOADED=Path(__file__).read_bytes()
require,identity,read_file,encoded=native.require,native.identity,native.read_file,native.encoded
def historical_owner(root=ROOT):
    root = Path(root)
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, timeout=30)
    require(git("rev-parse", HISTORY + "^{tree}").decode().strip() == HISTORY_TREE,
            "profile historical tree differs")
    require(subprocess.run(["git", "--no-replace-objects", "merge-base", "--is-ancestor", HISTORY, "HEAD"],
                           cwd=root, capture_output=True, timeout=30).returncode == 0,
            "profile historical source is not an ancestor")
    raw = git("show", HISTORY + ":" + ORIGINAL_OWNER)
    require(identity(raw) == {"bytes": 260802, "sha256": ORIGINAL_SHA256},
            "unchanged historical executor owner differs")
    return {"commit": HISTORY, "tree": HISTORY_TREE, "path": ORIGINAL_OWNER, **identity(raw)}


def source_names(root=ROOT):
 raw=read_file(Path(root)/LOADER)
 matches=re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];",raw,re.S)
 require(len(matches)==1,"one literal ARM profile source roster required")
 text=matches[0].decode()
 require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*',text),"literal source paths")
 names=tuple(native.relative(n)for n in re.findall(r'"([^"]+)"',text))
 require(names==tuple(sorted(set(names)))==SOURCES and not set(names)&set(OUTPUTS),"exact complete ARM source roster without publication cycle")
 return names

def native_identity(archive):
 obj=native.archive_member(archive)
 expected={"archive":identity(archive),"object":identity(obj)}
 return native.inspect_archive(archive,expected)

def binding_bytes(value):
 require(set(value)>={"archive","object","core_sha256"}and value["core_sha256"]==native.CORE_SHA256,"original fixed Core identity")
 for k in("archive","object"):
  p=value[k];require(set(p)=={"bytes","sha256"}and type(p["bytes"])is int and 0<p["bytes"]<=64<<20 and re.fullmatch("[0-9a-f]{64}",p["sha256"]),"bounded complete native identity")
 return ('// Generated only after the actual ARM Profile native qualification.\n'
  +'pub const ARCHIVE_BYTES: usize = '+str(value["archive"]["bytes"])+';\n'
  +'pub const ARCHIVE_SHA256: &str = "'+value["archive"]["sha256"]+'";\n'
  +'pub const OBJECT_BYTES: usize = '+str(value["object"]["bytes"])+';\n'
  +'pub const OBJECT_SHA256: &str = "'+value["object"]["sha256"]+'";\n'
  +'pub const CORE_SHA256: &str = "'+native.CORE_SHA256+'";\n'
  +'pub const METHODS: usize = 50;\n'
  +'pub const CONFIGURATIONS: usize = 4;\n'
  +'pub const CONSUMERS: usize = 6;\n'
  +'pub const SOURCE_ARCHIVE_CONTROLS: usize = 8;\n'
  +'pub const TYPED_CONTROLS: usize = 3;\n'
  +'pub const ACTUAL_SLICE_CONTROLS: usize = 40;\n'
  +'pub const ORDINARY_QUALIFIED: bool = false;\n'
  +'pub const SCHEDULE_CO_SELECTION_QUALIFIED: bool = false;\n').encode()

def parse_binding(raw):
 pattern=rb'// Generated only after the actual ARM Profile native qualification.\npub const ARCHIVE_BYTES: usize = ([0-9]+);\npub const ARCHIVE_SHA256: &str = "([0-9a-f]{64})";\npub const OBJECT_BYTES: usize = ([0-9]+);\npub const OBJECT_SHA256: &str = "([0-9a-f]{64})";\n'
 m=re.match(pattern,raw);require(m is not None,"qualified ARM binding format")
 value={"archive":{"bytes":int(m[1]),"sha256":m[2].decode()},"object":{"bytes":int(m[3]),"sha256":m[4].decode()},"core_sha256":native.CORE_SHA256}
 require(binding_bytes(value)==raw,"complete canonical ARM binding and qualification scope")
 return value

def manifest_bytes(sources,archive,expected,modes):
 require(tuple(sources)==SOURCES and set(modes)==set(sources)and not set(sources)&set(OUTPUTS),"complete ARM manifest source roster")
 value=native.inspect_archive(archive,expected)
 rows=["trnm-executor-profile-aarch64-slices-v1",
       "compiler "+common.COMPILER_COMMIT+" "+common.COMPILER_TREE,
       "core "+native.CORE_SHA256,"profile "+native.borrowed_extents.PROFILE,
       "archive profile "+str(value["archive"]["bytes"])+" "+value["archive"]["sha256"],
       "object profile "+str(value["object"]["bytes"])+" "+value["object"]["sha256"],
       "qualification 50 4 6 8 3 40","scope ordinary=false schedule=false"]
 for name,p in sources.items():
  native.relative(name)
  require(set(p)=={"bytes","sha256"}and type(p["bytes"])is int and p["bytes"]>=0 and re.fullmatch("[0-9a-f]{64}",p["sha256"])and modes[name]in("0644","0755"),"exact source identity/mode")
  rows.append(f"source {name} {p['bytes']} {p['sha256']} {modes[name]}")
 return ("\n".join(rows)+"\n").encode()

def verify_existing(root=ROOT,head=None):
 root=Path(root);admission=common.snapshot(root,head)if head is not None else None
 names=source_names(root);sources=native.capture(root,names);modes=native.source_modes(root,names)
 outputs=previous_files(root,OUTPUTS)
 require(all(v is not None and v["mode"]==0o644 for v in outputs.values()),"canonical current ARM output modes")
 binding=parse_binding(outputs[NATIVE+BINDING]["raw"])
 require({k:binding[k]for k in("archive","object")}==image_identity.qualified(),"source-owned qualified ARM profile archive identity differs")
 raw_hex=outputs[NATIVE+HEX]["raw"]
 require(raw_hex and len(raw_hex)==2*binding["archive"]["bytes"]and re.fullmatch(b"[0-9a-f]+",raw_hex),"lowercase exact archive hex")
 archive=bytes.fromhex(raw_hex.decode());value=native.inspect_archive(archive,binding)
 require(outputs[NATIVE+MANIFEST]["raw"]==manifest_bytes(sources,archive,binding,modes),"source/archive manifest differs")
 require(native.capture(root,names)==sources and native.source_modes(root,names)==modes and previous_files(root,OUTPUTS)==outputs,"complete publication interval changed")
 if admission is not None:common.revalidate(admission)
 return {"sources":sources,"source_modes":modes,"native":value,"outputs":{n:identity(row["raw"])for n,row in outputs.items()},
         "scope":{"native_target":"aarch64-unknown-linux-gnu","ordinary_executor_selected":False,"schedule_co_selection_qualified":False,"whole_chain_native":False}}
def output_state(path):
    path = Path(path)
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    raw = read_file(path)
    require(native.file_state(path.lstat()) == native.file_state(before),
            "profile output changed during identity capture")
    return {"raw": raw, "mode": stat.S_IMODE(before.st_mode),
            "version": native.file_state(before)}

def previous_files(root, names):
    return {name: output_state(Path(root) / native.relative(name)) for name in names}

def atomic_bytes(path, raw, prefix):
    fd, name = tempfile.mkstemp(prefix=prefix, dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
        return temporary
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise

def install_files(root, files, baseline, check):
    """Install both products and preserve concurrent changes during rollback."""
    root = Path(root)
    staged, descriptors, stage_states, owned, installed = {}, {}, {}, {}, []
    require(set(files) == set(baseline) == set(OUTPUTS), "profile installation roster differs")
    require(all(row is None or row["mode"] == 0o644 for row in baseline.values()),
            "profile predecessor output mode differs")
    try:
        require(previous_files(root, files) == baseline, "profile publication changed before install")
        for name, raw in files.items():
            path = root / name
            require(path.parent.resolve() == path.parent and path.parent.is_dir(), "linked publication parent")
            staged[name] = atomic_bytes(path, raw, ".profile-publish-")
            descriptors[name] = os.open(staged[name], os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            stage_states[name] = output_state(staged[name])
            require(stage_states[name]["version"] == native.file_state(os.fstat(descriptors[name])),
                    "profile staged descriptor differs")
        require(previous_files(root, files) == baseline, "profile publication changed while staging")
        for name in files:
            require(previous_files(root, [name])[name] == baseline[name],
                    "profile concurrent publication change")
            require(output_state(staged[name]) == stage_states[name], "profile staged file changed")
            os.replace(staged[name], root / name)
            installed.append(name)
            info = os.fstat(descriptors[name])
            owned[name] = {"raw": files[name], "mode": 0o644, "version": native.file_state(info)}
            require(output_state(root / name) == owned[name], "profile installed file differs")
        require(previous_files(root, files) == owned, "profile installed interval differs")
        check()
        require(previous_files(root, files) == owned, "profile publication changed during final verification")
    except BaseException as error:
        conflicts = []
        for name in reversed(installed):
            path = root / name
            try:
                require(output_state(path) == owned[name],
                        "concurrent profile publication changed during rollback")
                if baseline[name] is None:
                    path.unlink()
                else:
                    temporary = atomic_bytes(path, baseline[name]["raw"], ".profile-rollback-")
                    try:
                        require(output_state(path) == owned[name],
                                "concurrent profile publication changed before restore")
                        os.replace(temporary, path)
                    finally:
                        temporary.unlink(missing_ok=True)
            except BaseException as rollback_error:
                conflicts.append({"path": name, "error": str(rollback_error)})
        if conflicts:
            raise RuntimeError("profile rollback preserved conflicting paths: " + str(conflicts)) from error
        raise
    finally:
        for descriptor in descriptors.values():
            os.close(descriptor)
        for name, path in staged.items():
            if path.exists() or path.is_symlink():
                try:
                    if output_state(path) == stage_states.get(name):
                        path.unlink()
                except (OSError, ValueError):
                    pass


def build(output,compiler=None,*,install=False):
 from . import qualify
 out=native.fresh_output(output)
 require(read_file(ROOT/PREFIX/"publish.py")==LOADED,"loaded ARM publisher changed")
 compiler=common.compiler_root(compiler or os.environ.get("HIA_DIRECT_TOOLCHAIN_ROOT"))
 common.require_arm();qualified=image_identity.qualified();admission=common.snapshot()
 anchor=historical_owner()
 names=source_names();sources=native.capture(ROOT,names);modes=native.source_modes(ROOT,names);baseline=previous_files(ROOT,OUTPUTS)
 out.mkdir(parents=True)
 report={"schema":"trnm.executor-profile.aarch64-publication.v1","status":"FAIL","installed":False,
         "source_admission":admission,"source_map":sources,"source_modes":modes,"historical_owner":anchor,
         "ordinary_executor_selected":False,"schedule_co_selection_qualified":False,"whole_chain_native":False}
 try:
  result=qualify.run(out/"qualification",compiler=compiler);report["qualification"]=result
  require(result["status"]=="ARM_PROFILE_50_ORIGINAL_METHODS_AND_ACTUAL_SLICES_PASS"and result["methods"]==50
          and result["original_configurations"]==4 and result["actual_consumer_count"]==6
          and result["source_archive_control_methods"]==8 and result["typed_bridge_tests"]==3
          and result["actual_slice_boundary_cases"]==40,"complete actual ARM qualification required")
  archive=read_file(out/"qualification/native"/native.ARCHIVE_NAME)
  expected=result["native"];native.inspect_archive(archive,expected)
  require({k:expected[k]for k in("archive","object")}==qualified,"fresh ARM image differs from actual qualified source-owned identity")
  files={NATIVE+MANIFEST:manifest_bytes(sources,archive,expected,modes),NATIVE+HEX:archive.hex().encode(),NATIVE+BINDING:binding_bytes(expected)}
  candidate=out/"candidate"
  for name,raw in files.items():
   p=candidate/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);p.chmod(0o644)
  common.revalidate(admission)
  report["products"]={n:identity(raw)for n,raw in files.items()};report["candidate_root"]=str(candidate)
  if install:
   install_files(ROOT,files,baseline,lambda:verify_existing(ROOT))
   report["installed"]=True
  else:require(previous_files(ROOT,OUTPUTS)==baseline,"existing publication changed during external production")
  report["status"]="ARM_PROFILE_NATIVE_PUBLICATION_PASS_NOT_ORDINARY"
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:
  (out/"result.json").write_bytes(encoded(report))

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path);p.add_argument("--compiler",required=True,type=Path);p.add_argument("--install",action="store_true");a=p.parse_args()
 r=build(a.output,a.compiler,install=a.install);print(json.dumps({"status":r["status"],"installed":r["installed"]}))
