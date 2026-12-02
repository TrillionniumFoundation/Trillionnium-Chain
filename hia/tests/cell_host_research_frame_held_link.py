"""Private hosted original CHB1 receiver test; local invocation uses no socket."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import re
import struct
import tarfile
import tempfile

from hia.platform.bench.main_build import exact_native_text
from hia.tests import cell_host_research_frame_probe as probe
from hia.tests.test_da_cell_adoption_transition import BUILD_INPUTS, ROOT, RUST_TREE, compile_original, digest, run
from hia.tools.toolchain import build_native

CALLER = Path(__file__).with_name("rust_da_cell_host_research_frame_held_link.rs")
BRIDGE = Path(__file__).with_name("rust_da_cell_host_research_frame_static_bridge.rs")
SELECTOR = probe.descriptor.CASE + "research_fds::research_fd_sender_transfers_actual_complete_sealed_pair_with_original_deadline"
LOCAL = probe.descriptor.CASE + "research_fds::hia_exact_static_frame_no_socket"
OBJECT ="trnm_chb1_fixture.o"
ARCHIVE = "libtrnm_chb1_fixture.a"
PINS = (
    "59458da0e4c773c83d218d4130a4c1e36237d7cd8d89f97f6722df956edb1c7e",
    "7f01e0c5ac6d9ff953ae56bf88b3351c6a9db800a883b7a8ba0b1f978fdce878",
    "9e1e881bd0d26f8ee4a1a5efe539e986a32ee830fdd72dbf967318923ab2675c",
    "97a76cacba51a8864ddaa671cbcff2b7df417bfa496c93cbaa414e5b6dabc35f",
)
SENDER_OBSERVATION = b"        let mut position = 0;\n"
RECEIVER_OBSERVATION = b"            sender.join().unwrap().unwrap();\n"
RECEIPT = b"HIA_CHB1_HOSTED_NATIVE_FRAME_RECEIVED "


def apply_exact(raw, edits):
    out = raw
    for before, after in edits:
        if out.count(before) != 1:
            raise ValueError("Ambiguous exact original test-splice anchor")
        out = out.replace(before, after)
    restored = out
    for before, after in reversed(edits):
        if restored.count(after) != 1:
            raise ValueError("Ambiguous original restoration")
        restored = restored.replace(after, before)
    if restored != raw:
        raise ValueError("Original fixture restoration differs")
    return out


def prepare(root):
    git = ["git", "-C", ROOT]
    if run([*git,"rev-parse","HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
        raise ValueError("Wrong frozen original Rust workspace")
    run([*git,"diff","--quiet","HEAD","--","trillionnium"])
    archive = run([*git,"archive","--format=tar",RUST_TREE],timeout=45).stdout
    (root/"trillionnium").mkdir()
    with tarfile.open(fileobj=BytesIO(archive),mode="r:") as view:
        view.extractall(root/"trillionnium",filter="data")
    for name in BUILD_INPUTS:
        data = run([*git,"show","HEAD:"+name]).stdout
        dst = root/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
    module, tests = ((root/p).read_bytes() for p in (probe.MODULE,probe.TESTS))
    if tuple(map(digest,(module,tests))) != probe.PINS:
        raise ValueError("Wrong frozen source for hosted fixture")
    packing, rest = probe.BODY_END.split(b"        // The same original complete held file roster",1)
    if not rest.endswith(b"        Ok((native,frame))\n    }\n}\n"):
        raise ValueError("Unexpected packing scope")
    gate = b"#[cfg(test)]\n"
    staged = apply_exact(module, (
        (probe.CAPTURE_READY,probe.CAPTURE_READY+b"        "+gate+b"        let mut captured_native = Vec::new();\n"),
        (probe.CAPTURE_SITE,b"                "+gate+probe.CAPTURE+probe.CAPTURE_SITE),
        (SENDER_OBSERVATION,b"""        #[cfg(test)]
        let frame = {
            assert_eq!(files.len(), 4);
"""+packing+b"""
            hia_fixture_native_outgoing_frame(&native, &frame)
        };
