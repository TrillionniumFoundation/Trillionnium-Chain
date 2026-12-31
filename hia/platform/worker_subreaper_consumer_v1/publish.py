"""Generate ordinary subreaper products after actual new-epoch qualification."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
from hia.platform.worker_subreaper_consumer_v1 import provenance,source_contract,qualify
ROOT=Path(__file__).resolve().parents[3]
NATIVE="trillionnium/crates/trnm-worker-agent/native/"
OUTPUTS=(NATIVE+"worker_subreaper_selfhost.manifest",NATIVE+"worker_subreaper_selfhost.hex")
IMAGE_BYTES=40960
IMAGE_SHA256="e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea"
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
LOADER="trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs"
SOURCES=source_contract.SOURCES
def require(value,message):
    if not value:raise ValueError("Ordinary subreaper publication: "+message)
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def save(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
def source_names(root=ROOT):
    raw=(Path(root)/LOADER).read_bytes()
    matches=re.findall(rb"const\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];",raw,re.S)
    require(len(matches)==1,"one literal ordinary loader roster required")
    text=matches[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*',text) is not None,
            "nonliteral ordinary loader roster")
    names=tuple(re.findall(r'"([^"]+)"',text))
    require(names==SOURCES and tuple(sorted(set(names)))==SOURCES and not set(names)&set(OUTPUTS),
            "complete source roster differs or publication is self-referential")
    return names
def capture(root):
    return {name:provenance.pin(Path(root)/name) for name in source_names(root)}
def stable_sources(physical):
    return {name:{key:value[key] for key in ("bytes","sha256","mode")} for name,value in physical.items()}
def inspect_image(raw):
    require(identity(raw)=={"bytes":IMAGE_BYTES,"sha256":IMAGE_SHA256},"complete native image differs")
    expected=(b"\x7fELF\x02\x01\x01"+bytes(9),2,62,1,0x4000e8,64,0,0,64,56,3,0,0,0)
    require(struct.unpack_from("<16sHHIQQQIHHHHHH",raw)==expected,"ordinary ELF header differs")
    segments=[struct.unpack_from("<IIQQQQQQ",raw,64+56*i) for i in range(3)]
    require(segments==[(1,5,0,0x400000,0x400000,36864,36864,4096),
                       (1,6,36864,0x409000,0x409000,4096,4096,4096),
                       (0x6474e551,6,0,0,0,0,0,16)],"ordinary image W^X geometry differs")
    require(raw[36864:]==b"\3"+bytes(4095),"native process Once initial state differs")
    require(raw[2496:2504]==bytes(8),"initial fixed pidfd callback slot differs")
    return {**identity(raw),"pidfd_callback_slot":2496,"pidfd_bridge_entry":2560,"format":"ELF64LE","machine":"x86_64","writable_offset":36864,
            "writable_bytes":4096,"install":744,"snapshot":1768,"release":2024}

def manifest_bytes(sources,image):
    require(type(sources) is dict and tuple(sources)==SOURCES,"manifest source order/roster differs")
    inspect_image(image)
    rows=["trnm-worker-subreaper-consumer-selfhost-v1","compiler "+COMPILER_SHA256,
          f"image {IMAGE_BYTES} {IMAGE_SHA256}","layout 36864 4096 744 1768 2024"]
    for name,pin in sources.items():
        require(type(pin) is dict and set(pin)=={"bytes","sha256","mode"} and
                type(pin["bytes"]) is int and 0<=pin["bytes"]<=16<<20 and
                type(pin["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",pin["sha256"]) and
                type(pin["mode"]) is int and pin["mode"] in (0o644,0o755),
                "malformed source identity: "+name)
        rows.append(f"source {pin['bytes']} {pin['mode']:o} {pin['sha256']} {name}")
    return ("\n".join(rows)+"\n").encode()
def _verify_candidate(root=ROOT):
    root=Path(root);relationship=source_contract.verify(root);before=capture(root)
    outputs={name:provenance.pin(root/name) for name in OUTPUTS}
    require(all(pin["mode"]==0o644 for pin in outputs.values()),"ordinary product mode differs")
    encoded=(root/OUTPUTS[1]).read_bytes()
    require(re.fullmatch(rb"[0-9a-f]{81920}\n",encoded) is not None,"image hex is noncanonical")
    image=bytes.fromhex(encoded[:-1].decode())
    require((root/OUTPUTS[0]).read_bytes()==manifest_bytes(stable_sources(before),image),
            "installed current source/image binding differs")
    require(capture(root)==before,"candidate source interval changed")
    require(all(provenance.pin(root/name)==pin for name,pin in outputs.items()),
            "candidate output interval changed")
    return {"sources":stable_sources(before),"source_physical":before,"outputs":outputs,
            "native":inspect_image(image),"source_relationship":relationship,
            "committed_source_verified":False,"ordinary_dispatch_qualified":False}
def verify_existing(root,head):
    root=Path(root);before=source_contract.committed(root,head,(*SOURCES,*OUTPUTS))
    value=_verify_candidate(root)
    require(source_contract.committed(root,head,(*SOURCES,*OUTPUTS))==before,
            "committed publication interval changed")
    return {**value,"committed_source_verified":True,"head":head}
def build(output):
    out=Path(output).absolute()
    require(out.resolve()==out and not out.exists() and not out.is_relative_to(ROOT),
            "fresh canonical external publication output required")
    out.mkdir(parents=True)
    report={"schema":"trnm.worker-subreaper-consumer-publication.v1","status":"FAIL",
            "installed":False,"committed_source_verified":False,
            "ordinary_dispatch_qualified":False,"whole_worker_native":False}
    try:
        relationship=source_contract.verify();before=capture(ROOT)
        qualified=qualify.run(out/"qualification")
        require(qualified["status"]=="PASS" and qualified["source_before"]==before and
                qualified["source_after"]==before,"actual complete qualification differs")
        require(len(qualified["concurrency"])==9 and len(qualified["typed"])==18 and
                all(row["status"]=="PASS" for row in qualified["concurrency"]+qualified["typed"]),
                "complete runtime denominator differs")
        image_path=Path(qualified["selected_image_path"])
        require(image_path.is_relative_to(out/"qualification/construction") and
                provenance.pin(image_path)==qualified["selected_image"],"actual emitted image changed")
        image=image_path.read_bytes();native=inspect_image(image)
        files={OUTPUTS[0]:manifest_bytes(stable_sources(before),image),
               OUTPUTS[1]:image.hex().encode()+b"\n"}
        directory=out/"publication";directory.mkdir();outputs={}
        for name,raw in files.items():
            path=directory/Path(name).name;path.write_bytes(raw);path.chmod(0o644)
            pin=provenance.pin(path)
            require({k:pin[k] for k in ("bytes","sha256")}==identity(raw),"candidate readback differs")
            outputs[name]={"path":str(path),**pin}
        require(capture(ROOT)==before,"actual source interval changed")
        report.update(status="PASS",source_relationship=relationship,source_before=before,
                      source_after=capture(ROOT),native=native,outputs=outputs,
                      qualification=provenance.pin(out/"qualification/report.json"))
    except BaseException as error:
        report["error"]={"type":type(error).__name__,"message":str(error)}
    save(out/"report.json",report)
    return report
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    result=build(parser.parse_args().output)
    print(json.dumps({"status":result["status"],"installed":False,"ordinary_dispatch_qualified":False}))
    raise SystemExit(0 if result["status"]=="PASS" else 1)
