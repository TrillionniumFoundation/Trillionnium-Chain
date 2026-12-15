"""Derive the reviewable HIA coordinator; this is authoring, never a runtime evaluator."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent.parent
SEMANTICS = "def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:\n    if length(s) < 65536:\n        return 102\n    if length(w) < 1328:\n        return 102\n    phase = cp_get(s, 0)\n    if phase == 0:\n        return g9_start(r, s)\n    if phase == 1:\n        return g9_snapshot(r, s, w)\n    return g9_finish(s, u32(107), 0)\n\ndef g9_start(r: readbuf, s: mutbuf) -> u32:\n    n = length(r)\n    if n < 173:\n        return g9_finish(s, u32(100), 0)\n    if n > 684:\n        return g9_finish(s, u32(100), 0)\n    magic = gev2_read_u32(r, usize(0))\n    if magic != 961565255:\n        return g9_finish(s, u32(100), 0)\n    path = gev2_read_u32(r, usize(168))\n    limit = gev2_read_u32(r, usize(132))\n    if path == 0:\n        return g9_finish(s, u32(100), 0)\n    if path > 512:\n        return g9_finish(s, u32(100), 0)\n    if limit == 0:\n        return g9_finish(s, u32(100), 0)\n    if limit > 4096:\n        return g9_finish(s, u32(100), 0)\n    if n != 172 + path:\n        return g9_finish(s, u32(100), 0)\n    i = 172\n    while i < n:\n        if byte(r, i) == 0:\n            return g9_finish(s, u32(100), 0)\n        i = i + 1\n    cp_copy(r, 0, s, 256, n)\n    cp_copy(r, 4, s, 4096, 32)\n    cp_copy(r, 172, s, 4128, path)\n    cp_put(s, 0, 1)\n    cp_put(s, 8, 1)\n    cp_put(s, 16, 32 + path)\n    cp_put(s, 24, 0)\n    return 198\n\ndef g9_snapshot(r: readbuf, s: mutbuf, w: mutbuf) -> u32:\n    if length(r) != 1048576:\n        return g9_finish(s, u32(100), 0)\n    status = tr_read(r, 248)\n    if status != 0:\n        if status == 102:\n            return g9_finish(s, u32(102), 0)\n        return g9_finish(s, u32(100), 0)\n    if tr_read(r, 0) != 23:\n        return g9_finish(s, u32(100), 0)\n    if tr_read(r, 8) != 3:\n        return g9_finish(s, u32(100), 0)\n    n = tr_read(r, 24)\n    if n < 172:\n        return g9_finish(s, u32(100), 0)\n    if n > 1044480:\n        return g9_finish(s, u32(100), 0)\n    cp_copy(r, 4228, s, 128, 40)\n    cp_put(s, 40, n)\n    return g9_compute(r, s, w, n)\n\ndef g9_pack(r: readbuf, s: mutbuf, frame: mutbuf, n: u64) -> u64:\n    g9_write32(frame, 0, 944853575)\n    cp_wout(s, 260, frame, 4, 164)\n    g9_write32(frame, 168, n)\n    cp_copy(r, 4096, frame, 172, n)\n    return n + 172\n\ndef g9_candidate(p: readbuf, s: mutbuf, status: u32) -> u32:\n    if status != u32(0):\n        return g9_finish(s, status, 0)\n    if length(p) != 6221:\n        return g9_finish(s, u32(107), 0)\n    if gev2_read_u32(p, usize(0)) != 943870535:\n        return g9_finish(s, u32(107), 0)\n    body = gev2_read_u32(p, usize(4))\n    if body < 608:\n        return g9_finish(s, u32(107), 0)\n    if body > 6109:\n        return g9_finish(s, u32(107), 0)\n    if not gpo_equal(p, 8, s, 260, 32):\n        return g9_finish(s, u32(107), 0)\n    if not gpo_equal(p, 40, s, 128, 40):\n        return g9_finish(s, u32(107), 0)\n    if not gpo_equal(p, 80, s, 392, 32):\n        return g9_finish(s, u32(107), 0)\n    n = 112 + body\n    cp_copy(p, 0, s, 8192, n)\n    return g9_finish(s, u32(0), n)\n\ndef g9_finish(s: mutbuf, status: u32, n: u64) -> u32:\n    cp_put(s, 0, 2)\n    cp_put(s, 8, 0)\n    cp_put(s, 16, 0)\n    cp_put(s, 24, n)\n    cp_put(s, 32, u64(status))\n    return status\n\ndef g9_clear(s: mutbuf) -> u64:\n    i = 0\n    n = length(s)\n    while i < n:\n        store_byte(s, i, 0)\n        i = i + 1\n    return 0\n"
OWNERSHIP = "\nfn g9_compute(r:readbuf,s:mutbuf,w:mutbuf,n:u64) -> (u32) effects(alloc,read,write,trap) entry(entry)\nblock entry(r:readbuf,s:mutbuf,w:mutbuf,n:u64)\n  prefix:u64 = const() {\"value\":172}\n  size64:u64 = int.add.wrap(n,prefix)\n  size:usize = int.cast(size64) {\"mode\":\"wrap\"}\n  frame:buffer,created:bool = buffer.try_new(size)\n  branch created packet(r,s,w,n,frame) frame_oom(s,frame)\nblock packet(pr:readbuf,ps:mutbuf,pw:mutbuf,pn:u64,pf:buffer)\n  packet_size:usize = const() {\"value\":6221}\n  packet_owner:buffer,packet_created:bool = buffer.try_new(packet_size)\n  branch packet_created execute(pr,ps,pw,pn,pf,packet_owner) packet_oom(ps,pf,packet_owner)\nblock execute(er:readbuf,es:mutbuf,ew:mutbuf,en:u64,ef:buffer,ep:buffer)\n  frame_mut:mutbuf = borrow.mut(ef)\n  framed:u64 = call(er,es,frame_mut,en) {\"function\":\"g9_pack\"}\n  _ = loan.end(frame_mut)\n  frame_read:readbuf = borrow.read(ef)\n  packet_mut:mutbuf = borrow.mut(ep)\n  code:u32 = call(frame_read,packet_mut,ew) {\"function\":\"gr8_readback\"}\n  _ = loan.end(packet_mut)\n  _ = loan.end(frame_read)\n  packet_read:readbuf = borrow.read(ep)\n  result:u32 = call(packet_read,es,code) {\"function\":\"g9_candidate\"}\n  _ = loan.end(packet_read)\n  frame_clear:mutbuf = borrow.mut(ef)\n  cleared_frame:u64 = call(frame_clear) {\"function\":\"g9_clear\"}\n  _ = loan.end(frame_clear)\n  _ = owner.drop(ef)\n  packet_clear:mutbuf = borrow.mut(ep)\n  cleared_packet:u64 = call(packet_clear) {\"function\":\"g9_clear\"}\n  _ = loan.end(packet_clear)\n  _ = owner.drop(ep)\n  ret(result)\nblock frame_oom(fs:mutbuf,ff:buffer)\n  _ = owner.drop(ff)\n  frame_failure:u32 = const() {\"value\":104}\n  frame_zero:u64 = const() {\"value\":0}\n  frame_result:u32 = call(fs,frame_failure,frame_zero) {\"function\":\"g9_finish\"}\n  ret(frame_result)\nblock packet_oom(xs:mutbuf,xf:buffer,xp:buffer)\n  _ = owner.drop(xp)\n  _ = owner.drop(xf)\n  packet_failure:u32 = const() {\"value\":104}\n  packet_zero:u64 = const() {\"value\":0}\n  packet_result:u32 = call(xs,packet_failure,packet_zero) {\"function\":\"g9_finish\"}\n  ret(packet_result)\nend\n\nfn g9_write32(s:mutbuf,at:u64,value:u64) -> (u64) effects(read,write,trap) entry(entry)\nblock entry(s:mutbuf,at:u64,value:u64)\n  _ = call(s,at,value) {\"function\":\"gpo_put32\"}\n  zero:u64 = const() {\"value\":0}\n  ret(zero)\nend\n"
HELPER_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
EXTERNAL = {
    "src/control_plane/core.hepta": ("cp_get", "cp_put", "cp_copy", "cp_wout"),
    "platform/generation_sqlite_owner_v2/owner.hepta": ("gpo_put32", "gpo_equal"),
    "src/service_settlement/generation_event_codec_v2.hepta": ("gev2_read_u32",),
    "src/crypto/sha256_stream.hepta": ("tr_read",),
}


def derive(root):
    helper = root / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    raw = helper.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HELPER_SHA256:
        raise ValueError("Frozen authoring translator changed")
    spec = importlib.util.spec_from_file_location("v9_frozen_ssa_authoring", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    api = {}
    inputs = {str(helper): hashlib.sha256(raw).hexdigest()}
    for relative, names in EXTERNAL.items():
        path = root / "hia" / relative
        data = path.read_bytes()
        signatures = module.signatures(data.decode())
        api.update({name: signatures[name] for name in names})
        inputs[str(path)] = hashlib.sha256(data).hexdigest()
    api["g9_compute"] = (["readbuf", "mutbuf", "mutbuf", "u64"], ["u32"])
    api["g9_write32"] = (["mutbuf", "u64", "u64"], ["u64"])
    text = module.compile_source(SEMANTICS, api, program="trnm_generation_sqlite_readback_owner_v9")
    text = text.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)")
    text += OWNERSHIP
    return text, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.reference_root.resolve(strict=True)
    subprocess.run(["bash", str(root / "scripts/project-preflight.sh"), "--dev"],
                   cwd=root, check=True, capture_output=True, timeout=30)
    text, inputs = derive(root)
    path = HERE / "owner.hepta"
    if args.check:
        if path.read_text() != text:
            raise ValueError("Authored HIA owner differs from its reviewed source")
    else:
        path.write_text(text)
    print(json.dumps({"owner_sha256": hashlib.sha256(text.encode()).hexdigest(),
                      "functions": text.count("\nfn "),
                      "authoring_inputs": inputs, "mode": "check" if args.check else "write"},
                     sort_keys=True))


if __name__ == "__main__":
    main()