"""+SENDER_OBSERVATION),
    ))
    observed = apply_exact(tests, ((RECEIVER_OBSERVATION, RECEIVER_OBSERVATION+b"""
            let bytes = super::super::fd_handoff::hia_fixture_native_outgoing_len();
            assert_eq!(bytes, length + 4);
            println!("HIA_CHB1_HOSTED_NATIVE_FRAME_RECEIVED {bytes} 4");
"""),))
    caller = CALLER.read_bytes()
    pure = probe.instrument(root)[root/probe.MODULE]
    if not pure.startswith(module):
        raise ValueError("Missing exact original pre-I/O oracle composition")
    no_socket_case = b"""
#[test]
fn hia_exact_static_frame_no_socket() {
    with_research_handoff(|handoff, execution| {
        let (typed, original) = handoff.hia_original_held_outgoing_frame_only(
            execution, Instant::now() + Duration::from_secs(3), &AtomicBool::new(false)
        ).unwrap();
        let native = super::super::fd_handoff::hia_fixture_native_outgoing_frame(&typed, &original);
        assert_eq!(native, original);
        assert_eq!(&native[..4], &((native.len() - 4) as u32).to_be_bytes());
        println!("HIA_CHB1_LINKED_NO_SOCKET {}", native.len());
    });
}
"""
    sources = {root/probe.MODULE: staged+b"\n"+caller+pure[len(module):],
               root/probe.TESTS: observed+no_socket_case}
    for path,data in sources.items():
        path.write_bytes(data)
    return sources


def static_member(root):
    pin=json.loads((ROOT/"hia/qualification/compiler-binding.json").read_bytes())["compiler_sha256"]
    if os.environ.get("HIA_NATIVE_COMPILER_SHA256") != pin:
        raise ValueError("Exact qualified Selfhost pin required")
    obj=root/OBJECT
    receipt,_=build_native(probe.SOURCE,obj,kind="object",backend="selfhost",byte_exports=("f0",),
                           compiler=os.environ["HIA_NATIVE_COMPILER"],compiler_sha256=pin)
    data=obj.read_bytes()
    text=exact_native_text(data)
    if (digest(data),digest(text),receipt["compiler_wire_sha256"],
            receipt["chain_migration"]["composed_source_sha256"]) != PINS or (
            receipt["artifact_sha256"] != PINS[0] or receipt["claims"]["fallback_used"]):
        raise ValueError("Frozen HOF1 static closure changed")
    archive=root/ARCHIVE
    run(["ar","crsD",archive,obj])
    if run(["ar","t",archive]).stdout != OBJECT.encode()+b"\n" or run(["ar","p",archive,OBJECT]).stdout != data:
        raise ValueError("Unexpected member in static archive")
    return archive,text


def verify_executable(binary,text):
    [entry] = [line for line in run(["nm","--defined-only",binary]).stdout.splitlines()
               if line.endswith(b" T f0")]
    address=int(entry.split()[0],16)
    raw=binary.read_bytes()
    header=struct.unpack_from("<16sHHIQQQIHHHHHH",raw)
    if header[0][:7] != b"\x7fELF\x02\x01\x01" or header[2] != 62 or header[9] != 56:
        raise ValueError("Wrong linked x86_64 fixture")
    segments=[struct.unpack_from("<IIQQQQQQ",raw,header[5]+56*i) for i in range(header[10])]
    sites=[off+address-base for kind,flags,off,base,_,size,_,_ in segments
           if kind==1 and flags==5 and base<=address and address+len(text)<=base+size]
    if len(sites) != 1 or raw[sites[0]:sites[0]+len(text)] != text:
        raise ValueError("Final test executable did not retain exact stock f0 text")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hosted-receiver",action="store_true")
    args=parser.parse_args()
    if (platform.system(),platform.machine()) != ("Linux","x86_64"):
        raise ValueError("Only Linux x86_64 pinned stock fixture")
    if args.hosted_receiver and (os.environ.get("GITHUB_ACTIONS"),os.environ.get("RUNNER_OS")) != ("true","Linux"):
        raise ValueError("Receiver mode restricted to the designated hosted Linux runner")
    hosted_scope={}
    if args.hosted_receiver:
        actual=run(["git","rev-parse","HEAD"]).stdout.decode().strip()
        expected=os.environ.get("EXPECTED_CHB1_HEAD","")
        run_id=os.environ.get("GITHUB_RUN_ID","")
        attempt=os.environ.get("GITHUB_RUN_ATTEMPT","")
        if (re.fullmatch("[0-9a-f]{40}",expected) is None or actual != expected
                or os.environ.get("GITHUB_REPOSITORY") != "TrillionniumFoundation/Trillionnium-Chain"
                or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
                or os.environ.get("RUNNER_ARCH") != "X64"
                or not run_id.isascii() or not run_id.isdecimal()
                or not attempt.isascii() or not attempt.isdecimal()):
            raise ValueError("Missing exact authorized hosted head, attempt, or target")
        hosted_scope={"head":actual,"run_id":run_id,"run_attempt":attempt,"runner_arch":"X64"}
    if any(os.environ.get(k) for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER")):
        raise ValueError("Expected exact fixture linker settings")
    with tempfile.TemporaryDirectory(prefix="trnm-chb1-held-link-") as directory:
        root=Path(directory)
        overlay=prepare(root)
        archive,text=static_member(root)
        archive_before=archive.read_bytes()
        rust_request=os.environ.get("TRNM_HIA_RUSTC",os.environ.get("RUSTC","rustc"))
        sysroot=Path(run([rust_request,"--print","sysroot"]).stdout.decode().strip()).resolve(strict=True)
        rustc=sysroot/"bin/rustc"
        if not run([rustc,"--version"]).stdout.startswith(b"rustc 1.95.0 (59807616e "):
            raise ValueError("Frozen bridge Rust required")
        bridge=root/"libtrnm_chb1_fixed_bridge.rlib"
        bridge_source=BRIDGE.read_bytes()
        run([rustc,"--edition=2021","--crate-type=rlib","--crate-name=trnm_chb1_fixed_bridge",
             "-L",f"native={root}",BRIDGE,"-o",bridge],timeout=30)
        bridge_before=bridge.read_bytes()
        try:
            os.environ["CARGO_ENCODED_RUSTFLAGS"]="\x1f".join(
                ("--extern",f"trnm_chb1_fixed_bridge={bridge}"))
            binary=compile_original(root)
        finally:
            os.environ.pop("CARGO_ENCODED_RUSTFLAGS")
        verify_executable(binary,text)
        binary_sha=digest(binary.read_bytes())
        local=run([binary,"--exact",LOCAL,"--nocapture","--test-threads=1"],cwd=root,timeout=35)
        prefix=b"HIA_CHB1_LINKED_NO_SOCKET "
        [scope]=[line.split(prefix,1)[1] for line in local.stdout.splitlines() if prefix in line]
        if (local.stderr or b"1 passed; 0 failed" not in local.stdout
                or not scope.isdigit() or not 4<int(scope)<=131076):
            raise ValueError("Missing exact static f0 no-socket parity")
        record={"compiled_frozen_original": True,"linked_no_socket_frame_bytes":int(scope),"native_object_sha256":PINS[0],
                "native_text_sha256":PINS[1],"linked_binary_sha256":binary_sha,
                "receiver_executed":False}
        if args.hosted_receiver:
            observed=run([binary,"--exact",SELECTOR,"--nocapture","--test-threads=1"],cwd=root,timeout=35)
            [claim]=[line.split(RECEIPT,1)[1].split() for line in observed.stdout.splitlines() if RECEIPT in line]
            if (observed.stderr or b"1 passed; 0 failed" not in observed.stdout or len(claim)!=2
                    or claim[1]!=b"4" or not claim[0].isdigit() or not 4<int(claim[0])<=131076):
                raise ValueError("Missing actual exact original receiver/native on-wire evidence")
            record.update(receiver_executed=True,frame_bytes=int(claim[0]),received_descriptors=4,
                          receiver_stdout_sha256=digest(observed.stdout),**hosted_scope)
            print(observed.stdout.decode(),end="")
        if (archive.read_bytes()!=archive_before or bridge.read_bytes()!=bridge_before or BRIDGE.read_bytes()!=bridge_source
                or any(path.read_bytes()!=blob for path,blob in overlay.items())
                or digest(binary.read_bytes())!=binary_sha):
            raise ValueError("Linked source/artifact changed")
        print(json.dumps(record,sort_keys=True))


if __name__ == "__main__":
    main()
