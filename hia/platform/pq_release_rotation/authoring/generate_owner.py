"""Author an ELF relocation object; the delivered bytes are emitted by HIA."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,os.environ["HIA_TOOLCHAIN_ROOT"])
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source
from hepta.hia_agent_assembly import assemble_program

def reference():
    from hia.platform.pq_release_rotation.authoring.compose_reference import compose
    if (HERE.parent / "owner_linux_x64.S").read_bytes() != compose():
        raise ValueError("Frozen native primitive composition differs")
    with tempfile.TemporaryDirectory(prefix="trnm-release-rotation-author-") as name:
        path=Path(name)/"owner.o"
        result=subprocess.run(["/usr/bin/as","--64",str(HERE.parent/"owner_linux_x64.S"),"-o",str(path)],
                              capture_output=True,timeout=30)
        if result.returncode or result.stdout or result.stderr:
            raise ValueError("PQ release ownership reference assembler failed: "+repr(result.stderr))
        return path.read_bytes()

def generate():
    raw=reference()
    if len(raw)%8:
        raise ValueError("ELF64 ownership object is not aligned")
    words=[(8+at,int.from_bytes(raw[at:at+8],"little")) for at in range(0,len(raw),8) if any(raw[at:at+8])]
    groups=[words[at:at+96] for at in range(0,len(words),96)]
    lines=["def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:",
           "    if length(r) != 8:","        return 100",
           "    if tu_read(r) != "+str(int.from_bytes(b"RLROT001","little"))+":","        return 100",
           "    if length(o) < "+str(len(raw)+8)+":","        return 101",
           "    fill(o, 0, "+str(len(raw)+8)+", 0)",
           "    tu_put(o, 0, "+str(len(raw))+")"]
    lines.extend("    tu_chunk_"+str(i)+"(o)" for i in range(len(groups)))
    lines.extend(["    return 0",""])
    for i,rows in enumerate(groups):
        lines.append("def tu_chunk_"+str(i)+"(o: mutbuf) -> u64:")
        lines.extend("    tu_put(o, "+str(at)+", "+str(value)+")" for at,value in rows)
        lines.extend(["    return 0",""])
    lines.extend(["def tu_read(r: readbuf) -> u64:","    index = 0","    value = 0","    while index < 8:",
                  "        value = value | (byte(r, index) << (index * 8))","        index = index + 1",
                  "    return value","",
                  "def tu_put(o: mutbuf, at: u64, value: u64) -> u64:",
                  "    index = 0","    while index < 8:",
                  "        store_byte(o, at + index, value >> (index * 8))",
                  "        index = index + 1","    return 0",""])
    source=compile_source("\n".join(lines),{},program="trnm_pq_release_rotation_owner_emitter_v1").encode()
    assemble_program(source)
    return source,{"schema":"trnm.pq-release-rotation-authoring.v1","owner_object_bytes":len(raw),
                   "owner_object_sha256":hashlib.sha256(raw).hexdigest(),
                   "assembly_sha256":hashlib.sha256((HERE.parent/"owner_linux_x64.S").read_bytes()).hexdigest(),
                   "source_sha256":hashlib.sha256(source).hexdigest(),"source_bytes":len(source),
                   "native_emitter_required":True,"runtime_host_proxy":False}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true")
    p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    raw,proof=generate();target=HERE.parent/"owned_emitter.hepta"
    if a.check:
        if target.read_bytes()!=raw:raise ValueError("Ownership emitter changed")
    else:target.write_bytes(raw)
    a.receipt.write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n")
    print(json.dumps(proof,sort_keys=True))
