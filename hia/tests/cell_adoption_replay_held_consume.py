"""Opt-in source-bound test-only adoption replay consumption inside SQLite."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import tempfile
from unittest.mock import patch

from hia.platform.bench.main_build import exact_native_text
from hia.tests.cell_host_research_frame_held_link import verify_executable
from hia.tests import test_da_cell_adoption_transition as old
from hia.tools.toolchain import build_native

CALLER = Path(__file__).with_name("rust_da_cell_adoption_replay_held_consume.rs")
BRIDGE = Path(__file__).with_name("rust_da_cell_adoption_replay_static_bridge.rs")
PINS = (
    "6f41d706259217a09f22d931275369117aa565ae5ea72d6d19c536def0320a2c",
    "cfc1fbd2a906b08447478af2f183ce63aa7b2fecc1497a4ec2257ec174d34de8",
    "c477033ab4f9cb204073d29f9b9261eb5804b00fb2ae9064a2b726a04fc3ac89",
    "d8d7192e6cf627ef41025ecfda14372da6b0210266ca8db3982c197eb672a620",
)
OLD_CALL = b"        native_replay_evidence(1, &evidence, &candidate.observations)?;"
NEW_CALL = b"        native_consume_held_replay(1, &evidence, &candidate.observations)?;"
CASES = (
    "cell::adoption::store::native_consumed_held_replay_typed_boundaries",
    "cell::adoption::tests::all_four_actions_rollback_with_a_new_revision_and_exact_cold_readback",
    "cell::adoption::tests::lost_reply_reconciles_the_original_request_and_precommit_cut_rolls_back",
)


def emitted_original(root):
    overlay,leaf=old.prepare(root)
    if overlay.count(OLD_CALL)!=1:
        raise ValueError("Missing original held-row call after frozen observe")
    changed=overlay.replace(OLD_CALL,NEW_CALL)
    if changed.count(NEW_CALL)!=1 or changed.replace(NEW_CALL,OLD_CALL)!=overlay:
        raise ValueError("Non-mechanical original caller change")
    (root/old.OWNER).write_bytes(changed)
    caller=CALLER.read_bytes()
    body=old.PROBE.read_bytes()+b"\n"+caller
    leaf.write_bytes(body)
    return changed,leaf,body,caller


def archive_member(root):
    binding=json.loads((old.ROOT/"hia/qualification/compiler-binding.json").read_bytes())
    pin=binding["compiler_sha256"]
    if os.environ.get("HIA_NATIVE_COMPILER_SHA256")!=pin:
        raise ValueError("Missing exact Selfhost release pin")
    source=old.REPLAY
    obj=root/"rae1.o"
    receipt,_=build_native(source,obj,kind="object",backend="selfhost",byte_exports=("f0",),
                           compiler=os.environ["HIA_NATIVE_COMPILER"],compiler_sha256=pin)
    raw=obj.read_bytes()
    text=exact_native_text(raw)
    if (old.digest(raw),old.digest(text),receipt["compiler_wire_sha256"],
            receipt["chain_migration"]["composed_source_sha256"])!=PINS or (
            receipt["artifact_sha256"]!=PINS[0] or receipt["claims"]["fallback_used"]):
        raise ValueError("Wrong exact stock RAE1 private object")
    archive=root/"libtrnm_adoption_replay_fixture.a"
    old.run(["ar","crsD",archive,obj])
    if old.run(["ar","t",archive]).stdout!=b"rae1.o\n" or old.run(["ar","p",archive,"rae1.o"]).stdout!=raw:
        raise ValueError("Wrong exact immutable fixture archive")
    return archive,text


def lines_for(lines, label):
    return [tuple(line.split(label,1)[1].split()) for line in lines if label in line]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected-task",action="store_true")
    args=parser.parse_args()
    if (platform.system(),platform.machine())!=("Linux","x86_64"):
        raise ValueError("Only the fixed private x86-64 original SQLite fixture")
    if any(os.environ.get(k) for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS",
            "RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER")):
        raise ValueError("Expected exact fixture link settings")
    with tempfile.TemporaryDirectory(prefix="trnm-rae1-held-consume-") as d:
        root=Path(d)
        overlay,leaf,body,caller=emitted_original(root)
        selected_observation={}
        selected_overlay={}
        if args.selected_task:
            from hia.tests import cell_adoption_replay_selected_task as selected_task
            selected_overlay=selected_task.overlay_task(root,overlay)
            overlay=selected_overlay[root/old.OWNER]
        archive,text=archive_member(root)
        archive_bytes=archive.read_bytes()
        request=os.environ.get("TRNM_HIA_RUSTC",os.environ.get("RUSTC","rustc"))
        sysroot=Path(old.run([request,"--print","sysroot"]).stdout.decode().strip()).resolve(strict=True)
        rustc=sysroot/"bin/rustc"
        if not old.run([rustc,"--version"]).stdout.startswith(b"rustc 1.95.0 (59807616e "):
            raise ValueError("Frozen bridge Rust required")
        bridge=root/"libtrnm_adoption_replay_static_bridge.rlib"
        bridge_source=BRIDGE.read_bytes()
        old.run([rustc,"--edition=2021","--crate-type=rlib","--crate-name=trnm_adoption_replay_static_bridge",
                 "-L",f"native={root}",BRIDGE,"-o",bridge],timeout=30)
        bridge_bytes=bridge.read_bytes()
        flags="\x1f".join(("--extern",f"trnm_adoption_replay_static_bridge={bridge}"))
        with patch.dict(os.environ,{"CARGO_ENCODED_RUSTFLAGS":flags}):
            binary=old.compile_original(root)
        verify_executable(binary,text)
        binary_sha=old.digest(binary.read_bytes())
        results=[]
        for case in (*CASES, selected_task.CASE) if args.selected_task else CASES:
            run=old.run([binary,"--exact",case,"--nocapture","--test-threads=1"],cwd=root,timeout=45)
            if b"1 passed; 0 failed" not in run.stdout or run.stderr:
                raise ValueError("Missing independently successful frozen original selector")
            lines=run.stdout.splitlines()
            initial=lines_for(lines,b"HIA_ADOPTION_REPLAY_EVIDENCE ")
            consumed=lines_for(lines,b"HIA_ADOPTION_REPLAY_CONSUMED ")
            if not consumed or initial!=consumed or any(len(r)!=3 for r in consumed):
                raise ValueError("Original pre-transition typed native/old identity changed")
            cases_result=[(int(phase),int(code),bytes.fromhex(raw.decode("ascii"))) for phase,code,raw in consumed]
            if any(frame[:4]!=b"RAE1" or len(frame)>2120 for _,_,frame in cases_result):
                raise ValueError("Unexpected typed immutable frame")
            if case==CASES[0]:
                assert [(p,c) for p,c,_ in cases_result]==[(0,0),(0,10),(0,11)]
            else:
                assert {phase for phase,_,_ in cases_result}=={1}
                assert {code for _,code,_ in cases_result}=={0}
            if args.selected_task and case==selected_task.CASE:
                selected_observation=selected_task.observation(run)
            results.append({"selector":case,"count":len(consumed),"sha256":sha256(run.stdout).hexdigest()})
        if (leaf.read_bytes()!=body or CALLER.read_bytes()!=caller or BRIDGE.read_bytes()!=bridge_source
                or (root/old.OWNER).read_bytes()!=overlay or binary_sha!=old.digest(binary.read_bytes())
                or any(path.read_bytes()!=raw for path,raw in selected_overlay.items())
                or archive.read_bytes()!=archive_bytes or bridge.read_bytes()!=bridge_bytes):
            raise ValueError("Private frozen runner or sources changed")
        print(json.dumps({"native_stock":"selfhost","cases":results,
                          "linked_binary_sha256":binary_sha,"native_object_sha256":PINS[0],
                          "native_text_sha256":PINS[1],"production_modified":False,**selected_observation},sort_keys=True))


if __name__=="__main__":
    main()
